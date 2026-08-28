"""Leader:系统中唯一的编排者。三个函数对应 PRD 的 F2/F3/F4:
decompose(分解)→ dispatch(分发)→ aggregate(汇总)。"""
import json

from nanoteam import llm, prompts, worker
from nanoteam.task import Plan, Task


def decompose(goal: str, files: dict[str, str]) -> Plan:
    # 第 1 步(模型做判断):只发"目标 + 文件清单(路径与行数)",不发文件内容。
    # files 为空时清单为"(无)",模型仅依据目标分解——同一条代码路径,无特殊分支。
    listing = "\n".join(f"- {p}({len(text.splitlines())} 行)" for p, text in files.items()) or "(无)"
    raw = llm.chat(prompts.LEADER_DECOMPOSE, f"目标:{goal}\n\n文件清单:\n{listing}", json_mode=True)
    # 单层防御:解析失败、缺键、缺字段、引用清单外路径,一律抛出带模型原始输出的异常。
    # 不做自动修复重试——把失败如实暴露给读者,是"模型输出不可靠性"的第一课。
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"模型输出不是合法 JSON:{e}\n--- 模型原始输出 ---\n{raw}") from e
    if not isinstance(data, dict) or "tasks" not in data:
        raise ValueError(f"模型输出缺少顶层 tasks 键\n--- 模型原始输出 ---\n{raw}")
    tasks = []
    for i, item in enumerate(data["tasks"], 1):
        if not all(k in item for k in ("description", "expected_output", "files")):
            raise ValueError(f"第 {i} 个任务缺少字段\n--- 模型原始输出 ---\n{raw}")
        for path in item["files"]:
            if path not in files:
                raise ValueError(f"第 {i} 个任务引用了清单外的路径:{path}\n--- 模型原始输出 ---\n{raw}")
        # 第 2 步(代码做搬运):按模型给出的分组,把对应文件内容拼接成该任务自包含的材料包
        materials = "\n\n".join(f"===== {p} =====\n{files[p]}" for p in item["files"])
        tasks.append(Task(id=i, description=item["description"],
                          expected_output=item["expected_output"], materials=materials))
    # 文件分组仅在分解阶段的日志里展示,不进入 Task 数据结构(见 TDD 字段审计)
    print(f"[leader] 分解出 {len(tasks)} 个任务:")
    for t, item in zip(tasks, data["tasks"]):
        note = f"(材料:{'、'.join(item['files'])})" if item["files"] else ""
        print(f"  {t.id}. {t.description}{note}")
    return Plan(goal=goal, tasks=tasks)


def dispatch(plan: Plan) -> Plan:
    # 顺序执行,无并发;三态流转在此显式赋值,数据流一眼可见
    for task in plan.tasks:
        print(f"[worker-{task.id}] 开始执行:{task.description} ...")
        task.status = "running"
        task.result = worker.run(task)
        task.status = "done"
        print(f"[worker-{task.id}] 完成 ✓(产出 {len(task.result)} 字)")
    return plan


def aggregate(plan: Plan) -> str:
    # Leader 只接触各 Worker 的结论而非过程——这是对"上下文膨胀"失效边界的天然缓解
    sections = "\n\n".join(f"[任务 {t.id}] {t.description}\n{t.result}" for t in plan.tasks)
    return llm.chat(prompts.LEADER_AGGREGATE, f"目标:{plan.goal}\n\n各任务结论:\n\n{sections}")
