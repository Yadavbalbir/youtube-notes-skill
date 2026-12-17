#!/usr/bin/env python3
"""Turn notes.md + flashcards.md into handwritten-notebook notes: notes.html and notes.pdf.

Usage: python3 make_pdf.py youtube-notes/<video-title>

Diagrams (```diagram blocks) are drawn by diagrams.py. The PDF is printed by Chrome, Edge,
Chromium or Brave in headless mode. If none is found, notes.html is still written: open it
and use Print > Save as PDF. Python 3.8+, standard library only.
"""
import base64
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diagrams  # noqa: E402

REPO = "https://github.com/Yadavbalbir/youtube-notes-skill"
FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
TS_LABEL = re.compile(r"^(?:\d{1,2}:)?\d{1,2}:\d{2}$")
NOTE_KINDS = {
    "tip": "yellow", "remember": "yellow", "note": "yellow", "key idea": "yellow", "important": "yellow",
    "exam tip": "green", "exam": "green", "interview": "green",
    "mistake": "pink", "common mistake": "pink", "careful": "pink", "warning": "pink", "trap": "pink",
    "example": "blue", "analogy": "blue", "real life": "blue", "intuition": "blue",
}


# ---------------- inline Markdown ----------------

def inline(text):
    out = []
    for i, part in enumerate(re.split(r"(`[^`]*`)", text)):
        if i % 2:
            out.append("<code>%s</code>" % html.escape(part[1:-1]))
            continue
        pos, chunk = 0, []
        for m in LINK.finditer(part):
            chunk.append(_plain(part[pos:m.start()]))
            label, url = m.group(1), m.group(2)
            if TS_LABEL.match(label):
                chunk.append('<a class="ts" href="%s">%s</a>' % (html.escape(url, quote=True), html.escape(label)))
            else:
                chunk.append('<a href="%s">%s</a>' % (html.escape(url, quote=True), _plain(label)))
            pos = m.end()
        chunk.append(_plain(part[pos:]))
        out.append("".join(chunk))
    return "".join(out)


