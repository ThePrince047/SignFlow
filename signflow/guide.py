"""Offline lessons for beginners. The camera stays off until explicitly started."""

import string
import tkinter as tk
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageTk

from .camera import EDGES
from .ui import BG, INK, MINT, MUTED, PANEL, SURFACE, button, label

EXAMPLES = Path(__file__).with_name("examples")

GREETINGS = {
    "Hello": "Start a conversation. Watch the hand approach the face and move away.",
    "How are you": "Ask how someone is doing. Follow both hands through the entire question.",
    "Alright": "Give a short reply. Watch the fingers and the direction of the palm.",
    "Thank you": "Express gratitude. Notice where the motion begins and ends.",
    "Pleased": "Share a positive feeling. Copy the hand position relative to the chest.",
    "Good Morning": "Greet someone in the morning. Copy both parts as one sign.",
    "Good afternoon": "Use after midday. Watch the change in hand position.",
    "Good evening": "Greet someone in the evening. Compare the ending with Good night.",
    "Good night": "Say good night before leaving. Follow the movement all the way to rest.",
}

GESTURES = {
    "Open hand": "Face your palm toward the camera. Spread your thumb and extend all four fingers upward.",
    "Fist": "Curl all four fingers into your palm and tuck your thumb across them.",
    "Peace": "Raise your index and middle fingers in a V. Fold the remaining fingers and thumb.",
    "Pointing": "Extend just your index finger upward. Fold your thumb across the other fingers.",
    "Thumbs up": "Close your fingers into a fist and point your thumb up.",
    "OK": "Touch the tips of your thumb and index finger to form a circle. Extend the other fingers upward.",
    "Rock on": "Raise the index and little finger. Curl the middle and ring fingers down.",
    "Pinky promise": "Extend your little finger upward and fold your other fingers and thumb.",
}

DIALOGUES = {
    "At lunch": [
        ("You", "Water"),
        ("You", "Please"),
        ("Friend", "Alright"),
        ("You", "Thank you"),
    ],
    "Saying goodbye": [("You", "Good night"), ("Friend", "Bye bye")],
    "Checking in": [
        ("You", "Hello"),
        ("Friend", "How are you"),
        ("You", "Alright"),
        ("You", "Thank you"),
    ],
    "Before work": [
        ("You", "Good Morning"),
        ("Friend", "Good Morning"),
        ("You", "How are you"),
        ("Friend", "Alright"),
    ],
    "At the door": [
        ("You", "Good evening"),
        ("Friend", "Hello"),
        ("You", "How are you"),
        ("Friend", "Alright"),
    ],
}


