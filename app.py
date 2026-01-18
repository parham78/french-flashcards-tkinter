"""
French Flashcards (Tkinter)

- Loads a base deck from data/french_words.csv
- Saves progress to progress.json (known words)
- Auto-flips after a delay, with optional auto-advance
- Keyboard shortcuts:
    ✅ Right arrow / D  -> mark as known
    ❌ Left arrow / A   -> keep (next card)
    Space              -> pause/resume auto mode
    R                  -> reset progress
    Esc                -> quit
"""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Set, Optional

import tkinter as tk
from tkinter import messagebox


# ---------- Paths ----------
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
ASSETS_DIR = APP_DIR / "assets"
BASE_DECK_PATH = DATA_DIR / "french_words.csv"
PROGRESS_PATH = APP_DIR / "progress.json"


# ---------- Model ----------
@dataclass(frozen=True)
class Card:
    french: str
    english: str


# ---------- Storage ----------
def load_cards(csv_path: Path) -> List[Card]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Deck not found: {csv_path}")
    cards: List[Card] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if "French" not in reader.fieldnames or "English" not in reader.fieldnames:
            raise ValueError("CSV must have columns: French, English")
        for row in reader:
            fr = (row.get("French") or "").strip()
            en = (row.get("English") or "").strip()
            if fr and en:
                cards.append(Card(fr, en))
    if not cards:
        raise ValueError("Deck CSV contains no usable cards.")
    return cards


def load_known(progress_path: Path) -> Set[str]:
    if not progress_path.exists():
        return set()
    try:
        data = json.loads(progress_path.read_text(encoding="utf-8"))
        known = data.get("known_french", [])
        if isinstance(known, list):
            return {str(x) for x in known}
    except Exception:
        # corrupted progress file -> ignore safely
        return set()
    return set()


def save_known(progress_path: Path, known: Set[str]) -> None:
    payload = {"known_french": sorted(known)}
    tmp = progress_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(progress_path)


