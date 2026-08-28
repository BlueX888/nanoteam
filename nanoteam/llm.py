"""模型访问薄封装:整个项目唯一接触第三方 SDK 的文件。
想换用任何 OpenAI 兼容服务(DeepSeek、Qwen、GLM、Kimi …),只需改这一个文件。"""
import os

from openai import OpenAI

# 配置只来自三个环境变量:无配置文件、无 CLI 选项、不设默认值(不偏向任何供应商)
_CONFIG_HELP = """缺少环境变量:{missing}
nanoteam 需要三个环境变量,配置示例(任选一种写法,填入你自己的值):

  # DeepSeek 写法
  export NANOTEAM_API_KEY=<你的 API Key>
  export NANOTEAM_BASE_URL=https://api.deepseek.com
  export NANOTEAM_MODEL=deepseek-chat

  # Qwen(百炼 / DashScope)写法
  export NANOTEAM_API_KEY=<你的 API Key>
  export NANOTEAM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
  export NANOTEAM_MODEL=<模型名,如 qwen-plus>"""


def _client_and_model():
    # 每次调用都重新读环境变量、新建客户端:无缓存、无全局状态,显式 > 抽象
    env = {k: os.environ.get(k) for k in ("NANOTEAM_API_KEY", "NANOTEAM_BASE_URL", "NANOTEAM_MODEL")}
    missing = [k for k, v in env.items() if not v]
    if missing:
        raise SystemExit(_CONFIG_HELP.format(missing="、".join(missing)))
    return OpenAI(api_key=env["NANOTEAM_API_KEY"], base_url=env["NANOTEAM_BASE_URL"]), env["NANOTEAM_MODEL"]


def chat(system: str, user: str, json_mode: bool = False) -> str:
    client, model = _client_and_model()
    # json_mode=True 时启用模型原生的 JSON 输出模式(仅 decompose 使用)
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}
    # 不做流式、不做重试、不做 token 统计;API 失败时异常直接抛出(fail fast)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        **extra,
    )
    return resp.choices[0].message.content


def chat_tools(messages: list[dict], tools: list[dict]) -> dict:
    # 带工具声明的一次对话补全,仅 worker 的工具循环使用(TDD 第 10 节)。
    # 返回"可直接追加回 messages 的助手消息"形状的纯字典——边界纪律:
    # openai SDK 的对象类型不允许泄漏出本文件,系统其余部分只接触标准库类型。
    client, model = _client_and_model()
    resp = client.chat.completions.create(model=model, messages=messages, tools=tools)
    msg = resp.choices[0].message
    out = {"role": "assistant", "content": msg.content}
    if msg.tool_calls:
        out["tool_calls"] = [{"id": c.id, "type": "function",
                              "function": {"name": c.function.name, "arguments": c.function.arguments}}
                             for c in msg.tool_calls]
    return out
