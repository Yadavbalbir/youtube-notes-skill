#!/usr/bin/env python3
"""Turn notes.md + flashcards.md into notes.html (clickable flashcards) and notes.pdf.

Usage: python3 make_pdf.py youtube-notes/<video-title>

The PDF is printed by Chrome, Edge, Chromium or Brave in headless mode. If none
is found, notes.html is still written: open it and use Print > Save as PDF.
Python 3.8+, standard library only.
"""
import glob
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = "https://github.com/Yadavbalbir/youtube-notes-skill"
LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
TS_LABEL = re.compile(r"^(?:\d{1,2}:)?\d{1,2}:\d{2}$")


# ---------- a small Markdown subset: headings, lists, code, bold, links ----------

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
            cls = ' class="ts"' if TS_LABEL.match(label) else ""
            chunk.append('<a%s href="%s">%s</a>' % (cls, html.escape(url, quote=True), _plain(label)))
            pos = m.end()
        chunk.append(_plain(part[pos:]))
        out.append("".join(chunk))
    return "".join(out)


def _plain(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def markdown(md):
    lines = md.replace("\r\n", "\n").split("\n")
    out, para, lst = [], [], None

    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            para = []
        if lst:
            out.append("</%s>" % lst)
            lst = None

    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code)))
        elif not s:
            flush()
        elif re.match(r"^#{1,4} ", s):
            flush()
            level = len(s.split(" ")[0])
            text = s[level + 1:]
            anchor = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
            out.append('<h%d id="%s">%s</h%d>' % (level, anchor, inline(text), level))
        elif re.match(r"^([-*]|\d+\.) ", s):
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


# ---------- page ----------

