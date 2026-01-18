# French Flashcards (Tkinter)

A small desktop flashcard app to practice French ↔ English words.

## Features
- Auto-flips cards (pause/resume with **Space**)
- Marks words as **known** and saves your progress to `progress.json`
- Keyboard shortcuts + reset option
- Works offline

## Run
```bash
python app.py
```

## Controls
- ✅ **Right Arrow** / **D**: mark known
- ❌ **Left Arrow** / **A**: keep word (next)
- **Space**: pause/resume auto mode
- **R**: reset progress
- **Esc**: quit

## Data
- Base deck: `data/french_words.csv` (kept read-only)
- Progress: `progress.json` (auto-created; ignored by git)
