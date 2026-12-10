"""第 01 周 · 02 节随堂演练：20 分钟熟悉 Python 6 块核心积木。

只用 Python 标准库，不联网、不写文件，运行即打印每块积木的直观结果：
1. 变量与 5 种常见类型（int / float / str / bool / None）
2. 列表（list）与字典（dict）
3. 缩进、条件判断（if / elif / else）与循环（for / while / continue / break）
4. 函数（def）与 return
5. 类（class）与对象：属性（不加括号）vs 方法（加括号）
6. 模块导入（from pathlib import Path）与真实标准库对象
"""
from __future__ import annotations

from pathlib import Path


# ── 积木 4：函数（把一段常用动作打包成带输入口和出料口的固定工序） ──────────
def filter_works(items: list[dict], min_plays: int = 1000) -> list[dict]:
    """按播放量门槛筛选作品；return 把结果真正递给下一段代码。"""
    picked: list[dict] = []
    for item in items:
        if item.get("plays", 0) < min_plays:
            continue  # 不达标，跳过这一条，继续看下一条
        picked.append(item)
    return picked


# ── 积木 5：类（设计图纸）与对象（按图纸造出来的具体卡片） ──────────────────
class TaskCard:
    """一条选题任务卡图纸：自带数据（属性）和动作（方法）。"""

    def __init__(self, work_id: str, title: str, plays: int) -> None:
        self.work_id = work_id
        self.title = title
        self.plays = plays

    def is_ready(self, min_plays: int = 1000) -> bool:
        """方法：检查这张卡是否达到入池播放量门槛。"""
        return self.plays >= min_plays


def main() -> int:
    print("=== 1. 变量与 5 种常见类型 ===")
    plays = 1520            # int：整数，能算加减比较
    rate = 0.085            # float：小数
    title = "配料表前三位"   # str：文本，一定带引号
    is_verified = True      # bool：真假开关，只有 True / False
    reviewer = None         # None：空值，表示“现在还没填”，不是数字 0
    print(f"标题={title!r}, 播放={plays}, 转化={rate}, 已核对={is_verified}, 审稿人={reviewer}")

    print("\n=== 2. 列表（按序号排队）与字典（按字段名贴标签） ===")
    tags = ["配料表", "国标GB", "零添加"]
    work = {"work_id": "W001", "title": "配料表前三位", "plays": 1520}
    print("第一个标签 tags[0] =", tags[0])
    print("按标签读标题 work['title'] =", work["title"])
    print("安全读缺失字段 work.get('author', '未填写') =", work.get("author", "未填写"))
    print("检查字段存在 'work_id' in work =", "work_id" in work)

    sample_works = [
        {"work_id": "W001", "title": "配料表前三位", "plays": 1520},
        {"work_id": "W002", "title": "随手拍草稿", "plays": 420},
        {"work_id": "W003", "title": "国标 GB2760 怎么查", "plays": 2860},
    ]
    print("\n=== 3. 缩进、条件判断与两种循环（for / while） ===")
    for item in sample_works:
        if item["plays"] >= 2000:
            level = "重点备选"
        elif item["plays"] >= 1000:
            level = "达标备选"
        else:
            level = "先跳过"
        print(f"  {item['work_id']} ({item['plays']}) -> {level}")

    # while 循环：按条件重复，一定要配 max_steps 上限和 break（第 4 周 Agent 同样靠它防死循环）
    step = 0
    max_steps = 3
    while step < max_steps:
        step += 1
        print(f"  while 检查第 {step}/{max_steps} 步")
        if step == 2:
            print("  已确认目标状态，提前 break 停下")
            break

    print("\n=== 4. 函数调用与 return 返回值 ===")
    selected = filter_works(sample_works, min_plays=1000)
    print(f"达标作品数 = {len(selected)}，ID = {[w['work_id'] for w in selected]}")

    print("\n=== 5. 类与对象：.属性（不加括号） vs .方法()（加括号） ===")
    card = TaskCard(work_id="W001", title="配料表前三位", plays=1520)
    print("读属性 card.work_id =", card.work_id)
    print("读属性 card.title =", card.title)
    print("调方法 card.is_ready(1000) =", card.is_ready(1000))
    print("调方法 card.is_ready(2000) =", card.is_ready(2000))

    print("\n=== 6. 模块导入：真实标准库 Path 对象 ===")
    sample_path = Path("task.md")
    print("属性 sample_path.name =", sample_path.name)
    print("方法 sample_path.exists() =", sample_path.exists())
    print("\n[ok] 6 块核心积木演练完成，现在可以打开 lessons/W01/check_env.py 对照阅读。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