CSS = r"""
:root {
  --ink:#141b34; --muted:#5d6785; --line:#e4e7f0; --soft:#f5f6fb;
  --indigo:#4338ca; --blue:#2563eb; --amber:#f59e0b; --amber-soft:#fff7e6; --green:#16a34a;
}
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html { scroll-behavior: smooth; }
body { margin: 0; background: #eef0f7; color: var(--ink);
       font: 16px/1.65 "Inter", -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Devanagari", Arial, sans-serif; }
.page { max-width: 880px; margin: 0 auto; padding: 28px 20px 60px; }
a { color: var(--blue); }

/* hero */
.hero { position: relative; overflow: hidden; border-radius: 22px; padding: 30px 30px 26px; color: #fff;
        background: radial-gradient(120% 140% at 100% 0%, #2563eb 0%, #3730a3 45%, #1e1b4b 100%); }
.hero::after { content: ""; position: absolute; right: -60px; bottom: -80px; width: 260px; height: 260px;
               border-radius: 50%; background: rgba(255,255,255,.06); }
.hero-grid { position: relative; z-index: 1; display: grid; grid-template-columns: 1fr 220px; gap: 24px; align-items: center; }
.kicker { font-size: 12px; letter-spacing: .14em; text-transform: uppercase; opacity: .8; font-weight: 600; }
.hero h1 { font-size: 30px; line-height: 1.2; margin: 8px 0 14px; letter-spacing: -.01em; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { font-size: 12.5px; padding: 5px 10px; border-radius: 999px; background: rgba(255,255,255,.14);
        border: 1px solid rgba(255,255,255,.22); color: #fff; text-decoration: none; white-space: nowrap; }
.thumb { display: block; border-radius: 14px; overflow: hidden; box-shadow: 0 12px 30px rgba(0,0,0,.35); position: relative; }
.thumb img { display: block; width: 100%; aspect-ratio: 16/9; object-fit: cover; }
.thumb .play { position: absolute; inset: 0; display: grid; place-items: center; }
.thumb .play span { width: 46px; height: 46px; border-radius: 50%; background: rgba(0,0,0,.55); display: grid; place-items: center; }
.thumb .play span::before { content: ""; margin-left: 4px; border-left: 14px solid #fff; border-top: 9px solid transparent; border-bottom: 9px solid transparent; }

/* blocks */
.block { background: #fff; border-radius: 18px; padding: 22px 26px; margin-top: 18px; box-shadow: 0 1px 2px rgba(20,27,52,.06); }
.label { display: flex; align-items: center; gap: 10px; font-size: 13px; font-weight: 700; letter-spacing: .1em;
         text-transform: uppercase; color: var(--indigo); margin: 0 0 12px; }
.label::before { content: ""; width: 18px; height: 3px; border-radius: 2px; background: currentColor; }
.summary p { margin: 0 0 8px; font-size: 16.5px; }
.warn { margin-top: 12px; padding: 10px 14px; border-radius: 12px; background: var(--amber-soft); border: 1px solid #fde2a8;
        font-size: 14px; color: #7a4b00; }
.toc { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; }
.toc a { display: flex; gap: 10px; align-items: center; text-decoration: none; color: var(--ink); background: var(--soft);
         border: 1px solid var(--line); border-radius: 12px; padding: 9px 12px; font-size: 14.5px; line-height: 1.3; }
.toc b { flex: none; width: 24px; height: 24px; border-radius: 8px; display: grid; place-items: center; font-size: 12px;
         color: #fff; background: linear-gradient(135deg, var(--indigo), var(--blue)); }

/* topics */
.topic { background: #fff; border-radius: 18px; padding: 20px 26px 16px; margin-top: 14px; border: 1px solid var(--line);
         border-left: 5px solid var(--indigo); }
.topic h3 { display: flex; align-items: center; gap: 12px; margin: 0 0 8px; font-size: 19px; line-height: 1.3; }
.topic h3 .num { flex: none; width: 30px; height: 30px; border-radius: 10px; display: grid; place-items: center; font-size: 14px;
                 color: #fff; background: linear-gradient(135deg, var(--indigo), var(--blue)); }
.topic ul, .topic ol { margin: 6px 0; padding-left: 20px; }
.topic li { margin: 7px 0; }
.topic li::marker { color: var(--indigo); }
.topic p { margin: 8px 0; }
a.ts { display: inline-flex; align-items: center; gap: 4px; margin-left: 4px; padding: 1px 8px 1px 7px; border-radius: 999px;
       font: 600 12px/1.6 ui-monospace, "SF Mono", Menlo, Consolas, monospace; text-decoration: none; white-space: nowrap;
       color: #b91c1c; background: #fee2e2; border: 1px solid #fecaca; vertical-align: 1px; }
a.ts::before { content: ""; border-left: 7px solid currentColor; border-top: 4.5px solid transparent; border-bottom: 4.5px solid transparent; }
code { font: 13.5px ui-monospace, "SF Mono", Menlo, Consolas, monospace; background: #eef1fb; color: #3730a3; padding: 1px 6px; border-radius: 6px; }
pre { background: #0f172a; color: #e2e8f0; padding: 16px 18px; border-radius: 14px; overflow-x: auto; line-height: 1.55; }
pre code { background: none; color: inherit; padding: 0; font-size: 13px; }

/* key terms */
.terms { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
.term { background: var(--soft); border: 1px solid var(--line); border-radius: 14px; padding: 12px 14px; }
.term b { display: block; color: var(--indigo); margin-bottom: 2px; }
.term span { font-size: 14.5px; color: #333c58; }

/* quick revision */
.revise { background: linear-gradient(180deg, #fffaf0, #fff); border: 1px solid #fde7b0; }
.revise .label { color: #b45309; }
.revise ul { list-style: none; padding: 0; margin: 0; columns: 2; column-gap: 26px; }
.revise li { break-inside: avoid; position: relative; padding-left: 30px; margin: 0 0 10px; font-size: 15px; }
.revise li::before { content: "✓"; position: absolute; left: 0; top: 1px; width: 20px; height: 20px; border-radius: 6px;
                     display: grid; place-items: center; font-size: 12px; font-weight: 700; color: #fff; background: var(--amber); }

/* flashcards: screen */
.cards-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 4px; }
.cards-head .label { margin: 0; }
.hint { color: var(--muted); font-size: 14px; margin: 0 0 14px; }
button { font: inherit; font-size: 14px; font-weight: 600; border: 0; color: #fff; border-radius: 10px; padding: 8px 14px;
         cursor: pointer; background: linear-gradient(135deg, var(--indigo), var(--blue)); }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; }
.card { perspective: 1200px; min-height: 190px; cursor: pointer; }
.card-in { position: relative; height: 100%; min-height: 190px; transition: transform .55s cubic-bezier(.2,.8,.2,1); transform-style: preserve-3d; }
.card.open .card-in { transform: rotateY(180deg); }
.face { position: absolute; inset: 0; border-radius: 16px; padding: 16px 18px; backface-visibility: hidden; -webkit-backface-visibility: hidden;
        display: flex; flex-direction: column; overflow: auto; }
.front { background: linear-gradient(150deg, #312e81, #2563eb); color: #fff; }
.back { background: #fff; border: 1.5px solid #c7d2fe; transform: rotateY(180deg); }
.face .n { font-size: 12px; font-weight: 700; letter-spacing: .08em; opacity: .75; text-transform: uppercase; }
.front .q { font-size: 17px; font-weight: 700; line-height: 1.35; margin: auto 0; }
.front .tap { font-size: 12.5px; opacity: .75; }
.back .a { margin: auto 0; font-size: 15px; }
.back .n { color: var(--indigo); }
.print-only { display: none; }

footer { margin-top: 26px; text-align: center; color: var(--muted); font-size: 13px; }
footer a { color: var(--indigo); font-weight: 600; text-decoration: none; }

@media (max-width: 640px) {
  .hero-grid { grid-template-columns: 1fr; }
  .hero h1 { font-size: 24px; }
  .revise ul { columns: 1; }
  .block, .topic { padding: 18px; }
}

/* print */
@page { size: A4; margin: 12mm 12mm 14mm; }
@media print {
  body { background: #fff; font-size: 10.5pt; }
  .page { max-width: none; padding: 0; }
  .block, .topic { box-shadow: none; }
  .block { border: 1px solid var(--line); }
  .topic h3, .label { break-after: avoid; }
  li, pre, .term, .revise, .terms { break-inside: avoid; }
  pre { break-before: avoid; }
  .screen-only, button { display: none !important; }
  .print-only { display: block; }
  #flashcards { break-before: page; }
  .cards { display: block; border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
  .card, .card-in { min-height: 0; perspective: none; }
  .card-in { transform: none !important; display: grid; grid-template-columns: 1fr 1fr; break-inside: avoid; border-bottom: 1px solid var(--line); }
  .card:last-child .card-in { border-bottom: 0; }
  .face { position: static; border-radius: 0; padding: 10px 14px; backface-visibility: visible; transform: none; overflow: visible; }
  .front { background: #f5f6fb; color: var(--ink); border-right: 2px dashed #9aa3c2; }
  .front .q { font-size: 11pt; margin: 4px 0 0; }
  .back { border: 0; }
  .back .a { margin: 4px 0 0; font-size: 10.5pt; }
  .front .tap { display: none; }
  .face .n { font-size: 8pt; color: var(--muted); opacity: 1; }
}
"""

