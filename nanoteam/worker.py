"""Worker:任务执行者。每次 run() 调用即是"一个全新的 Worker 实例"——
函数内部组装全新的上下文,不依赖任何外部状态,这正是"上下文隔离"的实现。"""
from nanoteam import llm, prompts
from nanoteam.task import Task


def run(task: Task) -> str:
    # 组装自包含的任务包:描述 + 期望产出 + 材料(如有)
    parts = [f"任务描述:{task.description}", f"期望产出:{task.expected_output}"]
    if task.materials:
        parts.append(f"输入材料:\n{task.materials}")
    # 单轮调用:Worker 无状态、无工具、无记忆——领任务、交结论
    return llm.chat(prompts.WORKER_SYSTEM, "\n\n".join(parts))
