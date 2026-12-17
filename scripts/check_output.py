#!/usr/bin/env python3
"""Check notes.md and flashcards.md in a youtube-notes folder.

Usage: python3 check_output.py youtube-notes/<video-title>
Prints OK, or every problem it found (exit code 1). Fix them and run it again.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diagrams  # noqa: E402

LINK = re.compile(r"\[((?:\d{1,2}:)?\d{1,2}:\d{2})\]\((https?://[^)\s]+)\)")
T_PARAM = re.compile(r"[?&]t=(\d+)s?\b")


def secs(label):
    parts = [int(p) for p in label.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def check_link(label, url, meta, where, problems):
    vid, dur = meta.get("video_id"), meta.get("duration_seconds") or 0
    if vid and vid not in url:
        problems.append("%s: link %s is not for this video (%s)" % (where, url, vid))
        return
    m = T_PARAM.search(url)
    if not m:
        problems.append("%s: link %s has no &t=<seconds>s" % (where, url))
        return
    t = int(m.group(1))
    if abs(t - secs(label)) > 2:
        problems.append("%s: label [%s] does not match t=%ds in %s" % (where, label, t, url))
    if dur and t > dur + 5:
        problems.append("%s: [%s] is after the end of the video (%s)" % (where, label, meta.get("duration")))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    folder = sys.argv[1]
    problems = []
    try:
        with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        print("ERROR: no readable meta.json in %s. Run fetch_transcript.py first." % folder)
        sys.exit(1)
    has_links = bool(meta.get("link_pattern"))
    minutes = (meta.get("duration_seconds") or 0) / 60.0

    # notes.md
    notes_path = os.path.join(folder, "notes.md")
    links = sections = 0
    blocks = []
    if not os.path.exists(notes_path):
        problems.append("notes.md is missing")
    else:
        with open(notes_path, encoding="utf-8") as f:
            notes = f.read()
        if not notes.startswith("# "):
            problems.append("notes.md: first line must be '# <lecture title>'")
        for heading in ("## Summary", "## Contents", "## Quick revision"):
            if heading not in notes:
                problems.append("notes.md: missing the '%s' section" % heading)
        sections = len(re.findall(r"^### ", notes, re.M))
        if sections < 2:
            problems.append("notes.md: needs at least 2 topic sections ('### ...')")
        found = LINK.findall(notes)
        links = len(found)
        if has_links:
            for label, url in found:
                check_link(label, url, meta, "notes.md", problems)
            want = max(3, int(minutes / 4))
            if links < want:
                problems.append("notes.md: only %d timestamp links; a %d-minute lecture needs at least %d"
                                % (links, minutes, want))
        else:
            links = len(re.findall(r"\[(?:\d{1,2}:)?\d{1,2}:\d{2}\]", notes))
            if links < 3:
                problems.append("notes.md: add [hh:mm:ss] timestamps to the points")
        blocks = re.findall(r"^```(?:diagram|dg)[ \t]*\n(.*?)^```", notes, re.M | re.S)
        for n, block in enumerate(blocks, 1):
            try:
                diagrams.render(block)
            except diagrams.DiagramError as e:
                problems.append("notes.md diagram %d: %s (see templates/diagrams.md)" % (n, e))
        if minutes > 10 and not blocks:
            problems.append("notes.md: no diagrams. Add at least one ```diagram block for a structure, process "
                            "or comparison the lecture explains (see templates/diagrams.md)")
        if "[?]" in notes:
            print("note: notes.md has [?] marks where the captions were unclear (fine, just tell the user)")

    # flashcards.md
    cards_path = os.path.join(folder, "flashcards.md")
    cards = 0
    if not os.path.exists(cards_path):
        problems.append("flashcards.md is missing")
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from make_pdf import read_cards
        found = read_cards(cards_path)
        seen = set()
        for n, card in enumerate(found, 1):
            q, a = card["q"].strip(), card["a"].strip()
            if q.lower() in seen:
                problems.append("flashcards.md card %d: duplicate question '%s'" % (n, q[:60]))
            seen.add(q.lower())
            card_links = LINK.findall(a)
            if has_links:
                if not card_links:
                    problems.append("flashcards.md card %d: the answer needs a timestamp link" % n)
                for label, url in card_links:
                    check_link(label, url, meta, "flashcards.md card %d" % n, problems)
        cards = len(found)
        with open(cards_path, encoding="utf-8") as f:
            raw = f.read()
        if raw.count("Q:") != cards:
            problems.append("flashcards.md: %d 'Q:' lines but %d complete cards; every Q: needs an A:"
                            % (raw.count("Q:"), cards))
        if cards < 5:
            problems.append("flashcards.md: only %d cards, make at least 5" % cards)

    if problems:
        print("PROBLEMS (%d):" % len(problems))
        for p in problems:
            print("- " + p)
        sys.exit(1)
    print("OK: notes.md has %d topic sections, %d timestamp links and %d diagrams; flashcards.md has %d cards."
          % (sections, links, len(blocks) if os.path.exists(notes_path) else 0, cards))


if __name__ == "__main__":
    main()
