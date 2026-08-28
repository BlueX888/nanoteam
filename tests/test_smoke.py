"""冒烟测试:零网络、零 key、零测试框架,直接运行 `python tests/test_smoke.py`。

原理:系统与外界的接缝是可数的——v0.1 只有 llm.chat 一处;v0.2 引入搜索后
变成两处(模型:llm.chat / llm.chat_tools;搜索:search.run)。用赋值逐一替换
接缝即可离线跑完整闭环。接缝每多一处,这里就多替换一处——这正是"一个工具
如何改变整个系统"在测试里的体现。
替换能生效的前提,是全项目统一以 `from nanoteam import llm` + `llm.chat(...)` 的
引用形式访问接缝(禁止 `from nanoteam.llm import chat`,那会把函数引用复制进各模块,
替换将静默失效,测试会真实调用 API)。
"""
import json
import os

from nanoteam import leader, llm, search, worker
from nanoteam.task import Task

# ── 用例 1:零配置路径(未启用搜索,行为必须与 v0.1 完全一致)────────────────
os.environ.pop("NANOTEAM_SEARCH_URL", None)  # 确保搜索关闭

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


llm.chat = fake_chat  # 替换模型接缝(单轮入口)

plan = leader.decompose("测试目标", {"a.md": "材料第一行\n材料第二行"})
assert len(plan.tasks) == 2, "应分解出 2 个任务"
assert plan.tasks[0].materials and not plan.tasks[1].materials, "materials 拼接不符合预期"

plan = leader.dispatch(plan)
assert all(t.status == "done" and t.result for t in plan.tasks), "所有任务应为 done 且有结论"

final_text = leader.aggregate(plan)
assert final_text, "应产出最终文本"

# ── 用例 2:搜索开启路径(worker 的工具循环)──────────────────────────────────
os.environ["NANOTEAM_SEARCH_URL"] = "https://search.example/fake"  # 使 enabled() 为真

FAKE_RESULT = "[1] 预置搜索结果\nhttps://example.com\n结果摘要"
calls = {"n": 0}


def fake_search_run(query):
    return FAKE_RESULT


def fake_chat_tools(messages, tools):
    # 第 1 轮:要求搜索;第 2 轮:先断言搜索结果已回填进上下文,再交结论
    calls["n"] += 1
    if calls["n"] == 1:
        return {"role": "assistant", "content": None,
                "tool_calls": [{"id": "call_1", "type": "function",
                                "function": {"name": "web_search",
                                             "arguments": json.dumps({"query": "测试查询"})}}]}
    assert any(m.get("role") == "tool" and FAKE_RESULT in m["content"] for m in messages), \
        "搜索结果应以 tool 消息进入上下文"
    return {"role": "assistant", "content": "基于搜索的结论"}


llm.chat_tools = fake_chat_tools  # 替换模型接缝(工具入口)
search.run = fake_search_run      # 替换搜索接缝

result = worker.run(Task(id=1, description="需要搜索的任务", expected_output="一句话", materials=""))
assert result == "基于搜索的结论", "工具循环应在模型交出结论时终止"
assert calls["n"] == 2, "应恰好调用模型两轮(一轮搜索 + 一轮结论)"

os.environ.pop("NANOTEAM_SEARCH_URL", None)  # 清理,避免影响后续手测

# ── 用例 3:分解确认模式(取消路径)────────────────────────────────────────────
# 确认模式引入了又一处与外界的交互——标准输入,替换 builtins.input 即可离线测试,
# 手法与替换 llm.chat / search.run 一脉相承:接缝可数,逐一替换。
import builtins
import sys

from nanoteam import cli

os.environ["NANOTEAM_CONFIRM"] = "1"
builtins.input = lambda prompt="": "n"      # 模拟用户在确认环节选择取消
sys.argv = ["nanoteam", "测试目标"]          # 零文件运行,分解走无材料路径
llm.chat = lambda system, user, json_mode=False: json.dumps(
    {"tasks": [{"description": "子任务", "expected_output": "一句话", "files": []}]},
    ensure_ascii=False)
try:
    cli.main()
    raise AssertionError("确认环节选择取消后,应当退出而不执行任务")
except SystemExit as e:
    assert "已取消" in str(e.code), f"退出信息应说明已取消,实际为:{e.code}"
os.environ.pop("NANOTEAM_CONFIRM", None)

print("冒烟测试通过 ✓")
