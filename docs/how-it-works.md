# nanoteam 是如何工作的

> 这是一次重建,不是导览:每章给你一个必须解决的问题,你先设计,再对照真实代码。读完的验收标准只有一条——明天让你从零写一个 nanoteam,你写得出来。

前置要求:跑通过一次 nanoteam(见 [overview.md](overview.md)),会用 openai SDK 调一次模型。

**全文地图**——七章,每章回答一个问题:

| | 章 | 回答的问题 |
|---|---|---|
| 造零件 | 0 | 为什么一次调用不够? |
| | 1 | 执行者最少需要知道什么? |
| 拼系统 | 2 | 拆任务:该把全部资料发给模型吗? |
| | 3 | 汇总:回收过程还是回收结论? |
| | 4 | 调度器要几行? |
| 验证与进化 | 5 | 不花钱怎么测试? |
| | 6 | 加一个工具,系统哪里变了? |
| | 7 | 它会在哪里坏掉? |

每章的固定结构:**问题 → 你先设计 → 真实代码 → 取舍 → 动手**。"动手"都可直接复制运行。

---

## 第 0 章:为什么一次调用不够?

你手里只有 `chat(system, user) -> str`。需求:*"调研 2026 年适合个人开发者的国产大模型 API,对比价格与免费额度,给出选型建议。"*

直接塞进一次调用,得到的回答处处泛泛——目标里藏着四五个独立调查(DeepSeek、Qwen、其他候选、横向对比),一次调用里模型的注意力被摊薄在所有子问题上;若再附几万字资料,更没有哪部分被认真读。

> **你先设计:怎么解决?**

多数人会想到分而治之:拆成小任务,各调一次,再合起来。这就是 nanoteam 的全部结构:

```
拆(decompose)→ 做(dispatch × N)→ 合(aggregate)
```

一次运行恰好 N + 2 次模型调用。骨架三秒钟就想得到,后面六章解决的是真正的难点:**每一步的具体设计**。

## 第 1 章:执行者最少需要知道什么?

> **你先设计:给执行者(Worker)传哪些信息?列个字段清单。**

真实答案是 `task.py` 的六个字段:

```python
@dataclass
class Task:
    id: int                  # 序号:日志与报告溯源用它指代任务
    description: str         # 做什么
    expected_output: str     # 交付物长什么样
    materials: str           # 该任务所需的全部材料(可为空串)
    status: str = "pending"  # pending → running → done
    result: str = ""         # 交回的结论
```

**对照你的清单。**容易漏的是 `expected_output`:没有它,各 Worker 交回的格式无法对齐,汇总阶段会收到一堆碎片——好的任务要说清验收标准。容易多写的是 `priority`(顺序执行用不上)、`retries`(本项目出错即抛,第 2 章见)、`dependencies`(任务被要求相互独立,第 7 章看这个约定被打破时会怎样)。数据结构里每留一个字段,读者就多背一个概念——被否决的字段和被保留的一样,都是设计。

执行者本身不是类,是一个函数:

```python
def run(task: Task) -> str:
    parts = [f"任务描述:{task.description}", f"期望产出:{task.expected_output}"]
    if task.materials:
        parts.append(f"输入材料:\n{task.materials}")
    return llm.chat(prompts.WORKER_SYSTEM, "\n\n".join(parts))
```

**取舍:**它不依赖任何外部状态,每次调用现场组装全新上下文,用完即弃。这正是多智能体的本质价值——**上下文隔离**:任务 3 的执行者看不到任务 1 查了什么,不被无关信息污染。并行提速是可有可无的副产品(本项目根本没做并行),隔离才是目的。

**动手:**Worker 不需要 Leader 就能独立工作——

```sh
python3 -c "from nanoteam import worker; from nanoteam.task import Task
print(worker.run(Task(1,'介绍 dataclass 是什么','两句话','')))"
```

## 第 2 章:拆任务——该把全部资料发给模型吗?

拆需要语义理解,规则写不尽,所以由模型拆。难点在资料:

> **你先设计:用户带了 5 份资料共 8 万字。为了决定"哪份分给哪个任务",要把 8 万字全发给模型吗?**

判断"这份资料该归谁",看文件名和体量就够;8 万字塞进一次调用,贵、慢、可能超限。所以劈成两半:

