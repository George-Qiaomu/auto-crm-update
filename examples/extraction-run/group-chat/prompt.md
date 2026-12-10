你在执行仓库里的 member-insights-crm Skill。先读 SKILL.md 和 references/batch.md，按其中规则工作。

任务：从下面这批发言中提取成员线索，输出一个批次 JSON（格式见 references/batch.md）。
- source 固定为：{"scope": "demo-club", "kind": "group_chat", "id": "demo-group@chatroom"}
- messages 原样放进批次，不要改写。
- 每条发言一个 candidate。是本人的想尝试、卡点或愿意提供的帮助才写 signals；寒暄、附和用 "omit"；说话人没确认（author 以 unmapped: 开头）或归属不清用 "review" 并写 reason。
- quote 必须逐字摘自该条发言。
- 如果是在更新下面「已有记录」里同一位成员的旧议题，写 follows（source、anchor、topic 照抄旧记录），状态改成 resolved / withdrawn / trying 时尤其要写。
- tags 只能从这个固定列表里选 1–3 个：["复盘", "新人", "提问", "主持", "反馈"]。引荐和话题靠共同标签配对，列表外的标签会被脚本拦下。

成员对应（来源作者 ID → CRM 成员 ID）：
{"wxid_demo_a": ["demo-A"], "wxid_demo_b": ["demo-B"], "wxid_demo_c": ["demo-C"]}

已有记录：
[
 {
  "member_id": "demo-A",
  "date": "2026-03-04",
  "source": "workshop-demo",
  "anchor": "00:04:10@L2",
  "kind": "interest",
  "status": "active",
  "topic": "复盘时少点评、多提问",
  "summary": "希望在小组复盘时少给意见、多提问，让新老师自己说出遇到的困难。",
  "tags": [
   "复盘",
   "提问",
   "新人"
  ]
 },
 {
  "member_id": "demo-A",
  "date": "2026-03-04",
  "source": "workshop-demo",
  "anchor": "00:04:10@L2",
  "kind": "problem",
  "status": "active",
  "topic": "复盘开场提问",
  "summary": "小组复盘时新老师等其先点评，自己不知道开场该怎么问。",
  "tags": [
   "主持",
   "复盘",
   "提问"
  ]
 },
 {
  "member_id": "demo-B",
  "date": "2026-03-04",
  "source": "workshop-demo",
  "anchor": "00:04:48@L3",
  "kind": "offer",
  "status": "active",
  "topic": "分享匿名卡片活动的主持提纲",
  "summary": "愿意向大家分享主持提纲，供参考先写匿名卡片、再轮流读的做法。",
  "tags": [
   "主持"
  ]
 },
 {
  "member_id": "demo-A",
  "date": "2026-03-04",
  "source": "workshop-demo",
  "anchor": "00:05:23@L4",
  "kind": "interest",
  "status": "active",
  "topic": "教研讨论先写卡片再发言",
  "summary": "打算在下次教研时试用先写卡片再发言的流程。",
  "tags": [
   "主持"
  ]
 }
]

messages：
[
 {
  "anchor": "7300000000000000601",
  "author": "wxid_demo_c",
  "date": "2026-04-06",
  "text": "我带的项目组每周复盘也很安静，大家只报进度不提问题。有没有好用的复盘提纲？"
 },
 {
  "anchor": "7300000000000000701",
  "author": "wxid_demo_a",
  "date": "2026-04-08",
  "text": "新人不开口的问题算是解决了。上周教研用了匿名卡片，新老师第一次主动说了卡在哪里。现在每次复盘都先写卡片。"
 },
 {
  "anchor": "7300000000000000801",
  "author": "wxid_demo_b",
  "date": "2026-04-08",
  "text": "太好了，恭喜！"
 }
]

只输出这个 JSON 对象本身，不要解释，不要代码块。
