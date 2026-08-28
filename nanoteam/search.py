"""搜索薄封装:全项目唯一发起 HTTP 请求的地方(标准库 urllib,零新依赖)。
想换搜索服务,只改这一个文件——与 llm.py"想换模型服务只改那 50 行"完全对偶。

接口形状(TDD 10.4 选定的常见形状):HTTP POST、JSON 请求体 {"query": ...}、
Bearer 鉴权,响应含 results 列表(每项有 title/url/content 字段)。
接口不合的服务,改下面的 run() 即可,总共二十来行。"""
import json
import os
import urllib.request


def enabled() -> bool:
    # 是否启用搜索:只看 NANOTEAM_SEARCH_URL 是否设置。
    # 未设置时 worker 走 v0.1 单轮路径,行为与旧版完全一致(零配置退化)。
    return bool(os.environ.get("NANOTEAM_SEARCH_URL"))


def run(query: str) -> str:
    # 发起一次搜索,返回拼接好的结果文本(标题/链接/摘要,供模型阅读)。
    # fail fast:HTTP 失败或响应缺字段,异常直接抛出——不重试、不降级、不吞异常。
    req = urllib.request.Request(
        os.environ["NANOTEAM_SEARCH_URL"],
        data=json.dumps({"query": query}).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {os.environ.get('NANOTEAM_SEARCH_KEY', '')}"},
    )
    with urllib.request.urlopen(req) as resp:
        results = json.loads(resp.read())["results"]
    if not results:
        return "(无搜索结果)"
    return "\n\n".join(f"[{i}] {r['title']}\n{r['url']}\n{r['content']}"
                       for i, r in enumerate(results, 1))
