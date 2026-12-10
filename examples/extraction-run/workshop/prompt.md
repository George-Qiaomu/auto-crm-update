你在执行仓库里的 member-insights-crm Skill。先读 SKILL.md 和 references/batch.md，按其中规则工作。

任务：从下面这批发言中提取成员线索，输出一个批次 JSON（格式见 references/batch.md）。
- source 固定为：{"scope": "demo-club", "kind": "workshop", "id": "workshop-demo"}
- messages 原样放进批次，不要改写。
- 每条发言一个 candidate。是本人的想尝试、卡点或愿意提供的帮助才写 signals；寒暄、附和用 "omit"；说话人没确认（author 以 unmapped: 开头）或归属不清用 "review" 并写 reason。
- quote 必须逐字摘自该条发言。
- 如果是在更新下面「已有记录」里同一位成员的旧议题，写 follows（source、anchor、topic 照抄旧记录），状态改成 resolved / withdrawn / trying 时尤其要写。
- tags 只能从这个固定列表里选 1–3 个：["复盘", "新人", "提问", "主持", "反馈"]。引荐和话题靠共同标签配对，列表外的标签会被脚本拦下。

成员对应（来源作者 ID → CRM 成员 ID）：
{"wxid_demo_a": ["demo-A"], "wxid_demo_b": ["demo-B"], "wxid_demo_c": ["demo-C"]}

已有记录：
[]

messages：
[
 {
  "anchor": "00:04:10@L2",
  "author": "wxid_demo_a",
  "date": "2026-03-04",
  "text": "我们组复盘的时候，新老师都等我先点评，自己不说遇到了什么困难。我想少给意见、多提问，但不知道开场该怎么问。"
 },
 {
  "anchor": "00:04:48@L3",
  "author": "wxid_demo_b",
  "date": "2026-03-04",
  "text": "我们组用过匿名卡片：每人先写一张卡，写完再轮流读。我可以把主持提纲发给大家。"
 },
 {
  "anchor": "00:05:23@L4",
  "author": "wxid_demo_a",
  "date": "2026-03-04",
  "text": "先写卡片再说，这个我下次教研就试。"
 },
 {
  "anchor": "00:06:00@L5",
  "author": "unmapped:SPEAKER_02",
  "date": "2026-03-04",
  "text": "我也想要那份提纲。"
 }
]

只输出这个 JSON 对象本身，不要解释，不要代码块。
