import math
import os
import re
import shutil
import sys
import tkinter as tk
from pathlib import Path

import requests


CURRENT_VERSION = "1.0"
VERSION_URL = "https://example.com/version.txt"
DOWNLOAD_URL = "https://example.com/app.exe"
DOWNLOAD_NAME = "new_app.exe"
BATCH_NAME = "apply_update.bat"
REQUEST_TIMEOUT = 5

BG = "#120f0d"
PANEL = "#1a1613"
DISPLAY_TOP = "#2a241f"
DISPLAY_BOTTOM = "#171310"
GOLD = "#c9a86a"
GOLD_SOFT = "#e6d1a4"
TEXT = "#f7f1e7"
MUTED = "#b8aa93"
DIGIT = "#2a221c"
DIGIT_ACTIVE = "#3a2f27"
OPERATOR = "#8d6840"
OPERATOR_ACTIVE = "#a77a48"
ACCENT = "#5f4735"
ACCENT_ACTIVE = "#7b5d45"


def log(message: str) -> None:
    print(message)


def parse_version(version: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", version)
    return tuple(int(part) for part in parts) if parts else (0,)


def is_newer_version(remote_version: str, current_version: str) -> bool:
    remote = parse_version(remote_version)
    current = parse_version(current_version)
    max_len = max(len(remote), len(current))
    remote += (0,) * (max_len - len(remote))
    current += (0,) * (max_len - len(current))
    return remote > current


def fetch_remote_version() -> str | None:
    try:
        log("Checking for update...")
        response = requests.get(VERSION_URL, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        version = response.text.strip()
        return version or None
    except requests.RequestException as exc:
        log(f"Update check skipped: {exc}")
        return None


def get_runtime_paths() -> tuple[Path | None, Path]:
    if getattr(sys, "frozen", False):
        current_executable = Path(sys.executable).resolve()
        return current_executable, current_executable.parent
    script_path = Path(__file__).resolve()
    return None, script_path.parent


def download_update(target_path: Path) -> bool:
    temp_path = target_path.with_suffix(target_path.suffix + ".part")
    try:
        log("Downloading update...")
        with requests.get(DOWNLOAD_URL, stream=True, timeout=REQUEST_TIMEOUT) as response:
            response.raise_for_status()
            with open(temp_path, "wb") as file_handle:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        file_handle.write(chunk)
        shutil.move(str(temp_path), str(target_path))
        return True
    except (OSError, requests.RequestException) as exc:
        log(f"Update download failed: {exc}")
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass
        return False


def create_update_batch(batch_path: Path, current_executable: Path, downloaded_executable: Path) -> None:
    executable_name = current_executable.name
    lines = [
        "@echo off",
        "timeout /t 3 /nobreak >nul",
        f':wait_old_process',
        f'del "{current_executable}" >nul 2>&1',
        f'if exist "{current_executable}" (',
        "    timeout /t 1 /nobreak >nul",
        "    goto wait_old_process",
        ")",
        f'copy /y "{downloaded_executable}" "{current_executable}" >nul',
        f'start "" "{current_executable}"',
        f'del "{downloaded_executable}" >nul 2>&1',
        f'(goto) 2>nul & del "%~f0"',
        f"rem Restarted {executable_name}",
    ]
    batch_path.write_text("\n".join(lines), encoding="utf-8")


def launch_update_batch(batch_path: Path) -> None:
    os.startfile(str(batch_path))


def prepare_update() -> bool:
    remote_version = fetch_remote_version()
    if not remote_version or not is_newer_version(remote_version, CURRENT_VERSION):
        if remote_version:
            log(f"No update needed. Current version: {CURRENT_VERSION}")
        return False

    current_executable, base_dir = get_runtime_paths()
    if current_executable is None:
        log(
            f"New version {remote_version} found, but auto-replace is only available for the packaged .exe."
        )
        return False

    download_target = base_dir / DOWNLOAD_NAME
    batch_target = base_dir / BATCH_NAME

    try:
        if download_target.exists():
            download_target.unlink()
        if batch_target.exists():
            batch_target.unlink()
    except OSError as exc:
        log(f"Could not clean previous update files: {exc}")

    if not download_update(download_target):
        return False

    try:
        log(f"Update available: {remote_version}. Preparing installer...")
        create_update_batch(batch_target, current_executable, download_target)
        launch_update_batch(batch_target)
        return True
    except OSError as exc:
        log(f"Update install preparation failed: {exc}")
        try:
            if download_target.exists():
                download_target.unlink()
        except OSError:
            pass
        return False


def check_for_updates_before_launch() -> None:
    try:
        updated = prepare_update()
    except Exception as exc:  # pragma: no cover - final safeguard for startup
        log(f"Unexpected updater error: {exc}")
        return

    if updated:
        log("Update triggered. Closing current app instance.")
        sys.exit(0)


class PremiumCalculator:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Premium Calculator")
        self.root.geometry("390x640")
        self.root.minsize(360, 580)
        self.root.configure(bg=BG)

        self.expression = "0"
        self.history = ""
        self.reset_on_next_digit = False

        self.history_var = tk.StringVar(value="Ready")
        self.display_var = tk.StringVar(value="0")

        self._build_ui()
        self._bind_keys()

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BG, padx=18, pady=18)
        outer.pack(fill="both", expand=True)

        card = tk.Frame(
            outer,
            bg=PANEL,
            bd=0,
            highlightthickness=1,
            highlightbackground="#30261f",
        )
        card.pack(fill="both", expand=True)

        header = tk.Frame(card, bg=PANEL, padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Classic Edition",
            fg=GOLD_SOFT,
            bg=PANEL,
            font=("Georgia", 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Modern Calculator",
            fg=MUTED,
            bg=PANEL,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        display_shell = tk.Frame(card, bg="#0f0c0a", padx=2, pady=2)
        display_shell.pack(fill="x", padx=20, pady=(4, 12))

        display = tk.Frame(display_shell, bg=DISPLAY_BOTTOM, padx=18, pady=16)
        display.pack(fill="x")

        sheen = tk.Frame(display, bg=DISPLAY_TOP, height=8)
        sheen.pack(fill="x", side="top", pady=(0, 14))

        tk.Label(
            display,
            textvariable=self.history_var,
            anchor="e",
            bg=DISPLAY_BOTTOM,
            fg=MUTED,
            font=("Segoe UI", 11),
            pady=4,
        ).pack(fill="x")

        tk.Label(
            display,
            textvariable=self.display_var,
            anchor="e",
            bg=DISPLAY_BOTTOM,
            fg=TEXT,
            font=("Georgia", 31, "bold"),
            pady=6,
        ).pack(fill="x")

        keypad = tk.Frame(card, bg=PANEL, padx=20, pady=16)
        keypad.pack(fill="both", expand=True)

        for index in range(5):
            keypad.rowconfigure(index, weight=1)
        for index in range(4):
            keypad.columnconfigure(index, weight=1)

        buttons = [
            [("AC", "accent"), ("+/-", "accent"), ("%", "accent"), ("÷", "operator")],
            [("7", "digit"), ("8", "digit"), ("9", "digit"), ("×", "operator")],
            [("4", "digit"), ("5", "digit"), ("6", "digit"), ("-", "operator")],
            [("1", "digit"), ("2", "digit"), ("3", "digit"), ("+", "operator")],
            [("0", "digit_wide"), (".", "digit"), ("=", "gold")],
        ]

        row = 0
        for line in buttons:
            col = 0
            for label, style in line:
                span = 2 if style == "digit_wide" else 1
                button = self._make_button(keypad, label, style)
                button.grid(
                    row=row,
                    column=col,
                    columnspan=span,
                    sticky="nsew",
                    padx=7,
                    pady=7,
                )
                col += span
            row += 1

        footer = tk.Label(
            card,
            text="Keyboard supported  •  Premium desktop feel",
            fg="#8e7f69",
            bg=PANEL,
            font=("Segoe UI", 9),
            pady=12,
        )
        footer.pack()

    def _make_button(self, parent: tk.Frame, label: str, style: str) -> tk.Button:
        theme = {
            "digit": (DIGIT, DIGIT_ACTIVE, TEXT),
            "digit_wide": (DIGIT, DIGIT_ACTIVE, TEXT),
            "accent": (ACCENT, ACCENT_ACTIVE, GOLD_SOFT),
            "operator": (OPERATOR, OPERATOR_ACTIVE, TEXT),
            "gold": (GOLD, "#ddb97a", "#2a2016"),
        }
        bg, active, fg = theme[style]

        return tk.Button(
            parent,
            text=label,
            command=lambda value=label: self.on_press(value),
            bg=bg,
            activebackground=active,
            fg=fg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            font=("Segoe UI Semibold", 18),
            padx=6,
            pady=18,
            highlightthickness=0,
            cursor="hand2",
        )

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<Return>", lambda _: self.on_press("="))
        self.root.bind("<BackSpace>", lambda _: self.backspace())
        self.root.bind("<Escape>", lambda _: self.clear())

    def _on_key(self, event: tk.Event) -> None:
        char = event.char
        mapping = {
            "/": "÷",
            "*": "×",
            "-": "-",
            "+": "+",
            "\r": "=",
            "%": "%",
        }
        if char.isdigit():
            self.on_press(char)
        elif char == ".":
            self.on_press(".")
        elif char in mapping:
            self.on_press(mapping[char])

    def on_press(self, value: str) -> None:
        if value in "0123456789":
            self._append_digit(value)
        elif value == ".":
            self._append_decimal()
        elif value in {"+", "-", "×", "÷"}:
            self._append_operator(value)
        elif value == "AC":
            self.clear()
        elif value == "+/-":
            self.toggle_sign()
        elif value == "%":
            self.percent()
        elif value == "=":
            self.calculate()

    def _append_digit(self, digit: str) -> None:
        if self.reset_on_next_digit or self.expression == "0":
            self.expression = digit
            self.reset_on_next_digit = False
        else:
            self.expression += digit
        self._refresh()

    def _append_decimal(self) -> None:
        if self.reset_on_next_digit:
            self.expression = "0."
            self.reset_on_next_digit = False
            self._refresh()
            return

        current = self._current_number()
        if "." not in current:
            if self.expression[-1] in "+-×÷":
                self.expression += "0."
            else:
                self.expression += "."
            self._refresh()

    def _append_operator(self, operator: str) -> None:
        if self.expression[-1] in "+-×÷":
            self.expression = self.expression[:-1] + operator
        else:
            self.expression += operator
        self.reset_on_next_digit = False
        self._refresh()

    def clear(self) -> None:
        self.expression = "0"
        self.history = ""
        self.history_var.set("Ready")
        self.reset_on_next_digit = False
        self._refresh()

    def backspace(self) -> None:
        if self.reset_on_next_digit:
            self.expression = "0"
            self.reset_on_next_digit = False
        else:
            self.expression = self.expression[:-1] or "0"
        self._refresh()

    def toggle_sign(self) -> None:
        start, current = self._last_number_span()
        if current is None:
            return
        replacement = current[1:] if current.startswith("-") else f"-{current}"
        self.expression = self.expression[:start] + replacement + self.expression[start + len(current):]
        self._refresh()

    def percent(self) -> None:
        start, current = self._last_number_span()
        if current is None:
            return
        try:
            pct = float(current) / 100
        except ValueError:
            return
        self.expression = self.expression[:start] + self._format_number(pct)
        self._refresh()

    def calculate(self) -> None:
        try:
            safe = self.expression.replace("×", "*").replace("÷", "/")
            result = eval(safe, {"__builtins__": {}}, {"math": math})
            self.history = self.expression
            self.history_var.set(self.history)
            self.expression = self._format_number(result)
            self.display_var.set(self.expression)
            self.reset_on_next_digit = True
        except ZeroDivisionError:
            self.history_var.set("Cannot divide by zero")
            self.expression = "0"
            self.display_var.set("0")
            self.reset_on_next_digit = True
        except Exception:
            self.history_var.set("Invalid expression")
            self.reset_on_next_digit = True

    def _current_number(self) -> str:
        _, number = self._last_number_span()
        return number or ""

    def _last_number_span(self) -> tuple[int, str | None]:
        match = re.search(r"(-?\d+(?:\.\d+)?)$", self.expression)
        if not match:
            return len(self.expression), None
        return match.start(), match.group(1)

    def _format_number(self, value: float) -> str:
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return f"{value:.10f}".rstrip("0").rstrip(".")

    def _refresh(self) -> None:
        self.display_var.set(self.expression)
        if not self.history:
            self.history_var.set("Ready")


def main() -> None:
    check_for_updates_before_launch()
    root = tk.Tk()
    PremiumCalculator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
