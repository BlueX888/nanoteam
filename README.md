<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
  <img src="assets/logo.svg" alt="nanoteam" width="440">
</picture>

### A deep-research team in 1000 lines.

![核心代码行数](https://img.shields.io/badge/%E6%A0%B8%E5%BF%83%E4%BB%A3%E7%A0%81-174%20%2F%201000%20%E8%A1%8C-brightgreen)
![依赖](https://img.shields.io/badge/%E4%BE%9D%E8%B5%96-%E4%BB%85%20openai%20SDK-blue)
![协议](https://img.shields.io/badge/License-MIT-lightgrey)

**[快速开始](#快速开始)** ·
**[工作原理](#它是怎么工作的)** ·
**[配置](#配置)** ·
**[入门文档](docs/overview.md)** ·
**[机制精读](docs/how-it-works.md)** ·
**[示例](#示例examples)**

</div>

---

**nanoteam 是一个极简的多智能体教学项目**:以 deep research 为锚定场景,采用业界主流的
Orchestrator-Workers(编排者-工作者)模式——一个 Leader 把研究目标拆解、分发给多个
Worker 分头调查,再汇总成报告。全部核心代码控制在 1000 行以内(当前 **174 行**),
让新手在一天内读懂"deep research 类多智能体系统到底是怎么运转的"。

**它不是又一个框架,而是一份可以运行的教材。**
配套两级阅读:[overview.md](docs/overview.md)(入门:跑通并看懂大概)→
[how-it-works.md](docs/how-it-works.md)(精读:Orchestrator-Workers 机制拆解——拆、做、合、工具与失效边界)。

## 快速开始

三条命令跑通:

```sh
pip install -e .
export NANOTEAM_API_KEY=<你的Key> NANOTEAM_BASE_URL=<服务地址> NANOTEAM_MODEL=<模型名>   # 两种配法见下文"配置"
nanoteam "调研新手学习多智能体系统的三条路线,对比后给出建议"
```

第二步:**把研究问题换成你自己的,或附上你的资料**——

```sh
nanoteam "综合这两份笔记,给出结论" a.md b.md
```

带材料运行即是"基于给定材料的 deep research":Leader 把资料与角度分给各 Worker,
综合成报告,过程输出会多一行读入统计(`[leader] 读入 2 个文件,共 …`)。

> **行数统计口径(公开声明)**:仅统计 `nanoteam/` 下除 `prompts.py`、`__init__.py`
> 外所有 `.py` 文件的**非空、非注释行**;提示词、测试、示例、注释与空行不计入,
> 与 nanoGPT 惯例一致。任何人可用一行命令复核:`sh scripts/count_lines.sh`。
> 超过 1000 行即视为需求变更,CI 强制检查。

## 它是怎么工作的

一次完整运行 = **N + 2 次模型调用**(1 次分解 + N 次执行 + 1 次汇总),成本可预估
(开启可选的 web 搜索后,每次"执行"变为至多 `MAX_TOOL_ROUNDS` 轮的工具循环,见下文"配置"):

```
用户 ──goal[+文件]──▶ cli.py
                     │ 读文件 → files{路径→内容}(可为空)
                     ▼
              leader.decompose ──chat(json, 仅文件清单)──▶ LLM
                     │ 模型给出任务与文件分组;代码拼接内容
                     ▼
              leader.dispatch
                     │ for task in tasks:      ← 顺序执行,无并发
                     │     worker.run(task)    ← 每次全新上下文
                     ▼
              leader.aggregate ──chat──▶ LLM
                     │ 最终报告
                     ▼
                  cli.py ──print──▶ 用户
```

运行时你会看到完整的过程(过程透明是本项目的生命线):

```
[leader] 收到目标:调研新手学习多智能体系统的三条路线,对比后给出建议
[leader] 分解出 4 个任务:
  1. 调研路线一:从主流框架入手(CrewAI/AutoGen)
  2. 调研路线二:从极简实现入手(读源码型项目)
  ...
[worker-1] 开始执行:调研路线一 ...
[worker-1] 完成 ✓(产出 812 字)
...
[leader] 全部任务完成,开始汇总
[leader] 最终产出 ↓
```

## 配置

只有三个环境变量,无配置文件、无 CLI 选项。**不设默认值、不偏向任何供应商**,
任选一家 OpenAI 兼容服务(不想每次手敲,可 `cp .env.example .env` 填好后
`source .env`——那只是 shell 层的便利,nanoteam 本身只读环境变量):

| 环境变量 | 含义 | 必填 |
|---|---|:---:|
| `NANOTEAM_API_KEY` | 模型服务的 API Key | ✅ |
| `NANOTEAM_BASE_URL` | OpenAI 兼容服务地址 | ✅ |
| `NANOTEAM_MODEL` | 模型名 | ✅ |
| `NANOTEAM_SEARCH_URL` / `NANOTEAM_SEARCH_KEY` | 开启 web 搜索(v0.2) | 可选 |
| `NANOTEAM_CONFIRM` | 分解确认模式(v0.2) | 可选 |

<details>
<summary><b>两种供应商的配置示例(DeepSeek / Qwen)</b></summary>

```sh
# DeepSeek 写法
export NANOTEAM_API_KEY=<你的 API Key>
export NANOTEAM_BASE_URL=https://api.deepseek.com
export NANOTEAM_MODEL=deepseek-chat

# Qwen(百炼 / DashScope)写法
export NANOTEAM_API_KEY=<你的 API Key>
export NANOTEAM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
export NANOTEAM_MODEL=<模型名,如 qwen-plus>
```

</details>

**可选:开启 web 搜索(v0.2)。**再加两个环境变量,Worker 即可通过 function calling
自主搜索互联网,从"基于已有知识/材料的研究"升级为真正的 deep research:

```sh
export NANOTEAM_SEARCH_URL=https://api.tavily.com/search   # Tavily:接口形状零改动直用
export NANOTEAM_SEARCH_KEY=<你的搜索 Key>
```

接口形状为常见的"POST JSON `{"query": ...}` + Bearer 鉴权,响应含 results 列表
(title/url/content)",Tavily 原生即此格式;国内可选博查等服务,其响应字段不同,
需按 `search.py` 顶部注释改 `run()` 一个函数(全项目唯一发 HTTP 请求的地方,约 20 行)。

**可选:分解确认模式(v0.2)。**默认分解结果展示后自动执行;设置 `NANOTEAM_CONFIRM=1`
后会在执行前停下询问(回车继续,输入 `n` 取消)——这是 human-in-the-loop 的最小形态,
只有"继续/取消"两个选择,编辑任务留作读者练习:

```sh
export NANOTEAM_CONFIRM=1   # 不设置即保持全自动
```

## 仓库结构与行数分布

| 文件 | 行数(实测) | 职责 |
|---|:---:|---|
| `nanoteam/task.py` | 14 | 核心数据结构:`Task` 与 `Plan`,整个系统唯一的状态容器 |
| `nanoteam/llm.py` | 37 | 模型访问薄封装,**唯一接触第三方 SDK 的文件** |
| `nanoteam/search.py` | 23 | 搜索薄封装,**唯一发起 HTTP 请求的文件**(标准库 urllib,零新依赖) |
| `nanoteam/worker.py` | 28 | Worker:一次 `run()` 即一个全新实例,上下文隔离 + 最小工具循环 |
| `nanoteam/leader.py` | 40 | Leader:decompose / dispatch / aggregate,教学核心 |
| `nanoteam/cli.py` | 32 | 入口:读材料、可选的分解确认、跑流程、渲染过程 |
| **合计** | **174 / 1000** | |
| `nanoteam/prompts.py` | 不计入 | 全部提示词与工具声明(一等公民,场景锚定只发生在这里) |
| `tests/` `examples/` | 不计入 | 冒烟测试与三个示例 |

## 值得注意的设计约定

- **decompose 两步分工**:模型只看"目标 + 文件清单(路径与行数)"做判断,代码按分组
  搬运文件内容进 `Task.materials`——"模型做判断,代码做搬运"是 agent 工程的普适心法。
- **接缝是可数的**:v0.1 系统与外界的接缝只有 `llm.chat` 一处;开启搜索后变成两处
  (模型在 `llm.py`,搜索在 `search.py`)——"一个工具让接缝从一处变成两处"正是 v0.2
  的第一课。引用形式统一 `from nanoteam import llm` + `llm.chat(...)`(search 同理),
  **禁止** `from nanoteam.llm import chat`(后者会让冒烟测试的替换静默失效)。
- **fail fast,不兜底**:API 失败不重试;分解 JSON 无效时抛出并打印模型原始输出,
  让你亲眼观察模型行为;材料总量超过 `cli.py` 中的 `MAX_MATERIALS_CHARS`(10 万字符,
  可修改的常量)直接报错退出;工具循环超过 `worker.py` 中的 `MAX_TOOL_ROUNDS`(5 轮)
  同样抛错而非静默截断。
- **定位锚定,代码中立**:deep research 只出现在提示词与示例中,核心代码是通用编排
  引擎——换一套 `prompts.py`,nanoteam 就是另一个领域的团队。
- **已知失效边界**:Leader 会累积所有 Worker 的结论,Worker 数量增多后(经验值 4 个
  以上)会逼近上下文窗口上限。MVP 的 3–6 个任务不会触及,但你应该知道它会在哪里坏掉。
  另:开启搜索后,模型调用次数从确定的 N + 2 变为一个区间(每个 Worker 至多
  `MAX_TOOL_ROUNDS` 轮),成本不再是精确可预估的常数。

## 冒烟测试与 CI

```sh
python tests/test_smoke.py    # 零网络、零 key、零测试框架,毫秒级完成
sh scripts/count_lines.sh     # 行数检查,> 1000 即失败
```

测试用赋值逐一替换系统与外界的接缝(`llm.chat`、`llm.chat_tools`、`search.run`),
离线跑完整闭环。看懂这个测试,你就理解了"接缝是可数的"——接缝每多一处,
测试就多替换一处。

## 示例(examples/)

| 示例 | 讲什么 |
|---|---|
| [`research_sources.md`](examples/research_sources.md) | **纵切**:多份资料分头研读后综合(材料切分的典型形态) |
| [`research_angles.md`](examples/research_angles.md) | **横切**:同一材料多角度分析 |
| [`analyze_repo/`](examples/analyze_repo/) | **进阶·自举**:让 nanoteam 研究自己的代码库(文件遍历脚本不进核心代码) |

<details>
<summary><b>可讨论的临时决议</b></summary>

以下两点为不阻塞实现而采取的临时决议,欢迎在 issue 中讨论:

1. **不设任何默认模型与默认 base_url**:三个环境变量缺一即报错退出(报错信息附两种
   供应商的配置示例)。这避免了项目隐含推荐某家供应商,代价是首次配置多一步。
2. **最终报告仅终端打印,不落盘**。"把报告写入 Markdown 文件"留作下面的读者练习。

</details>

## 读者练习(从易到难)

1. 把最终报告写入 Markdown 文件(提示:改 `cli.py` 的最后三行);
2. 修改 `MAX_MATERIALS_CHARS`,体会材料超限时"报错 / 截断 / 摘要"三种方案的取舍;
3. 换掉 `prompts.py` 的三段提示词,把研究团队改造成翻译团队或评审团队——
   验证"核心代码零场景专用逻辑"是真的;
4. 把确认模式(`NANOTEAM_CONFIRM`)升级为"可编辑":确认时允许输入任务序号删掉
   某个任务再执行——这是向"多轮人机协作"(社区扩展方向)迈出的第一步。

## License

[MIT](LICENSE)
