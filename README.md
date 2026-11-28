# 中小卖家 / 小红书个体「闭环运营 AI Agent 系统」

> 一套将 **Agent 当作“带概率推理节点的软件系统”** 构建的垂直电商运营诊断与合规生成引擎。通过划清**确定性工程边界**与**大模型自主推理边界**，完整落地原生 `ReAct` 循环、`Hybrid RAG`、`MCP` 协议、`LangGraph` 断点持久化状态机与 `AgentOps` 自动化评测体系。

---

## 📌 核心工程设计亮点

相比常规的“纯 Prompt 问答包装”或“固定顺序脚本”，本项目重点解决生产级 Agent 落地的四个核心痛点：

1. **财务核算零容错（防算术幻觉）**
   涉及进货成本、退货损耗率、保本售价与净利率等精确指标时严禁大模型心算，通过 **Pydantic v2** 强类型 Schema 挂载确定性算账工具，并支持非法参数校验报错回传与模型自我修正（`Auto-fix Loop`）。
2. **高成本动作前的人工断点审批（Human-in-the-Loop）**
   引入显式任务状态机与 `Checkpointer` 断点持久化，在执行重度分析前进入 `WAITING_CONFIRM` 挂起等待人工确认，保障状态一致性与异常失败回滚。
3. **非授信外部数据隔离与双层合规护栏**
   针对外部商品评论中的刷单水评与**间接 Prompt 注入（Indirect Prompt Injection）**风险，在输入侧做数据清洗与结构隔离；在输出侧结合「确定性违禁词典 + 平台类目规则 `Hybrid RAG`」双重拦截违规话术。
4. **清晰的架构演进与可量化评测（Evals）**
   完整实现从「零框架手搓原生 SDK `ReAct` 循环」到「`LangGraph` 显式状态图重构」的工程演进，配套全链路 `Tracing` 日志与黄金测试集（`Golden Set`）持续追踪准确率与成本指标。

---

## 🏗️ 系统架构图

```mermaid
flowchart TB
    User["卖家 / 前端工作台"] -->|"结构化输入 / 审批确认"| API["接口层 FastAPI + SSE 流式推送"]
    API --> Orch["编排层: 原生状态机 -> LangGraph StateGraph"]

    subgraph Guard["状态与安全控制"]
        Orch --> HITL["Human-in-the-Loop 断点 Checkpointer"]
        Orch --> Sanitizer["输入清洗与防间接 Prompt 注入护栏"]
    end

    Orch -->|"动态决策节点"| Loop["Agent ReAct 推理与工具路由循环"]

    subgraph Capabilities["能力与知识层 (Tool Calling / MCP / RAG)"]
        Loop --> ProfitTool["profit-calc 确定性利润与保本价核算"]
        Loop --> CompTool["compliance-guard 广告法与违禁词扫描"]
        Loop --> ReviewTool["review-analyzer 差评去噪与痛点提炼"]
        Loop --> RAG["Hybrid RAG 小红书类目规则库 (Qdrant + BM25 + Rerank)"]
        Loop --> Mem["分层记忆 (任务短期上下文 + 店铺长期偏好)"]
    end

    subgraph Ops["AgentOps 底座层"]
        Trace["全链路 Tracing (Prompt / Tool / 耗时 / Token)"]
        Evals["Evals 黄金评测集 (规则断言 + LLM-as-a-Judge)"]
    end

    Loop -.-> Trace
    Evals -.->|"回归测试门禁"| Orch
```

---

## 📂 工程目录结构

```text
├── schemas/          # Pydantic v2 强类型数据契约与 DTO 定义
├── tools/            # 确定性业务工具（利润核算、违禁词扫描、评论解析）
├── agent/            # 原生 ReAct 循环、显式状态机与后续 LangGraph 编排图
├── rag/              # 平台规则文档切片、向量 + BM25 混合检索与 Rerank（阶段 2）
├── mcp_server/       # 标准 MCP Server 工具解耦封装（阶段 2）
├── api/              # FastAPI + SSE 异步流式服务与高可用重试/降级（阶段 3）
├── data/             # 离线基准语料（模拟商品评论含水评/注入样本、小红书类目规则库）
├── evals/            # Golden Set 黄金评测集与自动化评测脚本
├── PROJECT_SPEC.md   # 系统架构规划与设计说明书
├── .env.example      # 环境变量配置模板（真实密钥存放于本地 .env，严禁入库）
└── README.md         # 项目概览与运行指南
```