JS = """
document.querySelectorAll('.card').forEach(c => c.addEventListener('click', e => {
  if (e.target.closest('a')) return; c.classList.toggle('open'); }));
const b = document.getElementById('toggle');
if (b) b.addEventListener('click', () => {
  const cs = document.querySelectorAll('.card'); const open = [...cs].some(c => !c.classList.contains('open'));
  cs.forEach(c => c.classList.toggle('open', open)); b.textContent = open ? 'Hide answers' : 'Show all answers'; });
"""


def split_sections(md):
    """Return (title, {heading: text}) for '## ' sections, keeping order."""
    lines = md.replace("\r\n", "\n").split("\n")
    title = lines[0].lstrip("#").strip() if lines and lines[0].startswith("# ") else "Notes"
    sections, current, buf = [], "_intro", []
    for line in lines[1:]:
        if line.startswith("## "):
            sections.append((current, "\n".join(buf)))
            current, buf = line[3:].strip(), []
        else:
            buf.append(line)
    sections.append((current, "\n".join(buf)))
    return title, sections


def split_topics(text):
    topics, cur, buf, pre = [], None, [], []
    for line in text.split("\n"):
        if line.startswith("### "):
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


def clean_topic_title(t):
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
    if not topics:  # notes written without a '## Notes' heading
        for name, text in sections:
            _, t = split_topics(text)
            topics += t

    out = ['<div class="page">']
    # hero
    chips = []
    if meta.get("duration"):
        d = meta["duration"]
        chips.append('<span class="chip">⏱ %s</span>' % html.escape(d[3:] if d.startswith("00:") else d))
    if topics:
        chips.append('<span class="chip">%d topics</span>' % len(topics))
    cards_path = os.path.join(folder, "flashcards.md")
    cards = read_cards(cards_path) if os.path.exists(cards_path) else []
    if cards:
        chips.append('<a class="chip" href="#flashcards">%d flashcards</a>' % len(cards))
    if meta.get("captions"):
        chips.append('<span class="chip">captions: %s</span>' % html.escape(meta["captions"]))
    thumb = ""
    if vid:
        thumb = ('<a class="thumb" href="%s"><img src="https://i.ytimg.com/vi/%s/hqdefault.jpg" alt="" '
                 'onerror="this.closest(\'.thumb\').style.display=\'none\'"><div class="play"><span></span></div></a>'
                 % (html.escape(url, quote=True), html.escape(vid)))
    channel = meta.get("channel")
    kicker = "Lecture notes" + (" · " + html.escape(channel) if channel else "")
    out.append('<header class="hero"><div class="hero-grid"><div><div class="kicker">%s</div><h1>%s</h1>'
               '<div class="chips">%s</div></div>%s</div></header>' % (kicker, html.escape(title), "".join(chips), thumb))

    def section_html(name, text):
        low = name.lower()
        if low in ("_intro", "_notes_intro"):
            body = "\n".join(l for l in text.split("\n") if l.strip() and not l.startswith(("Video:", "Video :")))
            return '<div class="block">%s</div>' % markdown(body) if body.strip() else ""
        if low == "summary":
            paras, warns = [], []
            for p in re.split(r"\n\s*\n", text.strip()):
                if re.match(r"^(not in the captions|caption quality)", p.strip(), re.I):
                    warns.append('<div class="warn">%s</div>' % inline(" ".join(p.split())))
                elif p.strip():
                    paras.append(markdown(p))
            return '<section class="block summary"><div class="label">Summary</div>%s%s</section>' % ("".join(paras), "".join(warns))
        if low == "contents":
            if not topics:
                return '<section class="block"><div class="label">Contents</div>%s</section>' % markdown(text)
            items = "".join('<a href="#t%d"><b>%d</b>%s</a>' % (i, i, inline(clean_topic_title(t)))
                            for i, (t, _) in enumerate(topics, 1))
            return '<section class="block"><div class="label">Contents</div><div class="toc">%s</div></section>' % items
        if low == "key terms":
            terms = []
            for line in text.split("\n"):
                m = re.match(r"^\s*[-*]\s+\*\*(.+?)\*\*\s*[:：-]\s*(.+)$", line)
                if m:
                    terms.append('<div class="term"><b>%s</b><span>%s</span></div>' % (inline(m.group(1)), inline(m.group(2))))
            if terms:
                return '<section class="block"><div class="label">Key terms</div><div class="terms">%s</div></section>' % "".join(terms)
        if low.startswith("quick revision"):
            return '<section class="block revise"><div class="label">Quick revision</div>%s</section>' % markdown(text)
        return '<section class="block"><div class="label">%s</div>%s</section>' % (html.escape(name), markdown(text))

    placed_topics = False
    for name, text in other:
        if name.lower() in ("key terms",) or name.lower().startswith("quick revision"):
            if not placed_topics:
                out += topic_html(topics)
                placed_topics = True
        out.append(section_html(name, text))
    if not placed_topics:
        out += topic_html(topics)

    if cards:
        out.append('<section id="flashcards" class="block"><div class="cards-head"><div class="label">Flashcards</div>'
                   '<button id="toggle" class="screen-only">Show all answers</button></div>'
                   '<p class="hint screen-only">Tap a card to flip it.</p>'
                   '<p class="hint print-only">Fold the page along the dashed line. Read the question, say the answer, then check.</p>'
                   '<div class="cards">')
        for n, c in enumerate(cards, 1):
            out.append('<div class="card"><div class="card-in">'
                       '<div class="face front"><div class="n">Card %d / %d</div><div class="q">%s</div><div class="tap">Tap to flip</div></div>'
                       '<div class="face back"><div class="n">Answer</div><div class="a">%s</div></div>'
                       '</div></div>' % (n, len(cards), inline(c["q"]), inline(c["a"])))
        out.append("</div></section>")
    out.append('<footer>Made with <a href="%s">youtube-notes-skill</a> · notes come from the video\'s captions, '
               'so check anything important against the video</footer></div>' % REPO)
    page = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>%s</title><style>%s</style></head><body>%s<script>%s</script></body></html>"
            % (html.escape(title), CSS, "\n".join(out), JS))
    path = os.path.join(folder, "notes.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path, len(cards)


def topic_html(topics):
    out = []
    for i, (t, body) in enumerate(topics, 1):
        out.append('<section class="topic" id="t%d"><h3><span class="num">%d</span>%s</h3>%s</section>'
                   % (i, i, inline(clean_topic_title(t)), markdown(body)))
    return out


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
               "--print-to-pdf=" + os.path.abspath(pdf_path), pathlib.Path(os.path.abspath(html_path)).as_uri()]
        subprocess.run(cmd, capture_output=True, text=True, timeout=120)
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
    print("html:  %s (%d flashcards, tap to reveal)" % (html_path, n))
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
