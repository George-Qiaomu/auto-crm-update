# 从对话自动更新 CRM · Auto CRM Update

一套 Codex Skill，附可运行的 Python / SQLite 演示：从工作坊、社群群聊、用户访谈、课程答疑这类对话里，自动整理每个人的信息并更新 CRM。每位成员想尝试什么、卡在哪里、能帮别人什么，都按议题记成一条时间线，每条记录带日期，能回到原话。CRM 再据此列出下一步：该追问谁、可以介绍谁认识谁、下次聊什么。同一场讨论还能整理成一份群聊金句稿。下面用一个工作坊社群做演示。设计参考了一个 9 人社群实际用过的 CRM；公开版本里的成员和对话都是虚构的。

**一个例子。** 三月的团队教练工作坊上，教研组长 A 说，复盘时，新老师都等着组长先点评，自己的困难一句不提。成员 B 分享了匿名卡片的做法：每人先写一张卡，再轮流读，还愿意把主持提纲发给大家。A 说下次教研就试。四月，A 在群里说新人不开口的问题解决了，现在每次复盘都先写卡片。同月，成员 C 在群里说自己项目组的复盘也很安静，问有没有好用的提纲。

| 成员 A 的议题线 | 3 月 4 日 · 工作坊 | 4 月 8 日 · 群消息 |
| --- | --- | --- |
| 复盘时新人不开口 | 卡点：新老师等组长先点评，不说自己的困难 | **已解决** |
| 先写卡片再说 | 想尝试：下次教研先让大家写卡片 | **正在尝试**：每次复盘都先写卡片 |

五月的下一步看板（[完整看板](examples/board.md)）列出三件事：

- **跟进追问**：A 的「先写卡片再说」一个月没有新消息。可以问：现在效果怎么样？有新的卡点吗？
- **引荐建议**：C 的项目组复盘太安静，B 在三月的工作坊说过愿意分享匿名卡片的主持提纲。介绍前先问问两人现在是否还需要、还愿意。
- **话题**：A 在试卡片，B 有现成提纲，C 正卡着，适合下次工作坊一起聊「复盘」。

看板只给运营者参考，不会自动发出任何消息。

## 系统怎样工作

```mermaid
flowchart TD
    subgraph WS[工作坊]
        W1[录音] --> W2[本地语音转写：时间戳 + 说话人标签]
        W2 --> W3[声纹给出候选，运营者确认对应成员]
    end
    subgraph WX[微信群]
        C1[本机只读微信读取工具] --> C2[按游标只取指定群上次之后的新消息]
    end
    W3 --> X[Skill 提取：想尝试、卡点、能提供，并链接到旧议题]
    C2 --> X
    X --> V{脚本校验：原话、身份、议题链接、重复}
    V -->|通过| CRM[(成员议题时间线)]
    V -->|不确定| R[待核对]
    X --> Q[微信群金句稿]
    CRM --> B[下一步看板：跟进追问、引荐建议、话题]
    B -.运营者参考后在群里或工作坊开口.-> C1
```

| 环节 | 做什么 | 仓库里对应 |
| --- | --- | --- |
| 转写 | 先问使用者手上有什么：飞书会议妙记、腾讯会议逐字稿、只有录音，或已有文字稿，按对方的平台和权限选一种取法。只有录音时，用本地语音转写得到带时间戳和说话人标签（SPEAKER_00…）的 CSV | [SKILL.md](SKILL.md) 第 1 步 · 录音样例 [workshop-asr.csv](examples/workshop-asr.csv) |
| 确认说话人 | 声纹匹配可以先给出名字，但换场地、换麦克风时同一人也可能认不出，所以运营者确认一次对应关系。没确认的说话人不猜，原样进入待核对 | [transcript.py](scripts/transcript.py) · [workshop-speakers.json](examples/workshop-speakers.json) |
| 群消息增量读取 | 本机只读微信读取工具按游标读出指定群的新消息，每条带消息 ID 和发送者微信 ID。脚本跳过运营者自己的消息和表情、图片等。游标要等 CRM 写入并读回成功才前移，中途失败也不会漏消息 | [chat.py](scripts/chat.py) · [wechat-tail.jsonl](examples/wechat-tail.jsonl) |
| 提取 | Codex 读原文，找出本人想尝试、卡住和愿意提供的事。更新旧议题时写明接的是哪一条 | [SKILL.md](SKILL.md) · [批次格式](references/batch.md) |
| 校验与写入 | 脚本核对三件事：原话确实出自原文，说话人只对应一位成员，链接的旧议题属于同一人；然后查重、写入并读回 | [sync.py](scripts/sync.py) |
| 下一步看板 | 按日期算出每条议题的最新状态，列出跟进、引荐和话题 | [board.py](scripts/board.py) · [board.md](examples/board.md) |
| 群金句稿 | 选有人回应或延伸过的原话，整理成可复制的纯文本 | [recap.txt](examples/recap.txt) · [选句依据](examples/quote-evidence.md) |

