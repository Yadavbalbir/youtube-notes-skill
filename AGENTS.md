# Instructions for the AI agent

The user gave you a YouTube video link, either with this repository or after installing it as a skill.
(If they only asked you to install the skill, follow "If the user asks you to install this skill" in
`README.md` instead.) Turn the video into:

1. `notes.md`: topic-wise notes where every point links to the exact moment in the video.
2. `flashcards.md`: question and answer cards for revision.
3. `notes.pdf` and `notes.html`: both in one file, ready to read, print or share (the HTML has tap-to-reveal cards).

Follow these steps in order. Don't skip a step, and don't make up anything the video doesn't say.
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
Read all parts before you write anything. Never write notes from part of the video.

If the script printed `gaps`, those parts of the video have no captions (often code typed in silence,
or speech the captions missed). Don't guess what happens there. Add a line under the summary:
`Not in the captions: 09:42 to 12:10, ...`, and tell the user at the end.

If the speaker writes code or a formula on screen without reading it out, rebuild it only from what
they say, and label it "put together from what the speaker says; the screen isn't in the captions".

If large parts of the captions don't make sense (poor audio), say so in a "Caption quality" line under
the summary, keep only what you can read with confidence, and tell the user at the end.

Auto-generated captions mishear words. Fix a technical term only when the context makes it clear
(for example "hash map" heard as "hash mop"). If you can't tell, keep it and add `[?]`.

## 4. Write notes.md

Write `notes.md` in the output folder, following `TOOL/templates/notes-template.md`
(and `TOOL/templates/diagrams.md` for diagrams and sticky notes):

- `# <video title>`, then the video link and the duration.
- `## Summary`: 3 to 5 lines on what the video covers.
- `## Contents`: the topics, in video order.
- One `### <topic>` section per topic, in video order. Use short bullet points.
  End every bullet point with a timestamp link built from `link_pattern` in meta.json:
  `[12:40](https://www.youtube.com/watch?v=VIDEO_ID&t=760s)`.
  The label and `t=` must be the same moment (12:40 = 760 seconds). Use `h:mm:ss` labels past one hour.
- Keep definitions, formulas, steps and code from the video, in code blocks where it helps.
  Add worked examples the speaker gives.
- Draw diagrams. Wherever the speaker draws or describes a structure (a graph, tree, array, queue,
  stack), a process (the steps of an algorithm, a cycle, a pipeline) or a comparison (A vs B), add a
  ```` ```diagram ```` block right after the points it illustrates. Aim for about one diagram for
  every 2 or 3 topics, and at least one for any video over 10 minutes (in a talk or podcast, a comparison
  or the steps of the speaker's argument work well). The syntax for all types is
  in `TOOL/templates/diagrams.md`. Use the speaker's own example (their node names, values, steps),
  never a made-up one, and say what it shows in `caption:`.
- Add sticky notes (`> **Tip:** ...`, `> **Mistake:** ...`, `> **Exam tip:** ...`, `> **Example:** ...`)
  for things the speaker stresses: a warning, a common mistake, what comes in exams, a good analogy.
  About one per topic at most, each ending with its timestamp link. Also in `TOOL/templates/diagrams.md`.
- Mark the single most important phrase of a topic in `**bold**`: it prints as a yellow highlighter.
  Don't overuse it.
- `## Key terms`: each term with a one-line meaning.
- `## Quick revision`: the 8 to 15 points most worth remembering (what you'd revise before an exam or reuse later).

Write in English unless the user asks for another language. If the video is in Hindi or Hinglish,
still write the notes in clear English and keep the speaker's key terms.
Only use what's in the video. Don't add outside facts. If the speaker makes a mistake, keep what
they said and add a short note.

## 5. Write flashcards.md

Write `flashcards.md` in the output folder, following `TOOL/templates/flashcards-template.md`:
a `# Flashcards: <video title>` line, then one card per block, with a blank line between cards:

```
Q: What does level[v] tell you after BFS?
A: The shortest-path distance from s to v, in edges. [46:52](https://www.youtube.com/watch?v=VIDEO_ID&t=2812s)
```

- If the user asks for a number of cards, make exactly that many. Otherwise make about one card per
  5 minutes of video, between 10 and 60. For a short video, or captions too unclear to trust, make fewer
  (at least 5): never pad with cards the video doesn't support.
- Question: one clear question on one line. Answer: 1 to 3 short sentences on one line, ending with the
  timestamp link of the moment it's taught (same format as in the notes).
- Mix "what is", "why", "how does", "compare" and "what happens if" questions. No duplicates.

## 6. Check your work

```
python3 TOOL/scripts/check_output.py <the folder fetch_transcript.py printed>
```

Fix every problem it prints and run it again until it prints `OK`.

## 7. Make the PDF

```
python3 TOOL/scripts/make_pdf.py <the folder>
```

It writes `notes.html` and prints it to `notes.pdf` with Chrome, Edge, Chromium or Brave (headless, no window).
The notes look handwritten (notebook paper, hand-drawn diagrams, sticky notes). The PDF has the notes, then the flashcards as a two-column page: fold it along the dashed line to test yourself.
If it says the PDF was not made, tell the user to open `notes.html` in their browser and use Print → Save as PDF.

## 8. Tell the user

Keep it short:

- where `notes.pdf` is (open it first), and `notes.html` for flashcards you tap to reveal;
- that every timestamp in both files opens the video at that moment;
- if the captions were auto-generated, say so, and mention any `[?]` spots and any gaps;
- that they can ask you questions about the video now, and you'll answer from the transcript with timestamps;
- that the `.youtube-notes-skill` folder (the tool) can be deleted, or kept for the next video.
