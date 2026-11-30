# MENTOR_PROGRESS.md

## 1. 项目总览与总体方向
- **项目名称**：中小卖家 / 小红书个体「闭环运营 AI Agent 系统」
- **求职主攻方向**：**Python Agent 应用开发岗 + Java 后端 AI 应用岗（双栈两边都看）**
- **本机环境基线**：`Windows` + `Python 3.14.9` + `Git 2.53.0`（全程使用独立 `.venv` 虚拟环境；检索组件优先选高版本 Python 零编译坑的纯 Wheel 方案）
- **总体演进方向**（只定大方向，具体微任务按实战掌握节奏动态拆解，全程联动 `面试题库/详细题库` 129 道精选真题）：
  1. **原生内核期**：零框架基于原生 SDK + Pydantic 手搓确定性工具、`ReAct` 自愈循环、显式状态机与基础评测样例；
  2. **知识与协议期**：落地上下文裁剪、跨会话长期记忆、`data/` 外部语料防注入清洗、混合检索 `Hybrid RAG` 与标准 `MCP Server`；
  3. **生产编排与服务期**：引入 `LangGraph` 重构断点持久化状态机，补齐 `FastAPI + SSE`、超时重试/工具幂等/模型降级及 Java `Spring AI` 架构对照；
  4. **AgentOps 与冲刺期**：接入全链路 `Tracing` 与黄金评测集（Evals）产出量化指标，打磨门面级 `README.md` 与双栈真题全真答辩。

---

## 2. 当前动态进度
- **当前所处阶段**：`阶段 1：原生 Agent 内核期`
- **当前聚焦步**：安装 `openai` SDK 并配置本地 `.env` 密钥，在 `agent/react_agent.py` 中零框架手搓原生 `ReAct` 自愈循环内核（含 `tool_call_id` 配对、错参回传自愈与 `max_steps` 熔断，关联真题 `#5`、`#6`、`#17`）。
- **已完成里程碑**：
  - ✅ **[M1.1] 工程底座初始化与 Agent 边界厘清**：完成 `.venv`（`Python 3.14.9`）、`.gitignore`、`.env.example` 与分层目录搭建，吃透 `Workflow` vs `Agent` 控制流归属权与数值幻觉本质。
  - ✅ **[M1.2] Pydantic 强类型契约与零容错利润核算工具**：完成 `schemas/profit.py` 与 `tools/profit_calc.py` 开发与边界排雷，掌握 `Function Calling` 四步底层链路与 `Auto-fix Loop` 防死循环设计。
  - ✅ **[M1.3] 违禁词合规护栏工具落地**：完成 `schemas/compliance.py` 与 `tools/compliance_guard.py`，代码排版与类型注解全面对齐 PEP 8 企业级规范。
  - ✅ **[M1.4] 统一工具注册表与安全分发桥梁**：完成 `tools/registry.py`（`@dataclass ToolSpec` 白名单路由 + `model_validate_json` 一步反序列化校验 + 异常转自然语言 `Observation`），跑通 5 组正常与异常拦截自测。

---

## 3. 能力画像与面试储备
- **初始背景**：具备 **Java 编程基础**，熟悉面向对象、强类型与基础控制流；零 Agent 开发经验，坚持亲手敲代码吃透底层。
- **精选题库通关进度（共 129 题）**：`8 / 129`（已掌握题号：`#1`、`#3`、`#9`、`#12`、`#13`、`#102`、`#105`、`#107`；满分答法已归档至 `INTERVIEW_NOTES.md`）
- **当前带教侧重**：从纯本地工具层跨入真实大模型多轮消息协议（`system` / `user` / `assistant(tool_calls)` / `tool` 严格顺序配对）与原生 `ReAct` 闭环实现。

---

## 4. 实战踩坑与复盘
- **踩坑 1：Python Dunder（双下划线）命名与字节码忽略规则**
  - **现象**：首次建包误写为单下划线 `_init_.py` / `_inti_.py`，`.gitignore` 误写 `*.__pycache__`。
  - **根因与规范**：Python 魔术标识必须严格采用前后**双下划线**（`__init__.py`），单下划线会被当作普通模块忽略；字节码文件后缀为 `*.pyc`。
- **踩坑 2：Git 空目录不追踪机制**
  - **现象**：新建空文件夹后 `git status` 无显示。
  - **根因与规范**：Git 仅追踪文件对象；代码包通过 `__init__.py` 入库，纯数据目录（`data/`）通过 `.gitkeep` 占位入库。
- **踩坑 3：Pydantic 边界过严导致亏损场景崩溃 & `description` 量纲误导模型**
  - **现象**：`ProfitOutput` 误设 `ge=0` 导致亏本负数无法返回；`return_rate` 设 `le=1` 埋下除零隐患，且 `description` 复制粘贴残留“单位：元”。
  - **根因与规范**：出参契约须覆盖真实业务负向区间（亏损净利 `< 0`）；分母相关比率须用开区间 `lt=1`；`Field(description=...)` 会随 JSON Schema 直接喂给大模型，必须写清量纲与正例（如 `0.05`）。