---

## 🔄 技术栈与 Python / Java 企业级双栈映射

本项目核心编排与检索主线采用 **Python 3.10+** 实现，同时在架构分层上严格对齐 **Java 企业级微服务 / `Spring AI`** 落地规范，便于跨栈协同或向 Java 生态平移：

| 架构模块 | Python 实现方案（本仓库落地） | Java 企业级协同 / `Spring AI` 对应方案 |
| :--- | :--- | :--- |
| **接口契约与校验** | `Pydantic v2` (`BaseModel` + JSON Schema 导出) | Java `Record` / DTO + `Bean Validation` + `BeanOutputConverter` |
| **工具挂载与协议** | 原生 SDK `tools` + `FastMCP` / 标准 `MCP Server` | `Spring AI` `@Tool` 注解 + `Spring AI MCP Client/Server` |
| **状态机与断点编排** | 手搓 `ReAct` 循环 → `LangGraph` (`StateGraph` + `Checkpointer`) | `Spring AI Alibaba Graph` / 状态表持久化 + 分布式事务控制 |
| **混合检索 (RAG)** | `qdrant-client` (本地向量 + Payload 过滤) + `rank-bm25` + Rerank | `Spring AI` 模块化 RAG (`VectorStore` + `QuestionAnswerAdvisor` / 查询重写) |
| **服务化与高可用** | `FastAPI` + `SSE` + 指数退避重试 + 主备模型 `Fallback` | `Spring Boot WebFlux` (`Flux<ServerSentEvent>`) + `Resilience4j` 熔断限流 |

---

## 🗺️ 演进路线与评测看板（Roadmap & Evals）

- [ ] **阶段 1：原生 Agent 内核** —— 标准工程骨架、Pydantic 确定性工具、零框架手搓原生 SDK `ReAct` 自愈循环、显式状态机与首批基础测试集
- [ ] **阶段 2：上下文工程、Hybrid RAG 与 MCP** —— 窗口裁剪与长期记忆、`data/` 外部评论防注入清洗、小红书规则库混合检索、标准 `MCP Server` 封装
- [ ] **阶段 3：LangGraph 重构与高可用服务化** —— `LangGraph` 断点状态图重构、`FastAPI + SSE` 流式接口、超时重试/工具幂等/主备模型 `Fallback`
- [ ] **阶段 4：AgentOps 观测与黄金评测** —— 全链路 `Tracing` 日志接入、20~30 条黄金测试集回归评测与成本优化对比

> 📊 **量化评测基准表（随各阶段实测数据更新，拒绝虚构指标）**
>
> | 评测维度 | 基线版本（Baseline） | 优化后版本 | 核心优化手段 |
> | :--- | :---: | :---: | :--- |
> | 工具选择与参数提取一次成功率 | *待阶段 1 实测记录* | *待实测记录* | Schema 字段描述优化 + 校验报错回传自愈 |
> | 违禁词与违规话术拦截召回率 | *待阶段 2 实测记录* | *待实测记录* | 确定性词库 + 类目 Metadata 混合检索 RAG |
> | 单次诊断平均耗时 / Token 消耗 | *待阶段 4 实测记录* | *待实测记录* | 长评论上下文裁剪 + 大小模型分级路由 |

---

## 🚀 快速开始（Quick Start）

```powershell
# 1. 创建并激活独立虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 复制环境变量模板并填入真实大模型 API Key
Copy-Item .env.example .env

# 3. 安装依赖（随阶段推进更新 requirements.txt）
pip install -r requirements.txt
```
