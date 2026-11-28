"""
aven_app.py — UNIFIED LAUNCHER
================================================================
Single entry point for entire AVEN system.
Launches: Controller + Dashboard + Orb (all in one QApplication)
================================================================
"""

import sys
import os

# Ensure project root is on path so imports work regardless of cwd
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from aven_controller import AvenController
from aven_dashboard import AvenDashboard
# Orb is likely in ui/ subfolder based on your dir listing
# If aven_ui.py is actually in root, remove the 'ui.' prefix
try:
    from ui.aven_ui import AvenUI
except ImportError:
    # Fallback: try direct import if it's in root
    from aven_ui import AvenUI


class AvenApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setApplicationName("AVEN")
        self.app.setStyle("Fusion")
        
        # Dark palette for whole application
        palette = self.app.palette()
        from PySide6.QtGui import QColor, QPalette
        palette.setColor(QPalette.Window, QColor(7, 10, 16))
        palette.setColor(QPalette.WindowText, QColor(232, 237, 242))
        palette.setColor(QPalette.Base, QColor(13, 18, 27))
        palette.setColor(QPalette.AlternateBase, QColor(22, 28, 40))
        palette.setColor(QPalette.Text, QColor(232, 237, 242))
        palette.setColor(QPalette.Button, QColor(22, 28, 40))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(232, 237, 242))
        palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 255, 255))
        palette.setColor(QPalette.Highlight, QColor(255, 140, 0))
        palette.setColor(QPalette.HighlightedText, QColor(0, 0, 0))
        self.app.setPalette(palette)

        # === CENTRAL BRAIN (SINGLE INSTANCE) ===
        self.controller = AvenController()
        
        # === DASHBOARD ===
        self.dashboard = AvenDashboard(self.controller)
        self.dashboard.resize(1400, 840)
        
        # === ORB ===
        self.orb = AvenUI()
        # Orb positions itself automatically (bottom-right by default)
        
        # === CONNECT ORB TO CONTROLLER SIGNALS ===
        self.controller.state_changed.connect(self.orb.set_state)
        self.controller.log_updated.connect(self.orb.log)
        
        # Optional: when response comes, show briefly on orb log too
        self.controller.response_ready.connect(
            lambda text: self.orb.log(text[:50] + "..." if len(text) > 50 else text)
        )
        
        # Tell controller the orb is now connected
        self.controller.module_health["orb_ui"] = __import__("aven_controller", fromlist=["ModuleStatus"]).ModuleStatus.WORKING
        
        print("=" * 60)
        print("  AVEN — AUTONOMOUS VISION & EXECUTION NETWORK")
        print("  All systems online. Dashboard + Orb active.")
        print("=" * 60)

    def run(self):
        self.dashboard.show()
        self.orb.show()
        return self.app.exec()


def main():
    app = AvenApp()
    sys.exit(app.run())


if __name__ == "__main__":
    main()