class Guide(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app, bg=BG, padx=18, pady=16)
        self.app = app
        self.title("Signflow   /   Learn signs")
        self.clip = None
        self.timer = None
        self.paused = False
        self.slow = tk.BooleanVar(self, value=False)
        self.sequence = None
        self.photo = None
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Unmap>", self.on_hide)
        self.bind("<Map>", self.on_show)
        self.categories = {}
        label(self, "Learn signs", 19, MINT).pack(anchor="w")
        tabs = tk.Frame(self, bg=BG)
        tabs.pack(fill="x", pady=10)
        for title in ("Greetings", "Conversation", "Everyday", "Letters", "Gestures"):
            key = button(tabs, title, lambda t=title: self.category(t))
            key.pack(side="left", padx=2)
            self.categories[title] = key
        content = tk.Frame(self, bg=BG)
        content.pack(fill="both", expand=True)
        sidebar = tk.Frame(content, bg=PANEL)
        sidebar.pack(side="left", fill="y", padx=(0, 12))
        scroll = tk.Scrollbar(sidebar)
        scroll.pack(side="right", fill="y")
        self.items = tk.Listbox(
            sidebar,
            width=19,
            height=15,
            exportselection=False,
            bd=0,
            highlightthickness=0,
            bg=PANEL,
            fg=INK,
            selectbackground=MINT,
            selectforeground=BG,
            font=("Segoe UI", 12),
            yscrollcommand=scroll.set,
        )
        scroll.config(command=self.items.yview)
        self.items.pack(fill="both", expand=True)
        self.items.bind("<<ListboxSelect>>", self.choose)
        detail = tk.Frame(content, bg=BG)
        detail.pack(side="left", fill="both", expand=True)
        self.heading = label(detail, "", 15)
        self.heading.pack(fill="x")
        self.canvas = tk.Canvas(
            detail, width=480, height=270, bg=PANEL, highlightthickness=0
        )
        self.canvas.pack(pady=8)
        self.hint = label(detail, "", 11, MUTED, wraplength=475, height=3)
        self.hint.pack(fill="x")
        self.actions = tk.Frame(detail, bg=BG)
        self.actions.pack(fill="x", pady=6)
        self.play = button(self.actions, "Pause", self.toggle)
        self.replay = button(self.actions, "Replay", self.restart)
        self.slow_key = tk.Checkbutton(
            self.actions,
            text="Half speed",
            variable=self.slow,
            bg=BG,
            fg=INK,
            selectcolor=PANEL,
            activebackground=BG,
            activeforeground=MINT,
            font=("Segoe UI", 10),
        )
        self.next_key = button(self.actions, "Next turn", self.advance)
        self.practice = button(self.actions, "Practice", self.try_sign, True)
        self.practice.pack(side="right")
        self.footer = label(self, "", 10, MUTED, wraplength=690)
        self.footer.pack(anchor="w", pady=(10, 0))
        self.category("Greetings")

    def category(self, title):
        self.tab = title
        for name, key in self.categories.items():
            key.config(
                bg=MINT if name == title else SURFACE, fg=BG if name == title else INK
            )
        entries = {
            "Greetings": GREETINGS,
            "Conversation": DIALOGUES,
            "Everyday": self.app.words.examples,
            "Letters": string.ascii_uppercase,
            "Gestures": GESTURES,
        }[title]
        self.items.delete(0, "end")
        self.items.insert("end", *entries)
        self.items.selection_set(0)
        self.choose()

    def choose(self, event=None):
        selected = self.items.curselection()
        if not selected:
            return
        self.entry = self.items.get(selected[0])
        self.turn = 0
        self.show()

    def advance(self):
        self.turn = (self.turn + 1) % len(DIALOGUES[self.entry])
        self.show()

    def show(self):
        self.stop()
        self.canvas.delete("all")
        self.sequence = None
        self.paused = False
        self.play.config(text="Pause")
        for key in (self.play, self.replay, self.slow_key, self.next_key):
            key.pack_forget()
        name = self.entry
        self.heading.config(text=name)
        self.practice.config(text="Try on camera")
        if self.tab == "Letters":
            points = self.app.alphabet.example(name)[:, :, :2] * [1, 0.75]
            low, high = points.min(axis=(0, 1)), points.max(axis=(0, 1))
            points = (points - (low + high) / 2) * min(
                [400, 220] / (high - low + 0.001)
            ) + [240, 135]
            self.draw_hands(points)
            self.hint.config(
                text=f"Use {len(points)} hand(s). Match the diagram and hold for 0.75 seconds. Lower your hands to repeat."
            )
            self.footer.config(
                text="Each color is one hand. The dots mark joints and fingertips. These diagrams approximate the reference poses."
            )
            return
        if self.tab == "Gestures":
            self.canvas.create_text(
                240,
                135,
                text=GESTURES[name],
                width=395,
                font=("Segoe UI", 17),
                justify="center",
                fill=INK,
            )
            self.hint.config(
                text="Keep your wrist visible and your fingers upright. Try one hand at a time."
            )
            self.footer.config(
                text="These everyday gestures are for hand tracking practice. They do not add ISL words to the transcript."
            )
            return
        if self.tab == "Conversation":
            turns = DIALOGUES[name]
            who, name = turns[self.turn]
            self.heading.config(
                text=f"{self.turn + 1}/{len(turns)}    {who}   •   {name}"
            )
            self.next_key.pack(side="left", padx=2)
            self.next_key.config(
                text="Next turn" if self.turn + 1 < len(turns) else "Start over"
            )
        if name in self.app.words.examples:
            self.sequence = self.app.words.examples[name]
            self.hint.config(
                text="Copy the colored hands. Use the head and shoulders as position guides. Lower your hands to finish."
            )
            self.footer.config(
                text="Motion study from Gurav et al. (2022)  •  CC BY 4.0  •  One recorded example per sign."
            )
        else:
            self.clip = cv2.VideoCapture(str(EXAMPLES / f"{name}.mp4"))
            self.hint.config(text=GREETINGS[name])
            self.footer.config(
                text="INCLUDE  •  Sridhar et al. (2020)  •  CC BY 4.0     Watch once, then copy the signer. Lower your hands between signs."
            )
        for key in (self.play, self.replay, self.slow_key):
            key.pack(side="left", padx=2)
        self.restart()

    def draw_hands(self, points):
        for hand, color in zip(points, (MINT, "#fbbd79")):
            if not np.any(hand):
                continue
            for a, b in EDGES:
                self.canvas.create_line(*hand[a], *hand[b], width=3, fill=color)
            for x, y in hand:
                self.canvas.create_oval(
                    x - 2, y - 2, x + 2, y + 2, fill=INK, outline=""
                )

    def step(self):
        self.timer = None
        if self.paused:
            return
        if self.sequence is not None:
            frame = self.sequence[self.position]
            self.canvas.delete("all")
            shoulders = frame[:2]
            nose = frame[2]
            self.canvas.create_oval(
                *(nose - [28, 35]), *(nose + [28, 35]), outline=MUTED, width=2
            )
            self.canvas.create_line(*shoulders[0], *shoulders[1], fill=MUTED, width=3)
            self.draw_hands(frame[3:].reshape(2, 21, 2))
            self.position = (self.position + 1) % len(self.sequence)
            delay = 75 if self.position else 600
        elif self.clip is not None:
            ok, image = self.clip.read()
            if not ok:
                if self.position == 0:
                    self.hint.config(text="Could not open the example video.")
                    return
                self.clip.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self.position = 0
                delay = 500
            else:
                self.position += 1
                image = cv2.resize(image, (480, 270), interpolation=cv2.INTER_AREA)
                self.photo = ImageTk.PhotoImage(
                    Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
                )
                self.canvas.delete("all")
                self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
                delay = int(1000 / (self.clip.get(cv2.CAP_PROP_FPS) or 25))
        else:
            return
        self.timer = self.after(delay * (2 if self.slow.get() else 1), self.step)

    def cancel(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def restart(self):
        self.cancel()
        self.position = 0
        if self.clip is not None:
            self.clip.set(cv2.CAP_PROP_POS_FRAMES, 0)
        self.paused = False
        self.play.config(text="Pause")
        self.step()

    def toggle(self):
        self.paused = not self.paused
        self.play.config(text="Play" if self.paused else "Pause")
        self.cancel()
        if not self.paused:
            self.step()

    def try_sign(self):
        target = self.entry
        if self.tab == "Conversation":
            target = DIALOGUES[self.entry][self.turn][1]
        if self.tab == "Letters":
            self.app.pair_only.set(len(self.app.alphabet.example(self.entry)) == 2)
        self.app.practice(
            self.tab if self.tab in ("Letters", "Gestures") else "Live", target
        )

    def on_hide(self, event):
        if event.widget == self:
            self.cancel()

    def on_show(self, event):
        if event.widget == self and self.timer is None and not self.paused:
            self.step()

    def stop(self):
        self.cancel()
        if self.clip is not None:
            self.clip.release()
            self.clip = None

    def destroy(self):
        self.stop()
        super().destroy()
