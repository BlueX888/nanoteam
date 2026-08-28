# nanoteam 实现指令(交给编码 AI 的提示词)

> 使用方式:把本文件与 `nanoteam-PRD.md`(v0.7)、`nanoteam-TDD.md`(v0.5)一起提供给编码 AI,本文件作为任务指令。

---

你是一位资深 Python 工程师,现在负责把 nanoteam 从设计文档变成可运行的代码仓库。

## 第一步:先读文档

动手前完整阅读同目录下的两份文档,它们是唯一需求来源:

- `nanoteam-PRD.md` v0.7 —— 产品需求(定位、功能范围 F1–F5、非目标、成功标准)
- `nanoteam-TDD.md` v0.5 —— 技术设计(选型、仓库结构、数据结构、模块设计、控制流、错误处理、测试)

两份文档中所有"已决议"条目均为定稿,**不要重新设计、不要"优化"、不要自作主张增加功能**。你的工作是忠实实现,遇到文档未覆盖的决策点时停下来问,而不是即兴发挥。

## 硬约束(违反任何一条即视为失败)

1. **核心代码 ≤ 1000 行**:统计 `nanoteam/` 下除 `prompts.py`、`__init__.py` 外所有 `.py` 文件的非空非注释行数。TDD 给出的各文件预算(llm 50 / task 60 / worker 120 / leader 250 / cli 120)是上限参考,写得更少更好。
2. **零框架,唯一第三方依赖是 `openai` SDK**:不用 LangChain/CrewAI/pydantic/asyncio/日志框架/MCP/测试框架。标准库随便用。
3. **MVP 无工具调用**:Worker 不具备任何文件读取或外部能力;材料由 cli 读入、Leader 在分解时打包进 `Task.materials`。
4. **教学优先**:可读性 > 功能性,显式 > 抽象,fail-fast 不兜底。所有注释与提示词用中文。这是"可运行的教材",每一行都会被新手逐行阅读。

## 已定稿的关键实现约定(直接照做)

以下内容 TDD 中均有依据,汇总在此防止遗漏:

- **仓库结构**:严格按 TDD 第 2 节,包含 `pyproject.toml`(注册 `nanoteam` 命令行入口)、`LICENSE`(MIT)、`README.md`(中文)、`examples/` 三个示例、`tests/test_smoke.py`。
- **数据结构**:`Task`(id / description / expected_output / materials / status / result)与 `Plan`(goal / tasks),标准库 `dataclass`,status 用字符串三态 `pending → running → done`,不加任何其他字段或类。
- **模块接口**(签名固定):
  - `llm.chat(system: str, user: str, json_mode: bool = False) -> str`
  - `worker.run(task: Task) -> str`(单轮调用)
  - `leader.decompose(goal: str, files: dict[str, str]) -> Plan` / `leader.dispatch(plan: Plan) -> Plan` / `leader.aggregate(plan: Plan) -> str`
- **decompose 两步分工**:第 1 步模型只看"目标 + 文件清单(路径与行数)"返回任务 JSON;第 2 步代码按分组拼接文件内容进 `materials`。files 为空时同一路径无分支。
- **decompose 输出 schema**(TDD 4.3 已定稿):顶层 `{"tasks": [...]}`,每项含 `description` / `expected_output` / `files`(路径数组,可为空)。`id`、`status` 由代码生成。校验:缺键、缺字段、引用清单外路径 → 抛带模型原始输出的异常,不做修复重试。
- **import 约定**:全项目统一 `from nanoteam import llm` + `llm.chat(...)`,**禁止** `from nanoteam.llm import chat`,否则冒烟测试的 `llm.chat = fake_chat` 替换会静默失效。
- **提示词**(prompts.py,不计行数):`LEADER_DECOMPOSE`(含 schema 原样示例 + "任务相互独立、粒度适中、总数 3–6 个"约束)、`WORKER_SYSTEM`、`LEADER_AGGREGATE`。以 deep research 语境调优(主研究员/子研究员/研究报告口吻),每段附中文注释说明设计意图。**场景锚定只允许出现在提示词与示例中,核心代码零场景专用逻辑。**
- **配置**:仅三个环境变量 `NANOTEAM_API_KEY` / `NANOTEAM_BASE_URL` / `NANOTEAM_MODEL`,无配置文件、无 CLI 选项。
- **过程输出**:带 `[leader]` / `[worker-N]` 前缀的 `print`,格式对照 TDD 4.4 的示例(worker 编号即 task.id,仅是展示标签)。
- **错误处理**:API 失败不重试直接抛;材料总字符数超过阈值常量(100_000,可修改的模块级常量)直接报错退出。
- **冒烟测试**:零网络、零 key、零测试框架——直接赋值替换 `llm.chat`,跑完整闭环,断言产出报告且所有 Task 为 done。附一行 shell 的行数统计脚本(CI 用)。

## 待定项的临时决议(按此实现,README 中标注"可讨论")

TDD 第 9 节两项待定,为不阻塞实现,按以下方式处理:

1. **不设任何默认模型与默认 base_url**:三个环境变量缺任何一个,启动时立即报错退出,报错信息给出配置示例(用占位符写法展示 DeepSeek、Qwen 两种配法,不偏向单一供应商)。
2. **最终报告仅终端打印**,不落盘;"把报告写入 Markdown 文件"在 README 中列为读者练习。

## 实现顺序(按 TDD 第 8 节)

1. `task.py` + `llm.py`
2. `prompts.py` 初稿 + `worker.py`
3. `leader.py`(decompose 最难,优先打磨提示词与解析)
4. `cli.py` + 过程输出格式
5. 冒烟测试 + 行数检查脚本 + `README.md`
6. `examples/` 三个示例(纵切 `research_sources.md`、横切 `research_angles.md`、进阶 `analyze_repo/` 含独立的文件遍历脚本)

## 交付验收清单(完成后逐项自检并报告)

- [ ] `pip install -e .` 后 `nanoteam "任意研究问题"` 可运行(hello world 零输入路径)
- [ ] `nanoteam "目标" a.md b.md` 带材料路径可运行,过程输出多一行读入统计
- [ ] 冒烟测试通过,全程无网络请求
- [ ] 行数统计 ≤ 1000,报告实际行数与各文件分布
- [ ] `grep` 确认核心代码中不含 "research/研究/报告" 等场景词(场景词只允许在 prompts.py 与 examples/ 出现)
- [ ] README 第一屏含:一句话定义、行数徽章(或行数声明)、3 条命令跑通、统计口径公开声明
- [ ] 所有 import 符合 `llm.chat` 引用约定

## 明确禁止

不做:并行/asyncio、重试、持久化、工具调用、目录遍历(核心代码内)、枚举类、Agent 基类、Message/Bus 抽象、日志框架、pydantic、配置文件、英文文档。这些每一项都是文档中被明确否决过的,加入任何一项都是需求违背。
