"""
aven_dashboard.py — V3 "COMMAND CENTER"
================================================================
Layout inspired by: JARVIS Command Center reference (img2)
Center orb inspired by: Blue/Orange HUD orb (img1)
Theme: AVEN Orange primary + Cyan tech secondary
Perf: ZERO drop-shadows, solid cards, throttled timers.
API compatible with aven_app.py V2 launcher (same attrs/signals).
================================================================
HONEST NOTES:
 - Mic = visual hook only. Real STT = Phase 8, not built.
 - LLM panel shows ONLY real LM Studio status. No fake providers.
 - Memory panel shows REAL task counts, not fake 3380 memories.
 - No blur/glass - solid cards for Windows reliability + speed.
================================================================
"""

import sys
import math
import random
import ctypes
from datetime import datetime

import psutil

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QLineEdit,
    QTextEdit, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QScrollArea,
    QTableWidget, QTableWidgetItem, QStackedWidget, QSizePolicy, QProgressBar
)

from aven_controller import AvenController, ModuleStatus


# ================================================================
# THEME
# ================================================================
class ThemeManager:
    PRESETS = {
        "Orange":  "#ff8c00",
        "Cyan":    "#00e1ff",
        "Emerald": "#46faa0",
        "Violet":  "#a05aff",
        "Crimson": "#ff4b5f",
        "Gold":    "#ffe64b",
    }

    def __init__(self):
        self.accent = self.PRESETS["Orange"]
        self.secondary = "#00e1ff"
        self.bg_dark = "#06090f"
        self.bg_panel = "#0b1018"
        self.bg_card = "#111826"
        self.bg_input = "#0d1420"
        self.border = "#1e2735"
        self.border_light = "#2a3547"
        self.text_main = "#e8edf2"
        self.text_dim = "#8b95a5"
        self.green = "#46faa0"
        self.red = "#ff4b5f"
        self.yellow = "#ffb42d"
        self.grey = "#5a6272"
        self.cyan = "#00e1ff"


STATUS_COLOR_MAP = {
    ModuleStatus.WORKING: "#46faa0",
    ModuleStatus.NOT_INSTALLED: "#5a6272",
    ModuleStatus.STUB: "#ffb42d",
    ModuleStatus.ERROR: "#ff4b5f",
}

MODULE_LABELS = {
    "brain_llm": "Brain / LM Studio",
    "orb_ui": "Orb (aven_ui.py)",
    "dashboard": "Dashboard",
    "voice_stt": "Voice — STT",
    "voice_tts": "Voice — TTS",
    "vision_uitars": "Vision / UI-TARS",
    "memory_rag": "Memory / RAG",
    "guardrails": "Security Guardrails",
    "tool_router": "Tool Router",
    "browser_automation": "Browser Automation",
    "adobe_integration": "Adobe Integration",
}

MODULE_ICONS = {
    "brain_llm": "🧠", "orb_ui": "🔮", "dashboard": "📊",
    "voice_stt": "🎤", "voice_tts": "🔊", "vision_uitars": "👁️",
    "memory_rag": "💾", "guardrails": "🛡️", "tool_router": "⚙️",
    "browser_automation": "🌐", "adobe_integration": "🎬",
}

STATE_SEMANTIC_COLORS = {
    "listening": "#46faa0",
    "thinking": "#a05aff",
    "speaking": "#ffb42d",
    "executing": "#ff4b5f",
}

ENERGY_MAP = {"idle": 1.0, "listening": 1.5, "thinking": 2.1, "speaking": 1.7, "executing": 2.4}


def card(theme, radius=10):
    f = QFrame()
    f.setStyleSheet(f"""
        QFrame {{
            background: {theme.bg_card};
            border: 1px solid {theme.border};
            border-radius: {radius}px;
        }}
    """)
    return f


class SectionTitle(QLabel):
    def __init__(self, text, theme, accent_bar=True):
        super().__init__(text)
        bar = f"border-left: 3px solid {theme.accent}; padding-left: 8px;" if accent_bar else ""
        self.setStyleSheet(f"""
            color: {theme.text_main};
            font-family: 'Segoe UI'; font-size: 10px; font-weight: 700;
            letter-spacing: 2px; padding: 2px 0px; {bar}
        """)


