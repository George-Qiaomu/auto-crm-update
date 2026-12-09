# 工作坊成员 CRM · Workshop Member CRM

一套从工作坊逐字稿和群聊里整理成员信息的 Codex Skill，附可运行的 Python / SQLite 演示。运营者可以回到原发言核对一个人的需求，查看它后来怎样变化，也可以从同一场讨论整理一份微信群金句稿。

**一个例子。** 三月，成员 A 想让新人接手主持，卡在轮值排班。成员 B 分享了先主持十分钟的做法。四月，A 在群里确认排班问题已经解决。CRM 留下提出和解决的两条记录；三月的群回顾则保留了两个人当时怎样回应彼此。

| 成员 A 的议题 | 最近一次表达 | 当时状态 | 证据 |
| --- | --- | --- | --- |
| 希望了解怎样给新人安排轮值 | 3 月 4 日 | 待解决 | 工作坊 00:04:10 |
| 双人搭档，每人先主持十分钟 | 4 月 8 日 | 已解决 | 群消息 msg-07 |

[工作坊输入与提取样例](examples/workshop.json) · [次月群聊](examples/group-chat.json) · [微信群金句成稿](examples/recap.txt)

## 系统怎样工作

```mermaid
flowchart LR
    A[已有逐字稿或群聊] --> B[Skill 核对说话人和原话]
    B --> C[成员兴趣、问题、可提供的帮助]
    B --> D[适合群回顾的原话及回应]
    C --> E[校验身份、证据与重复记录]
    E --> F[CRM 更新与回读]
    E --> G[待核对项]
    D --> H[微信群纯文本草稿]
```

**成员记录**保留发言日期、具体场景、本人期待的支持及状态变化。成员和证据都明确的记录可以写入。归属不明的发言留待核对。**群回顾**选有人回应或延伸过的原话，运营者可以复制群稿，也能单独检查时间戳和回应。两项产物都可以在活动结束后，仅凭已有材料完成。

## 运行示例

需要 Python 3.9 或更高版本，仅使用标准库。从仓库根目录执行：

```sh
python3 scripts/demo.py
python3 -m unittest discover -s tests -v
```

演示在临时 SQLite 中写入两批虚构数据，读回成员的议题变化，再展示配套群稿。预期结果为工作坊写入 3 条、1 条待核对，次月群聊追加 1 条，两批重跑均新增 0 条。

要检查单批记录，或在本机保留数据库：

```sh
python3 scripts/sync.py examples/workshop.json examples/roster.json
python3 scripts/sync.py examples/workshop.json examples/roster.json --sqlite demo.sqlite
```

## 用自己的材料运行 Skill

把仓库放入 Codex 的个人技能目录：

```sh
git clone https://github.com/George-Qiaomu/workshop-member-crm.git ~/.codex/skills/member-insights-crm
```

在新聊天中提供可处理的逐字稿、发言时间与成员映射，然后输入：

> 用 $member-insights-crm 整理本场工作坊。给我每位成员新提到的兴趣、问题和可提供的帮助，对照上期记录标明变化，再给一份可发活动群的金句稿。先预览 CRM 更新。

Codex 负责理解原文和拟写群稿。Python 负责校验结构化结果、查重、写入与读回。演示自带事先整理好的提取结果和群稿，可离线复现。飞书对接提供字段映射与操作流程，实际同步需要配置目标表、成员关联和可用权限。仓库中的自动化测试覆盖本地路径。

## CRM 的组织方式

| 层次 | 运营者可以回答的问题 |
| --- | --- |
| 成员档案 | 这是哪位成员？哪些昵称已经核实？ |
| 营期 | 这批活动属于哪个周期，讨论什么主题？ |
| 营期参与记录 | 这个人当期想尝试什么，希望获得或提供什么？ |
| 互动记录 | 具体哪次发言表达了这个需求，后来有什么变化？ |

[CRM 字段与关系](references/crm-model.md) · [提取与金句 Skill](SKILL.md) · [批次数据格式](references/batch.md) · [飞书回写说明](references/feishu.md) · [群稿选句依据](examples/quote-evidence.md)
