# nanoteam 技术设计文档 (TDD)

| 项目 | 内容 |
|---|---|
| 项目名称 | nanoteam |
| 文档版本 | v0.5 (评审修复) |
| 日期 | 2026-08-28 |
| 关联文档 | nanoteam PRD v0.7 |
| 状态 | 待评审 |

> 本文档将 PRD 中的产品约束(≤1000 行核心逻辑、零框架、过程透明、可一天读完)落地为具体的技术方案。与 PRD 一样,本文档本身也追求"能被新手一口气读完"。

---

## 1. 技术选型总览

| 决策项 | 选择 | 理由 |
|---|---|---|
| 语言 | Python ≥ 3.10 | 中文 AI 学习者覆盖最广;3.10+ 支持 `list[str]`、`X | Y` 等简洁类型标注(本项目用到的唯一"新"特性) |
| 唯一第三方依赖 | `openai` 官方 SDK | 落实 PRD 3.4 依赖策略;OpenAI 兼容接口是事实标准,读者换 `base_url` 即可接入 DeepSeek、Qwen、GLM、Kimi 等国产模型 |
| 包管理 | 仅 `pyproject.toml` + pip | 不引入 poetry/uv 等额外工具,`pip install -e .` 一条命令完成安装 |
| 配置方式 | 三个环境变量 | `NANOTEAM_API_KEY`、`NANOTEAM_BASE_URL`、`NANOTEAM_MODEL`,无配置文件、无 CLI 参数矩阵 |
| 结构化输出 | JSON mode + 单层校验 | 依赖模型原生 JSON 输出能力(PRD 2.3 可行性判断);解析失败直接报错,不做多轮修复重试 |
| 测试 | 一个冒烟测试 + mock 模型 | 测试不是教学内容,只保证仓库"永远能跑通" |

**反选清单**(明确不用的东西,与 PRD 非目标对齐):不用 LangChain/CrewAI 等任何 agent 框架;不用 pydantic(标准库 `dataclasses` + `json` 足够);不用 asyncio(顺序执行无并发需求);不用日志框架(`print` 直出过程即是 F5 的实现);不用 MCP。

---

## 2. 仓库结构

```
nanoteam/
├── README.md                # 中文;第一屏:一句话定义 + 行数徽章 + 3 条命令跑通
├── LICENSE                  # MIT
├── pyproject.toml
├── nanoteam/
│   ├── __init__.py          # 空文件,不计入预算
│   ├── llm.py               # 模型访问薄封装           (~50 行)
│   ├── task.py              # 核心数据结构             (~60 行)
│   ├── worker.py            # Worker:执行单个任务     (~120 行)
│   ├── leader.py            # Leader:分解/分发/汇总   (~250 行)
│   ├── cli.py               # 入口:读入材料文件、跑流程、渲染过程 (~120 行)
│   └── prompts.py           # 全部提示词文本(一等公民,独立成文件)
├── examples/
│   ├── research_sources.md  # 纵切示例:多份资料分头研读后综合(deep research 的 MVP 完整体)
│   ├── research_angles.md   # 横切示例:同一材料多角度分析
│   └── analyze_repo/        # 进阶示例:代码库自举研究(含文件遍历脚本,逻辑不进核心代码)
└── tests/
    └── test_smoke.py        # mock 模型跑通完整闭环
```

**行数预算与统计口径**(落实 PRD 成功标准):

| 文件 | 预算 | 是否计入 1000 行 |
|---|---|---|
| llm.py / task.py / worker.py / leader.py / cli.py | 50+60+120+250+120 = **600 行** | ✅ 计入 |
| prompts.py | 不设限(但求精炼) | ❌ 不计入(口径:仅核心逻辑代码) |
| tests/、examples/、README | 不设限 | ❌ 不计入 |
| **余量** | **400 行** | 预留给实现期自然膨胀 |

CI 检查:统计 `nanoteam/` 下除 `prompts.py`、`__init__.py` 外所有 `.py` 文件的非空非注释行数,> 1000 即失败。口径与规则在 README 公开声明,统计脚本本身用一行 shell 实现,不引入 cloc 等工具。

---

## 3. 核心数据结构 (task.py)

全部用标准库 `dataclass` 定义,这些结构同时也是 Leader/Worker 之间消息协议的 schema:

