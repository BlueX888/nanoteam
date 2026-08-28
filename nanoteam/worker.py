"""Worker:任务执行者。每次 run() 调用即是"一个全新的 Worker 实例"——
函数内部组装全新的上下文,不依赖任何外部状态,这正是"上下文隔离"的实现。
多轮的工具循环也只活在一次 run() 的局部变量里,函数返回即消失。"""
import json

from nanoteam import llm, prompts, search
from nanoteam.task import Task

# 工具循环轮数上限,超过即抛异常(不静默截断)。这是读者可修改的常量,
# 练习点:体会上限过小(调查做不完)与过大(成本失控)之间的取舍。
MAX_TOOL_ROUNDS = 5


def run(task: Task) -> str:
    # 组装自包含的任务包:描述 + 期望产出 + 材料(如有)
    parts = [f"任务描述:{task.description}", f"期望产出:{task.expected_output}"]
    if task.materials:
        parts.append(f"输入材料:\n{task.materials}")
    user = "\n\n".join(parts)
    # 未配置搜索服务:单轮调用,行为与 v0.1 完全一致(显式分支,不藏在抽象里)
    if not search.enabled():
        return llm.chat(prompts.WORKER_SYSTEM, user)
    # 工具循环:模型自主决定何时搜索、搜几次;不再要求搜索(无 tool_calls)即是结论
    messages = [{"role": "system", "content": prompts.WORKER_SYSTEM},
                {"role": "user", "content": user}]
    for _ in range(MAX_TOOL_ROUNDS):
        msg = llm.chat_tools(messages, [prompts.SEARCH_TOOL])
        if not msg.get("tool_calls"):
            return msg["content"]
        messages.append(msg)  # 助手的工具调用消息必须回填,后续 tool 消息才能与之对应
        for call in msg["tool_calls"]:
            query = json.loads(call["function"]["arguments"])["query"]
            print(f"[worker-{task.id}] 搜索:{query}")
            # 只有一个工具,无需按 name 分派——不做通用工具执行器(PRD 非目标)
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": search.run(query)})
    raise RuntimeError(f"任务 {task.id} 的工具调用超过 {MAX_TOOL_ROUNDS} 轮上限,"
                       f"请精简任务或调大 worker.MAX_TOOL_ROUNDS")