# ================================================================
# HUD ORB — Image1 inspired. API compatible with old GlowCoreWidget
# ================================================================
class HUDOrbWidget(QWidget):
    """Dual-tone HUD orb: cyan tech rings + accent energy core.
    Keeps same API as V2 GlowCoreWidget: timer, set_energy_color(e, hex)
    """
    def __init__(self, accent_hex, secondary_hex="#00e1ff", parent=None):
        super().__init__(parent)
        self.setMinimumSize(280, 280)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.time = 0.0
        self.energy = 1.0
        self.target_energy = 1.0
        self.color = QColor(accent_hex)
        self.target_color = QColor(accent_hex)
        self.secondary = QColor(secondary_hex)

        random.seed(777)
        self.particles = []
        for _ in range(140):
            ang = random.uniform(0, 2 * math.pi)
            rad = random.uniform(52, 118)
            self.particles.append({
                "ang": ang, "rad": rad,
                "speed": random.uniform(0.15, 0.55) * (1 if random.random() > 0.3 else -1),
                "size": random.uniform(1.0, 2.2),
                "bright": random.uniform(0.5, 1.3),
                "wob": random.uniform(0, 6.28),
            })

        # Precomputed tick angles for perf
        self.ticks_outer = [i * (360.0 / 72) for i in range(72)]
        self.ticks_inner = [i * (360.0 / 48) for i in range(48)]

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(33)

    def set_energy_color(self, energy, color_hex):
        self.target_energy = energy
        self.target_color = QColor(color_hex)

    def _animate(self):
        self.time += 0.035
        self.energy += (self.target_energy - self.energy) * 0.08
        cr, cg, cb = self.color.red(), self.color.green(), self.color.blue()
        tr, tg, tb = self.target_color.red(), self.target_color.green(), self.target_color.blue()
        if (cr, cg, cb) != (tr, tg, tb):
            self.color = QColor(
                int(cr + (tr - cr) * 0.12),
                int(cg + (tg - cg) * 0.12),
                int(cb + (tb - cb) * 0.12),
            )
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        cx, cy = W / 2, H / 2 - 6
        R = min(W, H) / 2 - 12

        r, g, b = self.color.red(), self.color.green(), self.color.blue()
        sr, sg, sb = self.secondary.red(), self.secondary.green(), self.secondary.blue()
        pulse = (math.sin(self.time * 3 * self.energy) + 1) / 2

        # ---- outer glow halo ----
        grad = QRadialGradient(cx, cy, R)
        grad.setColorAt(0.0, QColor(255, 255, 255, int(150 + 40 * pulse)))
        grad.setColorAt(0.12, QColor(r, g, b, int(120 + 40 * pulse)))
        grad.setColorAt(0.38, QColor(r, g, b, 28))
        grad.setColorAt(0.62, QColor(sr, sg, sb, 14))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(grad)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), R, R)

        # ---- outer tick ring (cyan, static + rotating highlight) ----
        p.save()
        p.translate(cx, cy)
        for a in self.ticks_outer:
            is_major = (int(a) % 30 == 0)
            rad1 = R * 0.97
            rad2 = R * (0.90 if is_major else 0.94)
            t = math.radians(a)
            x1, y1 = math.cos(t) * rad1, math.sin(t) * rad1
            x2, y2 = math.cos(t) * rad2, math.sin(t) * rad2
            alpha = 150 if is_major else 60
            p.setPen(QPen(QColor(sr, sg, sb, alpha), 2.0 if is_major else 1.0))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.restore()

        # ---- rotating dashed rings ----
        def ring(radius_frac, color, w, dash, speed, alpha):
            p.save()
            p.translate(cx, cy)
            p.rotate(self.time * speed * 10)
            pen = QPen(QColor(*color, alpha), w)
            pen.setDashPattern(dash)
            p.setPen(pen)
            d = R * 2 * radius_frac
            p.drawEllipse(QPointF(0, 0), d / 2, d / 2)
            p.restore()

        ring(0.86, (sr, sg, sb), 1.4, [14, 7, 3, 7], 1.2, 130)
        ring(0.74, (r, g, b), 2.0, [22, 9], -1.7, 160)
        ring(0.62, (sr, sg, sb), 1.0, [2, 5], 2.4, 90)

        # ---- glowing arc segments (sweep feel like img1) ----
        p.save()
        p.translate(cx, cy)
        for k, (frac, span_deg, speed, col, alpha, w) in enumerate([
            (0.80, 55, 2.0, (r, g, b), 200, 3.0),
            (0.80, 25, 2.0, (255, 255, 255), 180, 2.0),
            (0.68, 80, -1.4, (sr, sg, sb), 180, 2.4),
            (0.52, 40, 3.0, (r, g, b), 150, 2.0),
        ]):
            p.save()
            p.rotate(self.time * speed * 14 + k * 40)
            pen = QPen(QColor(*col, alpha), w)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            d = R * 2 * frac
            rect = QRectF(-d / 2, -d / 2, d, d)
            p.drawArc(rect, 0, int(-span_deg * 16))
            p.restore()
        p.restore()

        # ---- inner tick ring (accent, rotating) ----
        p.save()
        p.translate(cx, cy)
        p.rotate(self.time * 8)
        for a in self.ticks_inner:
            is_major = (int(a) % 45 == 0)
            rad1 = R * 0.58
            rad2 = R * (0.52 if is_major else 0.55)
            t = math.radians(a)
            p.setPen(QPen(QColor(r, g, b, 140 if is_major else 55), 1.6 if is_major else 1.0))
            p.drawLine(QPointF(math.cos(t) * rad1, math.sin(t) * rad1),
                       QPointF(math.cos(t) * rad2, math.sin(t) * rad2))
        p.restore()

        # ---- orbiting particles ----
        p.setPen(Qt.NoPen)
        for pt in self.particles:
            ang = pt["ang"] + self.time * pt["speed"]
            wob = math.sin(self.time * 2 + pt["wob"]) * 3
            rad = (pt["rad"] / 118.0) * (R * 0.48) + wob
            x = cx + math.cos(ang) * rad
            y = cy + math.sin(ang) * rad * 0.92
            depth = 0.5 + 0.5 * math.sin(ang + pt["wob"])
            alpha = int(200 * pt["bright"] * (0.35 + 0.65 * depth) * 0.6)
            alpha = max(0, min(220, alpha))
            # mix accent + cyan particles
            if int(pt["wob"] * 10) % 3 == 0:
                col = QColor(sr, sg, sb, alpha)
            else:
                col = QColor(r, g, b, alpha)
            p.setBrush(col)
            s = pt["size"] * (0.7 + 0.5 * depth)
            p.drawEllipse(QPointF(x, y), s, s)

        # ---- core ----
        core_r = R * 0.16 * (1.0 + 0.08 * pulse * self.energy)
        core_grad = QRadialGradient(cx, cy, core_r * 2.2)
        core_grad.setColorAt(0.0, QColor(255, 255, 255, 235))
        core_grad.setColorAt(0.25, QColor(r, g, b, 200))
        core_grad.setColorAt(0.6, QColor(r, g, b, 60))
        core_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(core_grad)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), core_r * 2.2, core_r * 2.2)

        # ---- center text ----
        p.setPen(QColor(240, 246, 252, 245))
        tf = QFont("Segoe UI", max(13, int(R * 0.14)), QFont.Bold)
        tf.setLetterSpacing(QFont.AbsoluteSpacing, max(3, int(R * 0.045)))
        p.setFont(tf)
        p.drawText(QRectF(cx - R, cy + R * 0.30, R * 2, R * 0.22), Qt.AlignCenter, "A V E N")
        p.setPen(QColor(sr, sg, sb, 200))
        sf = QFont("Segoe UI", max(7, int(R * 0.055)))
        sf.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(sf)
        p.drawText(QRectF(cx - R, cy + R * 0.44, R * 2, R * 0.14), Qt.AlignCenter, "A I   C O R E")
        p.end()


# Keep old name as alias so launcher/patches never break
GlowCoreWidget = HUDOrbWidget


# ================================================================
# CIRCULAR GAUGE
# ================================================================
class CircularGauge(QWidget):
    def __init__(self, label, color_hex, parent=None):
        super().__init__(parent)
        self.label = label
        self.color = QColor(color_hex)
        self.value = 0.0
        self.display_value = 0.0
        self.setFixedSize(96, 112)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60)

    def set_value(self, v):
        self.value = max(0.0, min(100.0, v))

    def set_color(self, hex_color):
        self.color = QColor(hex_color)

    def _tick(self):
        self.display_value += (self.value - self.display_value) * 0.15
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        size = 74
        rect = QRectF(11, 4, size, size)
        pen_bg = QPen(QColor(255, 255, 255, 18), 7)
        pen_bg.setCapStyle(Qt.RoundCap)
        p.setPen(pen_bg)
        p.drawArc(rect, 0, 360 * 16)
        pen_fg = QPen(self.color, 7)
        pen_fg.setCapStyle(Qt.RoundCap)
        p.setPen(pen_fg)
        p.drawArc(rect, 90 * 16, int(-self.display_value / 100 * 360 * 16))
        p.setPen(QColor(230, 236, 242))
        p.setFont(QFont("Consolas", 11, QFont.Bold))
        p.drawText(rect, Qt.AlignCenter, f"{int(self.display_value)}%")
        p.setPen(QColor(140, 150, 165))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(QRectF(0, size + 4, size + 22, 18), Qt.AlignCenter, self.label)
        p.end()