```python
# 第 1 步(模型做判断):只发清单,不发内容
listing = "\n".join(f"- {p}({len(text.splitlines())} 行)" for p, text in files.items()) or "(无)"
raw = llm.chat(prompts.LEADER_DECOMPOSE, f"目标:{goal}\n\n文件清单:\n{listing}", json_mode=True)

# 第 2 步(代码做搬运):按模型给的分组,把文件内容拼进各任务
materials = "\n\n".join(f"===== {p} =====\n{files[p]}" for p in item["files"])
```

**模型负责判断,代码负责搬运**——生产级 agent 系统里你会反复见到这个分工。赠品:拼接发生在看得见的代码里,行为可预测。注意 `or "(无)"`:零文件运行走同一条路径,没有特殊分支——让边界情况流过通用逻辑,是控制行数的第一技巧。

> **你先设计:模型返回的 JSON 解析失败,怎么办?重试、让模型修复、还是抛出?**

nanoteam 抛出,且附上模型原始输出:

```python
raise ValueError(f"模型输出不是合法 JSON:{e}\n--- 模型原始输出 ---\n{raw}")
```

**取舍:**生产框架会选重试或修复;教材选暴露——模型输出的不可靠性是 agent 工程的第一课,擦掉它等于替你翘课。缺键、缺字段、引用清单外路径,同样处置。这个哲学叫 fail-fast,第 6 章它会救一次场。

## 第 3 章:汇总——回收过程还是回收结论?

> **你先设计:汇总时喂给模型什么——各 Worker 的完整工作过程,还是只有最终结论?**

4 个 Worker 的过程消息动辄数万 token,且随任务数线性膨胀。nanoteam 只回收结论:

```python
sections = "\n\n".join(f"[任务 {t.id}] {t.description}\n{t.result}" for t in plan.tasks)
return llm.chat(prompts.LEADER_AGGREGATE, f"目标:{plan.goal}\n\n各任务结论:\n\n{sections}")
```

**取舍:**这同时是失效边界的缓解阀——Leader 的上下文只随结论数量增长(它仍会坏,第 7 章)。汇总质量的另一半在 `LEADER_AGGREGATE` 提示词里:"综合而非拼接""关键论断标注来源任务"——报告里的"(任务 2)"就是这么来的。提示词决定行为,所以它独立成文件、像代码一样被审查,项目里称之为"一等公民"。

## 第 4 章:调度器要几行?

> **先猜一个数。你见过的任务调度框架可能有几千行。**

六行:

```python
for task in plan.tasks:
    print(f"[worker-{task.id}] 开始执行:{task.description} ...")
    task.status = "running"
    task.result = worker.run(task)
    task.status = "done"
    print(f"[worker-{task.id}] 完成 ✓(产出 {len(task.result)} 字)")
```

**取舍:**不并行,因为并发引入线程池、异常聚合、输出交错一串概念,对"理解机制"零贡献——凡是增加行数却不增加理解的,都不做(并行在 v0.3 路线图)。两行 print 别删:所有 `[leader]` `[worker-N]` 输出合起来是系统唯一的可观测面,"过程透明"是 PRD 的验收项,不是装饰。

入口 `cli.py` 补齐首尾:解析参数、读文件、依次调三个函数、打印结果。它只读用户指定的文件,不遍历目录——场景专用的预处理(如扫代码仓库)由 `examples/analyze_repo/` 的脚本负责,核心代码保持场景中立。

**动手:**至此 v0.1 完整。合上文档,画出从 goal 到最终报告的数据流图,对照第 0 章的三步检查。

## 第 5 章:不花钱怎么测试?

> **你先设计:让测试零网络、零 key、毫秒级完成。**

方向只有一个:把真模型换成假模型。关键是在哪儿换。数一遍系统与外界的接触点——只有一处,所有调用都经过 `llm.chat`。这种唯一接触点叫**接缝**,Python 的模块属性可以直接赋值:

```python
llm.chat = fake_chat   # tests/test_smoke.py:一行赋值,整个系统离线
```

> **预测:如果 worker.py 写的是 `from nanoteam.llm import chat`(直接导入函数),替换还有效吗?**

无效,而且**静默**无效:`from ... import` 把函数引用复制进 worker 模块,你替换的是 `llm` 模块上的名字,worker 手里那份原始引用不受影响——测试会不动声色地真实调用 API。这就是全项目唯一一条纪律型约定:必须 `from nanoteam import llm` + `llm.chat(...)`。"接缝只有一处"的代价是永远以引用形式访问它。

