"""Shared colors and controls."""

import tkinter as tk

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
