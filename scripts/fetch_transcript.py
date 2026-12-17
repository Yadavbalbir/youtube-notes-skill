#!/usr/bin/env python3
"""Fetch a YouTube lecture's captions and split them into timestamped parts.

Usage:
  python3 fetch_transcript.py "<VIDEO_LINK>" [--out DIR] [--lang CODE]
  python3 fetch_transcript.py --from-file transcript.txt [--url "<VIDEO_LINK>"] [--title "..."]

Writes DIR/meta.json and DIR/transcript/part-NN.md, then prints a summary.
Needs yt-dlp for links (not for --from-file). Python 3.8+, standard library only.
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

PART_SECONDS = 900   # one transcript part = 15 minutes of video
BLOCK_SECONDS = 30   # one timestamped line = about 30 seconds of speech
GAP_SECONDS = 90     # silence in the captions longer than this is reported as a gap


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def hms(seconds):
    s = int(seconds)
    return "%02d:%02d:%02d" % (s // 3600, (s % 3600) // 60, s % 60)


def find_ytdlp():
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    local = os.path.expanduser("~/.local/bin/yt-dlp")   # uv / pipx install here
    if os.path.exists(local):
        return [local]
    probe = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"],
                           capture_output=True, text=True)
    if probe.returncode == 0:
        return [sys.executable, "-m", "yt_dlp"]
    return None


def video_id_from_url(url):
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


def slugify(text, fallback):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:60].strip("-") or fallback


# ---------- caption choice ----------

def spoken_language(info):
    """Language of the original audio track. YouTube auto-dubs videos into many
    languages, so info["language"] alone is not enough: the original track is
    the audio format whose note says "original"."""
    for f in info.get("formats") or []:
        if f.get("acodec") not in (None, "none") and "original" in (f.get("format_note") or "") \
                and f.get("language"):
            return f["language"].split("-")[0]
    return (info.get("language") or "").split("-")[0]


def pick_track(info, want=None):
    """Return (language_code, is_auto) for the best caption track, or (None, None).

    Order: captions the creator uploaded (spoken language, then English), then
    YouTube's speech recognition of the original audio ("<lang>-orig"). Tracks
    made for auto-dubbed audio or machine-translated captions come last."""
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}
    auto = info.get("automatic_captions") or {}
    lang = spoken_language(info)

    def match(tracks, code):
        if not code:
            return None
        if code in tracks:
            return code
        for k in sorted(tracks):
            if k.split("-")[0] == code and not k.endswith("-orig"):
                return k
        return None

    if want:
        hit = match(manual, want)
        if hit:
            return hit, False
        for code in (want + "-orig", want):
            if code in auto:
                return code, True
    for code in (lang, "en"):
        hit = match(manual, code)
        if hit:
            return hit, False
    if manual:
        return sorted(manual)[0], False
    for code in (lang + "-orig" if lang else "", lang, "en-orig", "en"):
        if code and code in auto:
            return code, True
    origs = sorted(k for k in auto if k.endswith("-orig"))
    if origs:
        return origs[0], True
    return None, None


# ---------- parsers: each returns [(start_seconds, text), ...] ----------

def parse_json3(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs:
            continue
        text = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
        if text:
            out.append((ev.get("tStartMs", 0) / 1000.0, text))
    return out


VTT_TIME = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})\.(\d{3})\s*-->")


def parse_vtt(path):
    out, last = [], None
    start = None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            m = VTT_TIME.match(line)
            if m:
                h, mi, s, ms = m.groups()
                start = int(h or 0) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000.0
                continue
            if start is None or not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
                continue
            text = re.sub(r"<[^>]+>", "", line).strip()
            if text and text != last:   # auto captions repeat the previous line
                out.append((start, text))
                last = text
    return out


STAMP = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\b\s*(.*)$")
SPOKEN_DURATION = re.compile(r"^\d+\s+(second|seconds|minute|minutes|hour|hours)(,\s*\d+\s+\w+)*$", re.I)


def parse_pasted(path):
    """Text copied from YouTube's 'Show transcript' panel."""
    out, current = [], None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or SPOKEN_DURATION.match(line):
                continue
            m = STAMP.match(line)
            if m:
                h, mi, s, rest = m.groups()
                current = int(h or 0) * 3600 + int(mi) * 60 + int(s)
                if rest.strip():
                    out.append((current, rest.strip()))
                continue
            if current is not None:
                out.append((current, line))
    return out


# ---------- output ----------

def find_gaps(entries, duration):
    """Stretches of the video with no captions (often code typed in silence,
    or speech the auto-captions missed)."""
    times = [t for t, _ in entries]
    edges = [0.0] + times + ([float(duration)] if duration else [])
    gaps = []
    for a, b in zip(edges, edges[1:]):
        if b - a > GAP_SECONDS:
            gaps.append([hms(a), hms(b)])
    return gaps


def to_blocks(entries):
    blocks, start, words = [], None, []
    for t, text in entries:
        if start is None:
            start = t
        elif t - start >= BLOCK_SECONDS and words:
            blocks.append((start, " ".join(words)))
            start, words = t, []
        words.append(text)
    if words:
        blocks.append((start, " ".join(words)))
    return [(t, re.sub(r"\s+", " ", x).strip()) for t, x in blocks]


