import math
import sys
import os
import json
import shutil
import threading
import time
import winreg
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QTimer, QPoint, QTime
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QAction, QFont, QPixmap, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QMessageBox, QDialog, QTimeEdit,
    QLineEdit, QListWidget, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QSlider, QFileDialog
)

APP_NAME = "MasaustuDuvarSaati"
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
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
            command = f'"{executable}"' if getattr(sys, "frozen", False) else f'"{executable}" "{__file__}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass



def load_settings():
    defaults = {"scale": 1.0, "clock_color": "#0f141c", "background_image": ""}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as file:
            saved = json.load(file)
        if isinstance(saved, dict):
            defaults.update(saved)
    except (OSError, ValueError):
        pass
    return defaults


def save_settings(settings):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as file:
            json.dump(settings, file, ensure_ascii=False, indent=2)
    except OSError:
        pass


class ClockSettingsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.clock = parent
        self.setWindowTitle("Saat görünümü")
        self.setMinimumWidth(320)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Saat boyutu"))
        self.size_label = QLabel(f"%{round(parent.clock_scale * 100)}")
        layout.addWidget(self.size_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(70, 160)
        self.slider.setValue(round(parent.clock_scale * 100))
        self.slider.valueChanged.connect(lambda value: self.size_label.setText(f"%{value}"))
        layout.addWidget(self.slider)
        photo_button = QPushButton("Saat arka plan fotoğrafını seç")
        photo_button.clicked.connect(self.choose_photo)
        layout.addWidget(photo_button)
        reset_photo = QPushButton("Arka plan fotoğrafını kaldır")
        reset_photo.clicked.connect(self.reset_photo)
        layout.addWidget(reset_photo)
        done = QPushButton("Uygula ve saate dön")
        done.clicked.connect(self.apply_settings)
        layout.addWidget(done)

    def choose_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Saat arka plan fotoğrafını seç", "", "Resim dosyaları (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            ext = os.path.splitext(path)[1].lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
                ext = ".png"
            destination = os.path.join(CONFIG_DIR, "clock_background" + ext)
            shutil.copy2(path, destination)
            pixmap = QPixmap(destination)
            if pixmap.isNull():
                raise ValueError("Seçilen fotoğraf okunamadı.")
            self.clock.background_pixmap = pixmap
            self.clock.background_image = destination
            self.clock.update()
        except Exception as error:
            QMessageBox.warning(self, "Fotoğraf", f"Fotoğraf yüklenemedi:\n{error}")

    def reset_photo(self):
        self.clock.background_pixmap = QPixmap()
        self.clock.background_image = ""
        self.clock.update()

    def apply_settings(self):
        self.clock.set_clock_scale(self.slider.value() / 100.0)
        self.clock.persist_settings()
        self.accept()


def cuckoo_sound():
    # Windows sistem sesi: guguk kuşunu andıran iki perdeli çağrı.
    if sys.platform == "win32":
        try:
            import winsound
            for _ in range(4):
                winsound.Beep(880, 180)
                time.sleep(0.08)
                winsound.Beep(660, 320)
                time.sleep(0.18)
        except Exception:
            pass


class AlarmPopup(QWidget):
    def __init__(self, reminder):
        super().__init__()
        self.reminder = reminder
        self.setWindowTitle("Hatırlatma")
        self.setWindowFlags(Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setFixedSize(360, 270)
        self.setStyleSheet("background:#fff8e8;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 150, 18, 12)
        self.message = QLabel(reminder or "Hatırlatma zamanı!")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setStyleSheet("font: bold 15px 'Segoe UI'; color:#263238;")
        layout.addWidget(self.message)
        self.close_button = QPushButton("Tamam, kapat")
        self.close_button.setStyleSheet(
            "QPushButton{background:#286b50;color:white;border:0;border-radius:9px;"
            "padding:10px 22px;font:bold 12px 'Segoe UI';}"
            "QPushButton:hover{background:#1e543e;}"
        )
        self.close_button.clicked.connect(self.close)
        self.close_button.hide()
        layout.addWidget(self.close_button, alignment=Qt.AlignmentFlag.AlignCenter)
        self.show()
        QTimer.singleShot(5000, self.close_button.show)
        threading.Thread(target=cuckoo_sound, daemon=True).start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Not kağıdı
        p.setPen(QPen(QColor("#d6c59d"), 1))
        p.setBrush(QColor("#fffdf5"))
        p.drawRoundedRect(222, 22, 112, 83, 7, 7)
        p.setPen(QPen(QColor("#b7a77f"), 1))
        for y in (48, 65, 82):
            p.drawLine(235, y, 320, y)
        # Kuş: gövde, kanat, kafa ve gaga
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#4b9b78"))
        p.drawEllipse(42, 35, 142, 112)
        p.setBrush(QColor("#75bd91"))
        p.drawEllipse(65, 78, 82, 52)
        p.setBrush(QColor("#4b9b78"))
        p.drawEllipse(105, 17, 72, 72)
        p.setBrush(QColor("#f4c95d"))
        p.drawPolygon([QPoint(170, 48), QPoint(202, 58), QPoint(170, 67)])
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(148, 37, 13, 13)
        p.setBrush(QColor("#263238"))
        p.drawEllipse(153, 41, 6, 6)
        p.setBrush(QColor("#e9a4a0"))
        p.drawEllipse(132, 62, 18, 10)
        # Kuşun elindeki not kağıdına uzanan kanat
        p.setPen(QPen(QColor("#36775b"), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(151, 104, 224, 92)
        p.end()


class AlarmManager(QDialog):
    def __init__(self, parent, alarms):
        super().__init__(parent)
        self.setWindowTitle("Alarm ve hatırlatmalar")
        self.setMinimumWidth(350)
        self.alarms = alarms
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Her gün çalacak alarm saatini ve notunu ekle:"))
        row = QHBoxLayout()
        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setTime(QTime.currentTime().addSecs(60))
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Hatırlatma notu (isteğe bağlı)")
        row.addWidget(self.time_edit)
        row.addWidget(self.note_edit, 1)
        layout.addLayout(row)
        self.list_widget = QListWidget()
        self.refresh_list()
        layout.addWidget(self.list_widget)
        buttons = QHBoxLayout()
        add_button = QPushButton("Alarm ekle")
        remove_button = QPushButton("Seçileni sil")
        add_button.clicked.connect(self.add_alarm)
        remove_button.clicked.connect(self.remove_alarm)
        buttons.addWidget(add_button)
        buttons.addWidget(remove_button)
        layout.addLayout(buttons)
        activate_button = QPushButton("Alarmları etkinleştir ve saate dön")
        activate_button.setStyleSheet(
            "QPushButton{background:#286b50;color:white;border:0;border-radius:8px;"
            "padding:10px;font:bold 12px 'Segoe UI';}"
            "QPushButton:hover{background:#1e543e;}"
        )
        activate_button.clicked.connect(self.activate_alarms)
        layout.addWidget(activate_button)
        close_button = QPushButton("Sadece alarm sayfasını kapat")
        close_button.clicked.connect(self.reject)
        layout.addWidget(close_button)

    def activate_alarms(self):
        self.parent().alarms_enabled = True
        self.accept()

    def refresh_list(self):
        self.list_widget.clear()
        for alarm in self.alarms:
            self.list_widget.addItem(f'{alarm["time"]}  —  {alarm["note"] or "Hatırlatma"}')

    def add_alarm(self):
        item = {"time": self.time_edit.time().toString("HH:mm"), "note": self.note_edit.text().strip()}
        if item not in self.alarms:
            self.alarms.append(item)
            self.alarms.sort(key=lambda a: a["time"])
            self.refresh_list()
            self.note_edit.clear()

    def remove_alarm(self):
        index = self.list_widget.currentRow()
        if index >= 0:
            del self.alarms[index]
            self.refresh_list()


class AnalogClock(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Masaüstü Duvar Saati")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(460, 340)
        self.setMouseTracking(True)
        self.drag_offset = QPoint()
        self.pointer_pos = QPoint(-1000, -1000)
        self.plant_sway = 0.0
        self.settings = load_settings()
        self.clock_scale = max(0.7, min(1.6, float(self.settings.get("scale", 1.0))))
        self.clock_bg = QColor(self.settings.get("clock_color", "#0f141c"))
        self.background_image = self.settings.get("background_image", "")
        self.background_pixmap = QPixmap(self.background_image) if self.background_image and os.path.exists(self.background_image) else QPixmap()
        self.plant_growth = max(0, min(10, int(self.settings.get("plant_growth", 0))))
        self.plant_last_watered = float(self.settings.get("plant_last_watered", time.time()))
        self.watering_animation_until = 0.0
        self.alarms = []
        self.alarms_enabled = False
        self.fired_alarms = set()
        self.hourly_chimes = set()
        self.active_popups = []
        self.setToolTip("Taşımak için sol tuşla sürükle • Alarm için saat simgesine tıkla")
        self.settings_button = QPushButton("⚙", self)
        self.settings_button.setToolTip("Saat boyutu ve arka planı")
        self.settings_button.setStyleSheet(
            "QPushButton{background:rgba(235,245,255,225);color:#36536b;"
            "border:1px solid #9bb4c9;border-radius:19px;font:18px 'Segoe UI';}"
            "QPushButton:hover{background:#d9edff;}"
        )
        self.settings_button.clicked.connect(self.manage_settings)
        self.alarm_button = QPushButton("⏰", self)
        self.alarm_button.setGeometry(264, 8, 38, 38)
        self.alarm_button.setToolTip("Alarm / Hatırlatma ekle")
        self.alarm_button.setStyleSheet(
            "QPushButton{background:rgba(255,248,225,225);color:#6b4936;"
            "border:1px solid #c99b70;border-radius:19px;font:18px 'Segoe UI';}"
            "QPushButton:hover{background:#ffe3a8;}"
        )
        self.alarm_button.clicked.connect(self.manage_alarms)
        self.close_button = QPushButton("×", self)
        self.close_button.setGeometry(220, 8, 38, 38)
        self.close_button.setToolTip("Saati kapat")
        self.close_button.setStyleSheet(
            "QPushButton{background:rgba(255,235,230,225);color:#a33a32;"
            "border:1px solid #d58a7d;border-radius:19px;font:bold 23px 'Segoe UI';}"
            "QPushButton:hover{background:#f4b6aa;color:#70231e;}"
        )
        self.close_button.clicked.connect(QApplication.quit)
        self.water_button = QPushButton("💧 Sula", self)
        self.water_button.setToolTip("Çiçeği sula; her sulamada biraz daha büyür.")
        self.water_button.setStyleSheet("QPushButton{background:#d9f1ff;color:#17658a;border:1px solid #83c6e5;border-radius:12px;padding:5px 10px;font:bold 11px 'Segoe UI';} QPushButton:hover{background:#bde8fb;}")
        self.water_button.clicked.connect(self.water_plant)
        self.set_clock_scale(self.clock_scale, persist=False)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.show()

    def set_clock_scale(self, scale, persist=True):
        self.clock_scale = max(0.7, min(1.6, float(scale)))
        self.resize(round(460 * self.clock_scale), round(340 * self.clock_scale))
        self.settings_button.setGeometry(round(304*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.close_button.setGeometry(round(348*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.alarm_button.setGeometry(round(392*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.water_button.setGeometry(round(286*self.clock_scale), round(292*self.clock_scale), round(116*self.clock_scale), round(34*self.clock_scale))
        self.update()
        if persist:
            self.persist_settings()

    def persist_settings(self):
        save_settings({"scale": self.clock_scale, "clock_color": self.clock_bg.name(), "background_image": self.background_image, "plant_growth": self.plant_growth, "plant_last_watered": self.plant_last_watered})

    def water_plant(self):
        self.plant_growth = min(10, self.plant_growth + 1)
        self.plant_last_watered = time.time()
        self.watering_animation_until = time.time() + 2.0
        self.persist_settings()
        self.update()
        self.water_button.setText("🌱 Sulandı!")
        QTimer.singleShot(1400, lambda: self.water_button.setText("💧 Sula"))

    def plant_wilt(self):
        days = max(0.0, (time.time() - self.plant_last_watered) / 86400.0)
        return max(0.0, min(1.0, (days - 2.0) / 3.0))

    def manage_settings(self):
        ClockSettingsDialog(self).exec()

    def tick(self):
        # İmleç çiçeğin yanına gelince hafifçe sallanma efekti.
        px = self.pointer_pos.x() - 95
        py = self.pointer_pos.y() - 105
        distance = math.hypot(px - 153, py - 5)
        strength = max(0.0, min(1.0, (115 - distance) / 75))
        self.plant_sway = math.sin(time.monotonic() * 4.2) * 7.0 * strength
        self.update()
        now = datetime.now()
        # Her saat başında guguk kuşu penceresi bir kez gösterilir.
        if now.minute == 0:
            hourly_key = (now.date().isoformat(), now.hour)
            if hourly_key not in self.hourly_chimes:
                self.hourly_chimes.add(hourly_key)
                popup = AlarmPopup("Guguk! Saat başı.")
                self.active_popups.append(popup)
                popup.destroyed.connect(lambda _=None, p=popup: self.active_popups.remove(p) if p in self.active_popups else None)

        # Kullanıcı alarm sayfasından etkinleştirdikten sonra kişisel alarmlar çalışır.
        if self.alarms_enabled:
            for alarm in self.alarms:
                key = (now.date().isoformat(), alarm["time"])
                if now.strftime("%H:%M") == alarm["time"] and key not in self.fired_alarms:
                    self.fired_alarms.add(key)
                    popup = AlarmPopup(alarm["note"])
                    self.active_popups.append(popup)
                    popup.destroyed.connect(lambda _=None, p=popup: self.active_popups.remove(p) if p in self.active_popups else None)

    def paintEvent(self, event):
        side = min(self.width(), self.height())
        now = datetime.now()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(self.clock_scale, self.clock_scale)
        painter.translate(115, 110)
        painter.setPen(Qt.PenStyle.NoPen)
        clock_rect = __import__("PySide6.QtCore", fromlist=["QRectF"]).QRectF(-88, -88, 176, 176)
        if not self.background_pixmap.isNull():
            painter.save()
            clip = QPainterPath()
            clip.addEllipse(clock_rect)
            painter.setClipPath(clip)
            scaled = self.background_pixmap.scaled(176, 176, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            sx = max(0, (scaled.width() - 176) // 2)
            sy = max(0, (scaled.height() - 176) // 2)
            painter.drawPixmap(-88, -88, scaled.copy(sx, sy, 176, 176))
            painter.restore()
        else:
            bg = QColor(self.clock_bg)
            bg.setAlpha(210)
            painter.setBrush(bg)
            painter.drawEllipse(clock_rect)
        painter.setBrush(QColor(255, 255, 255, 12))
        painter.drawEllipse(-82, -82, 164, 164)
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
        painter.setPen(QColor(255, 255, 255, 230))
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        for number in range(1, 13):
            angle = math.radians(number * 30 - 90)
            x, y = math.cos(angle) * 57, math.sin(angle) * 57
            painter.drawText(int(x - 8), int(y - 8), 16, 16, Qt.AlignmentFlag.AlignCenter, str(number))
        seconds = now.second + now.microsecond / 1_000_000
        minutes = now.minute + seconds / 60
        hours = (now.hour % 12) + minutes / 60

        def hand(angle, length, width, color, tail=0):
            painter.save()
            painter.rotate(angle)
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(0, tail, 0, -length)
            painter.restore()

        hand(hours * 30, 42, 5, QColor(255, 255, 255, 245), 5)
        hand(minutes * 6, 61, 3, QColor(255, 255, 255, 245), 8)
        hand(seconds * 6, 69, 1.5, QColor(255, 105, 95, 255), 13)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 105, 95))
        painter.drawEllipse(-4, -4, 8, 8)

        # Çiçekler sulandıkça büyür; iki gün susuz kalınca yapraklar solmaya başlar.
        wilt = self.plant_wilt()
        growth = self.plant_growth / 10.0
        plant_scale = 0.78 + growth * 0.42
        painter.save()
        painter.translate(153, 25)
        painter.rotate(self.plant_sway + wilt * 5.0)
        painter.scale(plant_scale, plant_scale)
        def blend_color(first, second, amount):
            a, b = QColor(first), QColor(second)
            return QColor(
                round(a.red() + (b.red() - a.red()) * amount),
                round(a.green() + (b.green() - a.green()) * amount),
                round(a.blue() + (b.blue() - a.blue()) * amount)
            )

        stem_color = blend_color("#347a4b", "#9a9a58", wilt)
        leaf_color = blend_color("#4f9b61", "#a6a05c", wilt)
        painter.setPen(QPen(stem_color, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(-22, 66, -28, -42)
        painter.drawLine(0, 66, 3, -58)
        painter.drawLine(22, 66, 29, -34)
        painter.setPen(Qt.PenStyle.NoPen)

        def leaf(cx, cy, angle, droop=0):
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(angle + droop)
            painter.setBrush(leaf_color)
            painter.drawEllipse(-15, -6, 30, 12)
            painter.setBrush(QColor(255, 255, 255, 55))
            painter.drawEllipse(-10, -4, 17, 3)
            painter.restore()

        leaf(-28, 20, -28, wilt * 48)
        leaf(14, 8, 25, wilt * 48)
        leaf(-8, 40, 155, wilt * 55)
        leaf(27, 31, 18, wilt * 55)

        def flower(cx, cy, petal_color, size=1.0):
            painter.save()
            painter.translate(cx, cy)
            painter.scale(size * (1 - wilt * 0.13), size * (1 - wilt * 0.13))
            base = blend_color(petal_color, "#a99a70", wilt * 0.72)
            for layer, petal_count, radius, length, width in ((0, 10, 0, 23, 10), (1, 8, 3, 17, 8)):
                for angle in range(0, 360, int(360 / petal_count)):
                    painter.save()
                    painter.rotate(angle + (18 if layer else 0))
                    painter.setPen(QPen(base.darker(140), 0.8))
                    painter.setBrush(base.lighter(108 if layer == 0 else 118))
                    painter.drawEllipse(-width / 2, -radius - length + 3, width, length)
                    painter.restore()
            painter.setPen(QPen(QColor("#b87932"), 1))
            painter.setBrush(QColor("#e9a83e"))
            painter.drawEllipse(-8, -8, 16, 16)
            painter.setBrush(QColor("#fff0a6"))
            painter.drawEllipse(-4, -4, 8, 8)
            painter.restore()

        # Referanstaki gibi büyük, sevimli yeşil bitki yüzü
        painter.setPen(QPen(blend_color("#27643b", "#887d45", wilt), 3))
        painter.setBrush(blend_color("#65b94e", "#a5a05d", wilt))
        painter.drawEllipse(-43, -87, 86, 82)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(-24, -62, 18, 21)
        painter.drawEllipse(7, -62, 18, 21)
        painter.setBrush(QColor("#17251c"))
        painter.drawEllipse(-18, -56, 9, 12)
        painter.drawEllipse(13, -56, 9, 12)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(-16, -55, 4, 4)
        painter.drawEllipse(15, -55, 4, 4)
        painter.setBrush(QColor(232, 112, 111, 150))
        painter.drawEllipse(-33, -40, 13, 7)
        painter.drawEllipse(20, -40, 13, 7)
        painter.setPen(QPen(QColor("#243b24"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if wilt > 0.05:
            painter.drawArc(-9, -32, 20, 13, 20 * 16, 140 * 16)
        else:
            painter.drawArc(-10, -36, 21, 17, 200 * 16, 140 * 16)
        painter.restore()
        # Saksı, toprak ve dekoratif çizgiler
        painter.setPen(QPen(QColor("#9c5737"), 1))
        painter.setBrush(QColor("#d77d50"))
        painter.drawPolygon([QPoint(119, 68), QPoint(187, 68), QPoint(178, 105), QPoint(128, 105)])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#f0a16e"))
        painter.drawRoundedRect(115, 63, 76, 10, 4, 4)
        painter.setBrush(QColor("#79513a"))
        painter.drawEllipse(124, 65, 58, 5)
        painter.setPen(QPen(QColor("#f6c19b"), 2))
        painter.drawLine(132, 82, 174, 82)
        painter.drawLine(135, 91, 171, 91)
        # Sulama aparatı: bitkinin sağında sürekli görünür.
        painter.save()
        painter.setPen(QPen(QColor("#54798a"), 2))
        painter.setBrush(QColor("#8fd0df"))
        painter.drawRoundedRect(337, 178, 29, 36, 7, 7)
        painter.setBrush(QColor("#b8e8ed"))
        painter.drawEllipse(341, 174, 21, 10)
        painter.setBrush(QColor("#8fd0df"))
        painter.drawPolygon([QPoint(360, 185), QPoint(382, 175), QPoint(386, 181), QPoint(364, 196)])
        painter.setBrush(QColor("#54798a"))
        painter.drawEllipse(380, 173, 9, 7)
        painter.setBrush(QColor("#d8f5f7"))
        painter.drawEllipse(345, 184, 8, 20)
        painter.restore()
        if time.time() < self.watering_animation_until:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(70, 180, 235, 230))
            painter.drawEllipse(385, 185, 6, 10)
            painter.drawEllipse(391, 195, 5, 8)
            painter.drawEllipse(380, 198, 5, 8)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.show_menu(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        self.pointer_pos = event.position().toPoint()
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)
            event.accept()
        else:
            self.update()

    def show_menu(self, position):
        menu = QMenu(self)
        alarm_action = QAction("Alarm / Hatırlatma ekle", self)
        alarm_action.triggered.connect(self.manage_alarms)
        menu.addAction(alarm_action)
        menu.addSeparator()
        startup_action = QAction("Bilgisayar açılınca başlat", self)
        startup_action.setCheckable(True)
        startup_action.setChecked(startup_enabled())
        startup_action.setEnabled(False)
        menu.addAction(startup_action)
        menu.addSeparator()
        exit_action = QAction("Saati kapat", self)
        exit_action.triggered.connect(QApplication.quit)
        menu.addAction(exit_action)
        menu.exec(position)

    def manage_alarms(self):
        dialog = AlarmManager(self, self.alarms)
        dialog.exec()

    def change_startup(self, enabled):
        try:
            set_startup(enabled)
        except OSError as error:
            QMessageBox.warning(self, "Başlangıç ayarı", f"Ayar kaydedilemedi:\n{error}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Alarm penceresi veya alarm yöneticisi kapanınca tüm uygulamanın
    # kapanmasını engelle. Uygulama yalnızca saat üzerindeki X ile kapatılır.
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Masaüstü Duvar Saati")
    clock = AnalogClock()
    # İlk çalıştırmada Windows oturum açılışına otomatik başlatma kaydı ekle.
    # Kullanıcı daha sonra sağ tık menüsünden bu ayarı kapatabilir.
    if sys.platform == "win32":
        try:
            set_startup(True)
        except OSError:
            pass
    sys.exit(app.exec())
