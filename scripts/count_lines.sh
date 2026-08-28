#!/bin/sh
# 核心代码行数统计(CI 用)。口径:nanoteam/ 下除 prompts.py、__init__.py 外
# 所有 .py 文件的非空、非注释行数,≤ 1000 为合格。口径在 README 公开声明。
lines=$(find nanoteam -name '*.py' ! -name 'prompts.py' ! -name '__init__.py' -exec grep -vhE '^\s*(#|$)' {} + | wc -l | tr -d ' ')
echo "$lines"
if [ "$lines" -gt 1000 ]; then
    echo "核心代码 $lines 行,超过 1000 行上限——视为需求变更,请先改 PRD/TDD。" >&2
    exit 1
fi
