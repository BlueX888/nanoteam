"""冒烟测试:零网络、零 key、零测试框架,直接运行 `python tests/test_smoke.py`。

原理:整个系统与外界的接缝只有 llm.chat 一处,用赋值替换它即可离线跑完整闭环。
替换能生效的前提,是全项目统一以 `from nanoteam import llm` + `llm.chat(...)` 的
引用形式访问接缝(禁止 `from nanoteam.llm import chat`,那会把函数引用复制进各模块,
替换将静默失效,测试会真实调用 API)。
"""
import json

from nanoteam import leader, llm

# 预置的分解结果:两个任务,一个引用文件、一个不引用,覆盖 materials 拼接两种情况
FAKE_DECOMPOSE_JSON = json.dumps({
    "tasks": [
        {"description": "子任务甲", "expected_output": "三句话结论", "files": ["a.md"]},
        {"description": "子任务乙", "expected_output": "三句话结论", "files": []},
    ]
}, ensure_ascii=False)


def fake_chat(system, user, json_mode=False):
    # 分解调用(json_mode=True)返回预置 JSON,其余调用返回预置文本
    return FAKE_DECOMPOSE_JSON if json_mode else "预置结论文本"


llm.chat = fake_chat  # 关键一步:替换整个系统唯一的外部接缝

plan = leader.decompose("测试目标", {"a.md": "材料第一行\n材料第二行"})
assert len(plan.tasks) == 2, "应分解出 2 个任务"
assert plan.tasks[0].materials and not plan.tasks[1].materials, "materials 拼接不符合预期"

plan = leader.dispatch(plan)
assert all(t.status == "done" and t.result for t in plan.tasks), "所有任务应为 done 且有结论"

final_text = leader.aggregate(plan)
assert final_text, "应产出最终文本"

print("冒烟测试通过 ✓")
