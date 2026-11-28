"""
aven_controller.py
================================================================
AVEN CENTRAL CONTROLLER — The Shared Brain
================================================================
"""

import sys
import subprocess
import threading
import time
from datetime import datetime

import requests
import psutil

from PySide6.QtCore import QObject, Signal, QTimer

# ================================================================
# CONFIG
# ================================================================
LM_STUDIO_BASE_URL = "http://127.0.0.1:1234/v1"
LM_STUDIO_CHAT_URL = f"{LM_STUDIO_BASE_URL}/chat/completions"
LM_STUDIO_MODELS_URL = f"{LM_STUDIO_BASE_URL}/models"
LM_STUDIO_MODEL_NAME = "qwen3-8b"
REQUEST_TIMEOUT = 120

APP_MAP = {
    "notepad": "notepad.exe",
    "chrome": "chrome.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "paint": "mspaint.exe",
}

SELF_PROTECT_TERMS = ["powershell", "cmd", "terminal", "aven", "jarvis"]


class ModuleStatus:
    NOT_INSTALLED = "NOT_INSTALLED"
    STUB = "STUB"
    WORKING = "WORKING"
    ERROR = "ERROR"


class AvenController(QObject):
    state_changed = Signal(str)
    log_updated = Signal(str)
    response_ready = Signal(str)
    task_logged = Signal(dict)
    lm_status_changed = Signal(bool, str)
    system_stats_updated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.state = "idle"

        self.chat_history = [
            {
                "role": "system",
                "content": (
                    "You are AVEN, a local AI assistant running on a Windows PC. "
                    "If the user asks to open an application (notepad, calculator, chrome, "
                    "explorer, cmd, paint), reply EXACTLY in this format: <EXECUTE:app_name> "
                    "and nothing else. Otherwise, answer normally — short, concise, and in "
                    "whatever language/style the user used (English, Hindi, or Hinglish)."
                )
            }
        ]
        self.task_history = []
        self.lm_connected = False
        self.lm_model_name = "UNKNOWN"

        self.module_health = {
            "brain_llm": ModuleStatus.NOT_INSTALLED,
            "orb_ui": ModuleStatus.NOT_INSTALLED,
            "dashboard": ModuleStatus.NOT_INSTALLED,
            "voice_stt": ModuleStatus.NOT_INSTALLED,
            "voice_tts": ModuleStatus.NOT_INSTALLED,
            "vision_uitars": ModuleStatus.NOT_INSTALLED,
            "memory_rag": ModuleStatus.NOT_INSTALLED,
            "guardrails": ModuleStatus.STUB,
            "tool_router": ModuleStatus.STUB,
            "browser_automation": ModuleStatus.NOT_INSTALLED,
            "adobe_integration": ModuleStatus.NOT_INSTALLED,
        }

        self._health_timer = QTimer()
        self._health_timer.timeout.connect(self.check_lm_studio_health)
        self._health_timer.start(5000)
        self.check_lm_studio_health()

        self._stats_timer = QTimer()
        self._stats_timer.timeout.connect(self._update_system_stats)
        self._stats_timer.start(2000)

    def set_state(self, state: str):
        valid = ("idle", "listening", "thinking", "speaking", "executing")
        if state not in valid:
            return
        self.state = state
        self.state_changed.emit(state)

    def log(self, text: str):
        self.log_updated.emit(text)

    def check_lm_studio_health(self):
        def worker():
            changed = False
            try:
                resp = requests.get(LM_STUDIO_MODELS_URL, timeout=3)
                if resp.status_code == 200:
                    data = resp.json()
                    models = data.get("data", [])
                    model_name = models[0]["id"] if models else "UNKNOWN"
                    changed = (not self.lm_connected) or (model_name != self.lm_model_name)
                    self.lm_connected = True
                    self.lm_model_name = model_name
                    self.module_health["brain_llm"] = ModuleStatus.WORKING
                else:
                    changed = self.lm_connected
                    self.lm_connected = False
                    self.module_health["brain_llm"] = ModuleStatus.ERROR
            except Exception:
                changed = self.lm_connected
                self.lm_connected = False
                self.module_health["brain_llm"] = ModuleStatus.ERROR

            if changed:
                self.lm_status_changed.emit(self.lm_connected, self.lm_model_name)

        threading.Thread(target=worker, daemon=True).start()

    def _update_system_stats(self):
        def worker():
            stats = {
                "cpu": psutil.cpu_percent(interval=None),
                "mem": psutil.virtual_memory().percent,
                "gpu_temp": None,
            }
            try:
                result = subprocess.run(
                    ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=2,
                    creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
                )
                stats["gpu_temp"] = int(result.stdout.strip().split("\n")[0])
            except Exception:
                pass
            self.system_stats_updated.emit(stats)

        threading.Thread(target=worker, daemon=True).start()

    def record_task(self, task: str, status: str, summary: str = ""):
        entry = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "task": task,
            "status": status,
            "summary": summary,
        }
        self.task_history.append(entry)
        if len(self.task_history) > 200:
            self.task_history.pop(0)
        self.task_logged.emit(entry)

    def get_recent_tasks(self, limit=10):
        return self.task_history[-limit:][::-1]

    def execute_fast_reflex(self, cmd: str) -> bool:
        c = cmd.lower().strip()

        if any(k in c for k in ["start menu", "open start", "click start"]):
            self.set_state("executing")
            self.log("Toggling Start Menu")
            try:
                import pyautogui
                pyautogui.press("win")
                self.record_task(cmd, "SUCCESS", "Toggled Start Menu")
            except Exception as e:
                self.record_task(cmd, "FAILED", str(e))
            self.set_state("idle")
            return True

        if c.startswith("open ") or c.startswith("launch "):
            target = c.replace("open ", "").replace("launch ", "").strip()
            exe = APP_MAP.get(target, target)
            self.set_state("executing")
            self.log(f"Launching {exe}")
            try:
                subprocess.Popen(f"start {exe}", shell=True)
                self.record_task(cmd, "SUCCESS", f"Launched {exe}")
            except Exception as e:
                self.record_task(cmd, "FAILED", str(e))
            self.set_state("idle")
            return True

        if c.startswith("close ") and c.replace("close ", "").strip() in APP_MAP:
            target_app = c.replace("close ", "").strip()
            exe = APP_MAP[target_app]
            self.set_state("executing")
            self.log(f"Closing {exe}")
            subprocess.run(
                f'taskkill /IM "{exe}" /F', shell=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self.record_task(cmd, "SUCCESS", f"Terminated {exe}")
            self.set_state("idle")
            return True

        if c in ["context", "status", "active window"]:
            snap = self.get_context_snapshot()
            self.log(f"Active: {snap['active_window']}")
            self.record_task(cmd, "SUCCESS", str(snap))
            return True

        if c in ["history", "tasks"]:
            return True

        return False

    def get_context_snapshot(self):
        active_window = "UNKNOWN"
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            active_window = buff.value
        except Exception:
            pass
        clipboard = ""
        try:
            import pyperclip
            clipboard = pyperclip.paste()
        except Exception:
            pass
        return {"active_window": active_window, "clipboard": clipboard}

    def safe_alt_f4(self) -> bool:
        snap = self.get_context_snapshot()
        active_win = snap["active_window"].lower()
        if any(term in active_win for term in SELF_PROTECT_TERMS):
            self.log("Blocked self-termination attempt")
            return False
        try:
            import pyautogui
            pyautogui.hotkey("alt", "f4")
            return True
        except Exception:
            return False

    def handle_task(self, prompt: str):
        handled = self.execute_fast_reflex(prompt)
        if handled:
            return

        self.set_state("thinking")
        self.log(f"Processing: {prompt[:40]}")

        def worker():
            reply = self._call_lm_studio(prompt)

            if reply.startswith("<EXECUTE:"):
                app_name = reply.split("<EXECUTE:")[1].split(">")[0].strip()
                self.set_state("executing")
                self.log(f"Executing {app_name}")
                exe = APP_MAP.get(app_name, app_name)
                try:
                    subprocess.Popen(f"start {exe}", shell=True)
                    self.record_task(prompt, "SUCCESS", f"LLM-triggered launch: {exe}")
                except Exception as e:
                    self.record_task(prompt, "FAILED", str(e))
                self.response_ready.emit(f"Opened {app_name}")
            else:
                self.set_state("speaking")
                self.response_ready.emit(reply)
                self.record_task(prompt, "SUCCESS", "LLM response")

            time.sleep(0.6)
            self.set_state("idle")

        threading.Thread(target=worker, daemon=True).start()

    def _call_lm_studio(self, prompt: str) -> str:
        self.chat_history.append({"role": "user", "content": prompt})
        model_to_use = self.lm_model_name if self.lm_connected else LM_STUDIO_MODEL_NAME
        payload = {
            "model": model_to_use,
            "messages": self.chat_history,
            "temperature": 0.7,
            "max_tokens": 300,
        }
        try:
            resp = requests.post(LM_STUDIO_CHAT_URL, json=payload, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 200:
                reply = resp.json()["choices"][0]["message"]["content"].strip()
                self.chat_history.append({"role": "assistant", "content": reply})
                if len(self.chat_history) > 20:
                    self.chat_history = [self.chat_history[0]] + self.chat_history[-18:]
                return reply
            else:
                return f"[ERROR] LM Studio returned status {resp.status_code}: {resp.text[:200]}"
        except Exception as e:
            return f"[ERROR] Cannot reach LM Studio at {LM_STUDIO_CHAT_URL}: {e}"


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    controller = AvenController()

    controller.state_changed.connect(lambda s: print(f"[STATE] -> {s}"))
    controller.log_updated.connect(lambda t: print(f"[LOG] {t}"))
    controller.response_ready.connect(lambda r: print(f"[AVEN] {r}"))
    controller.lm_status_changed.connect(
        lambda ok, model: print(f"[LM STUDIO] Connected={ok}  Model={model}")
    )

    print("=" * 60)
    print(" AVEN CONTROLLER — STANDALONE TEST MODE")
    print(" Type a command. 'exit' to quit.")
    print("=" * 60)

    def repl():
        while True:
            cmd = input("\nAVEN >> ").strip()
            if cmd.lower() in ("exit", "quit"):
                app.quit()
                break
            if cmd:
                controller.handle_task(cmd)

    threading.Thread(target=repl, daemon=True).start()
    sys.exit(app.exec())