**分工。** Codex 判断语义：一句话是不是本人的需求，属于哪个议题，接上了哪条旧记录。Python 只做能确定的核对：原话、身份、链接、去重。核对不通过的条目进入待核对，由运营者决定。

**状态。** 每条议题线有四种状态：待推进、正在尝试、已解决、已撤回。改成「已解决」或「已撤回」必须有本人明确的表达，并链接到原议题。成员没说话不代表问题解决，所以长时间没有新消息的议题会进入跟进追问，而不是自动关闭。

## 运行示例

需要 Python 3.9 或更高版本，仅使用标准库。从仓库根目录执行：

```sh
python3 scripts/demo.py
python3 -m unittest discover -s tests -v
```

演示在临时 SQLite 中跑完一个虚构的月份：把转写 CSV 转成发言，从微信游标之后读出 5 条事件（保留 3 条，跳过表情和运营者自己的消息），写入两批线索，打印成员 A 的两条议题线和五月的下一步看板，最后展示群稿。预期结果为工作坊写入 3 条、1 条待核对，群聊写入 2 条、跳过 1 条，两批重跑均新增 0 条。

只看一条信息从转写到写入 CRM 的完整路径：

```sh
python3 scripts/trace.py
```

一次真实的模型提取（提示词、模型原始回答、检查结果和看板）保存在 [examples/extraction-run](examples/extraction-run/README.md)。

分步运行：

```sh
python3 scripts/transcript.py examples/workshop-asr.csv examples/workshop-speakers.json
python3 scripts/chat.py read examples/wechat-tail.jsonl --cursor examples/wechat-cursor.json
python3 scripts/sync.py examples/workshop.json examples/roster.json --sqlite demo.sqlite
python3 scripts/sync.py examples/group-chat.json examples/roster.json --sqlite demo.sqlite
python3 scripts/board.py demo.sqlite --as-of 2026-05-10 --names examples/members.json
```

## 用自己的材料运行 Skill

把仓库放入 Codex 的个人技能目录：

```sh
git clone https://github.com/George-Qiaomu/auto-crm-update.git ~/.codex/skills/auto-crm-update
```

在新聊天中说明工作坊文字从哪里来（飞书妙记、腾讯会议、录音或文字稿），或指定群聊范围，然后输入：

> 用 $auto-crm-update 整理本场工作坊。给我每位成员新提到的想尝试、卡点和可提供的帮助，接上他们之前的议题，更新下一步看板，再给一份可发活动群的金句稿。先预览 CRM 更新。

**每周自动运行。** `scripts/weekly.py` 每周三晚 10 点读取指定群的新消息，调用 Codex 提取，经脚本检查后写入并读回，再生成一份看板报告。电脑睡眠时醒来补跑，关机时下次登录补跑，失败时每小时重试；游标只在写入成功后前移，不会漏消息。用 `scripts/install_schedule.py install <配置文件>` 安装到 macOS。

演示自带事先整理好的提取结果和群稿，可离线复现。示例的转写和微信事件按真实工具的输出格式编写，内容是虚构的，仓库不包含语音转写和微信读取工具本身。飞书对接提供字段映射与操作流程，实际同步需要配置目标表、成员关联和可用权限。自动化测试覆盖本地路径。

## CRM 的组织方式

| 层次 | 运营者可以回答的问题 |
| --- | --- |
| 成员档案 | 这是哪位成员？哪些昵称已经核实？ |
| 活动周期 | 这批对话属于哪一期活动或项目，讨论什么主题？ |
| 参与记录 | 这个人在这一期想尝试什么，希望获得或提供什么？ |
| 互动记录 | 具体哪次发言表达了这个需求，接的是哪条旧议题？ |
| 下一步看板 | 谁该追问一下？谁和谁值得介绍？下次聊什么？ |

[CRM 字段与关系](references/crm-model.md) · [提取与金句 Skill](SKILL.md) · [批次数据格式](references/batch.md) · [飞书回写说明](references/feishu.md)