```python
@dataclass
class Task:
    id: int                # 从 1 开始的序号
    description: str       # 任务描述:做什么
    expected_output: str   # 期望产出:交付物长什么样
    materials: str         # 输入材料:Leader 切分好的、该任务所需的全部上下文
    status: str = "pending"    # pending → running → done
    result: str = ""       # Worker 交回的结论

@dataclass
class Plan:
    goal: str              # 用户原始目标
    tasks: list[Task]      # 分解出的任务清单
```

**字段审计:为什么是这六个,不多也不少。** 数据结构是初学者建立心智模型的地基,每个字段必须能回答"删掉你会怎样":

| 字段 | 删掉会怎样 | 结论 |
|---|---|---|
| `id` | 过程日志无法指代任务("worker-3 完成"),汇总时无法引用来源 | 保留 |
| `description` | Worker 不知道做什么 | 保留(Task 的灵魂) |
| `expected_output` | Worker 产出格式漂移,汇总质量不可控;也教会读者"好的任务要说清验收标准" | 保留 |
| `materials` | Worker 需要自己找材料 → 被迫引入工具调用,违反非目标 | 保留(自包含任务包 = "上下文隔离"教学点的数据结构体现;零输入运行时为空串,同一路径无分支) |
| `status` | 过程日志无法展示任务生命周期,违反 PRD F3 验收标准(待办/进行中/已完成) | 保留 |
| `result` | Worker 结论无处安放 | 保留 |

**考虑过并否决的字段**(写出来同样是教学内容):`priority`(顺序执行下无意义)、`dependencies`(PRD 已定 MVP 各任务独立,v0.3 再引入)、`retries`(fail-fast 哲学下无意义)、`files: list[str]`(与 materials 信息重复,任务的文件分组在分解阶段的日志中展示即可,不进数据结构)、`worker_id`(Worker 无状态无身份,一个任务一个新实例)。

**考虑过并否决的类**:`Message`/`Event`/`Bus`(Leader 与 Worker 就是普通函数调用,参数 Task、返回字符串——教学项目的"消息协议"应薄到几乎不存在)、`Agent` 基类(两个角色行为完全不同,强行抽象出基类只会让读者多学一个没有回报的概念)、`Result` 类(一个字符串字段不配拥有自己的类)。

其他要点:`status` 用字符串而非枚举,牺牲一点严谨换取新手零概念负担;三态流转在 leader.py 中显式赋值,数据流一眼可见("显式 > 抽象")。`Plan` 是整个系统唯一的状态容器——一次运行的全部状态就是一个 Plan 对象,打印它即可看到系统全貌,这也是调试和教学的支点。

---

## 4. 模块设计

### 4.1 llm.py — 模型访问薄封装 (~50 行)

对外仅暴露一个函数:

```python
def chat(system: str, user: str, json_mode: bool = False) -> str
```

职责:读环境变量创建客户端、发起一次对话补全、返回文本。`json_mode=True` 时启用模型的 JSON 输出模式。不做流式、不做重试、不做 token 统计。**这是整个项目唯一接触第三方 SDK 的文件**——读者若想换成任何其他模型服务,只需改这 50 行。

### 4.2 worker.py — 任务执行者 (~120 行)

```python
def run(task: Task) -> str
```

每次调用即是"一个全新的 Worker 实例":函数内部组装全新的上下文(WORKER_SYSTEM 提示词 + task 的描述/期望产出/材料),调用 `chat()`,返回结论文本。MVP 中 Worker 是单轮调用;若结论质量需要,可扩展为"起草 → 自查 → 修订"的固定两步,但仍无状态、无工具。

### 4.3 leader.py — 编排者 (~250 行,教学核心)

三个公开函数,直接对应 PRD 的 F2/F3/F4:

```python
def decompose(goal: str, files: dict[str, str]) -> Plan
    # F2,分两步,分工原则:模型做判断,代码做搬运。
    # 第 1 步(模型):把"目标 + 文件清单(仅路径与行数,不含内容)"发给模型,
    #   模型返回任务清单 JSON,每项含 description、expected_output、文件分组;
    # 第 2 步(代码):按模型给出的分组,把对应文件的内容拼接成各 Task.materials。
    # files 为空时(hello world 路径):清单为空,模型仅依据目标分解,
    #   Task.materials 为空串——同一条代码路径,无特殊分支。

def dispatch(plan: Plan) -> Plan
    # F3:for 循环顺序遍历 tasks,逐个更新 status、调用 worker.run()、写回 result

def aggregate(plan: Plan) -> str
    # F4:把所有 task 的 result 拼进汇总提示词,调用 chat(),返回最终报告
```