def write_parts(blocks, out_dir):
    tdir = os.path.join(out_dir, "transcript")
    os.makedirs(tdir, exist_ok=True)
    for old in glob.glob(os.path.join(tdir, "part-*.md")):
        os.remove(old)
    groups = {}
    for t, text in blocks:
        groups.setdefault(int(t // PART_SECONDS), []).append((t, text))
    keys = sorted(groups)
    files = []
    for n, key in enumerate(keys, 1):
        rows = groups[key]
        name = "part-%02d.md" % n
        with open(os.path.join(tdir, name), "w", encoding="utf-8") as f:
            f.write("# Part %d of %d (%s to %s)\n\n" % (n, len(keys), hms(rows[0][0]), hms(rows[-1][0])))
            for t, text in rows:
                f.write("[%s] %s\n" % (hms(t), text))
        files.append("transcript/" + name)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", help="YouTube video link")
    ap.add_argument("--out", help="output folder (default: ./youtube-notes/<video-title>)")
    ap.add_argument("--lang", help="caption language to prefer, e.g. en or hi")
    ap.add_argument("--from-file", help="use a transcript pasted from YouTube's 'Show transcript' panel")
    ap.add_argument("--url", dest="url_opt", help="video link to use with --from-file")
    ap.add_argument("--title", help="lecture title to use with --from-file")
    args = ap.parse_args()
    url = args.url or args.url_opt

    meta = {"url": url or "", "video_id": video_id_from_url(url), "title": args.title or "",
            "channel": "", "duration_seconds": 0}

    if args.from_file:
        entries = parse_pasted(args.from_file)
        if not entries:
            die("no timestamped lines found in %s. Copy the transcript with its timestamps." % args.from_file)
        meta.update(captions="pasted transcript", caption_language="")
        meta["duration_seconds"] = int(entries[-1][0]) + 30
    else:
        if not url:
            die("give a YouTube link, or --from-file with a pasted transcript.")
        ytdlp = find_ytdlp()
        if not ytdlp:
            die("yt-dlp is not installed. Install it (see AGENTS.md, step 1) and run this again.")
        r = subprocess.run(ytdlp + ["-J", "--skip-download", "--no-playlist", "--no-warnings", url],
                           capture_output=True, text=True)
        if r.returncode != 0:
            die("yt-dlp could not read the video:\n" + (r.stderr or r.stdout).strip()[-1500:])
        info = json.loads(r.stdout)
        meta.update(video_id=info.get("id") or meta["video_id"], title=args.title or info.get("title") or "",
                    channel=info.get("channel") or info.get("uploader") or "",
                    duration_seconds=int(info.get("duration") or 0))
        code, is_auto = pick_track(info, args.lang)
        if not code:
            die("NO_CAPTIONS: this video has no captions. Ask the user to open the video on YouTube, "
                "click '...more' then 'Show transcript', copy it into transcript.txt, and run again with "
                "--from-file transcript.txt --url \"%s\"." % url)
        tmp = tempfile.mkdtemp(prefix="youtube-notes-")
        try:
            r = subprocess.run(ytdlp + ["--skip-download", "--no-playlist", "--no-warnings",
                                        "--write-auto-subs" if is_auto else "--write-subs",
                                        "--sub-langs", code, "--sub-format", "json3/vtt/best",
                                        "-o", os.path.join(tmp, "sub.%(ext)s"), url],
                               capture_output=True, text=True)
            files = glob.glob(os.path.join(tmp, "sub.*"))
            if r.returncode != 0 or not files:
                die("could not download captions (%s):\n%s" % (code, (r.stderr or r.stdout).strip()[-1500:]))
            path = files[0]
            entries = parse_json3(path) if path.endswith(".json3") else parse_vtt(path)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if not entries:
            die("the caption file was empty.")
        meta.update(captions="auto-generated" if is_auto else "uploaded by the creator",
                    caption_language=code)

    vid = meta["video_id"]
    meta["title"] = meta["title"] or "Lecture"
    meta["link_pattern"] = ("https://www.youtube.com/watch?v=%s&t={seconds}s" % vid) if vid else ""
    meta["duration"] = hms(meta["duration_seconds"])
    out_dir = args.out or os.path.join("youtube-notes", slugify(meta["title"], vid or "lecture"))
    os.makedirs(out_dir, exist_ok=True)
    meta["parts"] = write_parts(to_blocks(entries), out_dir)
    meta["gaps"] = find_gaps(entries, meta["duration_seconds"])
    meta["fetched_at"] = datetime.date.today().isoformat()
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    words = sum(len(x.split()) for _, x in entries)
    print("OK")
    print("folder:   " + out_dir)
    print("title:    " + meta["title"])
    print("duration: " + meta["duration"])
    print("captions: %s %s" % (meta["captions"], meta.get("caption_language", "")))
    print("words:    %d" % words)
    print("parts:    %d (read every one, in order)" % len(meta["parts"]))
    for p in meta["parts"]:
        print("  " + os.path.join(out_dir, p))
    if meta["gaps"]:
        print("gaps:     no captions for " + ", ".join("%s to %s" % (a, b) for a, b in meta["gaps"]))
        print("          (tell the user these parts are not in the notes)")
    if meta["link_pattern"]:
        print("links:    " + meta["link_pattern"])
    else:
        print("links:    none (no video link given), write plain [hh:mm:ss] timestamps")


if __name__ == "__main__":
    main()
