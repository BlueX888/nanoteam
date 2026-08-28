"""入口:解析参数 → 读入材料 → decompose / dispatch / aggregate → 打印最终产出。
过程透明(PRD F5)由分布在各环节的带前缀 print 实现,本文件负责首尾两端。"""
import sys

from nanoteam import leader, search

# 材料总量上限(字符数),超限直接报错退出。
# 这是一个留给读者的练习点:试着改成截断、摘要或分批,体会各方案的取舍。
MAX_MATERIALS_CHARS = 100_000


def main():
    if len(sys.argv) < 2:
        sys.exit('用法:nanoteam "<目标>" [文件路径 ...]')
    goal, paths = sys.argv[1], sys.argv[2:]
    # 用户指定什么就读什么:不做目录遍历、不做扩展名过滤——
    # 场景专用的预处理(如遍历代码仓库)由 examples/ 中的独立脚本承担
    files = {p: open(p, encoding="utf-8").read() for p in paths}
    total = sum(len(text) for text in files.values())
    if total > MAX_MATERIALS_CHARS:
        sys.exit(f"材料总量 {total} 字符,超过上限 {MAX_MATERIALS_CHARS} 字符,请减少材料")
    print(f"[leader] 收到目标:{goal}")
    if search.enabled():  # 未配置搜索时不打印,过程输出与 v0.1 完全一致
        print("[leader] web 搜索已启用,Worker 可自主调用")
    if files:
        amount = f"{total / 10000:.1f} 万字符" if total >= 10000 else f"{total} 字符"
        print(f"[leader] 读入 {len(files)} 个文件,共 {amount}")
    plan = leader.decompose(goal, files)
    plan = leader.dispatch(plan)
    print("[leader] 全部任务完成,开始汇总")
    final_text = leader.aggregate(plan)
    print("[leader] 最终产出 ↓")
    print(final_text)


if __name__ == "__main__":
    main()