def _plain(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r'<mark>\1</mark>', s)
    s = re.sub(r"==(.+?)==", r'<mark>\1</mark>', s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


# ---------------- block Markdown (with diagrams and sticky notes) ----------------

class Seeds:
    n = 0

    @classmethod
    def next(cls):
        cls.n += 1
        return cls.n


def diagram_html(src):
    try:
        svg = diagrams.render(src, seed=Seeds.next())
        return '<figure class="fig">%s</figure>' % svg
    except diagrams.DiagramError as e:
        return '<div class="dg-error">Diagram error: %s</div>' % html.escape(str(e))


def sticky_html(lines):
    text = " ".join(l.strip() for l in lines).strip()
    m = re.match(r"^\*\*([^*]+?)[:!]?\*\*[:!]?\s*(.*)$", text) or re.match(r"^([A-Za-z ]{2,20})[:!]\s+(.*)$", text)
    kind, body = ("Note", text)
    if m and m.group(1).strip().lower() in NOTE_KINDS:
        kind, body = m.group(1).strip(), m.group(2)
    color = NOTE_KINDS.get(kind.lower(), "yellow")
    return '<aside class="sticky %s"><b>%s!</b> %s</aside>' % (color, html.escape(kind.title()), inline(body))


def markdown(md):
    lines = md.replace("\r\n", "\n").split("\n")
    out, para, lst, quote = [], [], None, []

    def flush():
        nonlocal para, lst, quote
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            para = []
        if lst:
            out.append("</%s>" % lst)
            lst = None
        if quote:
            out.append(sticky_html(quote))
            quote = []

    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush()
            lang = s[3:].strip().lower()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            if lang in ("diagram", "dg"):
                block = diagram_html("\n".join(code))
            else:
                block = '<pre class="code"><code>%s</code></pre>' % html.escape("\n".join(code))
            if out and out[-1].startswith("<p>") and out[-1].rstrip().endswith(":</p>"):
                block = '<div class="keep">%s%s</div>' % (out.pop(), block)   # keep "here is the code:" with the code
            out.append(block)
        elif not s:
            flush()
        elif s.startswith(">"):
            if para or lst:
                q = quote
                quote = []
                flush()
                quote = q
            quote.append(s.lstrip(">").strip())
        elif re.match(r"^#{1,4} ", s):
            flush()
            level = len(s.split(" ")[0])
            out.append("<h%d>%s</h%d>" % (min(level + 1, 5), inline(s[level + 1:]), min(level + 1, 5)))
        elif re.match(r"^([-*]|\d+\.) ", s):
            if quote:
                out.append(sticky_html(quote))
                quote = []
            kind = "ol" if s[0].isdigit() else "ul"
            if para:
                out.append("<p>%s</p>" % inline(" ".join(para)))
                para = []
            if lst != kind:
                if lst:
                    out.append("</%s>" % lst)
                out.append("<%s>" % kind)
                lst = kind
            out.append("<li>%s</li>" % inline(re.sub(r"^([-*]|\d+\.) ", "", s)))
        elif lst and line.startswith("  "):
            out[-1] = out[-1][:-5] + " " + inline(s) + "</li>"
        else:
            if lst:
                out.append("</%s>" % lst)
                lst = None
            para.append(s)
        i += 1
    flush()
    return "\n".join(out)


def read_cards(path):
    cards, cur, field = [], None, None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            s = raw.strip()
            m = re.match(r"^(?:\d+\.\s*)?(Q|A):\s*(.*)$", s)
            if m and m.group(1) == "Q":
                cur = {"q": m.group(2), "a": ""}
                cards.append(cur)
                field = "q"
            elif m and cur is not None:
                cur["a"] = m.group(2)
                field = "a"
            elif s and cur is not None and field and not s.startswith("#"):
                cur[field] += " " + s
            elif not s:
                field = None
    return [c for c in cards if c["q"] and c["a"]]


# ---------------- notebook page ----------------

def font_face():
    faces = []
    for name, file, weight in (("Kalam", "Kalam-Regular.ttf", 400), ("Caveat", "Caveat-Bold.ttf", 700)):
        path = os.path.join(FONTS, file)
        if os.path.exists(path):
            with open(path, "rb") as f:
                data = base64.b64encode(f.read()).decode()
            faces.append('@font-face{font-family:"%s";font-weight:%d;font-display:block;'
                         'src:url(data:font/ttf;base64,%s) format("truetype")}' % (name, weight, data))
    return "\n".join(faces)


BULLET = ("data:image/svg+xml;utf8," +
          "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 22 14'><path d='M1 7.5 Q9 6 17 7' fill='none' "
          "stroke='%23e0552a' stroke-width='2.2' stroke-linecap='round'/><path d='M12 2.5 L18 7 L12 11.5' fill='none' "
          "stroke='%23e0552a' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'/></svg>")
TICK = ("data:image/svg+xml;utf8," +
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M3 3.5 L21 2.5 L20.5 21 L3.5 21.5 Z' "
        "fill='%23fffdf6' stroke='%231d1b19' stroke-width='1.8' stroke-linejoin='round'/><path d='M6 12.5 L10.5 17 L22 3' "
        "fill='none' stroke='%2316a34a' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'/></svg>")
SQUIGGLE = ("data:image/svg+xml;utf8," +
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 300 14' preserveAspectRatio='none'><path d='M2 9 "
            "C 40 2, 70 13, 110 7 S 180 2, 220 8 S 280 11, 298 5' fill='none' stroke='%23e0552a' stroke-width='3.2' "
            "stroke-linecap='round'/></svg>")

CSS = r"""
:root { --ink:#1d1b19; --blue:#2b4c9b; --orange:#e0552a; --yellow:#ffd84a; --paper:#faf6ee; --grid:#ebe2cf;
        --margin:#f1b1a8; --muted:#7d7466; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html { background: #e9e3d6; }
body { margin: 0; color: var(--ink); font: 17px/28px "Kalam", "Noteworthy", "Comic Sans MS", cursive; }
.sheet { position: relative; max-width: 900px; margin: 24px auto; padding: 46px 48px 56px 96px; background-color: var(--paper);
  background-image: linear-gradient(90deg, transparent 64px, var(--margin) 64px, var(--margin) 66px, transparent 66px),
                    linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px);
  background-size: 100% 100%, 28px 28px, 28px 28px; box-shadow: 0 2px 0 #d8cfbd, 0 18px 40px rgba(60,45,20,.18); }
.hole { position: absolute; left: 22px; width: 20px; height: 20px; border-radius: 50%; background: #e9e3d6;
        box-shadow: inset 2px 2px 4px rgba(0,0,0,.18); }
a { color: var(--blue); }
mark { background: linear-gradient(100deg, transparent 2%, rgba(255,216,74,.85) 4%, rgba(255,216,74,.7) 94%, transparent 97%);
       color: inherit; padding: 0 3px; border-radius: 3px; }
em { color: var(--blue); }

/* title page */
.top { display: grid; grid-template-columns: 1fr 250px; gap: 28px; align-items: start; }
.kicker { font: 700 22px/1 "Caveat", cursive; color: var(--orange); transform: rotate(-1.5deg); display: inline-block; }
h1 { font: 700 54px/1.02 "Caveat", "Kalam", cursive; margin: 10px 0 6px; color: var(--ink); }
.squiggle { height: 14px; width: 72%; background: url("SQUIGGLE") no-repeat center / 100% 100%; margin: 0 0 14px; }
.tags { display: flex; flex-wrap: wrap; gap: 10px; }
.tag { font: 700 19px/1 "Caveat", cursive; padding: 6px 12px 5px; border: 2px solid var(--ink); background: #fffdf6;
       border-radius: 255px 18px 225px 18px / 18px 225px 18px 255px; color: var(--ink); text-decoration: none; }
.tag:nth-child(2n) { transform: rotate(1deg); } .tag:nth-child(3n) { transform: rotate(-1.2deg); }
.polaroid { display: block; background: #fff; padding: 10px 10px 34px; transform: rotate(2.5deg); position: relative;
            box-shadow: 0 8px 18px rgba(60,45,20,.25); text-decoration: none; margin-top: 8px; }
.polaroid img { display: block; width: 100%; aspect-ratio: 16/9; object-fit: cover; }
.polaroid span { position: absolute; left: 0; right: 0; bottom: 6px; text-align: center; font: 700 20px/1 "Caveat", cursive; color: var(--ink); }
.polaroid::before { content: ""; position: absolute; top: -12px; left: 50%; width: 92px; height: 26px; margin-left: -46px;
                    background: rgba(255,226,140,.75); transform: rotate(-4deg); box-shadow: 0 1px 2px rgba(0,0,0,.1); }

/* section labels */
.label { display: table; font: 700 34px/1 "Caveat", cursive; margin: 34px 0 10px; padding: 0 10px 0 6px; position: relative; }
.label::before { content: ""; position: absolute; left: -4px; right: -6px; bottom: 2px; height: 16px; z-index: -1;
                 background: rgba(255,216,74,.8); border-radius: 4px 12px 6px 14px; transform: rotate(-1deg); }
.label.blue::before { background: rgba(168,212,255,.85); } .label.green::before { background: rgba(155,227,176,.85); }
.label.pink::before { background: rgba(255,179,193,.85); }
section, .topic { position: relative; z-index: 0; }
.summary p { margin: 0 0 10px; font-size: 18px; }
.warn { margin: 10px 0 0; padding: 8px 14px; border: 2px dashed var(--orange); border-radius: 14px 6px 14px 8px; color: #9a3412; font-size: 15.5px; }

/* contents */
.toc { columns: 2; column-gap: 36px; margin: 4px 0 0; padding: 0; list-style: none; }
.toc li { break-inside: avoid; margin: 0 0 6px; }
.toc a { color: var(--ink); text-decoration: none; display: flex; gap: 10px; align-items: baseline; }
.toc b { flex: none; font: 700 24px/1 "Caveat", cursive; color: var(--orange); min-width: 22px; }

/* topics */
.topic { margin-top: 30px; }
.topic h3 { display: flex; align-items: center; gap: 12px; margin: 0 0 6px; font: 700 34px/1.05 "Caveat", cursive; color: var(--blue); }
.topic h3 .num { flex: none; position: relative; width: 44px; height: 44px; display: grid; place-items: center; color: var(--orange);
                 font-size: 30px; }
.topic h3 .num::before { content: ""; position: absolute; inset: 2px; border: 2.4px solid var(--orange);
                         border-radius: 52% 48% 55% 45% / 47% 55% 45% 53%; transform: rotate(-8deg); }
h4, h5 { font: 700 26px/1.1 "Caveat", cursive; color: var(--ink); margin: 16px 0 4px; }
ul, ol { margin: 4px 0 10px; padding-left: 0; }
ul { list-style: none; }
ul > li { position: relative; padding-left: 32px; margin: 2px 0 6px; }
ul > li::before { content: ""; position: absolute; left: 2px; top: 8px; width: 22px; height: 14px; background: url("BULLET") no-repeat center / contain; }
ol { padding-left: 28px; } ol > li::marker { font: 700 22px "Caveat", cursive; color: var(--orange); }
p { margin: 6px 0 10px; }
a.ts { font: 700 17px/1 "Caveat", cursive; color: #c2410c; text-decoration: none; white-space: nowrap; margin-left: 6px;
       padding: 1px 7px 0 18px; position: relative; border-bottom: 2px dotted #f0a27a; }
a.ts::before { content: ""; position: absolute; left: 6px; top: 50%; margin-top: -5px; border-left: 8px solid #c2410c;
               border-top: 5px solid transparent; border-bottom: 5px solid transparent; }
code { font: 600 14.5px "SF Mono", Menlo, Consolas, monospace; color: #9a3412; background: rgba(255,255,255,.75); padding: 1px 5px;
       border-radius: 4px; border: 1px solid #eadbc4; }
pre.code { margin: 12px 0 16px; padding: 14px 18px 14px 22px; background: #fffdf6 repeating-linear-gradient(transparent 0 27px, #dbe6f7 27px 28px);
           border: 2px solid var(--ink); border-radius: 6px 18px 8px 16px / 16px 8px 18px 6px; box-shadow: 4px 5px 0 rgba(29,27,25,.08);
           font: 600 14px/28px "SF Mono", Menlo, Consolas, monospace; overflow-x: auto; }
pre.code code { background: none; border: 0; padding: 0; color: #1e293b; font: inherit; }

/* diagrams */
.fig { margin: 14px 0 18px; text-align: center; }
.fig svg { max-width: 100%; height: auto; }
.dg-error { color: #b91c1c; border: 2px dashed #b91c1c; padding: 6px 10px; margin: 10px 0; }

/* sticky notes */
.sticky { display: block; margin: 14px 8px 18px; padding: 12px 18px 14px; position: relative; font-size: 17px; line-height: 26px;
          background: #fff1a6; box-shadow: 2px 6px 12px rgba(60,45,20,.18); transform: rotate(-1deg); }
.sticky:nth-of-type(2n) { transform: rotate(.8deg); }
.sticky b { font: 700 25px/1 "Caveat", cursive; color: var(--orange); margin-right: 4px; }
.sticky::before { content: ""; position: absolute; top: -10px; left: 30px; width: 70px; height: 20px; background: rgba(255,255,255,.55);
                  transform: rotate(-5deg); box-shadow: 0 1px 2px rgba(0,0,0,.08); }
.sticky.pink { background: #ffd1da; } .sticky.pink b { color: #be123c; }
.sticky.green { background: #c9f2d4; } .sticky.green b { color: #15803d; }
.sticky.blue { background: #cfe6ff; } .sticky.blue b { color: var(--blue); }

/* key terms */
.terms { margin: 4px 0 0; }
.term { display: grid; grid-template-columns: 210px 1fr; gap: 14px; align-items: baseline; padding: 4px 0;
        border-bottom: 1.5px dashed #d8ccb4; }
.term b { font: 700 25px/1.1 "Caveat", cursive; color: var(--orange); }

/* quick revision */
.revise { margin-top: 8px; padding: 16px 22px 10px; border: 2.4px solid var(--ink); background: rgba(255,253,246,.9);
          border-radius: 18px 8px 22px 10px / 10px 22px 8px 18px; box-shadow: 5px 6px 0 rgba(29,27,25,.08); }
.revise ul { columns: 2; column-gap: 34px; margin: 0; }
.revise li { break-inside: avoid; padding-left: 36px; }
.revise li::before { width: 24px; height: 24px; top: 1px; left: 0; background-image: url("TICK"); }

/* flashcards: index cards */
.cards-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.hint { color: var(--muted); margin: 0 0 14px; font-size: 15.5px; }
button { font: 700 21px/1 "Caveat", cursive; color: var(--ink); background: #fff6c8; border: 2px solid var(--ink); padding: 8px 16px 6px;
         border-radius: 255px 18px 225px 18px / 18px 225px 18px 255px; cursor: pointer; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 20px; }
.card { perspective: 1200px; min-height: 200px; cursor: pointer; }
.card:nth-child(3n+1) { transform: rotate(-.8deg); } .card:nth-child(3n+2) { transform: rotate(.6deg); }
.card-in { position: relative; min-height: 200px; height: 100%; transition: transform .6s cubic-bezier(.2,.8,.2,1); transform-style: preserve-3d; }
.card.open .card-in { transform: rotateY(180deg); }
.face { position: absolute; inset: 0; padding: 34px 18px 14px; backface-visibility: hidden; -webkit-backface-visibility: hidden;
        background: #fff repeating-linear-gradient(transparent 0 27px, #d6e4f7 27px 28px); background-position: 0 6px;
        box-shadow: 0 4px 12px rgba(60,45,20,.18); display: flex; flex-direction: column; overflow: auto; }
.face::before { content: ""; position: absolute; left: 0; right: 0; top: 26px; height: 2px; background: #f19a8f; }
.face .n { position: absolute; top: 4px; left: 14px; font: 700 18px/1 "Caveat", cursive; color: var(--muted); }
.front .q { font: 700 27px/1.15 "Caveat", cursive; margin: auto 0; color: var(--ink); }
.front .tap { font: 700 17px/1 "Caveat", cursive; color: var(--orange); text-align: right; }
.back { transform: rotateY(180deg); background-color: #fffdf0; }
.back .n { color: #15803d; }
.back .a { margin: auto 0; font-size: 16.5px; line-height: 26px; }
.print-only { display: none; }

footer { margin-top: 40px; text-align: center; font: 700 21px/1.2 "Caveat", cursive; color: var(--muted); }
footer a { color: var(--orange); }

@media (max-width: 680px) {
  .sheet { margin: 0; padding: 28px 18px 40px 46px; background-image: linear-gradient(90deg, transparent 32px, var(--margin) 32px, var(--margin) 34px, transparent 34px),
           linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px); }
  .hole { display: none; }
  .top { grid-template-columns: 1fr; }
  h1 { font-size: 42px; }
  .toc, .revise ul { columns: 1; }
  .term { grid-template-columns: 1fr; gap: 0; }
}

@page { size: A4; margin: 0; }
@media print {
  html { background: var(--paper); }
  body { font-size: 15px; line-height: 26px; }
  .sheet { max-width: none; margin: 0; box-shadow: none; padding: 14mm 14mm 14mm 26mm;
           background-size: 100% 100%, 26px 26px, 26px 26px;
           background-image: linear-gradient(90deg, transparent 17mm, var(--margin) 17mm, var(--margin) calc(17mm + 2px), transparent calc(17mm + 2px)),
                             linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px); }
  .hole { display: none; }
  .topic h3, .label, h4 { break-after: avoid; }
  li, .fig, .sticky, .term, pre.code, .revise, .keep { break-inside: avoid; }
  .fig svg { max-height: 92mm; width: auto; }
  section.revise-sec, section.terms-sec { break-inside: avoid; }
  .screen-only, button { display: none !important; }
  .print-only { display: block; }
  #flashcards { break-before: page; padding-top: 2mm; }
  .cards { display: block; border: 2px solid var(--ink); background: #fff; }
  .card { transform: none !important; min-height: 0; perspective: none; break-inside: avoid; }
  .card-in { transform: none !important; min-height: 0; display: grid; grid-template-columns: 1fr 1fr; border-bottom: 1.5px solid #d6e4f7; }
  .card:last-child .card-in { border-bottom: 0; }
  .face { position: relative; inset: auto; box-shadow: none; padding: 22px 14px 8px; backface-visibility: visible; transform: none; overflow: visible;
          background: transparent; }
  .face::before { display: none; }
  .face .n { top: 4px; font-size: 15px; }
  .front { border-right: 2px dashed var(--orange); }
  .front .q { font-size: 21px; margin: 0; }
  .front .tap { display: none; }
  .back { background: transparent; }
  .back .a { margin: 0; font-size: 14.5px; line-height: 22px; }
}
""".replace("SQUIGGLE", SQUIGGLE).replace("BULLET", BULLET).replace("TICK", TICK)

JS = """
document.querySelectorAll('.card').forEach(c => c.addEventListener('click', e => {
  if (e.target.closest('a')) return; c.classList.toggle('open'); }));
const b = document.getElementById('toggle');
if (b) b.addEventListener('click', () => {
  const cs = document.querySelectorAll('.card'); const open = [...cs].some(c => !c.classList.contains('open'));
  cs.forEach(c => c.classList.toggle('open', open)); b.textContent = open ? 'Hide answers' : 'Show all answers'; });
"""


def split_sections(md):
    lines = md.replace("\r\n", "\n").split("\n")
    title = lines[0].lstrip("#").strip() if lines and lines[0].startswith("# ") else "Notes"
    sections, current, buf = [], "_intro", []
    in_code = False
    for line in lines[1:]:
        if line.strip().startswith("```"):
            in_code = not in_code
        if line.startswith("## ") and not in_code:
            sections.append((current, "\n".join(buf)))
            current, buf = line[3:].strip(), []
        else:
            buf.append(line)
    sections.append((current, "\n".join(buf)))
    return title, sections


def split_topics(text):
    topics, cur, buf, pre = [], None, [], []
    in_code = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        if line.startswith("### ") and not in_code:
            if cur is not None:
                topics.append((cur, "\n".join(buf)))
            cur, buf = line[4:].strip(), []
        elif cur is None:
            pre.append(line)
        else:
            buf.append(line)
    if cur is not None:
        topics.append((cur, "\n".join(buf)))
    return "\n".join(pre), topics


def clean_title(t):
    return re.sub(r"^\d+[.)]\s*", "", t)


def build_html(folder):
    with open(os.path.join(folder, "notes.md"), encoding="utf-8") as f:
        notes_md = f.read()
    meta = {}
    try:
        with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        pass
    title, sections = split_sections(notes_md)
    vid = meta.get("video_id", "")
    url = meta.get("url") or ("https://www.youtube.com/watch?v=" + vid if vid else "")

    topics, other = [], []
    for name, text in sections:
        if name.lower() == "notes":
            pre, topics = split_topics(text)
            if pre.strip():
                other.append(("_notes_intro", pre))
        else:
            other.append((name, text))
    if not topics:
        for name, text in sections:
            topics += split_topics(text)[1]
    cards_path = os.path.join(folder, "flashcards.md")
    cards = read_cards(cards_path) if os.path.exists(cards_path) else []

    out = ['<div class="sheet">'] + ['<div class="hole" style="top:%dpx"></div>' % y for y in (120, 520, 920)]
    # title block
    tags = []
    if meta.get("duration"):
        d = meta["duration"]
        tags.append('<span class="tag">%s</span>' % html.escape(d[3:] if d.startswith("00:") else d))
    if topics:
        tags.append('<span class="tag">%d topics</span>' % len(topics))
    if cards:
        tags.append('<a class="tag" href="#flashcards">%d flashcards</a>' % len(cards))
    n_fig = notes_md.count("```diagram")
    if n_fig:
        tags.append('<span class="tag">%d diagrams</span>' % n_fig)
    photo = ""
    if vid:
        photo = ('<a class="polaroid" href="%s"><img src="https://i.ytimg.com/vi/%s/hqdefault.jpg" alt="" '
                 'onerror="this.closest(\'.polaroid\').style.display=\'none\'"><span>watch the lecture</span></a>'
                 % (html.escape(url, quote=True), html.escape(vid)))
    kicker = "my notes" + (" · " + html.escape(meta["channel"]) if meta.get("channel") else "")
    out.append('<header class="top"><div><span class="kicker">%s</span><h1>%s</h1><div class="squiggle"></div>'
               '<div class="tags">%s</div></div>%s</header>' % (kicker, html.escape(title), "".join(tags), photo))

    def labelled(name, cls=""):
        return '<div class="label %s">%s</div>' % (cls, html.escape(name))

    def section_html(name, text):
        low = name.lower()
        if low in ("_intro", "_notes_intro"):
            body = "\n".join(l for l in text.split("\n") if l.strip() and not l.lstrip().startswith("Video:"))
            return "<section>%s</section>" % markdown(body) if body.strip() else ""
        if low == "summary":
            paras, warns = [], []
            for p in re.split(r"\n\s*\n", text.strip()):
                if re.match(r"^(not in the captions|caption quality)", p.strip(), re.I):
                    warns.append('<div class="warn">%s</div>' % inline(" ".join(p.split())))
                elif p.strip():
                    paras.append(markdown(p))
            return '<section class="summary">%s%s%s</section>' % (labelled("In short"), "".join(paras), "".join(warns))
        if low == "contents":
            if not topics:
                return "<section>%s%s</section>" % (labelled("Contents", "blue"), markdown(text))
            items = "".join('<li><a href="#t%d"><b>%d.</b><span>%s</span></a></li>' % (i, i, inline(clean_title(t)))
                            for i, (t, _) in enumerate(topics, 1))
            return '<section>%s<ol class="toc">%s</ol></section>' % (labelled("Contents", "blue"), items)
        if low == "key terms":
            terms = []
            for line in text.split("\n"):
                m = re.match(r"^\s*[-*]\s+\*\*(.+?)\*\*\s*[:：-]\s*(.+)$", line)
                if m:
                    terms.append('<div class="term"><b>%s</b><span>%s</span></div>' % (inline(m.group(1)), inline(m.group(2))))
            if terms:
                return '<section class="terms-sec">%s<div class="terms">%s</div></section>' % (labelled("Key terms", "pink"), "".join(terms))
        if low.startswith("quick revision"):
            return '<section class="revise-sec">%s<div class="revise">%s</div></section>' % (labelled("Quick revision", "green"), markdown(text))
        return "<section>%s%s</section>" % (labelled(name), markdown(text))

    placed = False
    for name, text in other:
        low = name.lower()
        if (low == "key terms" or low.startswith("quick revision")) and not placed:
            out += topic_html(topics)
            placed = True
        out.append(section_html(name, text))
    if not placed:
        out += topic_html(topics)

    if cards:
        out.append('<section id="flashcards"><div class="cards-head">%s<button id="toggle" class="screen-only">Show all answers</button></div>'
                   '<p class="hint screen-only">Tap a card to flip it.</p>'
                   '<p class="hint print-only">Fold along the dashed line. Read the question, say the answer, then check.</p>'
                   '<div class="cards">' % labelled("Flashcards", "blue"))
        for n, c in enumerate(cards, 1):
            out.append('<div class="card"><div class="card-in">'
                       '<div class="face front"><div class="n">#%d of %d</div><div class="q">%s</div><div class="tap">tap to flip ↻</div></div>'
                       '<div class="face back"><div class="n">answer</div><div class="a">%s</div></div>'
                       '</div></div>' % (n, len(cards), inline(c["q"]), inline(c["a"])))
        out.append("</div></section>")
    out.append('<footer>made with <a href="%s">youtube-notes-skill</a> · notes come from the video\'s captions, '
               'so check anything important against the video</footer></div>' % REPO)
    page = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><title>%s</title>'
            "<style>%s\n%s</style></head><body>%s<script>%s</script></body></html>"
            % (html.escape(title), font_face(), CSS, "\n".join(out), JS))
    path = os.path.join(folder, "notes.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path, len(cards)


def topic_html(topics):
    return ['<section class="topic" id="t%d"><h3><span class="num">%d</span><span>%s</span></h3>%s</section>'
            % (i, i, inline(clean_title(t)), markdown(body)) for i, (t, body) in enumerate(topics, 1)]


# ---------------- PDF ----------------

def find_browser():
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
             "microsoft-edge", "microsoft-edge-stable", "brave-browser", "chrome", "msedge"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    mac = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
           "/Applications/Chromium.app/Contents/MacOS/Chromium",
           "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
    mac += [os.path.expanduser("~" + p) for p in mac]
    win = []
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if base:
            win += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                    os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                    os.path.join(base, "BraveSoftware", "Brave-Browser", "Application", "brave.exe")]
    for p in mac + win:
        if os.path.exists(p):
            return p
    return None


def print_pdf(browser, html_path, pdf_path):
    profile = tempfile.mkdtemp(prefix="youtube-notes-browser-")
    try:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + profile, "--no-pdf-header-footer", "--print-to-pdf-no-header",
               "--virtual-time-budget=4000",
               "--print-to-pdf=" + os.path.abspath(pdf_path), pathlib.Path(os.path.abspath(html_path)).as_uri()]
        subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired):
        pass
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    return os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    folder = sys.argv[1]
    if not os.path.exists(os.path.join(folder, "notes.md")):
        print("ERROR: no notes.md in %s" % folder)
        sys.exit(1)
    html_path, n = build_html(folder)
    print("html:  %s (%d flashcards, tap to flip)" % (html_path, n))
    pdf_path = os.path.join(folder, "notes.pdf")
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    browser = find_browser()
    if browser and print_pdf(browser, html_path, pdf_path):
        print("pdf:   %s" % pdf_path)
    else:
        print("pdf:   NOT MADE (no Chrome, Edge, Chromium or Brave found). Open notes.html in any browser "
              "and use Print > Save as PDF.")


if __name__ == "__main__":
    main()