**decompose 第 1 步的模型输出 schema(定稿,LEADER_DECOMPOSE 提示词中原样给出示例)**:

```json
{
  "tasks": [
    {
      "description": "调研路线一:从主流框架入手(CrewAI/AutoGen)",
      "expected_output": "500 字以内的调查结论,含代表项目与适用人群",
      "files": ["notes/frameworks.md"]
    }
  ]
}
```

约定:顶层是带 `tasks` 键的对象而非裸数组(部分模型的 JSON mode 要求顶层为对象);`files` 是该任务所需的文件路径列表,零输入运行时为空数组 `[]`;`id` 与 `status` 由代码在构造 Task 时生成,不由模型输出。校验规则(见本节末段的单层防御)即针对此 schema:缺 `tasks` 键、任务项缺字段、`files` 引用了清单外的路径,均抛异常。

**decompose 为什么分两步**——这是全项目最重要的一个设计决策,三个理由:其一,分解 prompt 只含文件清单而非全部内容,调用便宜且稳定(几十个文件的完整内容塞进一次调用,又贵又容易超限);其二,"模型负责判断(怎么分组),代码负责搬运(拼接内容)"的分工原则是 agent 工程的普适心法,值得作为教学重点;其三,对初学者而言,内容拼接发生在自己看得见的代码里而非模型黑盒里,行为完全可预测。模型输出的文件分组仅在分解阶段使用并打印到过程日志,不进入 Task 数据结构(见 task.py 字段审计)。

`decompose` 的 JSON 解析采用**单层防御**:`json.loads` 失败、缺字段或引用了不存在的文件路径,则抛出带原始输出的异常,提示用户重跑。不做自动修复循环——把失败如实暴露给读者,本身就是教学(模型输出不可靠性的第一课)。

### 4.4 cli.py — 入口与过程透明 (~120 行)

职责:解析命令行参数(**任意目标 + 零个或多个文本文件路径**,场景中立)→ 读取指定文件为 `files` 字典(路径 → 内容)→ 依次调用 decompose/dispatch/aggregate → 全程用带前缀的 `print` 渲染过程。不做目录遍历、不做扩展名过滤——用户指定什么就读什么;进阶示例(代码库分析)所需的仓库遍历由 examples/ 中的独立脚本完成,产出文件列表后仍走同一入口。

过程输出格式(F5 的实现,也是 README 演示的主画面):

```
[leader] 收到目标:调研新手学习多智能体系统的三条路线,对比后给出建议
[leader] 分解出 4 个任务:
  1. 调研路线一:从主流框架入手(CrewAI/AutoGen)
  2. 调研路线二:从极简实现入手(读源码型项目)
  3. 调研路线三:从原理文献入手(论文与官方教程)
  4. 梳理评估维度:上手成本/理解深度/迁移能力
[worker-1] 开始执行:调研路线一 ...
[worker-1] 完成 ✓(产出 812 字)
...
[leader] 全部任务完成,开始汇总
[leader] 研究报告 ↓
```

(带材料运行时,首行后会多一条 `[leader] 读入 2 个文件,共 1.8 万字符`,其余流程完全相同。日志中的 `worker-N` 编号即 task.id,仅是展示标签——Worker 本身无状态、无身份(见第 3 节字段审计对 `worker_id` 的否决),编号不构成系统状态。)

### 4.5 prompts.py — 提示词(一等公民)

三段提示词:`LEADER_DECOMPOSE`(含 4.3 节任务清单 JSON schema 的原样示例,与"任务必须相互独立、粒度适中、总数 3–6 个"的约束——数量上限用于控制单次运行成本,呼应 PRD 6.2 "学习者会反复跑")、`WORKER_SYSTEM`、`LEADER_AGGREGATE`。全部中文书写,每段附注释说明设计意图——提示词是 agent 系统的"真代码",教学文档将逐段讲解。

