import math
import sys
import os
import json
import shutil
import threading
import time
import winreg
from datetime import datetime, timedelta
from PySide6.QtCore import Qt, QTimer, QPoint, QTime, QDate, QByteArray, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QAction, QFont, QPixmap, QPainterPath
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QMessageBox, QDialog, QTimeEdit,
    QLineEdit, QListWidget, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QSlider, QFileDialog, QComboBox, QDateEdit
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
    defaults = {"scale": 1.0, "clock_color": "#0f141c", "background_image": "", "pot_color": "#d77d50"}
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
        layout.addWidget(QLabel("Saksı rengi"))
        self.pot_color_combo = QComboBox()
        for label, color in [
            ("Terracotta", "#d77d50"),
            ("Kiremit", "#b85f45"),
            ("Krem", "#e6c89b"),
            ("Pastel pembe", "#df9eae"),
            ("Adaçayı yeşili", "#8da98b"),
            ("Lacivert", "#58758f"),
            ("Mor", "#9b7bb5"),
        ]:
            self.pot_color_combo.addItem(label, color)
        current_color = parent.pot_color
        color_index = self.pot_color_combo.findData(current_color)
        self.pot_color_combo.setCurrentIndex(max(0, color_index))
        layout.addWidget(self.pot_color_combo)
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
        self.clock.pot_color = self.pot_color_combo.currentData()
        self.clock.persist_settings()
        self.clock.update()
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
        layout.setContentsMargins(18, 205, 18, 12)
        self.message = QLabel(reminder or "Hatırlatma zamanı!")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setStyleSheet("font: bold 15px 'Segoe UI'; color:#263238;")
        self.message.hide()  # Not, kuşun tuttuğu kağıtta çizilir.
        self.close_button = QPushButton("Tamam, kapat")
        self.close_button.setStyleSheet(
            "QPushButton{background:#286b50;color:white;border:0;border-radius:9px;"
            "padding:10px 22px;font:bold 12px 'Segoe UI';}"
            "QPushButton:hover{background:#1e543e;}"
        )
        self.close_button.clicked.connect(self.close)
        self.close_button.hide()
        layout.addWidget(self.close_button, alignment=Qt.AlignmentFlag.AlignCenter)
        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(self.update)
        self.animation_timer.start(45)
        self.show()
        QTimer.singleShot(5000, self.close_button.show)
        threading.Thread(target=cuckoo_sound, daemon=True).start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Kuşun kanadının ucunda tuttuğu not kağıdı.
        paper = QRectF(204, 25, 139, 119)
        p.setPen(QPen(QColor("#b7a77f"), 1.5))
        p.setBrush(QColor("#fffdf5"))
        p.drawRoundedRect(paper, 8, 8)
        p.setPen(QPen(QColor("#e4d9bd"), 1))
        for y in (49, 70, 91, 112):
            p.drawLine(216, y, 331, y)
        note = self.reminder.strip() or "Hatırlatma zamanı!"
        p.setPen(QColor("#35463b"))
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.drawText(QRectF(215, 34, 117, 99),
                   Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, note)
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
        p.drawLine(151, 104, 222, 104)

        # Yanında neşeyle uçuşan iki minik kuş; kanatları sürekli çırpar.
        flap = math.sin(time.monotonic() * 13.0)
        def tiny_bird(cx, cy, color, phase=0.0, scale=1.0):
            p.save()
            p.translate(cx, cy + math.sin(time.monotonic() * 4.0 + phase) * 3)
            p.scale(scale, scale)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(-11, -5, 22, 13)
            p.drawEllipse(3, -11, 12, 12)
            p.setBrush(QColor("#f4c95d"))
            p.drawPolygon([QPoint(14, -7), QPoint(22, -4), QPoint(14, -1)])
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(9, -9, 4, 4)
            p.setBrush(QColor("#263238"))
            p.drawEllipse(11, -8, 2, 2)
            p.setPen(QPen(QColor(color).darker(125), 3,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            wing_y = -8 - abs(flap) * 10
            p.drawLine(-2, -1, -8, wing_y)
            p.restore()
        tiny_bird(36, 178, "#f0a85c", 0.0, 0.9)
        tiny_bird(290, 174, "#79b9d4", 1.8, 0.78)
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
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setToolTip("Alarmın çalacağı tarih")
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Hatırlatma notu (isteğe bağlı)")
        row.addWidget(self.date_edit)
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
            alarm_date = alarm.get("date", "Her gün")
            self.list_widget.addItem(f'{alarm_date}  {alarm["time"]}  —  {alarm["note"] or "Hatırlatma"}')

    def add_alarm(self):
        item = {
            "date": self.date_edit.date().toString("yyyy-MM-dd"),
            "time": self.time_edit.time().toString("HH:mm"),
            "note": self.note_edit.text().strip()
        }
        if item not in self.alarms:
            self.alarms.append(item)
            self.alarms.sort(key=lambda a: (a.get("date", ""), a["time"]))
            self.parent().persist_settings()
            self.refresh_list()
            self.note_edit.clear()

    def remove_alarm(self):
        index = self.list_widget.currentRow()
        if index >= 0:
            del self.alarms[index]
            self.parent().persist_settings()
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
        self.resize(460, 340)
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
        self.plant_water_level = max(0.0, min(10.0, float(self.settings.get("plant_water_level", 0.0))))
        self.plant_overwater_count = max(0, int(self.settings.get("plant_overwater_count", 0)))
        self.pot_color = self.settings.get("pot_color", "#d77d50")
        self.watering_until = 0.0
        self.watering_animation_until = 0.0
        self.alarms = list(self.settings.get("alarms", []))
        self.alarms_enabled = False
        self.fired_alarms = set()
        self.hourly_chimes = set()
        self.active_popups = []
        self.setToolTip("Saati veya bitkiyi sol tuşla tutup sürükleyebilirsin • Sağ tık: menü")
        self.settings_button = QPushButton("⚙", self)
        self.settings_button.hide()
        self.settings_button.setToolTip("Saat boyutu ve arka planı")
        self.settings_button.setStyleSheet(
            "QPushButton{background:rgba(235,245,255,225);color:#36536b;"
            "border:1px solid #9bb4c9;border-radius:19px;font:18px 'Segoe UI';}"
            "QPushButton:hover{background:#d9edff;}"
        )
        self.settings_button.clicked.connect(self.manage_settings)
        self.alarm_button = QPushButton("⏰", self)
        self.alarm_button.hide()
        self.alarm_button.setGeometry(388, 8, 38, 38)
        self.alarm_button.setToolTip("Alarm / Hatırlatma ekle")
        self.alarm_button.setStyleSheet(
            "QPushButton{background:rgba(255,248,225,225);color:#6b4936;"
            "border:1px solid #c99b70;border-radius:19px;font:18px 'Segoe UI';}"
            "QPushButton:hover{background:#ffe3a8;}"
        )
        self.alarm_button.clicked.connect(self.manage_alarms)
        self.close_button = QPushButton("×", self)
        self.close_button.hide()
        self.close_button.setGeometry(344, 8, 38, 38)
        self.close_button.setToolTip("Saati kapat")
        self.close_button.setStyleSheet(
            "QPushButton{background:rgba(255,235,230,225);color:#a33a32;"
            "border:1px solid #d58a7d;border-radius:19px;font:bold 23px 'Segoe UI';}"
            "QPushButton:hover{background:#f4b6aa;color:#70231e;}"
        )
        self.close_button.clicked.connect(QApplication.quit)
        self.set_clock_scale(self.clock_scale, persist=False)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(self.update)
        self.animation_timer.start(33)
        self.show()

    def set_clock_scale(self, scale, persist=True):
        self.clock_scale = max(0.7, min(1.6, float(scale)))
        self.resize(round(460 * self.clock_scale), round(340 * self.clock_scale))
        self.settings_button.setGeometry(round(304*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.close_button.setGeometry(round(348*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.alarm_button.setGeometry(round(392*self.clock_scale), round(8*self.clock_scale), round(38*self.clock_scale), round(38*self.clock_scale))
        self.update()
        if persist:
            self.persist_settings()

    def persist_settings(self):
        save_settings({"scale": self.clock_scale, "clock_color": self.clock_bg.name(), "background_image": self.background_image, "plant_growth": self.plant_growth, "plant_last_watered": self.plant_last_watered, "plant_water_level": self.plant_water_level, "plant_overwater_count": self.plant_overwater_count, "pot_color": self.pot_color, "alarms": self.alarms})

    def water_plant(self):
        now = time.time()
        hours_since_water = max(0.0, (now - self.plant_last_watered) / 3600.0)
        self.plant_water_level = max(0.0, self.plant_water_level - hours_since_water / 6.0) + 1.0
        # Üst üste 10 dakika içinde yapılan sulamaları say; ilk üçünde yüz üzülmez.
        if now - self.plant_last_watered <= 600:
            self.plant_overwater_count += 1
        else:
            self.plant_overwater_count = 1
        self.plant_growth = min(10, self.plant_growth + 1)
        self.plant_last_watered = now
        self.watering_until = time.monotonic() + 2.5
        self.watering_animation_until = time.time() + 2.0
        self.persist_settings()
        self.update()

    def plant_days_dry(self):
        return max(0.0, (time.time() - self.plant_last_watered) / 86400.0)

    def plant_wilt(self):
        days = self.plant_days_dry()
        return max(0.0, min(1.0, (days - 2.0) / 3.0))

    def current_water_level(self):
        hours_since_water = max(0.0, (time.time() - self.plant_last_watered) / 3600.0)
        return max(0.0, self.plant_water_level - hours_since_water / 6.0)

    def plant_overwater(self):
        # İlk üç sulamada yüz normal kalır; dördüncü ve sonraki sık sulamalarda üzülür.
        still_recovering = (time.time() - self.plant_last_watered) < 600
        return self.plant_overwater_count >= 4 and still_recovering

    def plant_vomiting(self):
        still_recovering = (time.time() - self.plant_last_watered) < 600
        return self.plant_overwater_count >= 4 and still_recovering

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
                alarm_date = alarm.get("date")
                # Tarihsiz eski alarmlar günlük; tarih seçilenler yalnızca o gün çalar.
                date_matches = (not alarm_date) or (alarm_date == now.date().isoformat())
                key = (alarm_date or "daily", now.date().isoformat(), alarm["time"])
                if date_matches and now.strftime("%H:%M") == alarm["time"] and key not in self.fired_alarms:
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

        # Referans görseldeki gibi dört renkli, yüzlü çizgi film çiçekleri.
        wilt = self.plant_wilt()
        overwater = self.plant_overwater()
        vomiting = self.plant_vomiting()
        thirsty = self.plant_days_dry() >= 2.0
        sad_face = overwater or thirsty
        growth = self.plant_growth / 10.0
        painter.save()
        painter.translate(153, 25)
        painter.rotate(self.plant_sway + wilt * 5)
        stem_color = QColor("#347a4b") if wilt <= 0.02 else QColor("#78936a")
        painter.setPen(QPen(stem_color, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(-40, 76, -48, -34)
        painter.drawLine(4, 76, 7, -66)
        painter.drawLine(48, 76, 53, -30)
        painter.drawLine(-12, 76, -22, 20)
        painter.setPen(Qt.PenStyle.NoPen)
        leaf = QColor("#4f9b61") if wilt <= 0.02 else QColor("#9a9b58")
        painter.setBrush(leaf)
        for x, y, angle in [(-28, 38, -25), (18, 30, 25), (-50, 57, 35), (42, 53, -30), (0, 60, 0)]:
            painter.save()
            painter.translate(x, y)
            painter.rotate(angle)
            painter.drawEllipse(-18, -7, 36, 14)
            painter.restore()

        def flower(cx, cy, petal_color, radius=23, petals=10):
            base = QColor(petal_color)
            if wilt > 0.02:
                base = base.lighter(100 + int(22 * wilt))
            painter.save()
            painter.translate(cx, cy)
            painter.scale(1.0 + growth * 0.22, 1.0 + growth * 0.22)
            # Dolgun, yuvarlak taç yapraklar
            for angle in range(0, 360, int(360 / petals)):
                painter.save()
                painter.rotate(angle)
                painter.setPen(QPen(base.darker(155), 1.2))
                painter.setBrush(base)
                painter.drawEllipse(-radius * 0.34, -radius * 1.02, radius * 0.68, radius * 0.88)
                painter.setPen(QPen(QColor(255, 255, 255, 95), 1.2))
                painter.drawLine(-2, -radius * 0.91, -2, -radius * 0.48)
                painter.restore()
            # Sarı yüz merkezi
            painter.setPen(QPen(QColor("#a66d28"), 1.4))
            painter.setBrush(QColor("#ffdf62"))
            painter.drawEllipse(-radius * 0.76, -radius * 0.76, radius * 1.52, radius * 1.52)
            if vomiting:
                # Aşırı sulamada gözler X olur; 10 dakika sonra normal yüze döner.
                painter.setPen(QPen(QColor("#26352d"), max(2, radius * 0.085),
                                    Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                for ex in (-radius * 0.26, radius * 0.26):
                    painter.drawLine(QPoint(int(ex-radius*0.10), int(-radius*0.19)),
                                     QPoint(int(ex+radius*0.10), int(radius*0.01)))
                    painter.drawLine(QPoint(int(ex+radius*0.10), int(-radius*0.19)),
                                     QPoint(int(ex-radius*0.10), int(radius*0.01)))
            else:
                painter.setPen(QPen(QColor("#ffffff"), 1.2))
                painter.setBrush(QColor("#ffffff"))
                painter.drawEllipse(-radius * 0.43, -radius * 0.27, radius * 0.34, radius * 0.43)
                painter.drawEllipse(radius * 0.10, -radius * 0.27, radius * 0.34, radius * 0.43)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#24352a"))
                painter.drawEllipse(-radius * 0.34, -radius * 0.14, radius * 0.17, radius * 0.25)
                painter.drawEllipse(radius * 0.19, -radius * 0.14, radius * 0.17, radius * 0.25)
                painter.setBrush(QColor("#ffffff"))
                painter.drawEllipse(-radius * 0.31, -radius * 0.12, radius * 0.07, radius * 0.08)
                painter.drawEllipse(radius * 0.22, -radius * 0.12, radius * 0.07, radius * 0.08)
            painter.setPen(QPen(QColor("#8a4b32"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            if vomiting:
                # Çok fazla sulanınca kusma efekti.
                painter.drawArc(QRectF(-radius * 0.22, radius * 0.12, radius * 0.44, radius * 0.28), 20 * 16, 140 * 16)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#78b957"))
                painter.drawEllipse(QRectF(radius * 0.48, radius * 0.28, radius * 0.22, radius * 0.36))
                painter.drawEllipse(QRectF(radius * 0.57, radius * 0.48, radius * 0.15, radius * 0.22))
                # Ağızdan aşağı akan belirgin yeşil kusmuk damlaları.
                painter.setPen(QPen(QColor("#5b963d"), 2))
                painter.drawLine(QPoint(int(radius*0.43), int(radius*0.42)),
                                 QPoint(int(radius*0.62), int(radius*0.88)))
                painter.drawLine(QPoint(int(radius*0.62), int(radius*0.88)),
                                 QPoint(int(radius*0.72), int(radius*0.95)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#78b957"))
                painter.drawEllipse(QRectF(radius*0.57, radius*0.82, radius*0.18, radius*0.25))
            elif sad_face:
                # İki gün susuz kalınca veya fazla su alınca üzgün yüz.
                painter.drawArc(QRectF(-radius * 0.24, radius * 0.12, radius * 0.48, radius * 0.32), 20 * 16, 140 * 16)
                painter.setPen(QPen(QColor("#75a85a"), 2))
                painter.drawPoint(int(-radius * 0.55), int(radius * 0.18))
                painter.drawPoint(int(radius * 0.55), int(radius * 0.18))
            else:
                painter.drawArc(QRectF(-radius * 0.24, radius * 0.02, radius * 0.48, radius * 0.42), 200 * 16, 140 * 16)
            painter.restore()

        flower(-48, -34, "#ed79ad", 26, 9)
        flower(7, -66, "#c91f32", 25, 12)
        flower(53, -30, "#e94a36", 25, 8)
        flower(-22, 20, "#f3a51d", 19, 8)
        painter.restore()

        # Saksı belirgin biçimde genişletildi; dört çiçeğin tamamı saksının üzerinde dengeli durur.
        # Saksı çiçeklerin genişliğine göre daha kompakt tutuldu.
        pot_growth = growth * 3
        pot = QColor(self.pot_color)
        painter.setPen(QPen(pot.darker(145), 1.5))
        painter.setBrush(pot)
        painter.drawPolygon([
            QPoint(int(91-pot_growth), 70), QPoint(int(215+pot_growth), 70),
            QPoint(int(202+pot_growth), 116), QPoint(int(104-pot_growth), 116)
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(pot.lighter(118))
        painter.drawRoundedRect(int(86-pot_growth), 63, int(134+pot_growth*2), 12, 5, 5)
        painter.setBrush(pot.darker(125))
        painter.drawEllipse(144, 98, 18, 5)

        # Sulama kabı yalnızca sulama sırasında çiçeğin dibinde görünür.
        if time.monotonic() < self.watering_until:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            elapsed = time.monotonic()
            tilt = -24 + math.sin(elapsed * 13) * 3
            painter.translate(196, 40)
            painter.rotate(tilt)
            painter.setPen(QPen(QColor("#70452e"), 3))
            painter.setBrush(QColor("#d7a15d"))
            painter.drawRoundedRect(0, 0, 34, 26, 7, 7)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(5, -9, 25, 23, 0, 180 * 16)
            painter.drawLine(2, 8, -16, -4)
            painter.drawLine(-16, -4, -23, 1)
            painter.setPen(QPen(QColor("#70452e"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(28, 5, 36, -2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#39bde8"))
            phase = (elapsed * 10) % 1.0
            for i in range(4):
                drop_x = -25 - i * 7
                drop_y = 2 + ((phase + i * 0.23) % 1.0) * 22
                painter.drawEllipse(QRectF(drop_x - 2, drop_y, 5, 7))
            painter.restore()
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
        water_action = QAction("💧 Çiçekleri sula", self)
        water_action.triggered.connect(self.water_plant)
        menu.addAction(water_action)
        menu.addSeparator()
        alarm_action = QAction("Alarm / Hatırlatma ekle", self)
        alarm_action.triggered.connect(self.manage_alarms)
        menu.addAction(alarm_action)
        menu.addSeparator()
        settings_action = QAction("Ayarlar", self)
        settings_action.triggered.connect(self.manage_settings)
        menu.addAction(settings_action)
        menu.addSeparator()
        exit_action = QAction("Kapat", self)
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