# ================================================================
# MODULE ROW + MINI CARDS
# ================================================================
class ModuleRow(QFrame):
    def __init__(self, key, label, theme):
        super().__init__()
        self.key = key
        self.theme = theme
        self.setStyleSheet("QFrame { background: rgba(255,255,255,6); border-radius: 7px; border: none; }")
        self.setFixedHeight(42)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)
        self.icon = QLabel(MODULE_ICONS.get(key, "•"))
        self.icon.setFixedWidth(20)
        self.icon.setStyleSheet("font-size: 13px;")
        layout.addWidget(self.icon)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.name_lbl = QLabel(label)
        self.name_lbl.setStyleSheet(f"color: {theme.text_main}; font-family:'Segoe UI'; font-size: 9px; font-weight:600;")
        self.status_lbl = QLabel("NOT INSTALLED")
        self.status_lbl.setStyleSheet(f"color: {theme.text_dim}; font-family:'Consolas'; font-size: 7px;")
        col.addWidget(self.name_lbl)
        col.addWidget(self.status_lbl)
        layout.addLayout(col, stretch=1)
        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color: {theme.grey}; font-size: 11px;")
        layout.addWidget(self.dot)

    def update_status(self, status):
        color = STATUS_COLOR_MAP.get(status, self.theme.grey)
        self.dot.setStyleSheet(f"color: {color}; font-size: 11px;")
        self.status_lbl.setText(status.replace("_", " "))
        self.status_lbl.setStyleSheet(f"color: {color}; font-family:'Consolas'; font-size: 7px; font-weight:600;")


class ActiveMiniCard(QFrame):
    def __init__(self, key, label, theme):
        super().__init__()
        self.key = key
        self.theme = theme
        self.setStyleSheet(f"""
            QFrame {{ background: {theme.bg_input}; border: 1px solid {theme.border}; border-radius: 8px; }}
        """)
        self.setFixedHeight(64)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color: {theme.grey}; font-size: 10px;")
        top.addWidget(self.dot)
        self.name = QLabel(f"{MODULE_ICONS.get(key,'•')}  {label}")
        self.name.setStyleSheet(f"color: {theme.text_main}; font-family:'Segoe UI'; font-size: 9px; font-weight:600;")
        top.addWidget(self.name, stretch=1)
        layout.addLayout(top)
        self.status = QLabel("NOT INSTALLED")
        self.status.setStyleSheet(f"color: {theme.text_dim}; font-family:'Consolas'; font-size: 8px; padding-left: 18px;")
        layout.addWidget(self.status)

    def update_status(self, status):
        color = STATUS_COLOR_MAP.get(status, self.theme.grey)
        self.dot.setStyleSheet(f"color: {color}; font-size: 10px;")
        self.status.setText(status.replace("_", " "))
        self.status.setStyleSheet(f"color: {color}; font-family:'Consolas'; font-size: 8px; font-weight:600; padding-left: 18px;")


