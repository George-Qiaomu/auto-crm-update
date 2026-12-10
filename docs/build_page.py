#!/usr/bin/env python3
"""Build docs/trace.html: the scroll story with real code cut from the repo.

Every code block is copied from the source file by line range at build time,
so the page cannot drift from the code. Run after changing the scripts:
    python3 docs/build_page.py
"""
import html
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cut(path, start, end):
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()[start - 1:end]
    return textwrap.dedent("\n".join(lines))


def block(label, code):
    return f'<figure class="code"><figcaption>{html.escape(label)}</figcaption><pre>{html.escape(code)}</pre></figure>'


def find(path, needle, after=0, before=0):
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    i = next(n for n, line in enumerate(lines, 1) if needle in line)
    return cut(path, i - before, i + after)


STEPS = [
    dict(n="rec", card="三月工作坊，约两小时，全程录音。会后转写成带说话人标签的 CSV。",
         h="先有一场工作坊", p="社群每月聚一次，围绕一个主题聊两小时。成员的困难常在讨论里顺口说出。",
         code=block("输入 · examples/workshop-asr.csv（转写工具的真实输出格式）", cut("examples/workshop-asr.csv", 1, 2))),
    dict(n="asr", card="00:04:10  说话人1：我们组复盘的时候，新老师都等我先点评，自己不说遇到了什么困难。",
         h="录音变成文字", p="转写工具记下几分几秒、哪个声音、说了什么。飞书妙记、腾讯会议逐字稿或本地转写，先问手上有哪种。",
         q="之后每条记录都要能回到原话，所以每句带上时间和行号。",
         code=block("scripts/transcript.py · read_transcript()", find("scripts/transcript.py", "messages.append({", after=5))),
    dict(n="spk", card="说话人1 = 成员 A", h="确认是谁说的", p="工具只知道「说话人1」。运营者确认一次：这是成员 A。",
         q="声纹换个场地就可能认错，所以由人确认；没确认的标成 unmapped，不猜。",
         code=block("examples/workshop-speakers.json · 运营者确认的对应", cut("examples/workshop-speakers.json", 1, 5))),
    dict(n="ai", card="类型　卡点（待推进）\n议题　复盘时新人不开口\n标签　复盘、新人\n原话　「新老师都等我先点评，自己不说遇到了什么困难。」",
         h="AI 读出：这是 A 的卡点", p="AI 判断这句话是想尝试、卡住，还是能帮别人，并摘出原话。理解意思需要上下文，这一步交给 AI。",
         code=block("scripts/extract.py · 给模型的规则（节选）", find("scripts/extract.py", "quote 必须逐字", after=2))
         + block("scripts/extract.py · pin_messages()：核对时用原始输入，不用模型抄回来的", find("scripts/extract.py", "def pin_messages", after=4))),
    dict(n="check", card="✓ 出处存在　✓ 说话人对得上　✓ 只对应一位成员\n✓ 原话逐字在原文里　✓ 类型和标签在范围内",
         h="代码逐项核对", p="有唯一答案的事交给代码。任何一项不过，就停下，不写入。",
         code=block("scripts/sync.py · 原话必须逐字出现在原文", find("scripts/sync.py", "if quote not in text", after=1, before=1))
         + block("scripts/sync.py · 说话人必须只对应一位成员", find("scripts/sync.py", "member_ids = members.get", after=2))),
    dict(n="crm", card="成员 A · 复盘时新人不开口\n3 月 4 日　待推进　（工作坊 00:04:10）",
         h="记进 A 的时间线", p="每人每个议题一条线。只存摘要、状态、日期和出处，不存聊天全文。同一句按出处算唯一编号，重跑不会多记；写完立刻读回比对。",
         code=block("scripts/sync.py · apply_local()：去重写入，再读回", find("scripts/sync.py", 'insert = db.execute("INSERT', after=6))),
    dict(n="wx,read,ai,check,crm", card="4 月 8 日 A：「新人不开口的问题算是解决了。」\n\n3 月 4 日　待推进\n4 月 8 日　已解决　（指回三月那条，同一个人）",
         h="一个月后，群里接上了", p="每周三晚 10 点只读工作号所在群的新消息；关机就开机补跑。A 说解决了，新记录指回三月那条。",
         code=block("scripts/chat.py · 用消息 ID 和微信 ID，不用昵称", find("scripts/chat.py", 'messages.append({"anchor": ident["server_id_str"]', after=1))
         + block("scripts/sync.py · 新记录必须指向同一个人的旧记录", find("scripts/sync.py", 'if earlier[0] != row["member_id"]', after=1, before=2))),
    dict(n="board", card="跟进　A 在试卡片，一个月没消息：效果怎样？\n引荐　C 复盘太安静 ↔ B 有匿名卡片提纲\n话题　三人都在聊复盘，下次工作坊一起聊",
         h="变成运营者的下一句话", p="看板列出该追问谁、介绍谁认识谁、下次聊什么。只给运营者看，不自动发消息。沉默不等于解决。",
         code=block("scripts/board.py · 跟进问句与引荐配对", find("scripts/board.py", "QUESTION = {", after=5)
                    + "\n...\n" + find("scripts/board.py", 'shared = set(need["tags"])', after=1))),
    dict(n="ai,!check", bad=1, card="AI 写的原话：「新老师都不愿意说自己遇到了什么困难。」\n原文里没有这句 → 拦下，进待核对，不写入",
         h="如果 AI 改写了原话", p="意思差不多，但原文里没有这句。代码逐字比对，拦下。",
         code=block("python3 scripts/trace.py 的输出", "结论：[{'anchor': '00:04:10@L2', 'reason': 'quote_missing_from_source'}]")),
    dict(n="!spk,!check", bad=1, card="说话人3：「我也想要那份提纲。」\n没人认出是谁 → 拦下，等运营者补确认",
         h="如果没人认出说话人", p="不猜。这句话进「待核对」，由运营者决定补确认还是放弃。",
         code=block("python3 scripts/trace.py 的输出", "结论：[{'anchor': '00:06:00@L5', 'reason': 'member_missing_or_ambiguous'}]")),
]

template = (ROOT / "docs/page_template.html").read_text(encoding="utf-8")
steps_html = "\n".join(
    f'<section class="step{" bad" if s.get("bad") else ""}" data-n="{s["n"]}" data-card="{html.escape(s["card"])}"'
    f'{" data-bad=\"1\"" if s.get("bad") else ""}><div><h2 class="serif">{s["h"]}</h2><p>{s["p"]}</p>'
    f'{"<span class=q>" + s["q"] + "</span>" if s.get("q") else ""}{s["code"]}</div></section>'
    for s in STEPS)
(ROOT / "docs/trace.html").write_text(template.replace("<!--STEPS-->", steps_html), encoding="utf-8")
print("built docs/trace.html")
