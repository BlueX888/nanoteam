"""文件遍历脚本:代码库分析场景的预处理,逻辑不进核心代码。

用法:python examples/analyze_repo/collect.py <仓库目录> "<研究目标>"
收集仓库中的文本文件,打印清单,然后把"目标 + 文件列表"交给同一个 nanoteam 入口。
"""
import os
import sys

EXTS = {".py", ".md", ".toml"}                            # 收集哪些扩展名(可按需修改)
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules"}  # 跳过哪些目录


def collect(root: str) -> list[str]:
    paths = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if os.path.splitext(name)[1] in EXTS:
                paths.append(os.path.join(dirpath, name))
    return paths


def main():
    if len(sys.argv) != 3:
        sys.exit('用法:python collect.py <仓库目录> "<研究目标>"')
    root, goal = sys.argv[1], sys.argv[2]
    paths = collect(root)
    print(f"[collect] 收集到 {len(paths)} 个文件:")
    for p in paths:
        print(f"  {p}")
    # 预处理到此为止:研究流程完全复用 nanoteam 的标准入口
    from nanoteam import cli
    sys.argv = ["nanoteam", goal, *paths]
    cli.main()


if __name__ == "__main__":
    main()
