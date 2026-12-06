# ==================== 1. 导入依赖模块 ====================
# import / from ... import ... ：类似 Java 的 import
import json  # Python 标准库，用来把字典/列表格式化打印成 JSON 字符串
from collections.abc import Callable  # 类型注解：表示“可调用对象”（即函数），类似 Java 的 Function
from dataclasses import dataclass  # 装饰器：自动生成构造方法，类似 Java 的 record 或 Lombok @Data
from typing import Any  # 类型注解：表示“任意类型”，类似 Java 的 Object
from pydantic import BaseModel, ValidationError  # BaseModel 是所有数据模型的父类；ValidationError 是校验失败抛出的异常

# 从本项目其他文件夹导入自己写好的 Schema 类和工具函数
from schemas.compliance import ComplianceInput
from schemas.profit import ProfitInput
from tools.compliance_guard import check_compliance
from tools.profit_calc import calculate_profit


# ==================== 2. 定义工具元信息类 ====================
# @dataclass 是“装饰器”（类似 Java 注解 @Data），加在类上面会自动生成 __init__ 构造方法
@dataclass
class ToolSpec:
    """用来打包描述一个工具的 4 项核心信息（元信息载体）。"""

    name: str  # 工具名称（字符串）
    description: str  # 工具功能描述（给大模型看，决定什么时候调用它）
    input_model: type[BaseModel]  # type[...] 表示存的是“类本身”（类似 Java 的 Class<? extends BaseModel>），不是实例
    func: Callable[[Any], BaseModel]  # 存的是“函数引用”（接收任意参数，返回 BaseModel 子类实例）

# ==================== 2. 定义输出信息类 ====================
@dataclass
class ToolExecutionResult:
    """把「成功与否的布尔标记」和「返回给模型的文本内容」分开！"""

    is_ok:bool #是否执行成功
    content:str #成功时是结果 JSON，失败时是给模型看的错误提示
    error_type:str|None #失败分类，如 "UNKNOWN_TOOL"、"VALIDATION_ERROR"，成功时为 None——方便后面做错误分级和审计日志
# ==================== 3. 工具白名单注册表 ====================
# dict[str, ToolSpec] 对应 Java 的 Map<String, ToolSpec>
# 只有注册在这里的工具，大模型才有权调用（白名单机制，防越权）
TOOL_REGISTRY: dict[str, ToolSpec] = {
    # 字典格式为 "键": 值
    "calculate_profit": ToolSpec(
        name="calculate_profit",
        description="电商商品单均利润核算与风险评级工具。根据售价、进价、运费、平台扣点与退货率，计算单均真实净利、真实净利率、保本最低售价及红黄绿灯风险等级。",
        input_model=ProfitInput,  # 传类本身（不加括号）
        func=calculate_profit,  # 传函数本身（不加括号！加括号就会立刻执行）
    ),
    "check_compliance": ToolSpec(
        name="check_compliance",
        description="电商卖点与小红书文案违禁词合规审查工具。根据商品类目检测广告法极限词与类目高危词，返回命中词列表及修改建议。",
        input_model=ComplianceInput,
        func=check_compliance,
    ),
}


# ==================== 4. 导出 OpenAI Tools 协议 ====================
# def 定义函数；-> list[dict[str, Any]] 是返回值类型注解（等价于 Java 的 List>）
def get_openai_tools() -> list[dict[str, Any]]:
    """
    函数作用：把注册表里的工具，转换成 OpenAI Tool Calling 接口要求的标准 JSON 结构列表，
    后续发请求给大模型时直接塞进 tools 参数里。
    """
    tools: list[dict[str, Any]] = []  # 初始化一个空列表，用来收集转换后的工具字典

    # for ... in ... 遍历循环；.values() 取出字典里所有的 value（即每个 ToolSpec 对象）
    for spec in TOOL_REGISTRY.values():
        # .append(...) 往列表末尾添加元素，类似 Java 的 list.add(...)
        tools.append(
            {
                "type": "function",  # OpenAI 协议固定写法，声明这是一个函数工具
                "function": {
                    "name": spec.name,  # 取出工具名
                    "description": spec.description,  # 取出工具描述
                    # 调用 Pydantic 类的内置方法，自动把字段和 description 导出为标准 JSON Schema
                    "parameters": spec.input_model.model_json_schema(),
                },
            }
        )
    return tools  # 返回组装好的工具列表


