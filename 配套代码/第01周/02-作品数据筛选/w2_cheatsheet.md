# W2 语法速查 · 看懂并修改 CUA 自动化代码的 6 块 Python 积木

## 1. 变量与五种基本类型（贴标签 + 区分类型）

```python
min_plays = 1000              # int 整数（不加引号才能比大小）
ratio = 0.85                  # float 小数
title = "酱油国标怎么看"       # str 字符串（英文双/单引号）
passed = True                 # bool 布尔开关（True / False，首字母大写）
note = None                   # None 空值占位（表示“暂无”）
print(f"{title}：{min_plays}") # f-string 拼接变量
```

- `=` 是**赋值**（把右边的值贴上左边标签），`==` / `!=` / `>=` 才是**比较**。
- 数字 `1800` 与文字 `"1800"` 不能直接比大小，混用会触发 `TypeError`。

## 2. 列表与字典（抽屉排队 vs 字段名档案卡）

```python
work = {"work_id": "P001", "title": "酱油国标怎么看", "plays": 1800}
works = [work, {"work_id": "P002", "title": "牛奶国标速查", "plays": 500}]
print(works[0]["title"])        # 列表下标从 0 开始，字典按字段名取值
print(work.get("remark", "无")) # .get() 缺字段时返回默认值，不崩 KeyError
print("国标" in work["title"])  # in 判断子串或元素是否存在 → True
```

- 列表位置 `[0]` 会随排序/筛选改变，稳定业务身份始终认 `work_id`。

## 3. 条件分支与两种循环（冒号 `:` + 4 空格缩进管地盘）

```python
# if / elif / else + for 循环（按已知清单逐条过筛）
for item in works:
    if item["plays"] < 1000:
        continue              # 跳过不达标的当前项，继续下一条
    elif "国标" in item["title"]:
        print("重点保留：", item["work_id"])
    else:
        print("普通保留：", item["work_id"])

# while 循环（只要条件成立就继续跑，务必配上限防死循环；W4 Agent 循环核心）
step = 0
while step < 3:
    step += 1
    if step == 2:
        break                 # 遇到停止条件立刻紧急退出循环
```

- `and`（两边都成立）、`or`（任一成立）、`not`（取反）。

## 4. 函数 `def`（豆浆机：入口参数 → 内部处理 → `return` 交出结果）

```python
def select_works(records, threshold=1000):
    selected = []
    for record in records:
        if record["plays"] >= threshold:
            selected.append(record)
    return selected           # 必须与 for 对齐在循环外；只 print 不 return 下游拿到 None
```

## 5. 类 `class`、对象与点号 `.` 调用（读懂真实代码的关键一跃）

```python
class WorkCard:               # 类 = 模具图纸（类名习惯首字母大写）
    def __init__(self, work_id, title, plays):
        self.work_id = work_id
        self.title = title
        self.plays = plays

    def is_qualified(self, min_plays=1000):
        return self.plays >= min_plays

card = WorkCard("P001", "酱油国标怎么看", 1800)  # 对象 = 用模具造出的具体卡片
print(card.title)             # .属性（不带括号）：读取对象自身的数据特征
print(card.is_qualified(1000))# .方法()（带括号）：命令对象执行一个动作
```

- 打开 `works.py` 立刻能认出同类写法：`Path("...")` 造出路径对象 → `path.read_text()` 调方法读文本；`selected.append(work)` 调列表方法追加元素；`row["work_id"].strip()` 调字符串方法去两端空格；`args.min_plays` 读参数对象的属性。

## 6. 模块 `import` 与报错排错纪律

- `import json` / `from pathlib import Path`：把官方现成工具箱搬进当前脚本，不必重复造轮子。
- 排错先看报错**最后一行**（错误类型与原因，如 `TypeError`、`KeyError`），再往上看**行号**精准定位；`works.py` 会把缺字段坏输入拦截成 `[停]` 并返回退出码 `1`。