# ================================================================
# SIDEBAR V3
# ================================================================
class Sidebar(QWidget):
    NAV_ITEMS = [
        ("🏠", "COMMAND", "Home"),
        ("📊", "SYSTEM", "Monitor"),
        ("📜", "ACTIVITY", "Timeline"),
        ("🛡️", "SECURITY", "Guard"),
        ("⚙️", "SETTINGS", "Config"),
    ]

    def __init__(self, theme, controller, on_change):
        super().__init__()
        self.theme = theme
        self.controller = controller
        self.on_change = on_change
        self.buttons = []
        self.active_index = 0
        self.setFixedWidth(196)
        self.setStyleSheet(f"background: {theme.bg_panel}; border-right: 1px solid {theme.border};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 14, 10, 14)
        layout.setSpacing(4)

        logo = QLabel("◈  AVEN")
        logo.setStyleSheet(f"color: {theme.accent}; font-family:'Segoe UI'; font-size: 14px; font-weight:800; letter-spacing: 3px; padding: 4px 8px;")
        layout.addWidget(logo)
        sub = QLabel("COMMAND CENTER")
        sub.setStyleSheet(f"color: {theme.text_dim}; font-family:'Segoe UI'; font-size: 7px; letter-spacing: 3px; padding: 0px 8px 10px 8px;")
        layout.addWidget(sub)

        for i, (icon, label, tip) in enumerate(self.NAV_ITEMS):
            btn = QPushButton(f"  {icon}   {label}")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(44)
            btn.setToolTip(tip)
            btn.clicked.connect(lambda checked=False, idx=i: self._select(idx))
            layout.addWidget(btn)
            self.buttons.append(btn)

        layout.addSpacing(10)

        # Voice mini card (honest stub)
        voice = QFrame()
        voice.setStyleSheet(f"QFrame {{ background: {theme.bg_card}; border: 1px solid {theme.border}; border-radius: 8px; }}")
        vlay = QVBoxLayout(voice)
        vlay.setContentsMargins(10, 8, 10, 8)
        vlay.setSpacing(4)
        vlay.addWidget(SectionTitle("VOICE STATUS", theme))
        self.voice_lbl = QLabel("STT: NOT BUILT (Ph 8)")
        self.voice_lbl.setStyleSheet(f"color: {theme.text_dim}; font-family:'Consolas'; font-size: 8px;")
        vlay.addWidget(self.voice_lbl)
        self.voice_btn = QPushButton("🎤  TAP TO SPEAK")
        self.voice_btn.setCursor(Qt.PointingHandCursor)
        self.voice_btn.setFixedHeight(32)
        self.voice_btn.setToolTip("Visual hook only — real STT not built yet")
        self.voice_btn.pressed.connect(lambda: (controller.set_state("listening"), controller.log("Mic (sidebar) pressed — STT placeholder")))
        self.voice_btn.released.connect(lambda: controller.set_state("idle"))
        vlay.addWidget(self.voice_btn)
        layout.addWidget(voice)

        layout.addStretch()
        ver = QLabel("AVEN v3.0 • LOCAL ONLY")
        ver.setStyleSheet(f"color: {theme.grey}; font-family:'Consolas'; font-size: 7px; padding: 4px 8px;")
        layout.addWidget(ver)
        self._restyle()

    def _select(self, idx):
        self.active_index = idx
        self._restyle()
        self.on_change(idx)

    def _restyle(self):
        t = self.theme
        for i, btn in enumerate(self.buttons):
            if i == self.active_index:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: rgba(255,140,0,18); color: {t.accent};
                        border: 1px solid {t.border}; border-left: 3px solid {t.accent};
                        border-radius: 6px; text-align: left;
                        font-family:'Segoe UI'; font-size: 10px; font-weight: 700; letter-spacing: 1px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: transparent; color: {t.text_dim};
                        border: 1px solid transparent; border-radius: 6px; text-align: left;
                        font-family:'Segoe UI'; font-size: 10px; font-weight: 600; letter-spacing: 1px;
                    }}
                    QPushButton:hover {{ background: rgba(255,255,255,6); color: {t.text_main}; }}
                """)
        self.voice_btn.setStyleSheet(f"""
            QPushButton {{
                background: {t.bg_input}; color: {t.text_main};
                border: 1px solid {t.border_light}; border-radius: 16px;
                font-family:'Segoe UI'; font-size: 9px; font-weight: 600;
            }}
            QPushButton:pressed {{ border: 1px solid {t.accent}; color: {t.accent}; }}
        """)

    def apply_theme(self):
        self.setStyleSheet(f"background: {self.theme.bg_panel}; border-right: 1px solid {self.theme.border};")
        self._restyle()


# ================================================================
# TOP BAR V3
# ================================================================
class TopBar(QWidget):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.setFixedHeight(70)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 6, 20, 6)

        left = QVBoxLayout()
        left.setSpacing(0)
        self.title_lbl = QLabel("A V E N")
        self.title_lbl.setStyleSheet(f"color: {theme.accent}; font-family:'Segoe UI'; font-size: 19px; font-weight: 800; letter-spacing: 5px;")
        left.addWidget(self.title_lbl)
        sub = QLabel("AUTONOMOUS VISION & EXECUTION NETWORK")
        sub.setStyleSheet(f"color: {theme.text_dim}; font-family:'Segoe UI'; font-size: 7px; letter-spacing: 2px;")
        left.addWidget(sub)
        layout.addLayout(left)
        layout.addStretch()

        mid = QVBoxLayout()
        mid.setSpacing(0)
        mid.setAlignment(Qt.AlignCenter)
        self.date_lbl = QLabel("--")
        self.date_lbl.setAlignment(Qt.AlignCenter)
        self.date_lbl.setStyleSheet(f"color: {theme.text_dim}; font-family:'Segoe UI'; font-size: 9px;")
        self.clock_lbl = QLabel("--:--:--")
        self.clock_lbl.setAlignment(Qt.AlignCenter)
        self.clock_lbl.setStyleSheet(f"color: {theme.cyan}; font-family:'Consolas'; font-size: 17px; font-weight: 700;")
        mid.addWidget(self.date_lbl)
        mid.addWidget(self.clock_lbl)
        layout.addLayout(mid)
        layout.addStretch()

        self.lm_dot = QLabel("●")
        layout.addWidget(self.lm_dot)
        self.lm_text = QLabel("LM Studio: checking...")
        self.lm_text.setStyleSheet(f"color: {theme.text_dim}; font-family:'Consolas'; font-size: 9px;")
        layout.addWidget(self.lm_text)
        layout.addSpacing(14)
        self.state_badge = QLabel("IDLE")
        layout.addWidget(self.state_badge)
        layout.addSpacing(12)
        self.stop_btn = QPushButton("⏹  STOP")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setToolTip("Forces idle state. Does NOT cancel in-flight LLM call (real cancel pending).")
        layout.addWidget(self.stop_btn)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_clock)
        self._timer.start(1000)
        self._tick_clock()
        self.apply_theme()

    def _tick_clock(self):
        now = datetime.now()
        self.date_lbl.setText(now.strftime("%A, %d %B %Y"))
        self.clock_lbl.setText(now.strftime("%I:%M:%S %p"))

    def apply_theme(self):
        t = self.theme
        self.setStyleSheet(f"background: {t.bg_panel}; border-bottom: 1px solid {t.border};")
        self.title_lbl.setStyleSheet(f"color: {t.accent}; font-family:'Segoe UI'; font-size: 19px; font-weight: 800; letter-spacing: 5px;")
        self.update_state("idle")
        self.stop_btn.setStyleSheet(f"""
            QPushButton {{
                background: #1a1214; color: {t.red};
                border: 1px solid {t.red}; border-radius: 6px;
                font-family:'Segoe UI'; font-size: 10px; font-weight: 700; padding: 8px 14px;
            }}
            QPushButton:hover {{ background: #2a1518; }}
        """)

    def update_state(self, state):
        t = self.theme
        color = t.accent if state == "idle" else STATE_SEMANTIC_COLORS.get(state, t.accent)
        self.state_badge.setText(state.upper())
        self.state_badge.setStyleSheet(f"""
            color: {color}; background: #0d1420;
            border: 1px solid {color}; border-radius: 6px;
            font-family:'Consolas'; font-size: 10px; font-weight: 700;
            padding: 5px 14px; letter-spacing: 1px;
        """)

    def update_lm(self, connected, model_name):
        t = self.theme
        if connected:
            self.lm_dot.setStyleSheet(f"color: {t.green}; font-size: 12px;")
            short = (model_name[:28] + "..") if len(model_name) > 30 else model_name
            self.lm_text.setText(f"LM: {short}")
            self.lm_text.setToolTip(model_name)
        else:
            self.lm_dot.setStyleSheet(f"color: {t.red}; font-size: 12px;")
            self.lm_text.setText("LM: Disconnected")


# ================================================================
# HOME PAGE — COMMAND CENTER
# ================================================================
class HomePage(QWidget):
    ACTIVE_KEYS = ["brain_llm", "orb_ui", "dashboard", "guardrails", "tool_router", "vision_uitars"]

    def __init__(self, controller, theme):
        super().__init__()
        self.controller = controller
        self.theme = theme
        self.module_rows = {}
        self.active_cards = {}
        self.task_rows = []
        self._last_stats = {"cpu": 0, "mem": 0, "gpu_temp": None}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        main = QHBoxLayout()
        main.setSpacing(10)
        main.addWidget(self._build_left(), stretch=2)
        main.addWidget(self._build_center(), stretch=4)
        main.addWidget(self._build_right(), stretch=2)
        outer.addLayout(main, stretch=1)
        outer.addWidget(self._build_talk_bar())

    # ---- LEFT ----
    def _build_left(self):
        wrap = QVBoxLayout()
        wrap.setSpacing(10)
        w = QWidget()
        w.setLayout(wrap)

        ai = card(self.theme)
        al = QVBoxLayout(ai)
        al.setContentsMargins(12, 10, 12, 10)
        al.addWidget(SectionTitle("AI CORE OVERVIEW", self.theme))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none; background:transparent;}")
        content = QWidget()
        content.setStyleSheet("background:transparent;")
        cl = QVBoxLayout(content)
        cl.setSpacing(4)
        cl.setContentsMargins(0, 0, 0, 0)
        for key, label in MODULE_LABELS.items():
            row = ModuleRow(key, label, self.theme)
            self.module_rows[key] = row
            cl.addWidget(row)
        cl.addStretch()
        scroll.setWidget(content)
        al.addWidget(scroll)
        wrap.addWidget(ai, stretch=3)

        sysm = card(self.theme)
        sl = QVBoxLayout(sysm)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.addWidget(SectionTitle("SYSTEM MONITOR", self.theme))
        self.mini_bars = {}
        for key, label in [("cpu", "CPU"), ("mem", "MEM"), ("gpu", "GPU")]:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setFixedWidth(32)
            lbl.setStyleSheet(f"color: {self.theme.text_dim}; font-family:'Consolas'; font-size: 9px;")
            row.addWidget(lbl)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setStyleSheet(f"""
                QProgressBar {{ background: {self.theme.bg_input}; border: 1px solid {self.theme.border}; border-radius: 4px; }}
                QProgressBar::chunk {{ background: {self.theme.accent}; border-radius: 4px; }}
            """)
            row.addWidget(bar, stretch=1)
            val = QLabel("0%")
            val.setFixedWidth(38)
            val.setStyleSheet(f"color: {self.theme.text_main}; font-family:'Consolas'; font-size: 9px;")
            row.addWidget(val)
            sl.addLayout(row)
            self.mini_bars[key] = (bar, val)
        wrap.addWidget(sysm, stretch=1)
        return w

    # ---- CENTER ----
    def _build_center(self):
        wrap = QVBoxLayout()
        wrap.setSpacing(10)
        w = QWidget()
        w.setLayout(wrap)

        orb_card = card(self.theme)
        ol = QVBoxLayout(orb_card)
        ol.setContentsMargins(8, 8, 8, 8)
        top = QHBoxLayout()
        top.addWidget(SectionTitle("AVEN AI CORE", self.theme))
        top.addStretch()
        self.orb_state_lbl = QLabel("SYSTEM ONLINE")
        self.orb_state_lbl.setStyleSheet(f"color: {self.theme.text_dim}; font-family:'Consolas'; font-size: 9px; letter-spacing: 1px;")
        top.addWidget(self.orb_state_lbl)
        ol.addLayout(top)
        self.core_widget = HUDOrbWidget(self.theme.accent, self.theme.secondary)
        ol.addWidget(self.core_widget, stretch=1, alignment=Qt.AlignCenter)
        wrap.addWidget(orb_card, stretch=5)

        act = card(self.theme)
        al = QVBoxLayout(act)
        al.setContentsMargins(12, 10, 12, 10)
        al.addWidget(SectionTitle("ACTIVE MODULES", self.theme))
        grid = QGridLayout()
        grid.setSpacing(8)
        for i, key in enumerate(self.ACTIVE_KEYS):
            mc = ActiveMiniCard(key, MODULE_LABELS[key], self.theme)
            self.active_cards[key] = mc
            grid.addWidget(mc, i // 3, i % 3)
        al.addLayout(grid)
        wrap.addWidget(act, stretch=2)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        tl = card(self.theme)
        tll = QVBoxLayout(tl)
        tll.setContentsMargins(12, 10, 12, 10)
        tll.addWidget(SectionTitle("TASK TIMELINE", self.theme))
        self.task_box = QVBoxLayout()
        self.task_box.setSpacing(3)
        tll.addLayout(self.task_box)
        tll.addStretch()
        bottom.addWidget(tl, stretch=1)

        llm = card(self.theme)
        llml = QVBoxLayout(llm)
        llml.setContentsMargins(12, 10, 12, 10)
        llml.addWidget(SectionTitle("LLM STATUS", self.theme))
        self.llm_dot = QLabel("●  Checking...")
        self.llm_dot.setStyleSheet(f"color: {self.theme.text_dim}; font-family:'Consolas'; font-size: 10px;")
        llml.addWidget(self.llm_dot)
        self.llm_model = QLabel("model: unknown")
        self.llm_model.setStyleSheet(f"color: {self.theme.text_dim}; font-family:'Consolas'; font-size: 8px;")
        self.llm_model.setWordWrap(True)
        llml.addWidget(self.llm_model)
        self.task_count_lbl = QLabel("tasks: 0")
        self.task_count_lbl.setStyleSheet(f"color: {self.theme.grey}; font-family:'Consolas'; font-size: 8px;")
        llml.addWidget(self.task_count_lbl)
        llml.addStretch()
        bottom.addWidget(llm, stretch=1)
        wrap.addLayout(bottom, stretch=2)
        return w

    # ---- RIGHT ----
    def _build_right(self):
        wrap = QVBoxLayout()
        wrap.setSpacing(10)
        w = QWidget()
        w.setLayout(wrap)

        qc = card(self.theme)
        ql = QVBoxLayout(qc)
        ql.setContentsMargins(12, 10, 12, 10)
        ql.addWidget(SectionTitle("QUICK COMMANDS", self.theme))
        for label, cmd in [
            ("📝  Open Notepad", "open notepad"),
            ("🌐  Open Chrome", "open chrome"),
            ("🧮  Open Calculator", "open calc"),
            ("📁  Open Explorer", "open explorer"),
            ("ℹ️  Show Context", "context"),
        ]:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(32)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {self.theme.bg_input}; color: {self.theme.text_main};
                    border: 1px solid {self.theme.border}; border-radius: 6px;
                    text-align: left; padding-left: 10px;
                    font-family:'Segoe UI'; font-size: 9px;
                }}
                QPushButton:hover {{ border: 1px solid {self.theme.accent}; }}
            """)
            btn.clicked.connect(lambda checked=False, c=cmd: self.controller.handle_task(c))
            ql.addWidget(btn)
        wrap.addWidget(qc)

        live = card(self.theme)
        ll = QVBoxLayout(live)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.addWidget(SectionTitle("LIVE INTELLIGENCE FEED", self.theme))
        self.feed_box = QTextEdit()
        self.feed_box.setReadOnly(True)
        self.feed_box.setStyleSheet(f"""
            QTextEdit {{
                background: {self.theme.bg_input}; color: {self.theme.text_dim};
                border: 1px solid {self.theme.border}; border-radius: 6px;
                font-family:'Consolas'; font-size: 8px; padding: 6px;
            }}
        """)
        ll.addWidget(self.feed_box, stretch=1)
        wrap.addWidget(live, stretch=1)
        return w

    def _build_talk_bar(self):
        bar = card(self.theme, radius=22)
        bar.setFixedHeight(60)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 8, 16, 8)
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Type a command... (e.g. 'open notepad', 'hi kaise ho')")
        self.command_input.setStyleSheet(f"""
            QLineEdit {{
                background: {self.theme.bg_input}; color: {self.theme.text_main};
                border: 1px solid {self.theme.border}; border-radius: 16px;
                font-family:'Segoe UI'; font-size: 11px; padding: 9px 14px;
            }}
            QLineEdit:focus {{ border: 1px solid {self.theme.accent}; }}
        """)
        self.command_input.returnPressed.connect(self._send)
        layout.addWidget(self.command_input, stretch=1)
        self.mic_btn = QPushButton("🎤  TALK TO AVEN")
        self.mic_btn.setCursor(Qt.PointingHandCursor)
        self.mic_btn.setFixedHeight(38)
        self.mic_btn.setToolTip("Visual hook only — real STT not built (Phase 8)")
        self.mic_btn.pressed.connect(self._mic_press)
        self.mic_btn.released.connect(self._mic_release)
        self.mic_btn.setStyleSheet(f"""
            QPushButton {{
                background: {self.theme.accent}; color: #000;
                border: none; border-radius: 19px;
                font-family:'Segoe UI'; font-size: 10px; font-weight: 700; padding: 0 18px;
            }}
            QPushButton:pressed {{ background: #ffffff; }}
        """)
        layout.addWidget(self.mic_btn)
        send_btn = QPushButton("SEND")
        send_btn.setCursor(Qt.PointingHandCursor)
        send_btn.setFixedHeight(38)
        send_btn.setStyleSheet(f"""
            QPushButton {{
                background: {self.theme.bg_input}; color: {self.theme.text_main};
                border: 1px solid {self.theme.border_light}; border-radius: 19px;
                font-family:'Segoe UI'; font-size: 10px; font-weight: 700; padding: 0 22px;
            }}
            QPushButton:hover {{ border: 1px solid {self.theme.accent}; }}
        """)
        send_btn.clicked.connect(self._send)
        layout.addWidget(send_btn)
        return bar

    def _mic_press(self):
        self.controller.set_state("listening")
        self.controller.log("Mic pressed (STT placeholder - Phase 8)")

    def _mic_release(self):
        self.controller.set_state("idle")

    def _send(self):
        text = self.command_input.text().strip()
        if not text:
            return
        self.feed_box.append(f"YOU >> {text}")
        self.command_input.clear()
        self.controller.handle_task(text)

    def on_response(self, text):
        self.feed_box.append(f"AVEN >> {text}\n")
        sb = self.feed_box.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_log(self, text):
        self.feed_box.append(f"[LOG] {text}")

    def on_stats(self, stats):
        self._last_stats = stats
        cpu = stats.get("cpu", 0)
        mem = stats.get("mem", 0)
        gpu = stats.get("gpu_temp")
        self.mini_bars["cpu"][0].setValue(int(cpu))
        self.mini_bars["cpu"][1].setText(f"{cpu:.0f}%")
        self.mini_bars["mem"][0].setValue(int(mem))
        self.mini_bars["mem"][1].setText(f"{mem:.0f}%")
        if gpu is not None:
            self.mini_bars["gpu"][0].setValue(min(100, int(gpu)))
            self.mini_bars["gpu"][1].setText(f"{gpu}C")
        else:
            self.mini_bars["gpu"][1].setText("N/A")

    def on_lm(self, connected, model):
        t = self.theme
        if connected:
            self.llm_dot.setText("●  CONNECTED")
            self.llm_dot.setStyleSheet(f"color: {t.green}; font-family:'Consolas'; font-size: 10px; font-weight:700;")
        else:
            self.llm_dot.setText("●  DISCONNECTED")
            self.llm_dot.setStyleSheet(f"color: {t.red}; font-family:'Consolas'; font-size: 10px; font-weight:700;")
        self.llm_model.setText(f"model: {model}")

    def on_task(self, entry):
        # Update timeline (keep last 4)
        lbl = QLabel(f"{entry['time']}  {entry['task'][:28]}  → {entry['status']}")
        color = {"SUCCESS": self.theme.green, "FAILED": self.theme.red,
                 "BLOCKED": self.theme.yellow}.get(entry["status"], self.theme.text_dim)
        lbl.setStyleSheet(f"color: {color}; font-family:'Consolas'; font-size: 8px;")
        self.task_box.addWidget(lbl)
        self.task_rows.append(lbl)
        while len(self.task_rows) > 4:
            old = self.task_rows.pop(0)
            self.task_box.removeWidget(old)
            old.deleteLater()
        self.task_count_lbl.setText(f"tasks: {len(self.controller.task_history)}")

    def refresh_modules(self):
        for key, row in self.module_rows.items():
            row.update_status(self.controller.module_health.get(key, ModuleStatus.NOT_INSTALLED))
        for key, mc in self.active_cards.items():
            mc.update_status(self.controller.module_health.get(key, ModuleStatus.NOT_INSTALLED))
        self.task_count_lbl.setText(f"tasks: {len(self.controller.task_history)}")

    def set_orb_state_label(self, state):
        labels = {"idle": "SYSTEM ONLINE", "listening": "LISTENING",
                  "thinking": "PROCESSING", "speaking": "RESPONDING", "executing": "EXECUTING TASK"}
        self.orb_state_lbl.setText(labels.get(state, state.upper()))


