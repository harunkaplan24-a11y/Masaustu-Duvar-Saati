import sys
import math
import random
import time
import os
import winreg
from PySide6.QtCore import Qt, QTimer, QByteArray, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QAction
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget, QMenu

# Minik Hamster: masaustunde dolasan sevimli masaustu dostu.
# PySide6 gerektirir. Hamster cizimi SVG olarak uygulamanin icindedir.

def enable_startup():
    if sys.platform != "win32":
        return
    run_key = r"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            pythonw = sys.executable.replace("python.exe", "pythonw.exe")
            command = f'"{pythonw}" "{os.path.abspath(__file__)}"'
            winreg.SetValueEx(key, "MinikHamster", 0, winreg.REG_SZ, command)
    except OSError:
        pass

FOODS = {
    "Ay cekirdegi 🌻": "🌻",
    "Havuc 🥕": "🥕",
    "Misir 🌽": "🌽",
    "Elma 🍎": "🍎",
    "Findik 🌰": "🌰",
    "Badem": "🥜",
}

def hamster_svg(mood):
    if mood == "sulk":
        eyes = '<path d="M104 119 Q115 108 126 119 M174 119 Q185 108 196 119" stroke="#34251f" stroke-width="7" fill="none" stroke-linecap="round"/>'
        mouth = '<path d="M140 157 Q150 145 160 157" stroke="#8d5148" stroke-width="5" fill="none" stroke-linecap="round"/>'
        brows = '<path d="M101 101 L128 108 M172 108 L199 101" stroke="#75452f" stroke-width="6" stroke-linecap="round"/>'
    elif mood == "excited":
        eyes = '<ellipse cx="115" cy="119" rx="12" ry="17" fill="#201914"/><ellipse cx="185" cy="119" rx="12" ry="17" fill="#201914"/><circle cx="119" cy="113" r="4" fill="white"/><circle cx="189" cy="113" r="4" fill="white"/>'
        mouth = '<ellipse cx="150" cy="157" rx="12" ry="16" fill="#7f3537"/>'
        brows = '<path d="M100 94 Q114 84 129 94 M171 94 Q186 84 200 94" stroke="#75452f" stroke-width="5" fill="none" stroke-linecap="round"/>'
    elif mood == "eating":
        eyes = '<path d="M103 118 Q115 128 127 118 M173 118 Q185 128 197 118" stroke="#34251f" stroke-width="6" fill="none" stroke-linecap="round"/>'
        mouth = '<ellipse cx="150" cy="157" rx="16" ry="10" fill="#743d35"/>'
        brows = ''
    else:
        eyes = '<ellipse cx="115" cy="119" rx="11" ry="16" fill="#201914"/><ellipse cx="185" cy="119" rx="11" ry="16" fill="#201914"/><circle cx="119" cy="113" r="4" fill="white"/><circle cx="189" cy="113" r="4" fill="white"/>'
        mouth = '<path d="M137 151 Q150 169 163 151" stroke="#8d5148" stroke-width="5" fill="none" stroke-linecap="round"/>'
        brows = ''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300" viewBox="0 0 300 300">
    <defs>
      <radialGradient id="fur" cx="43%" cy="28%" r="75%"><stop stop-color="#ffd59a"/><stop offset=".55" stop-color="#d98b49"/><stop offset="1" stop-color="#a85f32"/></radialGradient>
      <radialGradient id="cream"><stop stop-color="#fff8e9"/><stop offset="1" stop-color="#ead9bd"/></radialGradient>
      <linearGradient id="ear" x2="0" y2="1"><stop stop-color="#f6b4a4"/><stop offset="1" stop-color="#d87d72"/></linearGradient>
    </defs>
    <ellipse cx="150" cy="274" rx="91" ry="13" fill="#392b20" opacity=".16"/>
    <ellipse cx="82" cy="76" rx="42" ry="48" fill="url(#fur)"/><ellipse cx="218" cy="76" rx="42" ry="48" fill="url(#fur)"/>
    <ellipse cx="82" cy="78" rx="25" ry="31" fill="url(#ear)"/><ellipse cx="218" cy="78" rx="25" ry="31" fill="url(#ear)"/>
    <ellipse cx="150" cy="170" rx="111" ry="112" fill="url(#fur)"/>
    <g fill="#f5d9b1" opacity=".55"><circle cx="74" cy="142" r="7"/><circle cx="91" cy="105" r="5"/><circle cx="218" cy="144" r="6"/><circle cx="202" cy="96" r="5"/><circle cx="59" cy="183" r="5"/><circle cx="237" cy="186" r="5"/></g>
    <ellipse cx="150" cy="202" rx="76" ry="70" fill="url(#cream)"/>
    <ellipse cx="108" cy="148" rx="32" ry="27" fill="#fff5e7"/><ellipse cx="192" cy="148" rx="32" ry="27" fill="#fff5e7"/>
    {brows}{eyes}
    <ellipse cx="150" cy="143" rx="10" ry="8" fill="#ee9b9b"/>
    {mouth}
    <ellipse cx="93" cy="158" rx="15" ry="8" fill="#ef9b91" opacity=".42"/><ellipse cx="207" cy="158" rx="15" ry="8" fill="#ef9b91" opacity=".42"/>
    <path d="M130 174 Q115 181 108 177 M170 174 Q185 181 192 177" stroke="#b98b70" stroke-width="2" fill="none"/>
    <ellipse cx="105" cy="261" rx="27" ry="15" fill="#f0c5a7"/><ellipse cx="195" cy="261" rx="27" ry="15" fill="#f0c5a7"/>
    <g fill="#fff" opacity=".28"><circle cx="94" cy="92" r="5"/><circle cx="205" cy="83" r="4"/></g>
    </svg>'''

class HamsterPet(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                            Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.resize(170, 178)
        screen = QApplication.primaryScreen().availableGeometry()
        self.screen_rect = screen
        self.x = screen.left() + screen.width() // 2
        self.y = screen.bottom() - 190
        self.direction = 1
        self.mood = "normal"
        self.mood_until = 0.0
        self.bubble = ""
        self.bubble_until = 0.0
        self.food = ""
        self.phase = 0.0
        self.last_move = time.monotonic()
        self.drag_offset = None
        self.renderer = QSvgRenderer()
        self.refresh_svg()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(35)
        self.move(int(self.x), int(self.y))
        self.show()

    def refresh_svg(self):
        self.renderer.load(QByteArray(hamster_svg(self.mood).encode("utf-8")))

    def say(self, text, seconds=2.0):
        self.bubble = text
        self.bubble_until = time.monotonic() + seconds
        self.update()

    def tick(self):
        now = time.monotonic()
        self.phase += 0.12
        if self.mood == "sulk" and now >= self.mood_until:
            self.mood = "normal"
            self.refresh_svg()
            self.say("Baristik mi? 🥺", 2.5)
        if self.mood not in ("sulk", "excited", "eating") and self.drag_offset is None:
            self.x += self.direction * 1.15
            if self.x > self.screen_rect.right() - self.width() - 5:
                self.direction = -1
            elif self.x < self.screen_rect.left() + 5:
                self.direction = 1
            self.y = self.screen_rect.bottom() - 190 + math.sin(self.phase) * 2
            self.move(int(self.x), int(self.y))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bob = math.sin(self.phase * 1.8) * 2
        if self.mood == "excited":
            bob += abs(math.sin(self.phase * 3.5)) * 8
        p.save()
        p.translate(0, bob)
        self.renderer.render(p, QRectF(0, 0, 170, 170))
        p.restore()
        if time.monotonic() < self.bubble_until and self.bubble:
            p.setPen(QColor("#513322"))
            p.setBrush(QColor(255, 250, 235, 245))
            p.drawRoundedRect(5, 0, 160, 35, 12, 12)
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            p.drawText(QRectF(10, 2, 150, 30), Qt.AlignmentFlag.AlignCenter, self.bubble)
        if self.mood in ("excited", "eating") and self.food:
            p.setFont(QFont("Segoe UI Emoji", 23))
            p.drawText(QRectF(120, 108, 42, 42), Qt.AlignmentFlag.AlignCenter, FOODS.get(self.food, "🌻"))
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.open_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            if self.mood == "sulk":
                self.say("Hala kusugum... 😤", 1.5)
            else:
                self.say(random.choice(["Cik cik! 🐹", "Merhaba! ❤️", "Bir sey mi oldu?", "Pati pati!"]), 1.4)
                self.mood = "excited"
                self.refresh_svg()
                QTimer.singleShot(700, self.return_to_normal)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            pos = event.globalPosition().toPoint() - self.drag_offset
            self.x, self.y = pos.x(), pos.y()
            self.move(pos)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None

    def return_to_normal(self):
        if self.mood == "excited":
            self.mood = "normal"
            self.refresh_svg()

    def open_menu(self, pos):
        menu = QMenu()
        feed = menu.addMenu("🥕 Besle")
        for name in FOODS:
            action = QAction(name, self)
            action.triggered.connect(lambda checked=False, n=name: self.feed(n))
            feed.addAction(action)
        menu.addAction("🍽 Yem sec", lambda: self.feed(random.choice(list(FOODS))))
        menu.addSeparator()
        menu.addAction("🙅 Vazgec", self.sulk)
        menu.addSeparator()
        menu.addAction("Kapat", QApplication.quit)
        menu.exec(pos)

    def feed(self, food):
        if self.mood == "sulk":
            self.say("Simdi istemiyorum... 😒", 2)
            return
        self.food = food
        self.mood = "excited"
        self.refresh_svg()
        self.say("Ooo! " + food + " 😍", 2.5)
        self.mood_until = time.monotonic() + 2.5
        QTimer.singleShot(2500, self.start_eating)

    def start_eating(self):
        if self.mood == "excited":
            self.mood = "eating"
            self.refresh_svg()
            self.say("Ham ham ham! 😋", 2.2)
            QTimer.singleShot(2200, self.finish_eating)

    def finish_eating(self):
        if self.mood == "eating":
            self.mood = "normal"
            self.food = ""
            self.refresh_svg()
            self.say("Cok guzeldi! ❤️", 2)

    def sulk(self):
        self.mood = "sulk"
        self.mood_until = time.monotonic() + 60
        self.food = ""
        self.refresh_svg()
        self.say("Peki... sana kustum. 😠", 3)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Minik Hamster")
    enable_startup()
    pet = HamsterPet()
    sys.exit(app.exec())
