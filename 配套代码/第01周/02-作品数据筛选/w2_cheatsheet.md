# W2 语法速查 · 从作品数据读懂 Python

```python
min_plays = 1000                  # 数字可比较，不加引号
work = {"work_id": "P001", "title": "酱油国标怎么看", "plays": 1800}
works = [work]                    # 列表中的每个元素是字典
print(works[0]["title"])          # 下标从 0 开始，字典按 key 取值

def select_works(records, threshold):
    selected = []
    for record in records:
        if record["plays"] >= threshold:
            selected.append(record)
    return selected

print(len(select_works(works, min_plays)))  # 1
```

`=` 赋值，`==` 比较相等，`>=` 比较大小。`and` 两边都成立才通过。函数参数把变化的条件放到入口，`return` 把结果交还调用者。缩进表示语句属于哪个代码块，不要把中文冒号写进代码。

看报错时先找最后一行和对应行号；本周 `works.py` 会把输入缺字段改写成 `[停]` 提示。播放量是模拟整数，筛选结果不是选题质量结论。
