#!/usr/bin/env python3
"""Check notes.md and flashcards.txt in a youtube-notes folder.

Usage: python3 check_output.py youtube-notes/<video-title>
Prints OK, or every problem it found (exit code 1). Fix them and run it again.
"""
import json
import os
import re
import sys

LINK = re.compile(r"\[((?:\d{1,2}:)?\d{1,2}:\d{2})\]\((https?://[^)\s]+)\)")
HREF = re.compile(r"<a href=\"(https?://[^\"]+)\">((?:\d{1,2}:)?\d{1,2}:\d{2})</a>")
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
        if "[?]" in notes:
            print("note: notes.md has [?] marks where the captions were unclear (fine, just tell the user)")

    # flashcards.txt
    cards_path = os.path.join(folder, "flashcards.txt")
    cards = 0
    if not os.path.exists(cards_path):
        problems.append("flashcards.txt is missing")
    else:
        with open(cards_path, encoding="utf-8") as f:
            lines = f.read().split("\n")
        headers = [l for l in lines if l.startswith("#")]
        for h in ("#separator:tab", "#html:true"):
            if h not in headers:
                problems.append("flashcards.txt: missing the header line '%s'" % h)
        want_fields = (3,) if "#tags column:3" in headers else (2, 3)
        seen = set()
        body_started = False
        for n, line in enumerate(lines, 1):
            if not line.strip():
                continue
            if line.startswith("#"):
                if body_started:
                    problems.append("flashcards.txt line %d: header lines must all be at the top" % n)
                continue
            body_started = True
            fields = line.split("\t")
            if len(fields) not in want_fields:
                problems.append("flashcards.txt line %d: needs question<TAB>answer<TAB>tag, found %d fields"
                                % (n, len(fields)))
                continue
            front, back = fields[0].strip(), fields[1].strip()
            if not front or not back:
                problems.append("flashcards.txt line %d: empty front or back" % n)
            if front.lower() in seen:
                problems.append("flashcards.txt line %d: duplicate card '%s'" % (n, front[:60]))
            seen.add(front.lower())
            if has_links:
                for url, label in HREF.findall(line):
                    check_link(label, url, meta, "flashcards.txt line %d" % n, problems)
            if has_links and not HREF.search(back):
                problems.append("flashcards.txt line %d: the answer needs a timestamp link" % n)
            cards += 1
        if cards < 5:
            problems.append("flashcards.txt: only %d cards, make at least 5" % cards)

    if problems:
        print("PROBLEMS (%d):" % len(problems))
        for p in problems:
            print("- " + p)
        sys.exit(1)
    print("OK: notes.md has %d topic sections and %d timestamp links; flashcards.txt has %d cards."
          % (sections, links, cards))


if __name__ == "__main__":
    main()
