# 一次真实的提取运行

演示里的 `workshop.json`、`group-chat.json` 是人工整理的参照答案。这个文件夹保存的是用 Codex（gpt-6.2-sol）真正跑一遍 Skill 的结果：`prompt.md` 是发给模型的全部内容，`codex-answer.txt` 是模型原样回答，`batch.json` 是解析后的批次，`board.md` 是写入后的看板。数据全部虚构。保存的是第二次运行（已用固定标签表）；第一次运行的结果只在下面留了总结。

```sh
python3 scripts/extract.py examples/extraction-run/workshop/messages.json examples/roster.json --kind workshop --source-id workshop-demo --out batch.json
python3 scripts/sync.py batch.json examples/roster.json --sqlite crm.sqlite
```

## 检查到了什么

| 检查 | 结果 |
| --- | --- |
| 原话是否逐字出自原文 | 全部通过 |
| 未确认的说话人（SPEAKER_02） | 模型标为待核对，脚本也拦下，没有写入 |
| 四月的群消息能否接上三月的议题 | 模型自己写了 `follows`：一条改为已解决，一条改为正在尝试；脚本核对指向的是同一位成员 |
| 寒暄「太好了，恭喜！」 | 跳过 |
| 引荐能否配上 | 第一次运行**没有配上**：模型给 B 的提纲打了「匿名卡片」「先写后说」，给 C 打了「复盘」，没有共同标签。脚本每条都放行，问题是在看板上发现的 |

第一次的问题说明，标签自由填写时，配对靠运气。改法是在 `roster.json` 里放一张固定的标签表，提示词要求只用表里的标签，`sync.py` 拦下表外的标签。第二次运行后，看板给出了 C 与 B 的引荐和一个共同话题。

模型每次的措辞不同（议题名、摘要会变），这是预期的。脚本检查的是能确定的部分：原话、身份、链接和标签；语义是否合适，由运营者看待核对项和看板来判断。
