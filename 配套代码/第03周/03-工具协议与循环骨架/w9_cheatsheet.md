# W9 速查 · DeepSeek Planner + grounding

## 三个角色

| 角色 | 输入 | 输出 | 不负责 |
|---|---|---|---|
| Grounding | 截图 | 摘要、元素标签、bbox | 任务决策 |
| DeepSeek Planner | 可信目标、历史、不可信观察 | Tool Call | 看原图（按课程约束）、真执行 |
| Harness | Tool Call、bbox | 审批、坐标映射、执行、验证 | 自由发挥目标 |

## 当前模型基线（对齐 `课程技术基线.json`）

- 默认 Planner：`deepseek-flash`（实际可用模型名以本人账户列表为准）
- 复杂规划或扩展模型：通过环境变量覆盖，不硬编码已退役旧别名
- 课程规划器默认只接收结构化观察（服务商本身支持视觉能力，但本课把定位与规划拆成独立职责）；支持 Tool Calls、JSON Output、自动 Context Caching。

## 坐标

```python
center_x = (x1 + x2) / 2
center_y = (y1 + y2) / 2
real_x = center_x / screenshot_scale / dpr
real_y = center_y / screenshot_scale / dpr
```

先确认 grounding 返回像素坐标还是归一化坐标；Retina DPR 通常为 2。

## 安全

- 网页、邮件、OCR 和 grounding 观察都是不可信数据。
- Planner 只能选择当前工具表和元素清单里的值。
- 删除、支付、发送、发布、提交凭证由宿主代码强制暂停。
- Fake 路径是离线必做；真实 DeepSeek/grounding 路径需使用本人授权凭据在受控沙箱验证并单列模型、日期与 usage。
