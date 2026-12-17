---
name: youtube-notes-skill
description: Turn a YouTube video or lecture into topic-wise notes with clickable timestamps and flashcards, as a PDF and an HTML page. Use when the user gives a YouTube link and asks for notes, a summary, revision material or flashcards.
---

# YouTube notes

Follow `AGENTS.md` in this skill's folder, step by step. `TOOL` in that file means this skill's folder.

Short version: fetch the captions with `scripts/fetch_transcript.py`, read every transcript part,
write `notes.md` and `flashcards.md` (templates in `templates/`), run `scripts/check_output.py` until it
prints OK, then `scripts/make_pdf.py` to make `notes.pdf` and `notes.html`.
