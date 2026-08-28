# 进阶示例:代码库自举研究

让 nanoteam 研究一个代码仓库——包括研究它自己(自举演示,验收兼彩蛋)。

核心代码是场景中立的:cli 只接收"目标 + 文件路径",不做目录遍历、不做扩展名过滤。
"遍历仓库、挑出值得读的文件"属于**代码库分析这个场景专用的预处理**,
所以它以独立脚本(`collect.py`)的形态存在于示例中,不进核心代码。
产出文件列表后,仍然走同一个 `nanoteam` 入口。

## 用法

```sh
# 自举:让 nanoteam 研究 nanoteam 自己(在仓库根目录执行)
python examples/analyze_repo/collect.py nanoteam "这个代码库如何实现 Leader-Worker 编排?梳理模块分工与控制流"

# 也可以指向任何其他仓库目录
python examples/analyze_repo/collect.py path/to/repo "这个项目的入口在哪里?核心抽象是什么?"
```

## 注意

- 材料总量有上限(见 `nanoteam/cli.py` 的 `MAX_MATERIALS_CHARS`,默认 10 万字符),
  超大仓库请先在 `collect.py` 里收紧收集规则(扩展名、目录、单文件大小),
  或只指向仓库的某个子目录——这本身就是"上下文工程"的练习;
- `collect.py` 默认只收集 `.py` / `.md` / `.toml` 文件,跳过 `.git`、`__pycache__` 等目录。