# ---------- App ----------
class FlashcardApp:
    BACKGROUND_COLOR = "#B1DDC6"

    def __init__(self, root: tk.Tk, *, scale: float = 0.5) -> None:
        self.root = root
        self.scale = float(scale)

        # state
        self.timer_id: Optional[str] = None
        self.auto_mode: bool = True  # pause/resume
        self.front_side: bool = True
        self.current: Optional[Card] = None

        # data
        self.all_cards: List[Card] = load_cards(BASE_DECK_PATH)
        self.known: Set[str] = load_known(PROGRESS_PATH)
        self.to_learn: List[Card] = self._compute_to_learn()

        # UI setup
        self._build_window()
        self._build_canvas()
        self._build_buttons()
        self._build_menu()
        self._bind_keys()

        # start
        self._next_card()

    # ----- Data helpers -----
    def _compute_to_learn(self) -> List[Card]:
        filtered = [c for c in self.all_cards if c.french not in self.known]
        random.shuffle(filtered)
        return filtered

    # ----- UI -----
    def _build_window(self) -> None:
        self.root.title("French Flashcards")
        win_w, win_h = int(800 * self.scale), int(626 * self.scale)
        self.root.geometry(f"{win_w}x{win_h}")
        self.root.config(bg=self.BACKGROUND_COLOR, padx=int(50 * self.scale), pady=int(50 * self.scale))

    def _build_canvas(self) -> None:
        card_w, card_h = int(800 * self.scale), int(526 * self.scale)

        self.canvas = tk.Canvas(
            self.root,
            width=card_w,
            height=card_h,
            bg=self.BACKGROUND_COLOR,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.grid(row=0, column=0, columnspan=2, pady=int(50 * self.scale))

        self.front_img = tk.PhotoImage(file=str(ASSETS_DIR / "card_front.png")).subsample(2, 2)
        self.back_img = tk.PhotoImage(file=str(ASSETS_DIR / "card_back.png")).subsample(2, 2)
        self.canvas_image = self.canvas.create_image(card_w // 2, card_h // 2, image=self.front_img)

        self.language_text = self.canvas.create_text(
            int(420 * self.scale),
            int(100 * self.scale),
            text="",
            fill="black",
            font=("Arial", int(60 * self.scale), "bold"),
        )

        self.word_text = self.canvas.create_text(
            int(420 * self.scale),
            int(263 * self.scale),
            text="",
            fill="black",
            font=("Arial", int(70 * self.scale), "bold"),
        )

        self.stats_text = self.canvas.create_text(
            int(420 * self.scale),
            int(30 * self.scale),
            text="",
            fill="black",
            font=("Arial", int(20 * self.scale), "bold"),
        )

    def _build_buttons(self) -> None:
        self.right_img = tk.PhotoImage(file=str(ASSETS_DIR / "right.png")).subsample(2, 2)
        self.wrong_img = tk.PhotoImage(file=str(ASSETS_DIR / "wrong.png")).subsample(2, 2)

        self.right_button = tk.Button(self.root, image=self.right_img, highlightthickness=0, bd=0, command=self.mark_known)
        self.wrong_button = tk.Button(self.root, image=self.wrong_img, highlightthickness=0, bd=0, command=self.keep_word)

        self.right_button.grid(row=2, column=0, pady=int(20 * self.scale))
        self.wrong_button.grid(row=2, column=1, pady=int(20 * self.scale))

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Reset progress", command=self.reset_progress)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Pause/Resume (Space)", command=self.toggle_auto_mode)
        menubar.add_cascade(label="View", menu=view_menu)

        self.root.config(menu=menubar)

    def _bind_keys(self) -> None:
        self.root.bind("<Right>", lambda _e: self.mark_known())
        self.root.bind("<Left>", lambda _e: self.keep_word())
        self.root.bind("d", lambda _e: self.mark_known())
        self.root.bind("a", lambda _e: self.keep_word())
        self.root.bind("<space>", lambda _e: self.toggle_auto_mode())
        self.root.bind("r", lambda _e: self.reset_progress())
        self.root.bind("<Escape>", lambda _e: self.root.destroy())

    # ----- Flow -----
    def _cancel_timer(self) -> None:
        if self.timer_id is not None:
            try:
                self.root.after_cancel(self.timer_id)
            except Exception:
                pass
            self.timer_id = None

    def _update_stats(self) -> None:
        remaining = len(self.to_learn)
        total = len(self.all_cards)
        known = len(self.known)
        status = "AUTO" if self.auto_mode else "PAUSED"
        self.canvas.itemconfig(self.stats_text, text=f"{status}  |  Remaining: {remaining}  |  Known: {known}/{total}")

    def _show_front(self, card: Card) -> None:
        self.front_side = True
        self.canvas.itemconfig(self.canvas_image, image=self.front_img)
        self.canvas.itemconfig(self.language_text, fill="black", text="French")
        self.canvas.itemconfig(self.word_text, fill="black", text=card.french)

    def _show_back(self, card: Card) -> None:
        self.front_side = False
        self.canvas.itemconfig(self.canvas_image, image=self.back_img)
        self.canvas.itemconfig(self.language_text, fill="white", text="English")
        self.canvas.itemconfig(self.word_text, fill="white", text=card.english)

    def _next_card(self) -> None:
        self._cancel_timer()

        if not self.to_learn:
            self._update_stats()
            messagebox.showinfo("Done!", "You finished the deck 🎉\nUse File → Reset progress to start over.")
            return

        # pop from shuffled list to avoid immediate repeats
        self.current = self.to_learn.pop()
        self._update_stats()
        self._show_front(self.current)

        if self.auto_mode:
            self.timer_id = self.root.after(3000, self.flip)

    def flip(self) -> None:
        if not self.current:
            return
        self._cancel_timer()

        if self.front_side:
            self._show_back(self.current)
            if self.auto_mode:
                self.timer_id = self.root.after(3000, self._next_card)
        else:
            self._show_front(self.current)
            if self.auto_mode:
                self.timer_id = self.root.after(3000, self.flip)

    # ----- Actions -----
    def mark_known(self) -> None:
        """✅ Mark current word as known and move on."""
        if not self.current:
            return
        self._cancel_timer()
        self.known.add(self.current.french)
        save_known(PROGRESS_PATH, self.known)
        self.to_learn = self._compute_to_learn()
        self._next_card()

    def keep_word(self) -> None:
        """❌ Keep the word (do not mark known) and move on."""
        self._cancel_timer()
        self._next_card()

    def toggle_auto_mode(self) -> None:
        self.auto_mode = not self.auto_mode
        self._update_stats()
        self._cancel_timer()
        if self.auto_mode and self.current:
            # resume from current side
            self.timer_id = self.root.after(3000, self.flip if self.front_side else self._next_card)

    def reset_progress(self) -> None:
        self._cancel_timer()
        if messagebox.askyesno("Reset progress", "Clear all saved progress and start over?"):
            self.known = set()
            save_known(PROGRESS_PATH, self.known)
            self.to_learn = self._compute_to_learn()
            self._next_card()


def main() -> None:
    root = tk.Tk()
    FlashcardApp(root, scale=0.5)
    root.mainloop()


if __name__ == "__main__":
    main()
