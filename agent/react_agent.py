import json
import os
from typing import Any
from dotenv import load_dotenv
from openai import OpenAI

from tools.registry import execute_tool, get_openai_tools

# ==================== 1. 加载环境变量与初始化客户端 ====================
# 自动读取项目根目录下的 .env 文件，将其中的键值对注入系统环境变量
load_dotenv()

API_KEY = os.getenv("LLM_API_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")  # 若使用中转站或 DeepSeek/Qwen 等兼容接口，在 .env 中配置此项
MODEL_NAME = os.getenv("LLM_MODEL", "gpt-4o-mini")  # 第二个参数为默认值，未配置时自动兜底

# 启动前强校验（Fail-Fast 机制）：缺少密钥直接阻断启动，避免跑到请求阶段才报错
if not API_KEY:
    raise ValueError("未检测到 LLM_API_KEY，请检查项目根目录下的 .env 文件是否配置正确！")

# 初始化 OpenAI 兼容客户端（当 BASE_URL 为 None 时，SDK 会自动使用官方默认地址）
client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


# ==================== 2. 定义系统提示词（Agent 行为铁律） ====================
SYSTEM_PROMPT = """你是一位资深的「电商与小红书闭环运营专家」，擅长商品利润核算与爆款种草文案撰写。
在执行任何任务时，你必须严格遵守以下两条行动纪律：

1. 【利润核算纪律】：凡涉及商品利润、净利率、保本最低售价计算或盈亏风险评估，严禁自行心算或估算，必须调用 `calculate_profit` 工具获取精确结果。
2. 【文案合规纪律】：凡输出商品卖点或小红书种草文案前，必须先调用 `check_compliance` 工具进行违禁词审查。若返回结果中 `is_compliant` 为 `false`，你必须根据 `suggestion` 提示删改所有违规词，并**再次调用 `check_compliance` 复检**，直到 `is_compliant` 变为 `true` 为止，才能向用户输出最终运营报告。"""


# ==================== 3. 参数哈希 ====================
def _build_tool_fingerprint(tool_name: str, raw_args: str) -> tuple[str, str]:
    """
    为工具调用生成唯一指纹 (tool_name, normalized_args)，用于识别重复错误调用。
    """
    try:
        # 1. 先反序列化再按 key 排序序列化，消除 {"a":1,"b":2} 与 {"b":2,"a":1} 的顺序差异
        parsed = json.loads(raw_args)
        normalized = json.dumps(parsed, sort_keys=True, ensure_ascii=False)
    except json.JSONDecodeError:
        # 2. 兜底：如果模型输出了非法 JSON（如截断、缺引号），退回去除首尾空白的原始字符串
        normalized = raw_args.strip()

    # Python 的 tuple 不可变且天然可哈希，可直接作为 dict 的 key
    return (tool_name, normalized)


# ==================== 4. ReAct 核心推理与行动循环 ====================
def run_react_agent(user_prompt: str, max_steps: int = 20) -> str:
    """
    函数作用：驱动大模型执行 Thought -> Action -> Observation 循环，
    自动调度工具并在达成目标后输出最终回复；超过最大步数则触发安全熔断。
    """
    # 初始化对话上下文列表（整个多轮工具调用的状态机都保存在这个 list 里）
    messages: list[Any] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    # 维护 (工具名, 归一化参数) -> 失败次数 的映射，用于防死循环熔断
    failed_counts: dict[tuple[str, str], int] = {}

    # range(1, max_steps + 1) 生成 1 到 max_steps 的整数序列，限制最大循环次数防止死循环烧钱
    for step in range(1, max_steps + 1):
        print(f"\n--- [Step {step}/{max_steps}] 正在请求大模型推理 ---")

        # 发起带工具定义的 Chat Completion 请求
        # temperature=0.2：较低的温度让模型提取 JSON 参数更严谨，同时保留适度的文案改写能力
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=get_openai_tools(),
            temperature=0.2,
        )

        # 取出模型本轮生成的消息对象
        assistant_msg = response.choices[0].message

        # 【退出条件】：如果 tool_calls 为空，说明模型认为信息已收集完毕，直接给出最终回答
        if not assistant_msg.tool_calls:
            print(f"--- [Step {step}] 推理完成，准备输出最终报告 ---")
            return assistant_msg.content or ""

        # 【执行动作】：必须先把模型本轮的 assistant_msg（包含 tool_calls 请求）追加进历史消息！
        # OpenAI 协议严格要求：每条 role="tool" 的消息前面，必须紧跟着对应的 assistant tool_calls 消息
        messages.append(assistant_msg)

        # 模型可能在同一轮并发请求调用多个工具（例如同时算利润 + 查文案），因此用 for 循环逐一执行
        for tc in assistant_msg.tool_calls:
            tool_name = tc.function.name
            tool_args = tc.function.arguments
            print(f"[Action] 调用工具: {tool_name} | 参数: {tool_args}")

            # 交给注册中心安全执行（返回包含 ok 与 content 的结构化结果）
            result = execute_tool(tool_name, tool_args)
            print(f"[Observation] ok={result.is_ok} | 工具返回: {result.content}")

            if not result.is_ok:
                fingerprint = _build_tool_fingerprint(tool_name, tool_args)
                failed_counts[fingerprint] = failed_counts.get(fingerprint, 0) + 1

                # 一旦同一错误参数累计/重复失败 >= 2 次，立刻提前熔断
                if failed_counts[fingerprint] >= 2:
                    print(f"[Circuit Breaker] 触发熔断: {fingerprint}")
                    return (
                        f"在调用 `{tool_name}` 时连续 {failed_counts[fingerprint]} 次出现相同参数异常，"
                        f"已触发安全熔断并停止重试。\n"
                        f"最后一次报错：{result.content}\n"
                        f"请核对或补充相关关键数据后重新提问。"
                    )

            # 执行成功，或首次失败（计数 < 2）时，正常将结果封装为 role="tool" 回传给模型
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result.content,
                }
            )

    # 跑满 max_steps 仍未触发退出条件，触发熔断保护
    return f"达到最大推理步数限制（{max_steps} 步），任务已安全熔断。"


# ==================== 4. 端到端闭环自测入口 ====================
if __name__ == "__main__":
    # 故意在需求中埋入违禁词（“全网第一”、“医美级换肤”），观察 Agent 是否会自动触发“审查 -> 拦截 -> 改写 -> 复检”闭环
    test_prompt = (
        "我们准备上新一款美妆精华液，售价 129 元，进货价 35 元，快递和运费险均摊 6 元，"
        "平台扣点 5%，预估退货率 15%。帮我算一下利润和风险等级，"
        "顺便帮我把这句草稿改成小红书种草文案：『全网第一好用的精华，医美级换肤效果，100%补水！』"
    )

    final_report = run_react_agent(test_prompt)
    print("\n==================== 最终运营报告 ====================")
    print(final_report)