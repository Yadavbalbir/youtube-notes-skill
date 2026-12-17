# Instructions for the AI agent

The user gave you this repository and a YouTube lecture link. Turn the lecture into:

1. `notes.md`: topic-wise notes where every point links to the exact moment in the video.
2. `flashcards.txt`: question and answer cards that import straight into Anki.

Follow these steps in order. Don't skip a step, and don't make up anything the lecture doesn't say.
`TOOL` below means the folder this file is in (for example `.youtube-notes-skill`, or the skill's folder
if it was installed as a skill).
On Windows use `python` (or `py`) wherever you see `python3`.

## 1. Check yt-dlp

Run `yt-dlp --version` (also try `~/.local/bin/yt-dlp --version`). If it isn't installed, tell the user
it's needed to read the video's captions, then install it with their OK. Use the first option that works:

- `uv` is installed: `uv tool install "yt-dlp[default]"` (takes seconds, any OS)
- Windows: `winget install yt-dlp.yt-dlp`
- Apple Silicon Mac with Homebrew: `brew install yt-dlp`
- Python 3.10 or newer: `python3 -m pip install -U "yt-dlp[default]"`

On Intel Macs, `brew install yt-dlp` may compile many packages from source and take hours: avoid it there.

## 2. Fetch the captions

```
python3 TOOL/scripts/fetch_transcript.py "<VIDEO_LINK>"
```

Add `--lang hi` (or another code) only if the user asks for a language.
The script prints the output folder (`youtube-notes/<video-title>/`), the duration, the caption type,
the transcript parts and the link pattern.

- If it prints `NO_CAPTIONS`, ask the user to open the video on YouTube, click "...more" and then
  "Show transcript", and paste everything into a file. Then run it again with
  `--from-file <that file> --url "<VIDEO_LINK>"`.
- If yt-dlp fails for another reason, run `yt-dlp -U` (or upgrade it the way you installed it) and try once more.
  If it still fails, show the user the error.

## 3. Read the whole transcript

Read `meta.json`, then every file in `transcript/`, in order. Each line is `[hh:mm:ss] text`.
Read all parts before you write anything. Never write notes from part of the lecture.

If the script printed `gaps`, those parts of the video have no captions (often code typed in silence,
or speech the captions missed). Don't guess what happens there. Add a line under the summary:
`Not in the captions: 09:42 to 12:10, ...`, and tell the user at the end.

If the teacher writes code or a formula on screen without reading it out, rebuild it only from what
they say, and label it "put together from what the teacher says; the screen isn't in the captions".

Auto-generated captions mishear words. Fix a technical term only when the context makes it clear
(for example "hash map" heard as "hash mop"). If you can't tell, keep it and add `[?]`.

## 4. Write notes.md

Write `notes.md` in the output folder, following `TOOL/templates/notes-template.md`:

- `# <lecture title>`, then the video link and the duration.
- `## Summary`: 3 to 5 lines on what the lecture covers.
- `## Contents`: the topics, in lecture order.
- One `### <topic>` section per topic, in lecture order. Use short bullet points.
  End every bullet point with a timestamp link built from `link_pattern` in meta.json:
  `[12:40](https://www.youtube.com/watch?v=VIDEO_ID&t=760s)`.
  The label and `t=` must be the same moment (12:40 = 760 seconds). Use `h:mm:ss` labels past one hour.
- Keep definitions, formulas, steps and code from the lecture, in code blocks where it helps.
  Add worked examples the teacher gives.
- `## Key terms`: each term with a one-line meaning.
- `## Quick revision`: the 8 to 15 points to remember before an exam.

Write in English unless the user asks for another language. If the lecture is in Hindi or Hinglish,
still write the notes in clear English and keep the teacher's key terms.
Only use what's in the lecture. Don't add outside facts. If the teacher makes a mistake, keep what
they said and add a short note.

## 5. Write flashcards.txt

Write `flashcards.txt` in the output folder: plain text, UTF-8, one card per line,
three fields separated by a TAB: `question<TAB>answer<TAB>tag`. The first lines must be:

```
#separator:tab
#html:true
#deck:YouTube Notes::<lecture title>
#tags column:3
```

- If the user asks for a number of cards, make exactly that many. Otherwise make about one card per
  5 minutes of lecture, between 10 and 60.
- Front: one clear question. Back: a short answer (1 to 3 lines; use `<br>` for line breaks, never a real
  newline or TAB inside a field), then `<br>` and the moment it's taught:
  `<a href="https://www.youtube.com/watch?v=VIDEO_ID&t=760s">12:40</a>`.
- Tag: the topic in lowercase-with-dashes.
- Mix "what is", "why", "how does", "compare" and "what happens if" questions. No duplicates.

## 6. Check your work

```
python3 TOOL/scripts/check_output.py <the folder fetch_transcript.py printed>
```

Fix every problem it prints and run it again until it prints `OK`.

## 7. Tell the user

Keep it short:

- where `notes.md` and `flashcards.txt` are;
- how to import the cards: in Anki, File → Import → choose `flashcards.txt`.
  The note type is Basic, and Front and Back are already set. Click Import;
- to open `notes.md` with any Markdown preview (VS Code, Obsidian) so the timestamps are clickable;
- if the captions were auto-generated, say so, and mention any `[?]` spots and any gaps;
- that they can ask you questions about the lecture now, and you'll answer from the transcript with timestamps;
- that the `.youtube-notes-skill` folder (the tool) can be deleted, or kept for the next video.
