# W3 语法速查 · 文件、异常与执行边界

```python
import json
from pathlib import Path

path = Path("outputs/selected.json")  # 相对当前终端目录
works = json.loads(path.read_text(encoding="utf-8"))
print(works[0]["work_id"])

try:
    with Path("outputs/note.txt").open("x", encoding="utf-8") as handle:
        handle.write("第一次创建\n")
except FileExistsError:
    print("旧文件保留，请换名字")
```

| 写法 | 含义 |
|---|---|
| `r` | 读取，文件必须存在 |
| `x` | 只创建新文件，已有文件时报错 |
| `w` | 覆盖旧内容，不能随便用在学员成果上 |
| `a` | 追加，重复运行可能重复写入 |
| `encoding="utf-8"` | 明确中文编码 |
| `if __name__ == "__main__"` | 直接运行时执行入口；被导入时不自动执行 |

CSV 用 `csv.DictReader` / `DictWriter`，JSON 用 `json.loads` / `json.dump`；不要靠字符串逗号分割处理带逗号的标题。先完整校验、后写入，才能保护原数据。

桌面输入在容器中做：`click` 是动作，控件回读才是结果证据。`FailSafeException` 和人工停止必须退出，不能放进重试；本周只输入 ASCII 任务 ID，中文剪贴板与通用控件定位留待后续。
