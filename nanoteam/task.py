"""核心数据结构:一次运行的全部状态就是一个 Plan 对象,打印它即可看到系统全貌。"""
from dataclasses import dataclass


@dataclass
class Task:
    id: int                  # 从 1 开始的序号,过程日志用它指代任务(worker-N 的 N)
    description: str         # 任务描述:做什么
    expected_output: str     # 期望产出:交付物长什么样(好的任务要说清验收标准)
    materials: str           # 输入材料:Leader 切分好的、该任务所需的全部上下文(可为空串)
    status: str = "pending"  # 三态流转:pending → running → done,在 leader 中显式赋值
    result: str = ""         # Worker 交回的结论


@dataclass
class Plan:
    goal: str                # 用户原始目标
    tasks: list[Task]        # 分解出的任务清单,MVP 中各任务相互独立
