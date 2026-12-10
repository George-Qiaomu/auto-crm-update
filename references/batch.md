# CRM 批次与本地验证

每个批次处理一个来源。`scope` 用已确认的项目或群 ID，`id` 用稳定的原文件或原服务 ID，`anchor` 用消息 ID、提交 ID 或 `时间戳@原行号` 等源内唯一定位。聊天日期按来源时区记录，工作坊日期缺失时标待核对。相同来源重跑沿用这些值。

CRM 成员映射 `roster.json` 由已确认的成员关联生成。键为同一 `scope` 内的来源作者 ID，值为已验证的 CRM 成员记录 ID 数组。工作坊用核实过的说话人编号，群聊用平台作者 ID。保留核对依据。CSV 资料缺稳定标识时可用已核实的原始行，源内重复姓名须明确消歧。缺映射或一个作者对应多条记录的线索进入待核对。

```json
{
  "scope": "cohort-demo",
  "members": {"speaker-1": ["rec_demo_1"], "speaker-2": ["rec_demo_2", "rec_demo_3"]}
}
```

`batch.json` 只取必要证据短句和对应定位，同一条发言的多项线索放在同一 `signals` 下。`messages` 保留已定位的证据窗口及作者，不必复制整场材料。`quote` 须出现在同一行的发言中。`topic` 写稳定的具体主题，能跨来源找到新旧记录，`summary` 写证据支持的情况。

```json
{
  "source": {"kind": "workshop", "scope": "cohort-demo", "id": "notes-demo-01"},
  "messages": [
    {"anchor": "00:31:02@L145", "author": "speaker-1", "date": "2026-12-08", "text": "我想试试让每个人先写下意见，再开口讨论。"}
  ],
  "candidates": [
    {"anchor": "00:31:02@L145", "author": "speaker-1", "disposition": "ready", "signals": [
      {"kind": "interest", "status": "active", "topic": "先写后说的讨论流程", "summary": "想尝试让成员先写下意见，再开口讨论", "quote": "我想试试让每个人先写下意见，再开口讨论。"}
    ]}
  ]
}
```

- 来源类型为 `workshop`、`group_chat`、`survey`。每个 `anchor` 唯一，同一定位只有一个候选。`author` 必须与发言记录相同。
- 线索类型为 `interest`、`problem`、`offer`。状态为 `active`、`trying`、`resolved`、`withdrawn`。`active` 表示发言当时成立；给出引荐前要检查目前是否仍适用。`trying` 表示本人说已经在做或在用。`resolved` 或 `withdrawn` 需要本人明确表达，并必须带 `follows`。整理最新状态时按证据日期和来源顺序判断，冲突未解决时不自动给出当前状态。
- `tags` 为可选的标签数组，用于引荐和话题。`roster.json` 有 `tags` 固定表时，表外的标签进入待核对（`unknown_tag:<标签>`）。
- `follows` 指向这条线索更新的旧线索：`{"source": "<旧来源 id>", "anchor": "<旧定位>", "topic": "<旧主题>"}`，须在同一 `scope`。写入时脚本检查旧线索存在、属于同一成员，并让新线索继承它的议题线 `thread`；不满足时该行进入 `review`，不写入。
- `disposition` 为 `ready`、`review` 或 `omit`。`review` 可加精简 `reason`，`omit` 留定位即可，二者可省略 `signals`。脚本核对来源、作者、身份和引文是否匹配。语义、谁在表达需求、资料受众与当前状态由执行 Skill 的助手核对。
- 稳定键取来源和定位。后续消息提供新证据时追加新行。重跑同一发言只保留一行。已有行的成员归属或摘要发生变化时报告冲突，供人工核实。入库字段仅包含摘要、成员记录 ID、状态、日期和定位。

```sh
python3 scripts/sync.py batch.json roster.json
python3 scripts/sync.py batch.json roster.json --sqlite pilot-crm.sqlite
```

默认只输出 JSON 写入预览与待核对项。指定 `--sqlite` 时在本地数据库事务中追加 `crm_insights`，读回验证后返回 `created`、`unchanged`、`conflict` 或 `review`。`ready` 是本轮可进入写入的行数，真正应用的结果取 `applied`。姓名、聊天全文和 `quote` 不进入数据库。需要保留原文时使用受限的本地工作目录，并复用源系统作为完整记录。
