import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QProgressBar, QFrame, QInputDialog
)
from PyQt6.QtCore import Qt, QTimer
from core import SystemCore

class BoosterWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.core = SystemCore()
        self.is_pro = self.core.check_saved_pro()
        self.init_ui()
        self.update_stats()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1500)

    def init_ui(self):
        self.setWindowTitle("PulseCore Booster")
        self.setFixedSize(410, 580)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.container = QFrame(self)
        self.container.setGeometry(10, 10, 390, 560)
        self.container.setStyleSheet('''
            QFrame {
                background-color: rgba(18, 20, 28, 248);
                border: 1px solid rgba(255, 255, 255, 30);
                border-radius: 20px;
                color: #FFFFFF;
                font-family: Sans-Serif;
            }
        ''')

        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(24, 20, 24, 24)
        layout.setSpacing(12)

        top_bar = QHBoxLayout()
        self.title = QLabel("⚡ PULSECORE PRO" if self.is_pro else "⚡ PULSECORE FREE")
        color = "#FFAB00" if self.is_pro else "#00E5FF"
        self.title.setStyleSheet(f"font-size: 15px; font-weight: bold; color: {color}; border: none;")

        key_btn = QPushButton("🔑")
        key_btn.setFixedSize(28, 28)
        key_btn.clicked.connect(self.manual_key_dialog)
        key_btn.setStyleSheet('''
            QPushButton {
                background: rgba(255, 171, 0, 25);
                border: 1px solid rgba(255, 171, 0, 80);
                border-radius: 14px;
                color: #FFAB00;
                font-size: 12px;
            }
            QPushButton:hover { background: rgba(255, 171, 0, 60); }
        ''')
        top_bar.addWidget(self.title)
        top_bar.addStretch()
        top_bar.addWidget(key_btn)

        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet('''
            QPushButton {
                background: rgba(255, 255, 255, 15);
                border: none;
                border-radius: 14px;
                color: #AAA;
                font-weight: bold;
            }
            QPushButton:hover { background: #FF4B4B; color: white; }
        ''')
        top_bar.addWidget(close_btn)
        layout.addLayout(top_bar)

        self.sys_info = QLabel("Система: загрузка...")
        self.sys_info.setStyleSheet("font-size: 12px; color: #7F8C9F; border: none;")
        layout.addWidget(self.sys_info)

        self.cpu_label = QLabel("CPU: 0%")
        self.cpu_label.setStyleSheet("font-size: 13px; color: #B0B8C8; border: none;")
        self.cpu_bar = self.create_bar("#00E5FF")
        layout.addWidget(self.cpu_label)
        layout.addWidget(self.cpu_bar)

        self.ram_label = QLabel("RAM: 0 / 0 ГБ")
        self.ram_label.setStyleSheet("font-size: 13px; color: #B0B8C8; border: none;")
        self.ram_bar = self.create_bar("#7C4DFF")
        layout.addWidget(self.ram_label)
        layout.addWidget(self.ram_bar)

        layout.addStretch()

        self.status_label = QLabel("Сканирование...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("font-size: 13px; color: #E0E6ED; border: none;")
        layout.addWidget(self.status_label)

        self.boost_btn = QPushButton("🧹 ОЧИСТИТЬ МУСОР")
        self.boost_btn.setFixedHeight(46)
        self.boost_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.boost_btn.clicked.connect(self.run_boost)
        self.boost_btn.setStyleSheet('''
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00E5FF, stop:1 #7C4DFF);
                border: none;
                border-radius: 14px;
                color: #0B0D14;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover { opacity: 0.9; }
        ''')
        layout.addWidget(self.boost_btn)

        self.game_btn = QPushButton("🔥 ИГРОВОЙ РЕЖИМ [PRO]")
        self.game_btn.setFixedHeight(44)
        self.game_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.game_btn.clicked.connect(self.run_game_mode)
        self.game_btn.setStyleSheet(self.pro_btn_style())
        layout.addWidget(self.game_btn)

        self.sort_btn = QPushButton("📁 РАЗОБРАТЬ ЗАГРУЗКИ [PRO]")
        self.sort_btn.setFixedHeight(44)
        self.sort_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sort_btn.clicked.connect(self.run_sort_downloads)
        self.sort_btn.setStyleSheet(self.pro_btn_style())
        layout.addWidget(self.sort_btn)

        junk = self.core.scan_junk()
        self.status_label.setText(f"Найдено временных файлов: {junk} МБ")

    def pro_btn_style(self):
        return '''
            QPushButton {
                background: rgba(255, 171, 0, 25);
                border: 1px solid #FFAB00;
                border-radius: 14px;
                color: #FFAB00;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover { background: rgba(255, 171, 0, 50); }
        '''

    def create_bar(self, color):
        bar = QProgressBar()
        bar.setFixedHeight(10)
        bar.setTextVisible(False)
        bar.setStyleSheet(f'''
            QProgressBar {{
                background-color: rgba(255, 255, 255, 15);
                border: none;
                border-radius: 5px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 5px;
            }}
        ''')
        return bar

    def update_stats(self):
        s = self.core.get_system_stats()
        self.sys_info.setText(f"ОС: {s['os']}  •  Свободно на диске: {s['disk_free_gb']} ГБ")
        self.cpu_label.setText(f"Нагрузка CPU: {s['cpu']}%")
        self.cpu_bar.setValue(int(s["cpu"]))
        self.ram_label.setText(f"Память RAM: {s['ram_used_gb']} / {s['ram_total_gb']} ГБ ({s['ram_percent']}%)")
        self.ram_bar.setValue(int(s["ram_percent"]))

    def manual_key_dialog(self):
        if self.is_pro:
            self.status_label.setText("👑 У вас активирована пожизненная PRO-версия!")
        else:
            self.check_pro_access()

    def check_pro_access(self) -> bool:
        if self.is_pro:
            return True
        key, ok = QInputDialog.getText(self, "Активация PRO", "Введите лицензионный ключ:")
        if ok and self.core.verify_key(key):
            self.is_pro = True
            self.title.setText("⚡ PULSECORE PRO")
            self.title.setStyleSheet("font-size: 15px; font-weight: bold; color: #FFAB00; border: none;")
            self.status_label.setText("🎉 PRO-версия активирована!")
            return True
        elif ok:
            self.status_label.setText("❌ Неверный ключ активации")
        return False

    def run_boost(self):
        res = self.core.clean_junk()
        self.status_label.setText(f"✅ Удалено объектов: {res['deleted_items']} ({res['freed_mb']} МБ)")
        self.update_stats()

    def run_game_mode(self):
        if not self.check_pro_access():
            return
        res = self.core.activate_game_mode()
        self.status_label.setText(
            f"🚀 Игровой режим: закрыто процессов {res['closed_apps']}, освобождено {res['freed_ram_mb']} МБ RAM"
        )
        self.update_stats()

    def run_sort_downloads(self):
        if not self.check_pro_access():
            return
        moved = self.core.sort_downloads()
        self.status_label.setText(f"📁 В папке Загрузки рассортировано файлов: {moved}")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = BoosterWindow()
    win.show()
    sys.exit(app.exec())
