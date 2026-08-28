# nanoteam 是如何工作的

> 一个目的:讲清 Orchestrator-Workers(编排者-工作者)架构的工作机制。nanoteam 的 174 行代码是这个机制的最小可运行实现,本文以它为标本。

前置:跑通过一次 nanoteam(见 [overview.md](overview.md))。

---

## 机制总览

一个复杂目标塞进一次模型调用,注意力被摊薄在所有子问题上,每个都只够蜻蜓点水。Orchestrator-Workers 的解法是三步:

```
              ┌── 拆 decompose ──┐   1 次调用:目标 → N 个任务
用户目标 ──▶  │                  │
              ├── 做 dispatch ───┤   N 次调用:每任务一个全新 Worker
              │                  │
              └── 合 aggregate ──┘   1 次调用:N 份结论 → 最终报告
```

一次运行恰好 **N + 2 次模型调用**。整个机制只依赖两个角色:Leader 负责拆与合(它从不干活),Worker 负责干活(它从不决策)。理解这个架构,只需要看清三个问题:任务怎么拆、Worker 之间为什么要隔离、结论怎么合。以下逐个拆解。

## 一、拆:模型做判断,代码做搬运

拆解需要语义理解,只能由模型做。但机制的关键在于**给模型看什么**:

```python
# 发给模型的只有目标 + 文件清单(路径与行数),不含文件内容
listing = "\n".join(f"- {p}({len(text.splitlines())} 行)" for p, text in files.items()) or "(无)"
raw = llm.chat(prompts.LEADER_DECOMPOSE, f"目标:{goal}\n\n文件清单:\n{listing}", json_mode=True)
```

模型返回 JSON:每个任务带描述、期望产出、文件分组。然后**代码**按分组把文件内容拼进各任务:

```python
materials = "\n\n".join(f"===== {p} =====\n{files[p]}" for p in item["files"])
```

为什么劈成两半?判断"哪份资料归哪个任务"看清单就够;把 8 万字资料塞进分解调用,贵、慢、可能超限。**模型负责判断,代码负责搬运**——这是 Orchestrator 的通用分工原则:编排者调用模型做决策,但信息的实际流动由确定性的代码完成。

拆出来的每个任务是一个**自包含的任务包**:

```python
@dataclass
class Task:
    description: str       # 做什么
    expected_output: str   # 交付物长什么样(没有它,各 Worker 交回的格式无法对齐)
    materials: str         # 该任务所需的全部材料
    ...                    # id / status / result:溯源、状态、结论
```

"自包含"是下一节隔离机制的前提:Worker 需要的一切都在包里,它不必、也不能向外看。

## 二、做:隔离,而不是并行

```python
for task in plan.tasks:          # Leader 的全部"调度"逻辑
    task.result = worker.run(task)

def run(task: Task) -> str:      # Worker 的全部逻辑
    parts = [f"任务描述:{task.description}", f"期望产出:{task.expected_output}"]
    if task.materials:
        parts.append(f"输入材料:\n{task.materials}")
    return llm.chat(prompts.WORKER_SYSTEM, "\n\n".join(parts))
```

注意 nanoteam 是**顺序执行**的,却仍然叫"多智能体"。这正是机制的核心:

**多智能体的本质价值是上下文隔离,不是并行提速。**每次 `worker.run(task)` 在函数内部组装全新上下文——只有这一个任务的描述、期望产出、材料,没有其他任务的任何信息。任务 3 的 Worker 不知道任务 1 查到了什么,不被它污染,也不把自己的过程泄漏给任务 4。

对比另一条路:让**一个** agent 循环着做完 N 件事。它的上下文会越滚越大,前面任务的细节持续干扰后面的判断,成本和错误率同时上升。"N 个 agent 各干一件事"与"一个 agent 干 N 件事"的差别,就是每个子任务拿到的上下文是干净聚焦的、还是塞满了别人的残留。

所以 Worker 无状态、无身份、用完即弃——日志里的 `worker-1`、`worker-2` 只是任务序号的展示,不存在编号为 1 的常驻实体。

## 三、合:只回收结论,不回收过程

```python
sections = "\n\n".join(f"[任务 {t.id}] {t.description}\n{t.result}" for t in plan.tasks)
return llm.chat(prompts.LEADER_AGGREGATE, f"目标:{plan.goal}\n\n各任务结论:\n\n{sections}")
```

进入汇总调用的是各任务的**结论**(`result`),不是 Worker 的工作过程。这是隔离机制的另一半:Worker 内部的搜索、草稿、中间消息在 `run()` 返回时全部丢弃,Leader 的上下文只随结论数量增长。隔离是双向的——Worker 看不到彼此,Leader 也不看 Worker 的过程。

## 四、加入工具:机制变了什么,没变什么

v0.2 给 Worker 加了唯一工具(web 搜索),用业界标准的 function calling:把工具声明发给模型,模型自主决定何时搜、搜几次,代码执行后回填,循环直到模型交出结论:

```python
for _ in range(MAX_TOOL_ROUNDS):
    msg = llm.chat_tools(messages, [prompts.SEARCH_TOOL])
    if not msg.get("tool_calls"):
        return msg["content"]              # 不再要求搜索,即是结论
    messages.append(msg)
    for call in msg["tool_calls"]:
        query = json.loads(call["function"]["arguments"])["query"]
        messages.append({"role": "tool", "tool_call_id": call["id"],
                         "content": search.run(query)})
```

**变了的:**Worker 从单轮变多轮;一次运行的成本从确定的 N + 2 次调用变成区间(取决于模型的搜索欲望)。

**没变的:**隔离。多轮消息只活在一次 `run()` 的局部变量里,函数返回即消失;Leader 依旧只收到最终结论。工具是 Worker 内部的事,架构的三步结构毫发未动——这也解释了为什么工具属于"单 agent 能力",与"多 agent 协作"是正交的两个维度。

一个真实教训(2026-08 首次联调):某个 Worker 用近似查询词连搜 10 次原地打转,撞上轮数上限报错。修复不在代码,在工具声明里加一句"总次数控制在 3 次以内,结果够用即停"——**模型的行为由它看到的文本控制**,这条原理对 Leader 的分解质量同样成立(去读一遍 `prompts.py`,三段提示词就是这个架构的另一半实现)。

## 五、机制的失效边界

这个架构不是万能的,它在两处会到达极限:

1. **汇总的上下文膨胀。**Leader 要装下全部结论,任务足够多、结论足够长时会逼近上下文窗口。"只回收结论"延缓它,不根治;根治要靠分层汇总。
2. **任务独立性靠约定,不靠机制。**提示词要求任务相互独立,但模型偶尔会拆出"基于前面任务的结果做对比"这类隐性依赖——而 Worker 之间不通信,该依赖注定落空。解决它需要任务依赖图,那是另一个复杂度级别的架构。

看到边界,你就理解了这个架构的适用范围:**子任务可独立完成的调研型工作**。这也是所有 deep research 类产品选择它的原因。

---

读完再跑一次 nanoteam,对照过程输出,你应该能在脑中实时对应到本文的每一步。想动手改造,README 的读者练习从这里接续。
