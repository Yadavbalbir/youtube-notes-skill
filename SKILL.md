---
name: youtube-notes-skill
description: Turn any YouTube video (lecture, tutorial, talk, podcast) into handwritten-style notes with hand-drawn diagrams, clickable timestamps and flashcards, as a PDF and an HTML page. Use whenever the user sends a YouTube link (youtube.com or youtu.be) and wants notes, a summary, revision material or flashcards, or just pastes a YouTube link.
---

# YouTube notes

Follow `AGENTS.md` in this skill's folder, step by step. `TOOL` in that file means this skill's folder.

Short version: fetch the captions with `scripts/fetch_transcript.py`, read every transcript part,
write `notes.md` and `flashcards.md` (templates in `templates/`), run `scripts/check_output.py` until it
prints OK, then `scripts/make_pdf.py` to make `notes.pdf` and `notes.html`.