# ================================================================
# SYSTEM MONITOR PAGE
# ================================================================
class ProcessTracker:
    def __init__(self):
        self._procs = {}

    def refresh(self):
        current_pids = set(psutil.pids())
        tracked = set(self._procs.keys())
        for pid in current_pids - tracked:
            try:
                p = psutil.Process(pid)
                p.cpu_percent(interval=None)
                self._procs[pid] = p
            except Exception:
                pass
        for pid in tracked - current_pids:
            self._procs.pop(pid, None)
        results = []
        for pid, p in list(self._procs.items()):
            try:
                results.append((p.name(), pid, p.cpu_percent(interval=None), p.memory_percent()))
            except Exception:
                self._procs.pop(pid, None)
        results.sort(key=lambda x: x[2], reverse=True)
        return results[:10]


class SystemMonitorPage(QWidget):
    def __init__(self, controller, theme):
        super().__init__()
        self.controller = controller
        self.theme = theme
        self.tracker = ProcessTracker()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)
        gauges = card(theme)
        gl = QHBoxLayout(gauges)
        gl.setContentsMargins(16, 16, 16, 16)
        gl.addStretch()
        self.cpu_gauge = CircularGauge("CPU", theme.accent)
        self.mem_gauge = CircularGauge("MEMORY", theme.green)
        self.gpu_gauge = CircularGauge("GPU TEMP", theme.red)
        gl.addWidget(self.cpu_gauge)
        gl.addWidget(self.mem_gauge)
        gl.addWidget(self.gpu_gauge)
        gl.addStretch()
        outer.addWidget(gauges)
        proc = card(theme)
        pl = QVBoxLayout(proc)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.addWidget(SectionTitle("LIVE PROCESS MONITOR (Top CPU)", theme))
        self.proc_table = QTableWidget(0, 4)
        self.proc_table.setHorizontalHeaderLabels(["PROCESS", "PID", "CPU %", "MEM %"])
        self.proc_table.horizontalHeader().setStretchLastSection(True)
        self.proc_table.verticalHeader().setVisible(False)
        self.proc_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._style_table()
        pl.addWidget(self.proc_table)
        outer.addWidget(proc, stretch=1)
        self._proc_timer = QTimer(self)
        self._proc_timer.timeout.connect(self._refresh_processes)
        self._proc_timer.start(5000)
        self._refresh_processes()

    def _style_table(self):
        t = self.theme
        self.proc_table.setStyleSheet(f"""
            QTableWidget {{
                background: {t.bg_input}; color: {t.text_main};
                border: 1px solid {t.border}; border-radius: 6px;
                font-family:'Consolas'; font-size: 10px; gridline-color: {t.border};
            }}
            QHeaderView::section {{
                background: {t.bg_panel}; color: {t.text_dim};
                border: none; padding: 6px;
                font-family:'Segoe UI'; font-size: 9px; font-weight: 700;
            }}
        """)

    def _refresh_processes(self):
        rows = self.tracker.refresh()
        self.proc_table.setRowCount(0)
        for name, pid, cpu, mem in rows:
            r = self.proc_table.rowCount()
            self.proc_table.insertRow(r)
            self.proc_table.setItem(r, 0, QTableWidgetItem(name))
            self.proc_table.setItem(r, 1, QTableWidgetItem(str(pid)))
            self.proc_table.setItem(r, 2, QTableWidgetItem(f"{cpu:.1f}"))
            self.proc_table.setItem(r, 3, QTableWidgetItem(f"{mem:.1f}"))

    def on_stats(self, stats):
        self.cpu_gauge.set_value(stats.get("cpu", 0))
        self.mem_gauge.set_value(stats.get("mem", 0))
        gpu = stats.get("gpu_temp")
        self.gpu_gauge.set_value(gpu if gpu is not None else 0)