**动手:**跑 `python tests/test_smoke.py`;再把 worker.py 的 import 改成禁止写法重跑,亲眼看测试"通过"一次真实计费的调用(记得改回来)。

## 第 6 章:加一个工具,系统哪里变了?

v0.1 的 Worker 只有训练数据里的知识,答不了"2026 年的价格"。

> **你先设计:让 Worker 会搜索。方案 A:代码固定流程(模型出搜索词→代码搜→塞回材料再答)。方案 B:function calling(把工具声明发给模型,由它自主决定何时搜、搜几次)。选哪个?**

A 少 30 行,但教的是自创变通;B 是当代 agent 系统的通用协议,学会即可迁移。教材选 B,核心是 worker 里的循环:

```python
for _ in range(MAX_TOOL_ROUNDS):
    msg = llm.chat_tools(messages, [prompts.SEARCH_TOOL])
    if not msg.get("tool_calls"):
        return msg["content"]        # 模型不再要求搜索,即是结论
    messages.append(msg)             # 助手的工具调用消息必须回填
    for call in msg["tool_calls"]:
        query = json.loads(call["function"]["arguments"])["query"]
        print(f"[worker-{task.id}] 搜索:{query}")
        messages.append({"role": "tool", "tool_call_id": call["id"],
                         "content": search.run(query)})
raise RuntimeError(...)              # 超过轮数上限:抛错,不静默截断
```

只有一个工具,所以没有注册表、没有按名分派。搜索住进新文件 `search.py`(标准库 urllib,约 20 行,全项目唯一发 HTTP 的地方)。

**系统哪里变了?**清点三处:接缝从一处变两处(模型、搜索),冒烟测试随之多替换一处;成本从确定的 N + 2 次调用变成区间(取决于模型的搜索欲望);Worker 从单轮变多轮,但多轮上下文只活在一次 `run()` 的局部变量里——隔离性质未变。

**翻车记(2026-08-28,首次真实联调)。**worker-2 领到"收集并对比价格信息"后,用近似查询词连搜 10 次原地打转,撞上 5 轮上限抛错退场。

> **先别往下看:你修哪里?调大 `MAX_TOOL_ROUNDS`?循环里加查询去重?**

都不对症——上限调大它打转更多轮,代码去重治标且加行数。病根是模型不知道**何时该停**,而这属于工具声明的职责。修复是在 `SEARCH_TOOL` 的 description 加三句:"总次数控制在 3 次以内""不要用相近的关键词重复搜索""结果够用即停"。复跑收敛:四个 Worker 分别搜 2、3、0、0 次。带走两条:**工具循环失控,先怀疑工具声明再考虑改代码**;轮数上限抛错而非静默截断,让失控第一时间暴露——第 2 章的 fail-fast 在此兑现。

## 第 7 章:它会在哪里坏掉?

最后一个零件:`NANOTEAM_CONFIRM=1` 开启分解确认——展示分解结果后停下询问,仅继续/取消两选。逻辑在 cli.py(人机交互是入口职责,leader 保持纯编排);它引入第三处外部交互(标准输入),测试替换 `builtins.input`,手法同第 5 章。

已知的三处失效边界,按你遇到的概率排序:

1. **分解质量漂移**:同一目标两次运行,任务数量与措辞都会变。把判断交给模型的固有代价;提示词约束与确认模式是仅有的两道闸。
2. **任务独立性靠约定不靠机制**:模型偶尔拆出"基于前三个任务的数据做对比"这类隐性依赖,而 Worker 之间不通信——该任务会靠自身知识完成,质量打折但不报错(真实联调中出现过)。依赖图是 v0.3 课题。
3. **上下文膨胀**:任务多、结论长时,汇总调用逼近上下文窗口。第 3 章的"只回收结论"延缓它,不根治。

**练习**(难度递增,各指向一章):报告落盘(第 4 章,入口职责)→ 改材料超限策略(第 2 章,报错/截断/摘要的取舍)→ 换提示词把研究团队改成翻译团队(第 3 章,验证核心代码零场景词:`grep -n "研究\|报告" nanoteam/*.py | grep -v prompts.py` 应无输出)→ 确认模式支持删除任务(第 7 章,你会立刻遇到"id 要不要重排"这类真实设计题)。

做完这些,你已经能从零重写它。v0.3(角色定制、依赖图、并行)在路线图里等你——或者,把这套思路带进你自己的领域。
