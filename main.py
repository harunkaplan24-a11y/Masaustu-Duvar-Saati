import math
import sys
import winreg
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QAction, QFont
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QMessageBox

APP_NAME = "MasaustuDuvarSaati"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_enabled():
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except (FileNotFoundError, OSError):
        return False


def set_startup(enabled):
    if sys.platform != "win32":
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            executable = sys.executable
            if getattr(sys, "frozen", False):
                command = f'"{executable}"'
            else:
                command = f'"{executable}" "{__file__}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


class AnalogClock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Masaüstü Duvar Saati")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(190, 190)
        self.drag_offset = QPoint()
        self.setToolTip("Taşımak için sol tuşla sürükle • Ayarlar için sağ tık")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(50)
        self.show()

    def paintEvent(self, event):
        side = min(self.width(), self.height())
        now = datetime.now()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(side / 190.0, side / 190.0)

        # Hafif gölgeli, yarı saydam kadran
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(15, 20, 28, 185))
        painter.drawEllipse(-88, -88, 176, 176)
        painter.setBrush(QColor(255, 255, 255, 12))
        painter.drawEllipse(-82, -82, 164, 164)

        # Dış çerçeve ve saat işaretleri
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 185), 2))
        painter.drawEllipse(-88, -88, 176, 176)
        for i in range(60):
            painter.save()
            painter.rotate(i * 6)
            major = i % 5 == 0
            painter.setPen(QPen(QColor(255, 255, 255, 225), 2.2 if major else 1))
            painter.drawLine(0, -77 if major else -80, 0, -68 if major else -76)
            painter.restore()

        # Saat rakamları
        painter.setPen(QColor(255, 255, 255, 230))
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        for number in range(1, 13):
            angle = math.radians(number * 30 - 90)
            x = math.cos(angle) * 57
            y = math.sin(angle) * 57
            painter.drawText(int(x - 8), int(y - 8), 16, 16,
                             Qt.AlignmentFlag.AlignCenter, str(number))

        seconds = now.second + now.microsecond / 1_000_000
        minutes = now.minute + seconds / 60
        hours = (now.hour % 12) + minutes / 60

        def hand(angle, length, width, color, tail=0):
            painter.save()
            painter.rotate(angle)
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.drawLine(0, tail, 0, -length)
            painter.restore()

        hand(hours * 30, 42, 5, QColor(255, 255, 255, 245), 5)
        hand(minutes * 6, 61, 3, QColor(255, 255, 255, 245), 8)
        hand(seconds * 6, 69, 1.5, QColor(255, 105, 95, 255), 13)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 105, 95))
        painter.drawEllipse(-4, -4, 8, 8)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)
            event.accept()

    def show_menu(self, position):
        menu = QMenu(self)
        startup_action = QAction("Bilgisayar açılınca başlat", self)
        startup_action.setCheckable(True)
        startup_action.setChecked(startup_enabled())
        startup_action.toggled.connect(self.change_startup)
        menu.addAction(startup_action)
        menu.addSeparator()
        exit_action = QAction("Saati kapat", self)
        exit_action.triggered.connect(QApplication.quit)
        menu.addAction(exit_action)
        menu.exec(position)

    def change_startup(self, enabled):
        try:
            set_startup(enabled)
        except OSError as error:
            QMessageBox.warning(self, "Başlangıç ayarı", f"Ayar kaydedilemedi:\n{error}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Masaüstü Duvar Saati")
    clock = AnalogClock()
    sys.exit(app.exec())