# ================================================================
# ACTIVITY PAGE
# ================================================================
class ActivityPage(QWidget):
    def __init__(self, controller, theme):
        super().__init__()
        self.controller = controller
        self.theme = theme
        self.last_window = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        c = card(theme)
        layout = QVBoxLayout(c)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.addWidget(SectionTitle("UNIFIED EVENT TIMELINE (Tasks + Window Switches)", theme))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["TIME", "TYPE", "DETAIL", "STATUS"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        t = theme
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background: {t.bg_input}; color: {t.text_main};
                border: 1px solid {t.border}; border-radius: 6px;
                font-family:'Consolas'; font-size: 10px; gridline-color: {t.border};
            }}
            QHeaderView::section {{
                background: {t.bg_panel}; color: {t.text_dim};
                border: none; padding: 6px;
                font-family:'Segoe UI'; font-size: 9px; font-weight: 700;
            }}
        """)
        layout.addWidget(self.table)
        outer.addWidget(c)
        self._window_timer = QTimer(self)
        self._window_timer.timeout.connect(self._poll_window)
        self._window_timer.start(3000)

    def _poll_window(self):
        try:
            win = self.controller.get_context_snapshot().get("active_window", "")
            if win and win != self.last_window:
                self.last_window = win
                self._add_row("WINDOW", f"Switched to: {win}", "INFO")
        except Exception:
            pass

    def _add_row(self, event_type, detail, status):
        self.table.insertRow(0)
        color = {"SUCCESS": self.theme.green, "FAILED": self.theme.red,
                 "BLOCKED": self.theme.yellow, "INFO": self.theme.text_dim}.get(status, self.theme.text_dim)
        for col, val in enumerate([datetime.now().strftime("%H:%M:%S"), event_type, detail, status]):
            item = QTableWidgetItem(str(val))
            if col == 3:
                item.setForeground(QColor(color))
            self.table.setItem(0, col, item)
        if self.table.rowCount() > 200:
            self.table.removeRow(self.table.rowCount() - 1)

    def on_task_logged(self, entry):
        self._add_row("TASK", f"{entry['task']} -> {entry['summary']}", entry["status"])


# ================================================================
# SECURITY PAGE
# ================================================================
class SecurityPage(QWidget):
    def __init__(self, controller, theme):
        super().__init__()
        self.controller = controller
        self.theme = theme
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)
        priv = card(theme)
        pl = QVBoxLayout(priv)
        pl.setContentsMargins(12, 10, 12, 10)
        pl.addWidget(SectionTitle("PRIVILEGE STATUS", theme))
        is_admin = self._check_admin()
        lbl = QLabel("⚠ Running as ADMINISTRATOR" if is_admin else "✓ Running as Standard User (recommended)")
        lbl.setStyleSheet(f"color: {theme.yellow if is_admin else theme.green}; font-family:'Consolas'; font-size: 11px; font-weight: 600;")
        pl.addWidget(lbl)
        outer.addWidget(priv)
        stop = card(theme)
        sl = QVBoxLayout(stop)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.addWidget(SectionTitle("EMERGENCY CONTROLS", theme))
        btn = QPushButton("⏹  EMERGENCY STOP — Force Idle State")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(44)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: #1a1214; color: {theme.red};
                border: 1px solid {theme.red}; border-radius: 8px;
                font-family:'Segoe UI'; font-size: 11px; font-weight: 700;
            }}
            QPushButton:hover {{ background: #2a1518; }}
        """)
        btn.clicked.connect(lambda: self.controller.set_state("idle"))
        sl.addWidget(btn)
        outer.addWidget(stop)
        guard = card(theme)
        gl = QVBoxLayout(guard)
        gl.setContentsMargins(12, 10, 12, 10)
        gl.addWidget(SectionTitle("GUARDRAIL EVENTS", theme))
        gl.addWidget(QLabel("No security guardrail engine connected yet.\n(aven_guardrails — status: STUB)"))
        outer.addWidget(guard)
        outer.addStretch()

    def _check_admin(self):
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False


