# ================================================================
# AVEN QUANTUM CORE — V5.7 (FIXED: STATUS LABEL NO LONGER CHANGES ON DESKTOP LOCK)
# Built by Aditya Sharma
# ================================================================
import sys
import math
import random
import ctypes
import threading
import subprocess
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QPoint, QRect
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QRadialGradient
from PySide6.QtWidgets import (
    QApplication, QWidget, QPushButton, QFrame, QVBoxLayout
)

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

user32 = ctypes.windll.user32
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_J = 0x4A
VK_M = 0x4D
HWND_BOTTOM = 1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

PHI = (1 + 5 ** 0.5) / 2
ICO_VERTS = [
    (-1, PHI, 0), (1, PHI, 0), (-1, -PHI, 0), (1, -PHI, 0),
    (0, -1, PHI), (0, 1, PHI), (0, -1, -PHI), (0, 1, -PHI),
    (PHI, 0, -1), (PHI, 0, 1), (-PHI, 0, -1), (-PHI, 0, 1),
]
ICO_EDGES = [
    (0, 1), (0, 5), (0, 7), (0, 10), (0, 11),
    (1, 5), (1, 7), (1, 8), (1, 9),
    (2, 3), (2, 4), (2, 6), (2, 10), (2, 11),
    (3, 4), (3, 6), (3, 8), (3, 9),
    (4, 5), (4, 9), (4, 11),
    (5, 9), (5, 11),
    (6, 7), (6, 8), (6, 10),
    (7, 8), (7, 10),
    (8, 9),
    (10, 11),
]

STATE_COLORS = {
    "idle":      (255, 140, 0),     # SUN ORANGE — PRIMARY DEFAULT
    "listening": (70, 250, 160),
    "thinking":  (160, 90, 255),
    "speaking":  (255, 175, 45),
    "executing": (255, 75, 95),
}
STATE_ENERGY = {
    "idle": 1.0, "listening": 1.5, "thinking": 2.1,
    "speaking": 1.7, "executing": 2.4,
}
STATE_LABELS = {
    "idle": "SYSTEM ONLINE",
    "listening": "LISTENING",
    "thinking": "PROCESSING",
    "speaking": "RESPONDING",
    "executing": "EXECUTING TASK",
}

BASE_W = 640
BASE_H = 700
BASE_CORE_Y = 290
BASE_COMPACT = 105
DEFAULT_ORB_SCALE = 0.70      # PRIMARY ORB SIZE
DEFAULT_TEXT_SCALE = 2.0      # PRIMARY TEXT SIZE


class ClickCatchOverlay(QWidget):
    def __init__(self, owner):
        super().__init__(None)
        self.owner = owner
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

    def mousePressEvent(self, event):
        self.owner.hide_all_menus()
        event.accept()


