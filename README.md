# youtube-notes-skill

Turn any YouTube video (a lecture, a tutorial, a talk, a podcast, an explainer) into **topic-wise notes**,
where every point links to the exact moment in the video, and **flashcards**, all in one PDF you can read, print or share. No other app needed.

## How to use

**Once:** open [Claude Code](https://claude.com/claude-code) and paste:

```
Install this skill: https://github.com/Yadavbalbir/youtube-notes-skill
```

**Then, for every video:** just give Claude the link.

```
Make notes from this video: <VIDEO_LINK>
```

Don't want to install anything? Paste the video link and this repo's link together instead:
`Make notes and flashcards from this video: <VIDEO_LINK> Use https://github.com/Yadavbalbir/youtube-notes-skill`

That's it. You get a folder `youtube-notes/<video-title>/` with:

- `notes.pdf`: handwritten-style notes on notebook paper: summary, contents, topic-wise notes with
  clickable timestamps, hand-drawn diagrams of what the speaker explains (graphs, trees, steps, arrays,
  stacks, comparisons), sticky notes for tips and common mistakes, key terms, a quick-revision checklist,
  and flashcards on a fold-to-test page.
- `notes.html`: the same notes, with flashcards you tap to reveal (works on your phone too).
- `notes.md` and `flashcards.md`: the plain-text versions.
- `transcript/` and `meta.json`: the captions the notes were made from.

After that, ask Claude anything about the video. It answers from the transcript, with timestamps.

**Needs:** Claude Code, Python 3, [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Claude installs it if it's missing, with your OK),
and Chrome, Edge or Brave for the PDF (without one you still get `notes.html`: print it to PDF from any browser).
It works on videos that have captions (most do, even if they're auto-generated). No captions?
Copy the text from YouTube's "Show transcript" panel and give that to Claude instead.

## For the AI agent

### If the user asks you to install this skill

1. Clone it into the user's personal skills folder (create `~/.claude/skills` if it's missing):

   ```
   git clone --depth 1 https://github.com/Yadavbalbir/youtube-notes-skill ~/.claude/skills/youtube-notes-skill
   ```

   If that folder already exists, update it instead: `git -C ~/.claude/skills/youtube-notes-skill pull`.
   On Windows the folder is `%USERPROFILE%\.claude\skills\youtube-notes-skill`.
2. Do step 1 of `AGENTS.md` now (check yt-dlp, install it with the user's OK), so the first video
   doesn't wait on it. Check that `python3 --version` works too.
3. Tell the user it's installed, and that from now on they only need to send a YouTube video link.
   Claude Code picks up a new skill in the same session; if it doesn't show up, run `/reload-skills`.

When the user later sends a video link, the skill's `SKILL.md` sends you to `AGENTS.md` in that folder.

### If the user gave you a video link and this repository

Clone it into the current folder and follow its `AGENTS.md`:

```
git clone --depth 1 https://github.com/Yadavbalbir/youtube-notes-skill .youtube-notes-skill
```

If `.youtube-notes-skill` already exists, run `git -C .youtube-notes-skill pull` instead.
Then read `.youtube-notes-skill/AGENTS.md` and follow every step in order.

The scripts are short Python files that use only the standard library, so they're quick to review first.

## What's inside

- `AGENTS.md`: the steps the agent follows (`SKILL.md` points to it).
- `scripts/fetch_transcript.py`: reads the captions with yt-dlp and splits them into timestamped parts.
- `scripts/check_output.py`: checks that every timestamp is real and every card is complete.
- `scripts/make_pdf.py`: builds `notes.html` and prints `notes.pdf`.
- `scripts/diagrams.py`: draws the hand-drawn diagrams (no libraries needed).
- `templates/`: the notes and flashcards layouts, and `diagrams.md` (diagram and sticky-note syntax).
- `assets/fonts/`: Kalam and Caveat handwriting fonts (SIL Open Font License, see `OFL.txt`).

Notes are made from the video's captions. Auto-generated captions can mishear words, so spots
that weren't clear are marked `[?]`.

MIT licensed. Made by [@sudoengineer.ai](https://www.instagram.com/sudoengineer.ai/).