# ================================================================
# SETTINGS PAGE
# ================================================================
class SettingsPage(QWidget):
    def __init__(self, controller, theme, on_theme_change):
        super().__init__()
        self.controller = controller
        self.theme = theme
        self.on_theme_change = on_theme_change
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)
        tc = card(theme)
        tl = QVBoxLayout(tc)
        tl.setContentsMargins(12, 10, 12, 10)
        tl.addWidget(SectionTitle("THEME / ACCENT COLOR", theme))
        row = QHBoxLayout()
        for name, hx in ThemeManager.PRESETS.items():
            b = QPushButton()
            b.setFixedSize(36, 36)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(name)
            b.setStyleSheet(f"QPushButton {{ background: {hx}; border-radius: 18px; border: 2px solid #2a3547; }} QPushButton:hover {{ border: 2px solid #ffffff; }}")
            b.clicked.connect(lambda checked=False, c=hx: self.on_theme_change(c))
            row.addWidget(b)
        row.addStretch()
        tl.addLayout(row)
        outer.addWidget(tc)
        lm = card(theme)
        ll = QVBoxLayout(lm)
        ll.setContentsMargins(12, 10, 12, 10)
        ll.addWidget(SectionTitle("LM STUDIO CONNECTION", theme))
        info = QHBoxLayout()
        self.ep_lbl = QLabel(f"model: {getattr(controller, 'lm_model_name', 'unknown')}")
        self.ep_lbl.setStyleSheet(f"color: {theme.text_dim}; font-family:'Consolas'; font-size: 10px;")
        info.addWidget(self.ep_lbl)
        info.addStretch()
        rb = QPushButton("🔄 Reconnect")
        rb.setCursor(Qt.PointingHandCursor)
        rb.setStyleSheet(f"QPushButton {{ background: {theme.bg_input}; color: {theme.accent}; border: 1px solid {theme.accent}; border-radius: 6px; font-family:'Segoe UI'; font-size: 10px; font-weight: 700; padding: 6px 14px; }}")
        rb.clicked.connect(controller.check_lm_studio_health)
        info.addWidget(rb)
        ll.addLayout(info)
        outer.addWidget(lm)
        vc = card(theme)
        vl = QVBoxLayout(vc)
        vl.setContentsMargins(12, 10, 12, 10)
        vl.addWidget(SectionTitle("VOICE SETTINGS (Phase 8 — not built)", theme))
        for label in ["Enable Speech-to-Text (Whisper)", "Enable Text-to-Speech", "Wake Word Detection"]:
            r = QHBoxLayout()
            l = QLabel(label)
            l.setStyleSheet(f"color: {theme.text_dim}; font-family:'Segoe UI'; font-size: 10px;")
            tgl = QPushButton("OFF")
            tgl.setEnabled(False)
            tgl.setFixedSize(50, 24)
            tgl.setStyleSheet(f"background: {theme.bg_input}; color:{theme.grey}; border-radius: 12px; font-size: 9px;")
            r.addWidget(l)
            r.addStretch()
            r.addWidget(tgl)
            vl.addLayout(r)
        outer.addWidget(vc)
        outer.addStretch()