class AvenUI(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)

        self.ui_scale = 1.0
        self.min_scale = 0.5
        self.max_scale = 1.6

        self.text_scale = DEFAULT_TEXT_SCALE
        self.min_text_scale = 0.8
        self.max_text_scale = 2.0

        self.resize(BASE_W, BASE_H)
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 25, screen.bottom() - self.height() - 20)

        self.time = 0.0
        self.cursor_x = self.width() / 2
        self.cursor_y = BASE_CORE_Y
        self.cursor_inside = False

        self.yaw = 0.0
        self.pitch = 0.0
        self.target_yaw = 0.0
        self.target_pitch = 0.0

        self.energy = 1.0
        self.target_energy = 1.0

        self.desktop_locked = False
        self.position_pinned = False
        self.dragging = False
        self.drag_offset = QPoint()
        self.compact_mode = False
        self.last_hotkey_state = False
        self.last_menu_hotkey_state = False

        self.state = "idle"
        self.log_text = "AWAITING COMMAND..."

        self.color = QColor(*STATE_COLORS["idle"])
        self.target_color = QColor(*STATE_COLORS["idle"])

        self.sweep_angle = 0.0
        self.wave_phases = [random.uniform(0, math.pi * 2) for _ in range(40)]

        self.cpu_pct = 0
        self.mem_pct = 0
        self.gpu_temp = None
        self._telemetry_tick = 0
        self._gpu_query_lock = threading.Lock()
        self._gpu_query_running = False

        self.particles = []
        random.seed(74219)

        for _ in range(1200):
            theta = random.uniform(0, math.pi * 2)
            phi = math.acos(random.uniform(-1, 1))
            shell = random.random()
            radius = random.uniform(90, 165) if shell < 0.65 else random.uniform(195, 235)
            x = math.sin(phi) * math.cos(theta) * radius
            y = math.sin(phi) * math.sin(theta) * radius
            z = math.cos(phi) * radius
            self.particles.append({
                "bx": x, "by": y, "bz": z, "ox": 0.0, "oy": 0.0, "oz": 0.0,
                "radius": radius, "speed": random.uniform(0.12, 0.45),
                "phase": random.uniform(0, math.pi * 2),
                "size": random.uniform(0.9, 2.6),
                "brightness": random.uniform(0.6, 1.4), "is_core": False
            })

        for _ in range(300):
            theta = random.uniform(0, math.pi * 2)
            phi = math.acos(random.uniform(-1, 1))
            radius = (random.random() ** 1.8) * 42
            x = math.sin(phi) * math.cos(theta) * radius
            y = math.sin(phi) * math.sin(theta) * radius
            z = math.cos(phi) * radius
            self.particles.append({
                "bx": x, "by": y, "bz": z, "ox": 0.0, "oy": 0.0, "oz": 0.0,
                "radius": radius, "speed": random.uniform(0.8, 1.8),
                "phase": random.uniform(0, math.pi * 2),
                "size": random.uniform(1.2, 3.2),
                "brightness": random.uniform(1.2, 2.0), "is_core": True
            })

        self.menu_button = QPushButton("⋮", self)
        self.menu_button.setFixedSize(42, 32)
        self.menu_button.setCursor(Qt.PointingHandCursor)
        self.menu_button.clicked.connect(self.toggle_menu)
        self.menu_button.move(self.width() // 2 - 21, 628)
        self.update_styles()

        self.overlay = ClickCatchOverlay(self)
        self.control_menu = None
        self.position_menu = None
        self.create_menus()

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.animate)
        self.timer.start(16)

        self.hotkey_timer = QTimer(self)
        self.hotkey_timer.timeout.connect(self.check_hotkey)
        self.hotkey_timer.start(35)

        self.apply_scale(DEFAULT_ORB_SCALE)
        self.apply_text_scale(DEFAULT_TEXT_SCALE)

    def set_state(self, state: str):
        if state not in STATE_COLORS:
            return
        self.state = state
        self.target_color = QColor(*STATE_COLORS[state])
        self.target_energy = STATE_ENERGY[state]

    def log(self, text: str):
        self.log_text = text[:60].upper()

    def apply_scale(self, scale: float):
        scale = max(self.min_scale, min(self.max_scale, scale))
        self.ui_scale = scale
        if not self.compact_mode:
            new_w = int(BASE_W * scale)
            new_h = int(BASE_H * scale)
            old_topleft = self.frameGeometry().topLeft()
            self.resize(new_w, new_h)
            self.move(old_topleft)
            self.menu_button.move(self.width() // 2 - 21, int(628 * scale))
        self.update()

    def apply_text_scale(self, scale: float):
        scale = max(self.min_text_scale, min(self.max_text_scale, scale))
        self.text_scale = scale
        self.update()

    def _gpu_query_worker(self):
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=1.5,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
            )
            val = result.stdout.strip().split("\n")[0]
            self.gpu_temp = int(val)
        except Exception:
            self.gpu_temp = None
        finally:
            with self._gpu_query_lock:
                self._gpu_query_running = False

    def trigger_gpu_query(self):
        with self._gpu_query_lock:
            if self._gpu_query_running:
                return
            self._gpu_query_running = True
        threading.Thread(target=self._gpu_query_worker, daemon=True).start()

    def update_styles(self):
        r, g, b = self.color.red(), self.color.green(), self.color.blue()
        self.menu_button.setStyleSheet(f"""
            QPushButton {{
                background: rgba(8, 12, 16, 195);
                color: rgba({r}, {g}, {b}, 235);
                border: 1px solid rgba({r}, {g}, {b}, 110);
                border-radius: 9px;
                font-family: "Segoe UI"; font-size: 19px; padding-bottom: 5px;
            }}
            QPushButton:hover {{
                background: rgba({r}, {g}, {b}, 35);
                border: 1px solid rgba(255, 255, 255, 220); color: #ffffff;
            }}
        """)

    def _menu_stylesheet(self):
        r, g, b = self.color.red(), self.color.green(), self.color.blue()
        return f"""
            QFrame {{ background: rgba(6, 10, 14, 250); border: 1px solid rgba({r}, {g}, {b}, 150); border-radius: 15px; }}
            QPushButton {{ background: transparent; color: rgba(220, 240, 245, 225); border: none; border-radius: 8px; text-align: left; padding-left: 17px; font-family: "Segoe UI"; font-size: 10px; letter-spacing: 1px; }}
            QPushButton:hover {{ background: rgba({r}, {g}, {b}, 30); color: #ffffff; }}
        """

    def create_menus(self):
        self.control_menu = QFrame(self.overlay)
        self.control_menu.setFixedSize(260, 330)
        layout = QVBoxLayout(self.control_menu)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(5)

        self.title_btn = QPushButton("A V E N   CONTROL")
        self.title_btn.setEnabled(False)
        layout.addWidget(self.title_btn)

        move_button = QPushButton("MOVE")
        move_button.clicked.connect(self.open_position_menu)
        layout.addWidget(move_button)

        self.pin_button = QPushButton("PIN POSITION")
        self.pin_button.clicked.connect(self.toggle_pin)
        layout.addWidget(self.pin_button)

        self.desktop_button = QPushButton("DESKTOP BACKGROUND")
        self.desktop_button.clicked.connect(self.toggle_desktop_lock)
        layout.addWidget(self.desktop_button)

        compact_button = QPushButton("MINIMIZE / COMPACT")
        compact_button.clicked.connect(self.minimize_ui)
        layout.addWidget(compact_button)

        color_button = QPushButton("COLOR / APPEARANCE")
        color_button.clicked.connect(self.cycle_color)
        layout.addWidget(color_button)

        test_button = QPushButton("⟲ TEST STATE CYCLE (DEMO)")
        test_button.clicked.connect(self.demo_cycle_states)
        layout.addWidget(test_button)

        close_button = QPushButton("CLOSE AVEN")
        close_button.clicked.connect(self.close_ui)
        close_button.setStyleSheet("color: rgba(255, 120, 100, 220);")
        layout.addWidget(close_button)

        self.control_menu.hide()

        self.position_menu = QFrame(self.overlay)
        self.position_menu.setFixedSize(250, 330)
        pos_layout = QVBoxLayout(self.position_menu)
        pos_layout.setContentsMargins(10, 12, 10, 12)
        pos_layout.setSpacing(3)
        positions = ["top_left", "top_center", "top_right", "center_left", "center",
                     "center_right", "bottom_left", "bottom_center", "bottom_right"]
        for position in positions:
            button = QPushButton(position.replace("_", " ").upper())
            button.clicked.connect(lambda checked=False, p=position: self.move_to(p))
            pos_layout.addWidget(button)
        pos_back = QPushButton("← BACK")
        pos_back.clicked.connect(self.open_control_menu)
        pos_layout.addWidget(pos_back)
        self.position_menu.hide()

        self.apply_menu_styles()

    def apply_menu_styles(self):
        style = self._menu_stylesheet()
        r, g, b = self.color.red(), self.color.green(), self.color.blue()
        for m in (self.control_menu, self.position_menu):
            if m:
                m.setStyleSheet(style)
        if self.title_btn:
            self.title_btn.setStyleSheet(f"color: rgba({r}, {g}, {b}, 190); font-size: 8px; letter-spacing: 2px;")

    def demo_cycle_states(self):
        order = ["idle", "listening", "thinking", "speaking", "executing"]
        idx = (order.index(self.state) + 1) % len(order) if self.state in order else 0
        self.set_state(order[idx])
        self.log(f"Demo state -> {order[idx]}")
        self.hide_all_menus()

    def hide_all_menus(self):
        self.overlay.hide()
        for m in (self.control_menu, self.position_menu):
            if m:
                m.hide()

    def show_popup(self, widget):
        screen = QApplication.primaryScreen().availableGeometry()
        self.overlay.setGeometry(screen)
        self.overlay.show()
        self.overlay.raise_()

        for m in (self.control_menu, self.position_menu):
            if m and m is not widget:
                m.hide()

        anchor_global = self.menu_button.mapToGlobal(QPoint(0, self.menu_button.height() + 6))
        x = anchor_global.x() - widget.width() + self.menu_button.width()
        y = anchor_global.y()
        x = max(screen.left() + 10, min(x, screen.right() - widget.width() - 10))
        y = max(screen.top() + 10, min(y, screen.bottom() - widget.height() - 10))

        local_x = x - screen.left()
        local_y = y - screen.top()
        widget.move(local_x, local_y)
        widget.show()
        widget.raise_()

    def toggle_menu(self):
        if self.control_menu.isVisible():
            self.hide_all_menus()
        else:
            self.show_popup(self.control_menu)

    def open_control_menu(self):
        self.show_popup(self.control_menu)

    def open_position_menu(self):
        self.show_popup(self.position_menu)

    def toggle_pin(self):
        self.position_pinned = not self.position_pinned
        self.pin_button.setText("UNPIN POSITION" if self.position_pinned else "PIN POSITION")
        self.hide_all_menus()

    def toggle_desktop_lock(self):
        if self.desktop_locked:
            self.unlock_desktop()
        else:
            self.lock_desktop()
        self.hide_all_menus()

    def lock_desktop(self):
        hwnd = int(self.winId())
        self.desktop_locked = True
        self.setWindowFlag(Qt.WindowStaysOnTopHint, False)
        self.show()
        user32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        self.desktop_button.setText("UNLOCK DESKTOP")
        self.update()

    def unlock_desktop(self):
        self.desktop_locked = False
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.show()
        self.raise_()
        self.activateWindow()
        self.desktop_button.setText("DESKTOP BACKGROUND")
        self.update()

    def check_hotkey(self):
        ctrl = user32.GetAsyncKeyState(VK_CONTROL) & 0x8000
        alt = user32.GetAsyncKeyState(VK_MENU) & 0x8000
        key_j = user32.GetAsyncKeyState(VK_J) & 0x8000
        key_m = user32.GetAsyncKeyState(VK_M) & 0x8000

        pressed_lock = ctrl and alt and key_j
        if pressed_lock and not self.last_hotkey_state:
            if self.desktop_locked:
                self.unlock_desktop()
            else:
                self.lock_desktop()
        self.last_hotkey_state = bool(pressed_lock)

        pressed_menu = ctrl and alt and key_m
        if pressed_menu and not self.last_menu_hotkey_state:
            self.toggle_menu()
        self.last_menu_hotkey_state = bool(pressed_menu)

    def minimize_ui(self):
        self.hide_all_menus()
        self.compact_mode = True
        self.saved_geometry = self.geometry()
        c = int(BASE_COMPACT * self.ui_scale)
        self.resize(c, c)
        self.menu_button.hide()
        self.move(self.saved_geometry.center() - QPoint(c // 2, c // 2))
        self.update()

    def restore_ui(self):
        if not self.compact_mode:
            return
        self.compact_mode = False
        self.setGeometry(self.saved_geometry)
        self.menu_button.show()
        self.update()

    def close_ui(self):
        self.timer.stop()
        self.hotkey_timer.stop()
        QApplication.quit()

    def cycle_color(self):
        colors = [(255, 140, 0), (70, 250, 160), (160, 90, 255), (255, 75, 95), (255, 230, 75), (0, 225, 255)]
        current = (self.target_color.red(), self.target_color.green(), self.target_color.blue())
        try:
            index = colors.index(current) + 1
        except ValueError:
            index = 0
        if index >= len(colors):
            index = 0
        self.target_color = QColor(*colors[index])
        self.hide_all_menus()

    def move_to(self, position):
        screen = QApplication.primaryScreen().availableGeometry()
        w, h, margin = self.width(), self.height(), 25
        locations = {
            "top_left": (screen.left() + margin, screen.top() + margin),
            "top_center": (screen.center().x() - w // 2, screen.top() + margin),
            "top_right": (screen.right() - w - margin, screen.top() + margin),
            "center_left": (screen.left() + margin, screen.center().y() - h // 2),
            "center": (screen.center().x() - w // 2, screen.center().y() - h // 2),
            "center_right": (screen.right() - w - margin, screen.center().y() - h // 2),
            "bottom_left": (screen.left() + margin, screen.bottom() - h - margin),
            "bottom_center": (screen.center().x() - w // 2, screen.bottom() - h - margin),
            "bottom_right": (screen.right() - w - margin, screen.bottom() - h - margin),
        }
        if position in locations:
            self.move(*locations[position])
        self.hide_all_menus()

    def mousePressEvent(self, event):
        if self.compact_mode:
            if event.button() == Qt.LeftButton:
                self.restore_ui()
            return
        if event.button() == Qt.LeftButton:
            if self.position_pinned:
                return
            if self.menu_button.geometry().contains(event.position().toPoint()):
                return
            self.dragging = True
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.compact_mode:
            return
        pos = event.position().toPoint()
        self.cursor_x, self.cursor_y = pos.x(), pos.y()
        self.cursor_inside = True
        core_y = BASE_CORE_Y * self.ui_scale
        center_x, center_y = self.width() / 2, core_y
        nx = (self.cursor_x - center_x) / center_x
        ny = (self.cursor_y - center_y) / center_y
        self.target_yaw = nx * 0.65
        self.target_pitch = -ny * 0.50
        if self.dragging:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False

    def leaveEvent(self, event):
        self.cursor_inside = False
        self.target_yaw = 0.0
        self.target_pitch = 0.0

    def animate(self):
        self.time += 0.016
        self.sweep_angle = (self.sweep_angle + 1.4) % 360
        self.yaw += (self.target_yaw - self.yaw) * 0.065
        self.pitch += (self.target_pitch - self.pitch) * 0.065
        self.energy += (self.target_energy - self.energy) * 0.05

        cr, cg, cb = self.color.red(), self.color.green(), self.color.blue()
        tr, tg, tb = self.target_color.red(), self.target_color.green(), self.target_color.blue()
        if (cr, cg, cb) != (tr, tg, tb):
            self.color = QColor(int(cr + (tr - cr) * 0.1), int(cg + (tg - cg) * 0.1), int(cb + (tb - cb) * 0.1))
            self.update_styles()
            self.apply_menu_styles()

        self._telemetry_tick += 1
        if self._telemetry_tick % 30 == 0:
            if HAS_PSUTIL:
                self.cpu_pct = psutil.cpu_percent(interval=None)
                self.mem_pct = psutil.virtual_memory().percent
            self.trigger_gpu_query()

        self.update()

    def project(self, x, y, z):
        yaw = self.yaw + self.time * 0.12
        pitch = self.pitch + math.sin(self.time * 0.2) * 0.035
        cy, sy = math.cos(yaw), math.sin(yaw)
        x2 = x * cy - z * sy
        z2 = x * sy + z * cy
        cp, sp = math.cos(pitch), math.sin(pitch)
        y2 = y * cp - z2 * sp
        z3 = y * sp + z2 * cp
        perspective = 1.0 + z3 / 540
        return (x2 * perspective, y2 * perspective, z3)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self.compact_mode:
            self._paint_compact(painter)
            painter.end()
            return

        s = self.ui_scale
        cx = self.width() // 2
        core_y = BASE_CORE_Y * s
        c_red, c_green, c_blue = self.color.red(), self.color.green(), self.color.blue()

        self._paint_corner_brackets(painter, c_red, c_green, c_blue, s)
        self._paint_radar_sweep(painter, cx, core_y, c_red, c_green, c_blue, s)
        self._paint_hud_rings(painter, cx, core_y, c_red, c_green, c_blue, s)
        self._paint_glow(painter, cx, core_y, c_red, c_green, c_blue, s)
        self._paint_icosahedron(painter, cx, core_y, c_red, c_green, c_blue, s)
        self._paint_particles(painter, cx, core_y, c_red, c_green, c_blue, s)

        if self.state in ("listening", "speaking"):
            self._paint_waveform(painter, cx, core_y, c_red, c_green, c_blue, s)

        self._paint_telemetry(painter, c_red, c_green, c_blue, s)
        self._paint_typography(painter, cx, s)

        painter.end()

    def _paint_compact(self, painter):
        cx, cy = self.width() // 2, self.height() // 2
        s = self.ui_scale
        pulse = (math.sin(self.time * 3) + 1) / 2
        for i in range(16, 0, -1):
            r = (8 + i * 2 + pulse * 3) * s
            alpha = int(2 + 40 * (1 - i / 16))
            painter.setBrush(QColor(self.color.red(), self.color.green(), self.color.blue(), alpha))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(int(cx - r), int(cy - r), int(r * 2), int(r * 2))
        d = max(4, int(10 * s))
        painter.setBrush(QColor(255, 255, 255, 240))
        painter.drawEllipse(cx - d // 2, cy - d // 2, d, d)

    def _paint_corner_brackets(self, painter, r, g, b, s):
        m, ln = int(14 * s), int(30 * s)
        w, h = self.width(), self.height()
        pen = QPen(QColor(r, g, b, 190), max(1, int(2 * s)))
        painter.setPen(pen)
        painter.drawLine(m, m + ln, m, m)
        painter.drawLine(m, m, m + ln, m)
        painter.drawLine(w - m, m + ln, w - m, m)
        painter.drawLine(w - m, m, w - m - ln, m)
        painter.drawLine(m, h - m - ln, m, h - m)
        painter.drawLine(m, h - m, m + ln, h - m)
        painter.drawLine(w - m, h - m - ln, w - m, h - m)
        painter.drawLine(w - m, h - m, w - m - ln, h - m)

    def _paint_radar_sweep(self, painter, cx, core_y, r, g, b, s):
        rad = 235 * s
        painter.save()
        painter.translate(cx, core_y)
        painter.rotate(self.sweep_angle)
        for i in range(8):
            alpha = int(45 * (1 - i / 8))
            painter.setBrush(QColor(r, g, b, alpha))
            painter.setPen(Qt.NoPen)
            span = -3 * 16
            start = int((-i * 4) * 16)
            painter.drawPie(int(-rad), int(-rad), int(rad * 2), int(rad * 2), start, span)
        painter.restore()

    def _paint_hud_rings(self, painter, cx, core_y, r, g, b, s):
        painter.save()
        painter.translate(cx, core_y)
        painter.rotate(self.yaw * 15)

        d1 = 450 * s
        painter.save()
        painter.rotate(self.time * 10 * self.energy)
        p1 = QPen(QColor(r, g, b, 75), max(1.0, 1.2 * s))
        p1.setDashPattern([12, 8, 30, 8])
        painter.setPen(p1)
        painter.drawEllipse(int(-d1 / 2), int(-d1 / 2), int(d1), int(d1))
        painter.restore()

        d2 = 310 * s
        painter.save()
        painter.rotate(-self.time * 22 * self.energy)
        p2 = QPen(QColor(r, g, b, 140), max(1.0, 1.8 * s))
        p2.setDashPattern([16, 10, 4, 10])
        painter.setPen(p2)
        painter.drawEllipse(int(-d2 / 2), int(-d2 / 2), int(d2), int(d2))
        painter.restore()

        d3 = 540 * s
        painter.save()
        painter.rotate(self.time * 6)
        p3 = QPen(QColor(r, g, b, 55), max(0.6, 1.0 * s))
        p3.setDashPattern([2, 6])
        painter.setPen(p3)
        painter.drawEllipse(int(-d3 / 2), int(-d3 / 2), int(d3), int(d3))
        painter.restore()

        painter.setPen(QPen(QColor(255, 255, 255, 40), max(1.0, 1.0 * s)))
        t1, t2 = int(240 * s), int(220 * s)
        painter.drawLine(-t1, 0, -t2, 0)
        painter.drawLine(t2, 0, t1, 0)
        painter.drawLine(0, -t1, 0, -t2)
        painter.drawLine(0, t2, 0, t1)
        painter.restore()

    def _paint_glow(self, painter, cx, core_y, r, g, b, s):
        pulse = (math.sin(self.time * 3.5 * self.energy) + 1) / 2
        radius = 140 * (0.9 + 0.1 * self.energy) * s
        grad = QRadialGradient(cx, core_y, radius)
        grad.setColorAt(0.0, QColor(255, 255, 255, int(180 + 40 * pulse)))
        grad.setColorAt(0.12, QColor(r, g, b, int(130 + 30 * pulse)))
        grad.setColorAt(0.40, QColor(r, g, b, 35))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(grad)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(int(cx - radius), int(core_y - radius), int(radius * 2), int(radius * 2))

    def _paint_icosahedron(self, painter, cx, core_y, r, g, b, s):
        scale_val = (118 + 8 * math.sin(self.time * 1.5)) * s
        spin = self.time * 0.6
        projected = []
        for vx, vy, vz in ICO_VERTS:
            x, y, z = vx * scale_val, vy * scale_val, vz * scale_val
            cy_, sy_ = math.cos(spin), math.sin(spin)
            x2 = x * cy_ - z * sy_
            z2 = x * sy_ + z * cy_
            px, py, pz = self.project(x2, y, z2)
            projected.append((px, py, pz))

        pen = QPen(QColor(r, g, b, 110), max(0.6, 1.1 * s))
        painter.setPen(pen)
        for a, bIdx in ICO_EDGES:
            ax, ay, _ = projected[a]
            bx, by, _ = projected[bIdx]
            painter.drawLine(int(cx + ax), int(core_y + ay * 0.82),
                              int(cx + bx), int(core_y + by * 0.82))

    def _paint_particles(self, painter, cx, core_y, c_red, c_green, c_blue, s):
        render_list = []
        max_dist = 160 * s
        off_a = 38 * s
        off_b = 14 * s

        for p in self.particles:
            bx, by, bz = p["bx"] * s, p["by"] * s, p["bz"] * s
            if p["is_core"]:
                spin_y = self.time * p["speed"] * 1.5 * self.energy
                nx = bx * math.cos(spin_y) - bz * math.sin(spin_y)
                nz = bx * math.sin(spin_y) + bz * math.cos(spin_y)
                spin_x = self.time * p["speed"]
                ny = by * math.cos(spin_x) - nz * math.sin(spin_x)
                nz = by * math.sin(spin_x) + nz * math.cos(spin_x)
                x, y, z = nx, ny, nz
            else:
                spin_y = self.time * (0.12 + 15.0 / (p["radius"] + 10.0))
                nx = bx * math.cos(spin_y) - bz * math.sin(spin_y)
                nz = bx * math.sin(spin_y) + bz * math.cos(spin_y)
                spin_x = self.time * 0.08
                ny = by * math.cos(spin_x) - nz * math.sin(spin_x)
                nz = by * math.sin(spin_x) + nz * math.cos(spin_x)
                x, y, z = nx, ny, nz

            sx = cx + x
            sy = core_y + y * 0.82
            dx, dy = sx - self.cursor_x, sy - self.cursor_y
            dist = math.sqrt(dx * dx + dy * dy)

            target_ox = target_oy = target_oz = 0.0
            if self.cursor_inside and 0.001 < dist < max_dist:
                f = (1.0 - dist / max_dist) ** 2
                target_ox = (dx / dist) * f * off_a + (-dy / dist) * f * off_b
                target_oy = (dy / dist) * f * off_a + (dx / dist) * f * off_b

            p["ox"] += (target_ox - p["ox"]) * 0.12
            p["oy"] += (target_oy - p["oy"]) * 0.12
            p["oz"] += (target_oz - p["oz"]) * 0.12

            x += p["ox"]; y += p["oy"]; z += p["oz"]

            px3, py3, pz3 = self.project(x, y, z)
            screen_px = cx + px3
            screen_py = core_y + py3 * 0.82

            depth = max(0.35, min(1.35, 0.55 + (pz3 + 220 * s) / (440 * s) * 0.75))
            size = p["size"] * depth * s
            radial = math.sqrt(px3 * px3 + py3 * py3)
            fade = max(0.0, min(1.0, 1.0 - max(0.0, radial - 190 * s) / (50 * s)))
            alpha = int(25 + 210 * p["brightness"] * depth * (fade ** 2))
            if radial < 45 * s:
                alpha += int(80 * (1.0 - radial / (45 * s)))
            alpha = max(0, min(255, alpha))

            color = QColor(245, 255, 255, alpha) if (radial < 25 * s and depth > 0.8) else QColor(c_red, c_green, c_blue, alpha)
            if alpha >= 5:
                render_list.append((pz3, screen_px, screen_py, size, color))

        render_list.sort(key=lambda item: item[0])
        painter.setPen(Qt.NoPen)
        for _, px, py, size, col in render_list:
            painter.setBrush(col)
            d = max(1, int(size))
            painter.drawEllipse(int(px - size / 2), int(py - size / 2), d, d)

    def _paint_waveform(self, painter, cx, core_y, r, g, b, s):
        bars = 40
        base_radius = 250 * s
        for i in range(bars):
            angle = (2 * math.pi / bars) * i
            amp = abs(math.sin(self.time * 6 + self.wave_phases[i])) * ((18 if self.state == "listening" else 26) * s)
            length = (8 * s) + amp
            x1 = cx + math.cos(angle) * base_radius
            y1 = core_y + math.sin(angle) * base_radius * 0.82
            x2 = cx + math.cos(angle) * (base_radius + length)
            y2 = core_y + math.sin(angle) * (base_radius + length) * 0.82
            alpha = int(120 + 100 * (amp / (26 * s)))
            painter.setPen(QPen(QColor(r, g, b, min(255, alpha)), max(1.0, 2.2 * s)))
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

    def _paint_telemetry(self, painter, r, g, b, s):
        ts = s * self.text_scale
        painter.setPen(QColor(r, g, b, 190))
        font = QFont("Consolas", max(7, int(8 * ts)))
        painter.setFont(font)
        now = datetime.now().strftime("%H:%M:%S")

        lines = [f"STATE: {self.state.upper()}"]
        if HAS_PSUTIL:
            lines.append(f"CPU: {self.cpu_pct:.0f}%   MEM: {self.mem_pct:.0f}%")
        gpu_str = f"{self.gpu_temp}°C" if self.gpu_temp is not None else "N/A"
        lines.append(f"GPU TEMP: {gpu_str}")
        lines.append(f"TIME: {now}")

        x = int(30 * s)
        y = int(34 * s)
        line_h = int(15 * ts)
        for line in lines:
            painter.drawText(x, y, line)
            y += line_h

    def _paint_typography(self, painter, cx, s):
        c_red, c_green, c_blue = self.color.red(), self.color.green(), self.color.blue()
        ts = s * self.text_scale

        painter.setPen(QColor(240, 250, 255, 245))
        title_font = QFont("Segoe UI", max(12, int(20 * ts)))
        title_font.setWeight(QFont.DemiBold)
        title_font.setLetterSpacing(QFont.AbsoluteSpacing, max(3, int(9 * ts)))
        painter.setFont(title_font)
        title = "A V E N"
        tw = painter.fontMetrics().horizontalAdvance(title)
        painter.drawText(int(cx - tw // 2), int(500 * s), title)

        # FIXED: status label now ALWAYS reflects the real state.
        # It no longer gets overridden to "DESKTOP BACKGROUND" when locked.
        status = STATE_LABELS.get(self.state, "SYSTEM ONLINE")
        status_font = QFont("Segoe UI", max(7, int(8 * ts)))
        status_font.setLetterSpacing(QFont.AbsoluteSpacing, max(1, int(3 * ts)))
        painter.setFont(status_font)
        painter.setPen(QColor(c_red, c_green, c_blue, 190))
        sw = painter.fontMetrics().horizontalAdvance(status)
        painter.drawText(int(cx - sw // 2), int(526 * s), status)

        painter.setPen(QColor(165, 205, 220, 195))
        founder_font = QFont("Segoe UI", max(7, int(9 * ts)))
        painter.setFont(founder_font)
        founder = "⤷ Founder — Aditya Sharma"
        fw = painter.fontMetrics().horizontalAdvance(founder)
        painter.drawText(int(cx - fw // 2), int(554 * s), founder)

        painter.setPen(QPen(QColor(c_red, c_green, c_blue, 60), max(1.0, 1.0 * s)))
        painter.drawLine(int(cx - 95 * s), int(571 * s), int(cx + 95 * s), int(571 * s))

        ticker_font = QFont("Consolas", max(6, int(7 * ts)))
        painter.setFont(ticker_font)
        painter.setPen(QColor(c_red, c_green, c_blue, 150))
        tick = f"› {self.log_text}"
        tw2 = painter.fontMetrics().horizontalAdvance(tick)
        painter.drawText(int(cx - tw2 // 2), int(590 * s), tick)

    def resizeEvent(self, event):
        if self.compact_mode:
            return
        self.menu_button.move(self.width() // 2 - 21, int(628 * self.ui_scale))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("AVEN")
    aven = AvenUI()
    aven.show()
    sys.exit(app.exec())