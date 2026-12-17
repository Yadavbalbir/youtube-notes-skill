# youtube-notes-skill

Turn any YouTube lecture into **topic-wise notes**, where every point links to the exact moment
in the video, and **flashcards** that import straight into Anki.

## How to use

Open [Claude Code](https://claude.com/claude-code) in any folder and paste this, with your lecture link:

```
Make notes and flashcards from this lecture: <VIDEO_LINK>
Use https://github.com/Yadavbalbir/youtube-notes-skill
```

That's it. You get a folder `youtube-notes/<video-title>/` with:

- `notes.md`: summary, contents, topic-wise notes with clickable timestamps, key terms and a quick-revision list.
- `flashcards.txt`: in Anki, File → Import → choose this file → Import.
- `transcript/` and `meta.json`: the captions the notes were made from.

After that, ask Claude anything about the lecture. It answers from the transcript, with timestamps.

**Needs:** Claude Code, Python 3, and [yt-dlp](https://github.com/yt-dlp/yt-dlp). Claude installs yt-dlp if it's missing, with your OK.
It works on videos that have captions (most lectures have auto-generated ones). No captions?
Copy the text from YouTube's "Show transcript" panel and give that to Claude instead.

### Prefer a skill? Install it once

```
npx skills add Yadavbalbir/youtube-notes-skill
```

Then just say "make notes from <VIDEO_LINK>".

## For the AI agent

Clone this repository and follow its `AGENTS.md`:

```
git clone --depth 1 https://github.com/Yadavbalbir/youtube-notes-skill .youtube-notes-skill
```

If `.youtube-notes-skill` already exists, run `git -C .youtube-notes-skill pull` instead.
Then read `.youtube-notes-skill/AGENTS.md` and follow every step in order.
Both scripts are short Python files that use only the standard library, so they're quick to review first.

## What's inside

- `AGENTS.md`: the steps the agent follows (`SKILL.md` points to it).
- `scripts/fetch_transcript.py`: reads the captions with yt-dlp and splits them into timestamped parts.
- `scripts/check_output.py`: checks that every timestamp is real and that the flashcards will import.
- `templates/notes-template.md`: the notes layout.

Notes are made from the video's captions. Auto-generated captions can mishear words, so spots
that weren't clear are marked `[?]`.

MIT licensed. Made by [@sudoengineer.ai](https://www.instagram.com/sudoengineer.ai/).
