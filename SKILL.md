---
name: youtube-notes-skill
description: Turn a YouTube video or lecture into topic-wise notes with clickable timestamps and Anki flashcards. Use when the user gives a YouTube link and asks for notes, a summary, revision material, flashcards or Anki cards.
---

# YouTube notes

Follow `AGENTS.md` in this skill's folder, step by step. `TOOL` in that file means this skill's folder.

Short version: fetch the captions with `scripts/fetch_transcript.py`, read every transcript part,
write `notes.md` (template in `templates/notes-template.md`) and `flashcards.txt` (Anki file headers),
then run `scripts/check_output.py` until it prints OK.
