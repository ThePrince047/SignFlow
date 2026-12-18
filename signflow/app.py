"""Tk desktop interface. Only the main thread touches widgets."""

import tkinter as tk
from pathlib import Path
from time import monotonic
from tkinter import filedialog, messagebox, simpledialog

if __name__ == "__main__":
    # Use the same launcher when the editor runs this file directly.
    import runpy
    import sys

    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    runpy.run_path(str(root / "main.py"), run_name="__main__")
    raise SystemExit

from PIL import Image, ImageTk

from .alphabet import Alphabet, Hold
from .camera import EDGES, Camera
from .gestures import gesture
from .vision import ROOT
from .words import Vocabulary

BG = "#101723"
PANEL = "#1a2637"
INK = "#f3f7ff"
MUTED = "#acbfd5"
MINT = "#6de6bb"
SURFACE = "#2b3d54"


def label(parent, text, size=11, color=INK, **kwargs):
    return tk.Label(
        parent,
        text=text,
        font=("Segoe UI", size, "bold" if size > 11 else "normal"),
        bg=parent["bg"],
        fg=color,
        anchor="w",
        justify="left",
        **kwargs,
    )


def button(parent, text, command, primary=False):
    return tk.Button(
        parent,
        text=text,
        command=command,
        font=("Segoe UI", 10, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=8,
        cursor="hand2",
        bg=MINT if primary else SURFACE,
        fg=BG if primary else INK,
        activebackground="#bcf7df",
        activeforeground=BG,
    )


class App(tk.Tk):
    def __init__(self, index):
        super().__init__()
        self.title("Signflow  |  Indian Sign Language")
        self.configure(bg=BG, padx=22, pady=18)
        self.index = index
        self.camera = None
        self.alphabet = Alphabet(Path(__file__).with_name("letters.npz"))
        self.words = Vocabulary(ROOT / "personal.npz")
        self.frames = []
        self.recording = False
        self.hold = Hold()
        self.mode = "Letters"
        self.last_time = None
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", pady=(0, 16))
        label(header, "Signflow", 22, MINT).pack(side="left")
        label(header, "Indian Sign Language   /   Live transcription", 11, MUTED).pack(
            side="left", padx=18
        )
        self.toggle = button(header, "Start camera", self.switch)
        self.toggle.pack(side="right")
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.preview = tk.Canvas(
            left, width=640, height=460, bg="#080e17", highlightthickness=0
        )
        self.preview.pack(fill="both", expand=True)
        self.picture = self.preview.create_image(320, 230)
        self.notice = self.preview.create_text(
            320,
            230,
            text="Start camera to begin",
            fill=MUTED,
            width=540,
            justify="center",
            font=("Segoe UI", 13),
        )
        self.status = label(left, "Camera off", 11, MUTED)
        self.status.pack(fill="x", pady=(10, 0))
        side = tk.Frame(body, bg=PANEL, padx=18, pady=16)
        side.pack(side="right", fill="y", padx=(16, 0))
        modes = tk.Frame(side, bg=PANEL)
        modes.pack(fill="x")
        self.tabs = {}
        for name in ("Letters", "Greetings", "Gestures"):
            tab = button(modes, name, lambda m=name: self.select(m))
            tab.pack(side="left", expand=True, fill="x", padx=2)
            self.tabs[name] = tab
        self.result = label(side, "—", 21, MINT, wraplength=310)
        self.result.pack(fill="x", pady=(8, 0))
        self.tip = label(side, "", 10, MUTED, wraplength=310)
        self.tip.pack(fill="x", pady=(4, 10))
        self.controls = tk.Frame(side, bg=PANEL)
        self.controls.pack(fill="x")
        self.record_button = button(self.controls, "Record sign", self.capture, True)
        self.teach = button(self.controls, "Teach last", self.teach_last)
        self.pause = button(self.controls, "Pause typing", self.pause_letters)
        self.pair_only = tk.BooleanVar(value=False)
        self.pair_check = tk.Checkbutton(
            self.controls,
            text="Two hands only",
            variable=self.pair_only,
            command=self.reset_hold,
            bg=PANEL,
            fg=INK,
            selectcolor=BG,
            activebackground=PANEL,
            activeforeground=MINT,
            font=("Segoe UI", 10),
        )
        self.paused = False
        label(side, "Transcript", 13).pack(fill="x", pady=(14, 6))
        self.text = tk.Text(
            side,
            width=28,
            height=5,
            wrap="word",
            font=("Segoe UI", 13),
            bg=BG,
            fg=INK,
            insertbackground=MINT,
            relief="flat",
            padx=10,
            pady=10,
            undo=True,
        )
        self.text.pack(fill="both", expand=True)
        for actions in [
            [
                ("Space", lambda: self.append(" ")),
                ("Backspace", self.backspace),
                ("Clear", lambda: self.text.delete("1.0", "end")),
            ],
            [
                ("Copy", self.copy_text),
                ("Save text", self.save),
                ("Sign list", self.guide),
            ],
        ]:
            row = tk.Frame(side, bg=PANEL)
            row.pack(fill="x", pady=(8, 0))
            for name, action in actions:
                button(row, name, action).pack(
                    side="left", expand=True, fill="x", padx=2
                )
        self.select("Letters")
        self.bind(
            "<F2>",
            lambda e: (
                self.capture()
                if self.mode == "Greetings"
                else self.mode == "Letters" and self.pause_letters()
            ),
        )
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(30, self.tick)

    def select(self, mode):
        self.mode = mode
        self.reset_hold()
        self.recording = False
        self.frames = []
        self.result.config(text="—")
        for name, tab in self.tabs.items():
            tab.config(
                bg=MINT if name == mode else SURFACE, fg=BG if name == mode else INK
            )
        for widget in (self.pause, self.pair_check, self.record_button, self.teach):
            widget.pack_forget()
        if mode == "Letters":
            self.tip.config(
                text="Hold a letter for 0.75 s. Lower both hands briefly to repeat it. F2 pauses typing."
            )
            self.pause.pack(side="left", fill="x", expand=True)
            self.pair_check.pack(side="right", padx=(6, 0))
        elif mode == "Gestures":
            self.tip.config(
                text="Show upright hands to see common gestures. These labels stay out of your transcript."
            )
        else:
            self.tip.config(
                text="Press F2 to start and end one sign. Use Teach last to label that recording."
            )
            self.record_button.config(text="Record sign")
            self.record_button.pack(side="left", expand=True, fill="x")
            self.teach.pack(side="right", padx=(6, 0))

    def switch(self):
        if self.camera:
            self.camera.stop.set()
            self.toggle.config(state="disabled")
            self.recording = False
            self.record_button.config(text="Record sign")
            return
        self.camera = Camera(self.index)
        self.camera.start()
        self.toggle.config(text="Stop camera")
        self.reset_hold()

    def reset_hold(self):
        self.hold = Hold()
        self.last_pair = float("-inf")

    def tick(self):
        try:
            cam = self.camera
            if cam is None:
                return
            if not cam.is_alive():
                self.camera = None
                self.toggle.config(text="Start camera", state="normal")
                self.preview.itemconfig(self.picture, image="")
                self.preview.itemconfig(self.notice, text=cam.error or "Camera off")
                self.status.config(text="Camera off")
                self.result.config(text="—")
                self.recording = False
                self.record_button.config(text="Record sign")
                return
            packet = cam.latest
            if packet is None:
                self.preview.itemconfig(self.notice, text=cam.status)
                return
            now, rgb, hands = packet
            if now == self.last_time:
                return
            self.last_time = now
            w, h = self.preview.winfo_width(), self.preview.winfo_height()
            image = Image.fromarray(rgb)
            image.thumbnail((w, h))
            self.photo = ImageTk.PhotoImage(image)
            self.preview.coords(self.picture, w // 2, h // 2)
            self.preview.itemconfig(self.picture, image=self.photo)
            self.preview.itemconfig(self.notice, text="")
            self.status.config(
                text=f"Camera {self.index}     •     {len(hands)} hands detected     •     Local processing"
            )
            if self.mode == "Letters":
                self.read_letter(hands, now)
            elif self.mode == "Gestures":
                self.result.config(text=" / ".join(map(gesture, hands)) or "—")
            elif self.recording:
                self.frames.append(hands)
                elapsed = now - self.started
                self.result.config(text=f"Recording  {elapsed:.1f} s")
                if elapsed >= 5:
                    self.capture()
        finally:
            self.after(25, self.tick)

    def read_letter(self, hands, now):
        if len(hands) == 2:
            self.last_pair = now
        elif now - self.last_pair < 0.22:
            # Ignore brief tracking loss without committing a partial pose.
            self.result.config(text="Finding hands…")
            return
        if self.pair_only.get() and len(hands) < 2:
            sign = ""
            display = "Show both hands"
        else:
            sign = self.alphabet.predict(hands)
            display = sign or ("Uncertain" if len(hands) else "—")
        self.result.config(text=display)
        if not self.paused:
            self.append(self.hold.update(sign, now))

    def capture(self):
        if not self.camera or self.camera.latest is None:
            self.result.config(text="Start camera first")
            return
        if not self.recording:
            self.started = monotonic()
            self.frames = []
            self.recording = True
            self.record_button.config(text="Finish sign")
            return
        self.recording = False
        self.record_button.config(text="Record sign")
        try:
            sign = self.words.predict(self.frames)
        except ValueError:
            sign = ""
        self.result.config(text=sign or "Try again")
        if sign:
            prefix = (
                " "
                if self.text.get("1.0", "end-1c")
                and not self.text.get("end-2c", "end-1c").isspace()
                else ""
            )
            self.append(prefix + sign + " ")

    def teach_last(self):
        if self.recording or not self.frames:
            messagebox.showinfo("Teach a sign", "Finish recording a sign first.")
            return
        name = simpledialog.askstring(
            "Teach a sign", "Word or phrase for this recording (up to 40 characters)"
        )
        if not name or not name.strip():
            return
        name = name.strip()
        if len(name) > 40:
            messagebox.showerror("Label too long", "Use up to 40 characters.")
            return
        try:
            self.words.teach(name, self.frames)
            self.result.config(text="Sign saved")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not save sign", str(exc))

    def pause_letters(self):
        self.paused = not self.paused
        self.reset_hold()
        self.pause.config(text="Resume typing" if self.paused else "Pause typing")

    def append(self, value):
        if value:
            self.text.insert("end", value)
            self.text.see("end")

    def backspace(self):
        self.text.delete("end-2c", "end-1c")

    def copy_text(self):
        self.clipboard_clear()
        self.clipboard_append(self.text.get("1.0", "end-1c"))

    def save(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text", "*.txt")]
        )
        if path:
            try:
                Path(path).write_text(self.text.get("1.0", "end-1c"), encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Save failed", str(exc))

    def guide(self):
        import string

        window = tk.Toplevel(self, bg=BG, padx=18, pady=16)
        window.title("ISL reference")
        label(window, "Fingerspelling  /  reference poses", 15, MINT).pack(anchor="w")
        grid = tk.Frame(window, bg=BG)
        grid.pack(pady=10)
        canvas = tk.Canvas(
            window, width=450, height=230, bg=PANEL, highlightthickness=0
        )
        canvas.pack()

        def show(letter):
            canvas.delete("all")
            points = self.alphabet.example(letter)[:, :, :2] * [1, 0.75]
            low = points.min(axis=(0, 1))
            high = points.max(axis=(0, 1))
            points = (points - (low + high) / 2) * min(
                [370, 190] / (high - low + 0.001)
            ) + [225, 115]
            canvas.create_text(
                28, 28, text=letter, fill=INK, font=("Segoe UI", 20, "bold")
            )
            for hand, color in zip(points, (MINT, "#fbbd79")):
                for a, b in EDGES:
                    canvas.create_line(*hand[a], *hand[b], width=3, fill=color)
                for x, y in hand:
                    canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=INK, outline="")

        for i, letter in enumerate(string.ascii_uppercase):
            key = button(grid, letter, lambda value=letter: show(value))
            key.config(width=2, padx=5)
            key.grid(row=i // 13, column=i % 13, padx=1, pady=1)
        show("A")
        names = sorted(set(self.words.labels) | set(self.words.personal))
        label(window, "Isolated signs", 13).pack(anchor="w", pady=(14, 4))
        label(window, "  •  ".join(names), 10, MUTED, wraplength=450).pack(anchor="w")

    def close(self):
        if self.camera:
            self.camera.stop.set()
            if self.camera.ident is not None:
                self.camera.join(timeout=1)
        self.destroy()