**锚定发生在这一层**:提示词以 deep research 语境调优——Leader 以"主研究员"口吻分解研究角度与分配资料,Worker 以"子研究员"口吻产出调查结论,aggregate 产出结构化研究报告。代码对此一无所知,换一套提示词 nanoteam 就是另一个领域的团队,这正是"定位锚定、代码中立"的落点,也是留给读者的头号改造练习。

---

## 5. 端到端控制流

一次完整运行的时序(也是教学文档的主线图):

```
用户 ──goal[+文件]──▶ cli.py
                     │ 读文件 → files{路径→内容}(可为空)
                     ▼
              leader.decompose ──chat(json, 仅文件清单)──▶ LLM
                     │ 模型给出任务与文件分组;代码拼接内容
                     │ Plan(tasks[1..N], 各带自包含的 materials)
                     ▼
              leader.dispatch
                     │ for task in tasks:      ← 顺序执行,无并发
                     │     worker.run(task) ──chat──▶ LLM   ← 每次全新上下文
                     │     task.result ◀──结论
                     ▼
              leader.aggregate ──chat──▶ LLM
                     │ 最终报告
                     ▼
                  cli.py ──print──▶ 用户
```

关键性质:模型调用总次数 = N + 2(1 次分解 + N 次执行 + 1 次汇总),成本可预估;Leader 只接触各 Worker 的**结论**而非过程,这是对"上下文膨胀"失效边界(PRD 5 节)的天然缓解,也应在教学文档中点明。

---

## 6. 错误处理与边界

原则:**fail fast,如实暴露,不掩盖**(与教学目标一致,与生产框架的兜底哲学刻意相反)。

- API 调用失败:不重试,异常直接抛出,退出码非 0。
- 分解 JSON 无效:抛异常并打印模型原始输出,供读者观察模型行为。
- 材料总量超限:所有文件字符数之和超过阈值常量(如 10 万字符)时直接报错退出,提示用户减少材料。阈值是一个读者可修改的常量,也是一个练习点。
- 不做目录遍历、扩展名过滤、单文件截断——这些属于特定场景(如代码库分析)的预处理,由 examples/ 中的示例脚本承担,核心代码保持场景中立。

---

## 7. 测试与 CI

- `tests/test_smoke.py`:测试开始时直接用赋值替换模型函数(`llm.chat = fake_chat`,fake 版对分解调用返回预置 JSON、其余返回预置文本),然后跑完整闭环,断言能产出报告且各 Task 状态为 done。零网络、零 key、零测试框架魔法,毫秒级完成——初学者看这个测试就能理解"整个系统与外界的接缝只有 llm.chat 一处"。
- **import 约定(使替换生效的前提)**:全项目统一以 `from nanoteam import llm` + `llm.chat(...)` 的形式调用模型,禁止 `from nanoteam.llm import chat`——后者会把函数引用复制进各模块,赋值替换将静默失效,测试会真实调用 API。这条约定本身也是教学点:"接缝只有一处"的代价是必须始终以引用形式访问接缝。
- CI 两个检查:冒烟测试通过;行数 ≤ 1000(见第 2 节口径)。
- 不追求覆盖率。测试的唯一使命是保护"clone 下来必能跑"的承诺。

---

## 8. 实现顺序建议

1. task.py + llm.py(地基,半天)
2. prompts.py 初稿 + worker.py(可单独手测一个 Task)
3. leader.py(decompose 最难,优先打磨其提示词与解析)
4. cli.py + 过程输出格式
5. 冒烟测试 + CI + README
6. 三层示例:hello world(零输入)验收核心闭环 → examples/ 横切与纵切示例 → 进阶自举示例(用 nanoteam 分析 nanoteam 自己,配文件遍历脚本),"自举演示"作为最终验收兼传播彩蛋

## 9. 待定项

1. 接入默认值:`NANOTEAM_MODEL` 与 `NANOTEAM_BASE_URL` 未设置时是否给默认值?给哪家的?(注意:base_url 不设默认时 openai SDK 会默认指向 OpenAI 官方服务,与模型默认值是同一个"是否隐含推荐某供应商"的问题,需一并决定)
2. 最终报告是否落盘为 Markdown 文件(而非仅终端打印)?

> 已决议:~~materials 切分方式~~ → 模型按文件清单输出分组、代码拼接内容(2026-08-28,理由见 4.3 节)。
