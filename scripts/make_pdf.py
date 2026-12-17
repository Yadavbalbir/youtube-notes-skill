#!/usr/bin/env python3
"""Turn notes.md + flashcards.md into notes.html (clickable flashcards) and notes.pdf.

Usage: python3 make_pdf.py youtube-notes/<video-title>

The PDF is printed by Chrome, Edge, Chromium or Brave in headless mode. If none
is found, notes.html is still written: open it and use Print > Save as PDF.
Python 3.8+, standard library only.
"""
import glob
import html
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

CSS = """
:root { --ink:#1d2433; --muted:#5b6478; --line:#e3e6ee; --accent:#2457d6; --soft:#f4f6fb; }
* { box-sizing: border-box; }
body { margin: 0; font: 16px/1.6 -apple-system, "Segoe UI", Roboto, "Noto Sans", "Noto Sans Devanagari", Arial, sans-serif; color: var(--ink); }
main { max-width: 820px; margin: 0 auto; padding: 40px 24px 64px; }
h1 { font-size: 28px; line-height: 1.25; margin: 0 0 6px; }
h2 { font-size: 21px; margin: 34px 0 10px; padding-bottom: 6px; border-bottom: 2px solid var(--line); }
h3 { font-size: 17px; margin: 24px 0 6px; color: var(--accent); }
p, li { margin: 6px 0; }
ul, ol { padding-left: 22px; }
a { color: var(--accent); }
a.ts { font: 600 12px/1 ui-monospace, Menlo, Consolas, monospace; text-decoration: none; background: #e8eefc;
       padding: 3px 6px; border-radius: 5px; white-space: nowrap; margin-left: 2px; }
code { font: 13.5px ui-monospace, Menlo, Consolas, monospace; background: var(--soft); padding: 1px 5px; border-radius: 4px; }
pre { background: #0f1729; color: #e6ebf5; padding: 14px 16px; border-radius: 10px; overflow-x: auto; }
pre code { background: none; color: inherit; padding: 0; }
main > p:first-of-type { color: var(--muted); font-size: 14px; }
.cards-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; }
.hint { color: var(--muted); font-size: 14px; }
button { font: inherit; font-size: 14px; border: 1px solid var(--line); background: #fff; border-radius: 8px; padding: 6px 12px; cursor: pointer; }
.cards { display: grid; gap: 12px; margin-top: 14px; }
.card { border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; cursor: pointer; background: #fff; }
.card .n { color: var(--muted); font-size: 13px; }
.card .q { font-weight: 600; }
.card .a { display: none; margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--line); }
.card.open .a { display: block; }
.card .tap { color: var(--muted); font-size: 13px; margin-top: 6px; }
.card.open .tap { display: none; }
footer { margin-top: 48px; color: var(--muted); font-size: 13px; border-top: 1px solid var(--line); padding-top: 12px; }
@page { size: A4; margin: 14mm 14mm 16mm; }
@media print {
  body { font-size: 11.5pt; }
  main { max-width: none; padding: 0; }
  h2, h3 { break-after: avoid; }
  li, pre { break-inside: avoid; }
  #flashcards { break-before: page; }
  button, .tap, .screen-only { display: none !important; }
  .print-only { display: block !important; }
  .cards { display: block; }
  .card { display: grid; grid-template-columns: 1fr 1fr; gap: 0; padding: 0; border-radius: 0; border: 0;
          border-bottom: 1px solid var(--line); break-inside: avoid; }
  .card .q, .card .a { display: block; padding: 8px 10px; margin: 0; border: 0; }
  .card .q { border-right: 1.5px dashed #9aa3b5; }
  .card .n { display: none; }
  a.ts { background: none; padding: 0; }
}
.print-only { display: none; }
"""

JS = """
document.querySelectorAll('.card').forEach(c => c.addEventListener('click', e => {
  if (e.target.closest('a')) return; c.classList.toggle('open'); }));
const b = document.getElementById('toggle');
if (b) b.addEventListener('click', () => {
  const cs = document.querySelectorAll('.card'); const open = [...cs].some(c => !c.classList.contains('open'));
  cs.forEach(c => c.classList.toggle('open', open)); b.textContent = open ? 'Hide answers' : 'Show all answers'; });
"""


def build_html(folder):
    with open(os.path.join(folder, "notes.md"), encoding="utf-8") as f:
        notes_md = f.read()
    title = notes_md.split("\n", 1)[0].lstrip("# ").strip() or "Notes"
    body = markdown(notes_md)
    cards_path = os.path.join(folder, "flashcards.md")
    cards = read_cards(cards_path) if os.path.exists(cards_path) else []
    parts = []
    if cards:
        parts.append('<section id="flashcards"><div class="cards-head"><h2>Flashcards</h2>'
                     '<button id="toggle">Show all answers</button></div>'
                     '<p class="hint screen-only">Tap a card to see the answer.</p>'
                     '<p class="hint print-only">Fold the page along the dashed line, read the question, '
                     'say the answer, then check.</p><div class="cards">')
        for n, c in enumerate(cards, 1):
            parts.append('<div class="card"><div class="n">%d / %d</div><div class="q">%s</div>'
                         '<div class="tap">Tap to reveal</div><div class="a">%s</div></div>'
                         % (n, len(cards), inline(c["q"]), inline(c["a"])))
        parts.append("</div></section>")
    page = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>%s</title><style>%s</style></head><body><main>%s%s"
            '<footer>Made with <a href="%s">youtube-notes-skill</a>. Notes are made from the video\'s captions; '
            "check anything important against the video.</footer></main><script>%s</script></body></html>"
            % (html.escape(title), CSS, body, "".join(parts), REPO, JS))
    out = os.path.join(folder, "notes.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    return out, len(cards)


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