# ================================================================
# MAIN DASHBOARD
# ================================================================
class AvenDashboard(QMainWindow):
    def __init__(self, controller: AvenController):
        super().__init__()
        self.controller = controller
        self.theme = ThemeManager()
        self.setWindowTitle("AVEN — Command Dashboard")
        self.resize(1500, 900)
        self.setMinimumSize(1280, 800)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.topbar = TopBar(self.theme)
        root.addWidget(self.topbar)
        body = QHBoxLayout()
        body.setSpacing(0)
        root.addLayout(body, stretch=1)
        self.sidebar = Sidebar(self.theme, controller, self._switch_page)
        body.addWidget(self.sidebar)

        from PySide6.QtWidgets import QStackedWidget as _SW
        self.stack = _SW()
        body.addWidget(self.stack, stretch=1)

        self.home_page = HomePage(controller, self.theme)
        self.system_page = SystemMonitorPage(controller, self.theme)
        self.activity_page = ActivityPage(controller, self.theme)
        self.security_page = SecurityPage(controller, self.theme)
        self.settings_page = SettingsPage(controller, self.theme, self._change_theme)
        for pg in (self.home_page, self.system_page, self.activity_page,
                   self.security_page, self.settings_page):
            self.stack.addWidget(pg)

        self.setStyleSheet(f"background: {self.theme.bg_dark};")
        self._connect_signals()
        self.topbar.stop_btn.clicked.connect(lambda: self.controller.set_state("idle"))

        # Fix V2 "checking..." stuck: push current real status immediately
        self.topbar.update_lm(controller.lm_connected, controller.lm_model_name)
        self.home_page.on_lm(controller.lm_connected, controller.lm_model_name)
        self.home_page.refresh_modules()

        self._module_timer = QTimer(self)
        self._module_timer.timeout.connect(self.home_page.refresh_modules)
        self._module_timer.start(2000)
        self.controller.module_health["dashboard"] = ModuleStatus.WORKING

    def _switch_page(self, idx):
        self.stack.setCurrentIndex(idx)

    def _connect_signals(self):
        c = self.controller
        c.state_changed.connect(self._on_state_changed)
        c.log_updated.connect(self._on_log)
        c.response_ready.connect(self._on_response)
        c.task_logged.connect(self._on_task_logged)
        c.lm_status_changed.connect(self._on_lm)
        c.system_stats_updated.connect(self._on_stats)

    def _on_state_changed(self, state):
        self.topbar.update_state(state)
        self.home_page.set_orb_state_label(state)
        color = self.theme.accent if state == "idle" else STATE_SEMANTIC_COLORS.get(state, self.theme.accent)
        self.home_page.core_widget.set_energy_color(ENERGY_MAP.get(state, 1.0), color)

    def _on_log(self, text):
        self.home_page.on_log(text)

    def _on_response(self, text):
        self.home_page.on_response(text)

    def _on_task_logged(self, entry):
        self.activity_page.on_task_logged(entry)
        self.home_page.on_task(entry)

    def _on_lm(self, connected, model):
        self.topbar.update_lm(connected, model)
        self.home_page.on_lm(connected, model)

    def _on_stats(self, stats):
        self.system_page.on_stats(stats)
        self.home_page.on_stats(stats)

    def _change_theme(self, hex_color):
        self.theme.accent = hex_color
        self.sidebar.apply_theme()
        self.topbar.apply_theme()
        self.cpu_gauge_fix()
        if self.controller.state == "idle":
            self.home_page.core_widget.set_energy_color(1.0, hex_color)

    def cpu_gauge_fix(self):
        try:
            self.system_page.cpu_gauge.set_color(self.theme.accent)
        except Exception:
            pass


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AVEN Dashboard")
    controller = AvenController()
    dashboard = AvenDashboard(controller)
    dashboard.show()
    sys.exit(app.exec())