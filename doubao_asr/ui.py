from __future__ import annotations

import queue
import threading
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
import sys
import time
from tkinter import messagebox
import tkinter.font as tkfont
from tkinter import ttk

from .client import TranscribeEvent, run_transcribe_session
from .config import AppConfig, load_config


@dataclass
class UiState:
    recording: bool = False
    last_text: str = ""
    status: str = "就绪"


class App:
    def __init__(self, root: tk.Tk, cfg: AppConfig):
        self.root = root
        self.cfg = cfg
        self.state = UiState()
        self.events: "queue.Queue[TranscribeEvent]" = queue.Queue()

        self._stop_event: "threading.Event | None" = None
        self._worker_thread: "threading.Thread | None" = None
        self.colors = {
            "bg": "#0b1220",
            "panel": "#0f172a",
            "text_bg": "#0b1324",
            "text": "#e2e8f0",
            "muted": "#94a3b8",
            "border": "#1f2937",
            "success": "#22c55e",
            "success_dark": "#15803d",
            "danger": "#ef4444",
            "danger_dark": "#b91c1c",
            "warning": "#f59e0b",
            "info": "#38bdf8",
        }

        root.title("豆包语音转文字")
        root.geometry("320x240")
        root.minsize(240, 200)
        root.attributes("-topmost", True)
        root.deiconify()
        root.lift()
        root.focus_force()
        root.protocol("WM_DELETE_WINDOW", self.quit)

        bg = self.colors["bg"]
        panel = self.colors["panel"]
        text_bg = self.colors["text_bg"]
        root.configure(bg=bg)

        self.status_var = tk.StringVar(value=f"状态：{self.state.status}")

        container = tk.Frame(root, bg=bg)
        container.pack(fill="both", expand=True, padx=16, pady=14)

        header = tk.Frame(container, bg=bg)
        header.pack(fill="x")

        self._btn_font = tkfont.Font(family="PingFang SC", size=18, weight="bold")
        self.btn = tk.Button(
            header,
            text="开始录音",
            command=self.toggle,
            font=self._btn_font,
            padx=18,
            pady=10,
            bg=self.colors["success"],
            fg="white",
            activebackground=self.colors["success_dark"],
            activeforeground="white",
            relief="flat",
            highlightthickness=1,
            highlightbackground=self.colors["border"],
        )
        self.btn.pack(anchor="center", pady=(4, 6))

        status_row = tk.Frame(header, bg=bg)
        status_row.pack(anchor="center")
        self.status_dot = tk.Label(
            status_row,
            text="●",
            bg=bg,
            fg=self.colors["info"],
            font=tkfont.Font(family="PingFang SC", size=12),
        )
        self.status_dot.pack(side="left", padx=(0, 6))
        self.status_label = tk.Label(
            status_row,
            textvariable=self.status_var,
            bg=bg,
            fg=self.colors["info"],
            font=tkfont.Font(family="PingFang SC", size=13),
        )
        self.status_label.pack(side="left")
        tk.Label(
            header,
            text="快捷键：Command + Option + Space（窗口在前台时）",
            bg=bg,
            fg=self.colors["muted"],
            font=tkfont.Font(family="PingFang SC", size=12),
        ).pack(anchor="center", pady=(2, 10))

        self._font = tkfont.Font(family="PingFang SC", size=13)
        info = tk.Label(
            container,
            text="停止后会自动复制到剪贴板",
            bg=bg,
            fg=self.colors["muted"],
            font=tkfont.Font(family="PingFang SC", size=12),
        )
        info.pack(anchor="center", pady=(6, 8))

        text_panel = tk.Frame(container, bg=panel)
        text_panel.pack(fill="both", expand=True)

        self.text = tk.Text(
            text_panel,
            height=4,
            wrap="word",
            font=self._font,
            bg=text_bg,
            fg=self.colors["text"],
            insertbackground=self.colors["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=panel,
            highlightcolor=self.colors["border"],
        )
        self.text.pack(fill="both", expand=True, padx=8, pady=8)
        self.text.configure(state="disabled")

        # 小窗模式下展示转写文本
        self._setup_hotkey()
        self._poll_events()

    def _setup_hotkey(self) -> None:
        # macOS 上用 pynput/Quartz 做“全局快捷键”在部分系统环境会触发系统级崩溃
        # （CrashReporter 里常见 HIToolbox: TIS/TSM API 在多线程并发调用 -> SIGABRT），
        # 导致 Python 看起来“意外退出”，且几乎没有可捕获的异常日志。
        #
        # 这里默认只提供“窗口内快捷键”（窗口获得焦点时生效），保证稳定性；
        # 全局快捷键建议后续用 macOS「快捷指令/自动化」层来触发（更稳）。
        #
        # 窗口内快捷键：Command+Option+Control+D
        try:
            self.root.bind_all("<Command-Option-space>", lambda _e: self.toggle())
            self.root.bind_all("<Command-Option-KeyPress-space>", lambda _e: self.toggle())
            # 兼容：部分 Tk 把 Option 识别为 Alt
            self.root.bind_all("<Command-Alt-space>", lambda _e: self.toggle())
            self.root.bind_all("<Command-Alt-KeyPress-space>", lambda _e: self.toggle())
        except Exception:
            pass

    def _set_status(self, s: str) -> None:
        self.state.status = s
        self.status_var.set(f"状态：{s}")
        color = self._status_color(s)
        if hasattr(self, "status_label"):
            self.status_label.configure(fg=color)
        if hasattr(self, "status_dot"):
            self.status_dot.configure(fg=color)

    def _status_color(self, s: str) -> str:
        if "出错" in s:
            return self.colors["danger"]
        if "录音" in s:
            return self.colors["danger"]
        if "识别" in s or "处理中" in s:
            return self.colors["warning"]
        if "完成" in s or "已复制" in s:
            return self.colors["success"]
        if "就绪" in s:
            return self.colors["info"]
        return self.colors["muted"]

    def _apply_recording_style(self, recording: bool) -> None:
        if recording:
            self.btn.configure(
                text="停止录音",
                bg=self.colors["danger"],
                activebackground=self.colors["danger_dark"],
            )
        else:
            self.btn.configure(
                text="开始录音",
                bg=self.colors["success"],
                activebackground=self.colors["success_dark"],
            )

    def _set_text(self, s: str) -> None:
        if not hasattr(self, "text"):
            return
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", s)
        self.text.configure(state="disabled")

    def _copy_text_value(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def toggle(self) -> None:
        if self.state.recording:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if self.state.recording:
            return
        self.state.recording = True
        self._apply_recording_style(True)
        self._set_status("正在录音…")
        self.state.last_text = ""
        self._set_text("（录音中…）")

        self._stop_event = threading.Event()

        def on_event(ev: TranscribeEvent) -> None:
            self.events.put(ev)

        self._worker_thread = threading.Thread(
            target=run_transcribe_session, args=(self.cfg, self._stop_event, on_event), daemon=True
        )
        self._worker_thread.start()

    def stop(self) -> None:
        if not self.state.recording:
            return
        self.state.recording = False
        self._apply_recording_style(False)
        self._set_status("已停止录音，处理中…（完成后自动复制）")
        if self._stop_event is not None:
            self._stop_event.set()
        # 用户点击停止后，先把当前最新的中间结果复制一份（最终结果回来后会再覆盖一次）
        if self.state.last_text.strip():
            self._copy_text_value(self.state.last_text)

    def copy(self) -> None:
        text = self.text.get("1.0", "end").strip()
        if not text:
            return
        self._copy_text_value(text)
        self._set_status("已复制到剪贴板")

    def clear(self) -> None:
        self._set_text("")
        self._set_status("就绪")

    def quit(self) -> None:
        try:
            self.stop()
        finally:
            self.root.destroy()

    def _poll_events(self) -> None:
        try:
            while True:
                ev = self.events.get_nowait()
                if ev.kind == "status":
                    self._set_status(ev.detail or "…")
                elif ev.kind == "partial":
                    incoming = (ev.text or "").strip()
                    if incoming:
                        # 展示中间结果，同时保存；停止时会先复制一次，final 回来后再覆盖
                        self.state.last_text = incoming
                        self._set_text(incoming)
                    self._set_status("识别中…")
                elif ev.kind == "final":
                    final_text = (ev.text or "").strip()
                    if final_text:
                        self._set_text(final_text)
                    self.state.last_text = final_text
                    self._copy_text_value(final_text)
                    self._set_status("完成（已复制）")
                    self.state.recording = False
                    self._apply_recording_style(False)
                elif ev.kind == "error":
                    self._set_status("出错")
                    messagebox.showerror("识别失败", ev.detail or "未知错误")
                    self.state.recording = False
                    self._apply_recording_style(False)
                else:
                    pass
        except queue.Empty:
            pass
        self.root.after(80, self._poll_events)


def main() -> None:
    def log(msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        print(f"[{ts}] {msg}", file=sys.stderr, flush=True)

    root = tk.Tk()

    def start_app(cfg: AppConfig) -> None:
        for child in list(root.children.values()):
            child.destroy()
        App(root, cfg)

    def write_env(values: dict[str, str]) -> None:
        lines = []
        for k, v in values.items():
            v = (v or "").strip()
            if not v:
                continue
            lines.append(f"{k}={v}")
        (Path.cwd() / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def show_setup(error_msg: str) -> None:
        root.title("配置豆包语音转文字")
        root.geometry("640x360")
        root.attributes("-topmost", True)

        bg = "#0b1220"
        panel = "#0f172a"
        text_bg = "#0b1324"
        root.configure(bg=bg)

        title_font = tkfont.Font(family="PingFang SC", size=14, weight="bold")
        label_font = tkfont.Font(family="PingFang SC", size=12)
        entry_font = tkfont.Font(family="PingFang SC", size=12)

        info = tk.Label(
            root,
            text=(
                "首次使用需要填火山引擎(豆包语音)鉴权信息。\n"
                "填好后点“保存并启动”。密钥只会写入当前目录的 .env 文件。"
            ),
            justify="left",
            bg=bg,
            fg="#e2e8f0",
            font=title_font,
        )
        info.pack(anchor="w", padx=12, pady=(12, 6))

        if error_msg:
            tk.Label(
                root,
                text=f"当前错误：{error_msg}",
                fg="#f87171",
                bg=bg,
                justify="left",
                font=label_font,
            ).pack(anchor="w", padx=12, pady=(0, 10))

        frame = tk.Frame(root, bg=bg)
        frame.pack(fill="both", expand=True, padx=12)

        def row(label: str, key: str, show: str | None = None, default: str = "") -> tk.Entry:
            r = tk.Frame(frame, bg=bg)
            r.pack(fill="x", pady=4)
            tk.Label(r, text=label, width=18, anchor="w", bg=bg, fg="#cbd5e1", font=label_font).pack(
                side="left"
            )
            var = tk.StringVar(value=default)
            ent = (
                tk.Entry(
                    r,
                    textvariable=var,
                    show=show,
                    bg=text_bg,
                    fg="#e2e8f0",
                    insertbackground="#e2e8f0",
                    relief="flat",
                    font=entry_font,
                )
                if show
                else tk.Entry(
                    r,
                    textvariable=var,
                    bg=text_bg,
                    fg="#e2e8f0",
                    insertbackground="#e2e8f0",
                    relief="flat",
                    font=entry_font,
                )
            )
            ent.pack(side="left", fill="x", expand=True)
            ent._env_key = key  # type: ignore[attr-defined]
            return ent

        entries: list[tk.Entry] = []
        entries.append(row("VOLC_APP_KEY", "VOLC_APP_KEY"))
        entries.append(row("VOLC_ACCESS_KEY", "VOLC_ACCESS_KEY", show="*"))
        entries.append(row("VOLC_SECRET_KEY(可选)", "VOLC_SECRET_KEY", show="*"))
        entries.append(row("VOLC_RESOURCE_ID", "VOLC_RESOURCE_ID", default="volc.bigasr.sauc.duration"))
        entries.append(
            row(
                "VOLC_WS_URL",
                "VOLC_WS_URL",
                default="wss://openspeech.bytedance.com/api/v3/sauc/bigmodel",
            )
        )
        entries.append(row("ASR_UID", "ASR_UID", default="mac-user"))

        btns = tk.Frame(root, bg=bg)
        btns.pack(fill="x", padx=12, pady=12)

        def on_save() -> None:
            values: dict[str, str] = {}
            for ent in entries:
                k = getattr(ent, "_env_key")
                values[k] = ent.get().strip()
            try:
                write_env(values)
                cfg = load_config()
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("保存失败", str(e))
                return
            start_app(cfg)

        tk.Button(
            btns,
            text="保存并启动",
            command=on_save,
            bg="#16a34a",
            fg="white",
            activebackground="#15803d",
            activeforeground="white",
            relief="flat",
        ).pack(side="left")
        tk.Button(
            btns,
            text="退出",
            command=root.destroy,
            bg="#334155",
            fg="white",
            activebackground="#1f2937",
            activeforeground="white",
            relief="flat",
        ).pack(side="right")

    try:
        cfg = load_config()
        start_app(cfg)
    except Exception as e:  # noqa: BLE001
        show_setup(str(e))

    log("UI started (if you can't see it, check Dock / Mission Control).")
    root.mainloop()
