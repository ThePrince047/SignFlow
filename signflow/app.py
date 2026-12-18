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

from PIL import Image, ImageOps, ImageTk

from .alphabet import Alphabet, Hold
from .camera import Camera
from .gestures import gesture
from .guide import Guide
from .live import LiveSigns
from .ui import BG, INK, MINT, MUTED, PANEL, SURFACE, button, label
from .vision import ROOT
from .words import Vocabulary


class App(tk.Tk):
    def __init__(self, index):
        super().__init__()
        self.title("Signflow  |  Indian Sign Language")
        self.configure(bg=BG, padx=22, pady=18)
        self.index = index
        self.learning = None
        self.camera = None
        self.alphabet = Alphabet(Path(__file__).with_name("letters.npz"))
        self.words = Vocabulary(ROOT / "personal.npz")
        self.frames = []
        self.recording = False
        self.hold = Hold()
        self.mode = "Live"
        self.last_time = None
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", pady=(0, 16))
        label(header, "Signflow", 22, MINT).pack(side="left")
        self.fill_view = True
        self.fullscreen = False
        self.header = header
        self.toggle = button(header, "Start camera", self.switch)
        self.toggle.pack(side="right")
        button(header, "Learn signs", self.guide).pack(side="right", padx=10)
        self.fit_button = button(header, "Show full frame", self.toggle_fit)
        self.fit_button.pack(side="right")
        button(header, "Full screen  F11", self.toggle_fullscreen).pack(
            side="right", padx=10
        )
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.preview = tk.Canvas(
            left, width=640, height=460, bg="#080e17", highlightthickness=0
        )
        self.preview.pack(fill="both", expand=True)
        self.preview.bind("<Double-Button-1>", self.toggle_fullscreen)
        self.preview.bind("<Configure>", self.resize_preview)
        self.bind("<F11>", self.toggle_fullscreen)
        self.bind(
            "<Escape>", lambda event: self.fullscreen and self.toggle_fullscreen()
        )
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
        self.sidebar = side
        self.body = body
        self.left = left
        side.pack(before=left, side="right", fill="y", padx=(16, 0))
        modes = tk.Frame(side, bg=PANEL)
        modes.pack(fill="x")
        self.tabs = {}
        for name in ("Live", "Letters", "Greetings", "Gestures"):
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
                ("Learn", self.guide),
            ],
        ]:
            row = tk.Frame(side, bg=PANEL)
            row.pack(fill="x", pady=(8, 0))
            for name, action in actions:
                button(row, name, action).pack(
                    side="left", expand=True, fill="x", padx=2
                )
        self.select("Live")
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

    def resize_preview(self, event):
        self.preview.coords(self.notice, event.width // 2, event.height // 2)
        self.preview.itemconfig(self.notice, width=max(1, event.width - 32))

    def toggle_fit(self):
        self.fill_view = not self.fill_view
        self.fit_button.config(
            text="Show full frame" if self.fill_view else "Fill view"
        )

    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        self.attributes("-fullscreen", self.fullscreen)
        if self.fullscreen:
            self.sidebar.pack_forget()
            self.header.pack_forget()
            self.configure(padx=0, pady=0)
            self.status.config(text="Esc to exit full screen")
        else:
            self.configure(padx=22, pady=18)
            self.header.pack(before=self.body, fill="x", pady=(0, 16))
            self.sidebar.pack(before=self.left, side="right", fill="y", padx=(16, 0))
            if self.camera is None:
                self.status.config(text="Camera off")

    def select(self, mode):
        self.target = ""
        self.mode = mode
        self.live = LiveSigns()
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
        if mode == "Live":
            self.tip.config(
                text="Raise your hands to sign. Lower them for half a second between signs. Learn signs shows each motion."
            )
            self.teach.pack(fill="x")
        elif mode == "Letters":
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
        self.live = LiveSigns()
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
            resize = ImageOps.fit if self.fill_view else ImageOps.contain
            image = resize(
                image, (max(2, w), max(2, h)), method=Image.Resampling.BILINEAR
            )
            self.photo = ImageTk.PhotoImage(image)
            self.preview.coords(self.picture, w // 2, h // 2)
            self.preview.itemconfig(self.picture, image=self.photo)
            self.preview.itemconfig(self.notice, text="")
            self.status.config(
                text=f"Camera {self.index}     •     {len(hands)} hands detected     •     Local processing"
                + (
                    f"     •     {self.result['text']}     •     Esc to exit"
                    if self.fullscreen
                    else ""
                )
            )
            if self.mode == "Live":
                self.read_live(hands, now)
            elif self.mode == "Letters":
                self.read_letter(hands, now)
            elif self.mode == "Gestures":
                poses = list(map(gesture, hands))
                self.result.config(text=" / ".join(poses) or "—")
                if self.target in poses:
                    self.feedback(self.target)
            elif self.recording:
                self.frames.append(hands)
                elapsed = now - self.started
                self.result.config(text=f"Recording  {elapsed:.1f} s")
                if elapsed >= 5:
                    self.capture()
        finally:
            self.after(25, self.tick)

    def read_live(self, hands, now):
        frames = self.live.update(hands, now)
        if frames is not None:
            self.frames = frames
            self.translate()
        elif self.live.start is not None:
            self.result.config(text="Signing…")
        elif self.result["text"] == "Signing…":
            self.result.config(text="Try again")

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
            letter = self.hold.update(sign, now)
            if self.target and letter:
                self.feedback(letter)
            elif not self.target:
                self.append(letter)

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
        self.translate()

    def translate(self):
        try:
            sign = self.words.predict(
                self.frames, greetings_only=self.mode == "Greetings"
            )
        except ValueError:
            sign = ""
        self.result.config(text=sign or "Try again")
        if self.target:
            self.feedback(sign)
            return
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
        if self.learning is None or not self.learning.winfo_exists():
            self.learning = Guide(self)
        self.learning.deiconify()
        self.learning.lift()
        return self.learning

    def feedback(self, sign):
        message = "Matched" if sign == self.target else "Try again"
        self.tip.config(
            text=f"{message}  •  Practicing {self.target}. Select a mode to exit practice."
        )

    def practice(self, mode, target):
        self.select(mode)
        self.target = target
        self.tip.config(
            text=f"Practicing {target}. Lower your hands after signing. Select a mode to exit practice."
        )
        if mode == "Letters" and self.paused:
            self.pause_letters()
        if self.learning is not None and self.learning.winfo_exists():
            self.learning.withdraw()
        if self.camera is None:
            self.switch()

    def close(self):
        if self.camera:
            self.camera.stop.set()
            if self.camera.ident is not None:
                self.camera.join(timeout=1)
        self.destroy()