# ==================== 5. 安全执行工具的统一入口 ====================
def execute_tool(name: str, raw_arguments: str) -> ToolExecutionResult:
    """
    函数作用：接收大模型返回的工具名和 JSON 参数字符串，按“白名单检查 -> 参数校验 -> 执行函数 -> 转 JSON 返回”
    的流程安全调度工具，并把所有报错转成自然语言字符串返回给大模型（不让程序崩溃）。
    """
    # .get(name) 从字典取值：找到就返回对应的 ToolSpec，找不到返回 None（类似 Java 的 map.get() 返回 null）
    spec = TOOL_REGISTRY.get(name)

    # is None 判断是否为空（Python 里判断空值固定用 is None，不用 == None）
    if spec is None:
        # f"..." 叫 f-string，花括号 {name} 会直接替换成变量的值
        result=ToolExecutionResult(False,f"错误：未知工具 {name}，请仅调用已提供的白名单工具。","UNKNOWN_TOOL")
        return result

    # try ... except ... 对应 Java 的 try ... catch ...
    try:
        # 1. 反序列化 + 校验：把 JSON 字符串解析并校验成对应的 Input 对象（如 ProfitInput）
        #    如果 JSON 格式损坏，或者字段值越界（如 return_rate=20），这里会直接抛出 ValidationError
        validated_params = spec.input_model.model_validate_json(raw_arguments)

        # 2. 执行工具函数：把校验通过的参数对象传给注册好的函数，拿到 Output 对象
        output = spec.func(validated_params)

        # 3. 序列化返回：把 Output 对象转成 JSON 字符串，方便作为 tool message 喂回给大模型
        return ToolExecutionResult(True,output.model_dump_json(),None)

    # 精准捕获 Pydantic 的校验异常，并把异常对象命名为 e
    except ValidationError as e:
        # 不让程序崩掉，而是把具体错在哪里的信息拼成字符串返回，让大模型看懂后自己修正重试
        return ToolExecutionResult(False,f"参数校验失败，请根据报错修正参数后重试：{e}","VALIDATION_ERROR")
 

# ==================== 6. 本地自测入口 ====================
# 只有直接运行本文件（如 python -m tools.registry）时，下面代码才会执行；
# 如果本文件被其他文件 import，下面的测试代码不会执行（类似 Java 的 main 方法）
if __name__ == "__main__":
    print("=== OpenAI Tools Schema ===")
    # json.dumps 把 Python 列表/字典转成美观的 JSON 字符串：
    # ensure_ascii=False 让中文正常显示（不转成 \uXXXX）；indent=2 表示缩进 2 个空格
    print(json.dumps(get_openai_tools(), ensure_ascii=False, indent=2))

    # \n 表示换行；单引号 '...' 包裹双引号 JSON 字符串，避免内部双引号需要转义
    print("\n=== 测试 1：正常调用 calculate_profit ===")
    profit_args = '{"selling_price": 100, "product_cost": 30, "shipping_cost": 6, "platform_fee_rate": 0.05, "return_rate": 0.2}'
    print(execute_tool("calculate_profit", profit_args))

    print("\n=== 测试 2：正常调用 check_compliance ===")
    compliance_args = '{"text": "全网第一好用，医美级换肤效果！", "category": "beauty"}'
    print(execute_tool("check_compliance", compliance_args))

    print("\n=== 测试 3：未知工具拦截 ===")
    print(execute_tool("delete_database", "{}"))

    print("\n=== 测试 4：参数校验失败拦截 ===")
    bad_args = '{"selling_price": 100, "product_cost": 30, "shipping_cost": 6, "platform_fee_rate": 0.05, "return_rate": 20}'
    print(execute_tool("calculate_profit", bad_args))

    print("\n=== 测试 5：非法 JSON 语法拦截 ===")
    print(execute_tool("calculate_profit", '{"selling_price": 100,'))