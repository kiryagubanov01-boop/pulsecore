from __future__ import annotations

import sys
import traceback
from datetime import datetime

from PyQt6.QtCore import Qt, QSettings, QSize, QThread, QTimer, QObject, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QProgressBar, QPushButton, QSpinBox, QStyle,
    QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from core import JunkPreview, SortResult, SystemCore
from licensing import activate, deactivate, load_activation, mask_key

APP_TITLE = "PulseCore"

STYLE = """
QWidget { color: #E8EDF6; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 13px; }
QMainWindow, #shell { background: transparent; }
#shell { background: rgba(15, 18, 27, 252); border: 1px solid rgba(255,255,255,28); border-radius: 18px; }
#titleBar { background: transparent; border-bottom: 1px solid rgba(255,255,255,18); }
#sidebar { background: rgba(11, 14, 22, 210); border-right: 1px solid rgba(255,255,255,16); }
#brand { font-size: 18px; font-weight: 800; letter-spacing: 2px; color: #FFFFFF; }
#brandDot { color: #00E5FF; }
#version { color: #77839A; font-size: 11px; }
#navButton {
    background: transparent; border: none; border-radius: 10px; padding: 11px 14px;
    color: #9AA7BC; text-align: left; font-size: 13px; font-weight: 600;
}
#navButton:hover { background: rgba(255,255,255,12); color: #FFFFFF; }
#navButton:checked { background: rgba(0,229,255,20); color: #00E5FF; border: 1px solid rgba(0,229,255,55); }
#pageTitle { font-size: 21px; font-weight: 700; color: #FFFFFF; }
#muted { color: #8793A8; font-size: 12px; }
#card { background: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,14); border-radius: 14px; }
#cardTitle { color: #9AA7BC; font-size: 12px; font-weight: 600; }
#metricValue { font-size: 26px; font-weight: 700; color: #FFFFFF; }
#metricUnit { color: #8793A8; font-size: 12px; }
#primary, #accent {
    border: none; border-radius: 10px; padding: 11px 18px; font-weight: 700; color: #08121A;
}
#primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #00E5FF,stop:1 #7C4DFF); }
#accent { background: rgba(255,171,0,22); border: 1px solid #FFAB00; color: #FFAB00; }
#ghost { background: rgba(255,255,255,8); border: 1px solid rgba(255,255,255,18); border-radius: 10px; padding: 10px 16px; color: #C9D3E3; }
#primary:hover, #accent:hover, #ghost:hover { margin: 1px; }
#primary:disabled, #accent:disabled, #ghost:disabled { background: rgba(255,255,255,8); color: #5E697D; border: none; }
#winButton { background: transparent; border: none; border-radius: 8px; font-size: 16px; color: #9AA7BC; width: 30px; height: 28px; }
#winButton:hover { background: rgba(255,255,255,14); color: #FFFFFF; }
#winClose:hover { background: #E04545; color: #FFFFFF; }
#chip { border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 700; }
#chipFree { background: rgba(0,229,255,16); color: #00E5FF; }
#chipPro { background: rgba(255,171,0,20); color: #FFAB00; }
QListWidget { background: rgba(255,255,255,5); border: 1px solid rgba(255,255,255,12); border-radius: 12px; padding: 6px; }
QListWidget::item { background: transparent; border-radius: 8px; padding: 8px; }
QListWidget::item:hover { background: rgba(255,255,255,8); }
QListWidget::item:selected { background: rgba(0,229,255,12); }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 5px; border: 1px solid #5D6B80; background: rgba(255,255,255,6); }
QCheckBox::indicator:checked { border-color: #00E5FF; background: #00E5FF; }
QLineEdit { background: rgba(255,255,255,7); border: 1px solid rgba(255,255,255,18); border-radius: 10px; padding: 10px 12px; color: #FFFFFF; }
QLineEdit:focus { border-color: #00E5FF; }
QSpinBox { background: rgba(255,255,255,7); border: 1px solid rgba(255,255,255,18); border-radius: 10px; padding: 6px 10px; }
QProgressBar { background: rgba(255,255,255,10); border: none; border-radius: 6px; height: 8px; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #00E5FF,stop:1 #7C4DFF); border-radius: 6px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,18); border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #1C2230; color: #E8EDF6; border: 1px solid rgba(255,255,255,20); padding: 5px; }
"""


class Worker(QObject):
    finished = pyqtSignal(object)
    failed = pyqtSignal(str)
    done = pyqtSignal()

    def __init__(self, function, args: tuple, kwargs: dict) -> None:
        super().__init__()
        self.function = function
        self.args = args
        self.kwargs = kwargs

    def run(self) -> None:
        try:
            self.finished.emit(self.function(*self.args, **self.kwargs))
        except Exception:
            self.failed.emit(traceback.format_exc(limit=2))
        finally:
            self.done.emit()


class TitleBar(QFrame):
    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.window_ref = window
        self.setObjectName("titleBar")
        self.setFixedHeight(46)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 12, 0)
        layout.setSpacing(8)
        logo = QLabel("PULSECORE")
        logo.setObjectName("brand")
        layout.addWidget(logo)
        dot = QLabel("•")
        dot.setObjectName("brandDot")
        layout.addWidget(dot)
        self.status_chip = QLabel("FREE")
        self.status_chip.setObjectName("chip")
        self.status_chip.setStyleSheet("background: rgba(0,229,255,16); color: #00E5FF;")
        layout.addWidget(self.status_chip)
        layout.addStretch()
        self.status_label = QLabel("Готово")
        self.status_label.setObjectName("muted")
        layout.addWidget(self.status_label)
        layout.addSpacing(12)
        for text, name, handler, tooltip in (
            ("–", "winButton", window.showMinimized, "Свернуть"),
            ("□", "winButton", window.toggle_maximized, "Развернуть"),
            ("×", "winClose", window.quit_app, "Закрыть"),
        ):
            button = QPushButton(text)
            button.setObjectName(name)
            button.setToolTip(tooltip)
            button.clicked.connect(handler)
            layout.addWidget(button)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint() - self.window_ref.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and hasattr(self, "drag_origin"):
            self.window_ref.move(event.globalPosition().toPoint() - self.drag_origin)
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        self.window_ref.toggle_maximized()


class Page(QWidget):
    def __init__(self, main: "MainWindow", title: str, subtitle: str) -> None:
        super().__init__()
        self.main = main
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 22, 28, 24)
        outer.setSpacing(6)
        header = QHBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        header.addWidget(heading)
        header.addStretch()
        outer.addLayout(header)
        description = QLabel(subtitle)
        description.setObjectName("muted")
        description.setWordWrap(True)
        outer.addWidget(description)
        outer.addSpacing(10)
        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        outer.addLayout(self.body)
        outer.addStretch()

    def set_pro(self, enabled: bool) -> None:
        return None


def make_card(title: str) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    label = QLabel(title)
    label.setObjectName("cardTitle")
    layout.addWidget(label)
    return card, layout


class OverviewPage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Обзор системы", "Актуальные показатели и быстрый доступ к основным действиям")
        grid = QGridLayout()
        grid.setSpacing(12)
        self.metrics: dict[str, tuple[QLabel, QProgressBar, QLabel]] = {}
        for column, (key, name) in enumerate((("cpu", "Процессор"), ("ram", "Память"), ("disk", "Диск"))):
            card, layout = make_card(name)
            value = QLabel("—")
            value.setObjectName("metricValue")
            detail = QLabel("")
            detail.setObjectName("muted")
            bar = QProgressBar()
            bar.setTextVisible(False)
            layout.addWidget(value)
            layout.addWidget(bar)
            layout.addWidget(detail)
            grid.addWidget(card, 0, column)
            self.metrics[key] = (value, bar, detail)
        self.body.addLayout(grid)

        quick_card, quick_layout = make_card("Быстрые действия")
        row = QHBoxLayout()
        self.scan_button = QPushButton("Проверить мусор")
        self.scan_button.setObjectName("primary")
        self.scan_button.clicked.connect(lambda: (main.show_page(1), main.cleaner.scan()))
        self.game_button = QPushButton("Игровой режим")
        self.game_button.setObjectName("ghost")
        self.game_button.clicked.connect(lambda: main.show_page(2))
        self.files_button = QPushButton("Загрузки")
        self.files_button.setObjectName("ghost")
        self.files_button.clicked.connect(lambda: main.show_page(3))
        for button in (self.scan_button, self.game_button, self.files_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(button)
        quick_layout.addLayout(row)
        self.body.addWidget(quick_card)

        log_card, log_layout = make_card("Журнал действий")
        self.log_list = QListWidget()
        self.log_list.setMaximumHeight(150)
        log_layout.addWidget(self.log_list)
        self.body.addWidget(log_card)

    def refresh(self) -> None:
        stats = self.main.core.get_system_stats()
        cpu_value, cpu_bar, cpu_detail = self.metrics["cpu"]
        cpu_value.setText(f"{int(stats['cpu'])}%")
        cpu_bar.setValue(int(stats["cpu"]))
        cpu_detail.setText("Текущая загрузка")
        ram_value, ram_bar, ram_detail = self.metrics["ram"]
        ram_value.setText(f"{int(stats['ram_percent'])}%")
        ram_bar.setValue(int(stats["ram_percent"]))
        ram_detail.setText(f"{stats['ram_used_gb']} / {stats['ram_total_gb']} ГБ")
        disk_value, disk_bar, disk_detail = self.metrics["disk"]
        disk_value.setText(f"{stats['disk_free_gb']} ГБ")
        disk_bar.setValue(int(stats["disk_percent"]))
        disk_detail.setText(f"Свободно из {stats['disk_total_gb']} ГБ ({stats['disk_path']})")

    def set_pro(self, enabled: bool) -> None:
        self.game_button.setText("Игровой режим" if enabled else "Игровой режим (PRO)")


class CleanerPage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Очистка", "Удаляются только файлы старше заданного возраста из проверенных кэшей")
        card, layout = make_card("Обнаруженные данные")
        controls = QHBoxLayout()
        self.scan_button = QPushButton("Сканировать")
        self.scan_button.setObjectName("primary")
        self.scan_button.clicked.connect(self.scan)
        self.clean_button = QPushButton("Очистить выбранное")
        self.clean_button.setObjectName("accent")
        self.clean_button.clicked.connect(self.clean)
        self.total_label = QLabel("Нажмите «Сканировать» для анализа")
        self.total_label.setObjectName("muted")
        for button in (self.scan_button, self.clean_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            controls.addWidget(button)
        controls.addStretch()
        controls.addWidget(self.total_label)
        layout.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        layout.addWidget(self.list)
        self.body.addWidget(card)
        self.previews: dict[str, JunkPreview] = {}

    def scan(self) -> None:
        self.progress.setRange(0, 0)
        self.progress.setVisible(True)
        self.main.run_task(
            self.main.core.scan_junk,
            kwargs={"older_than_hours": self.main.cleanup_hours()},
            on_done=self.on_scan,
            busy=(self.scan_button, self.clean_button),
        )

    def on_scan(self, previews: dict[str, JunkPreview]) -> None:
        self.previews = previews
        self.list.clear()
        total = 0
        count = 0
        for preview in previews.values():
            if preview.count == 0:
                continue
            item = QListWidgetItem()
            checkbox = QCheckBox(
                f"{preview.target.label}  —  {preview.size / (1024 ** 2):.1f} МБ, {preview.count} файлов"
            )
            checkbox.setChecked(True)
            checkbox.setToolTip(str(preview.target.path))
            item.setSizeHint(QSize(20, 34))
            item.setData(Qt.ItemDataRole.UserRole, preview.target.key)
            self.list.addItem(item)
            self.list.setItemWidget(item, checkbox)
            total += preview.size
            count += preview.count
        self.total_label.setText(f"Найдено {count} файлов, {total / (1024 ** 2):.1f} МБ")
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        self.clean_button.setEnabled(count > 0)
        self.main.log(f"Сканирование завершено: {count} файлов")

    def clean(self) -> None:
        selected: dict[str, JunkPreview] = {}
        for index in range(self.list.count()):
            item = self.list.item(index)
            checkbox = self.list.itemWidget(item)
            if checkbox is not None and checkbox.isChecked():
                key = item.data(Qt.ItemDataRole.UserRole)
                if key in self.previews:
                    selected[key] = self.previews[key]
        if not selected:
            self.main.notify("Выберите хотя бы одну категорию", "Внимание")
            return
        amount = sum(preview.size for preview in selected.values()) / (1024 ** 2)
        if self.main.confirm_actions() and not self.main.confirm(
            f"Будет удалено {sum(p.count for p in selected.values())} файлов (~{amount:.1f} МБ) из кэшей. Продолжить?"
        ):
            return
        self.progress.setRange(0, 0)
        self.progress.setVisible(True)
        self.main.run_task(
            self.main.core.clean_junk,
            kwargs={"previews": selected},
            on_done=self.on_clean,
            busy=(self.scan_button, self.clean_button),
        )

    def on_clean(self, result) -> None:
        data = result.as_dict() if hasattr(result, "as_dict") else result
        self.main.log(f"Очищено {data['deleted_items']} файлов, {data['freed_mb']} МБ")
        self.main.notify(f"Освобождено {data['freed_mb']} МБ", "Готово")
        self.scan()


class GameModePage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Игровой режим", "Временно закрывает фоновые приложения, расходующие память и CPU")
        warning, warning_layout = make_card("Важно")
        note = QLabel(
            "Незаданные изменения в закрытых приложениях будут потеряны. "
            "Проверьте список перед применением."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        warning_layout.addWidget(note)
        self.body.addWidget(warning)

        card, layout = make_card("Обнаруженные процессы")
        controls = QHBoxLayout()
        self.refresh_button = QPushButton("Найти процессы")
        self.refresh_button.setObjectName("ghost")
        self.refresh_button.clicked.connect(self.refresh_processes)
        self.apply_button = QPushButton("Применить режим")
        self.apply_button.setObjectName("accent")
        self.apply_button.clicked.connect(self.apply)
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.apply_button)
        controls.addStretch()
        layout.addLayout(controls)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        layout.addWidget(self.list)
        self.body.addWidget(card)
        self.locked = QLabel("Доступно после активации PRO")
        self.locked.setObjectName("muted")
        self.body.addWidget(self.locked)

    def refresh_processes(self) -> None:
        processes = self.main.core.find_heavy_processes()
        self.list.clear()
        for process in processes:
            item = QListWidgetItem()
            checkbox = QCheckBox(f"{process.name}  —  {process.memory_mb:.0f} МБ (PID {process.pid})")
            checkbox.setChecked(True)
            item.setData(Qt.ItemDataRole.UserRole, process.pid)
            item.setSizeHint(QSize(20, 34))
            self.list.addItem(item)
            self.list.setItemWidget(item, checkbox)
        if not processes:
            placeholder = QListWidgetItem("Подходящие процессы не найдены")
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(placeholder)
        self.main.log(f"Найдено процессов для игрового режима: {len(processes)}")

    def apply(self) -> None:
        pids = []
        for index in range(self.list.count()):
            item = self.list.item(index)
            checkbox = self.list.itemWidget(item)
            if checkbox is not None and checkbox.isChecked():
                pids.append(item.data(Qt.ItemDataRole.UserRole))
        if not pids:
            self.main.notify("Выберите процессы для закрытия", "Внимание")
            return
        if self.main.confirm_actions() and not self.main.confirm(
            f"Закрыть выбранных процессов: {len(pids)}? Несохранённые данные будут утеряны."
        ):
            return
        self.main.run_task(
            self.main.core.activate_game_mode,
            kwargs={"pids": pids},
            on_done=self.on_applied,
            busy=(self.refresh_button, self.apply_button),
        )

    def on_applied(self, result) -> None:
        data = result.as_dict() if hasattr(result, "as_dict") else result
        self.main.log(f"Игровой режим: закрыто {data['closed_apps']}, освобождено {data['freed_ram_mb']} МБ")
        self.main.notify(f"Освобождено {data['freed_ram_mb']} МБ RAM", "Готово")
        self.refresh_processes()

    def set_pro(self, enabled: bool) -> None:
        self.refresh_button.setEnabled(enabled)
        self.apply_button.setEnabled(enabled)
        self.locked.setVisible(not enabled)
        if not enabled:
            self.list.clear()


class DownloadsPage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Загрузки", "Файлы распределяются по категориям без перезаписи существующих")
        card, layout = make_card("Предпросмотр сортировки")
        controls = QHBoxLayout()
        self.plan_button = QPushButton("Показать файлы")
        self.plan_button.setObjectName("ghost")
        self.plan_button.clicked.connect(self.preview)
        self.sort_button = QPushButton("Разобрать")
        self.sort_button.setObjectName("accent")
        self.sort_button.clicked.connect(self.sort)
        self.undo_button = QPushButton("Отменить последнюю")
        self.undo_button.setObjectName("ghost")
        self.undo_button.clicked.connect(self.undo)
        for button in (self.plan_button, self.sort_button, self.undo_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            controls.addWidget(button)
        controls.addStretch()
        layout.addLayout(controls)
        self.list = QListWidget()
        layout.addWidget(self.list)
        self.body.addWidget(card)
        self.locked = QLabel("Доступно после активации PRO")
        self.locked.setObjectName("muted")
        self.body.addWidget(self.locked)
        self.result: SortResult | None = None

    def preview(self) -> None:
        self.main.run_task(
            self.main.core.plan_downloads,
            on_done=self.on_preview,
            busy=(self.plan_button, self.sort_button, self.undo_button),
        )

    def on_preview(self, result: SortResult) -> None:
        self.result = result
        self.list.clear()
        for move in result.moves:
            item = QListWidgetItem(f"{move.source.name}  →  {move.destination.parent.name}/")
            item.setToolTip(f"{move.source}\n{move.destination}")
            self.list.addItem(item)
        if not result.moves:
            item = QListWidgetItem("Файлы для сортировки не найдены")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.list.addItem(item)
        self.main.log(f"В загрузках найдено файлов для сортировки: {result.moved}")

    def sort(self) -> None:
        if self.result is None:
            self.preview()
            return
        if self.main.confirm_actions() and not self.main.confirm(
            f"Переместить {self.result.moved} файлов по папкам категорий?"
        ):
            return
        self.main.run_task(
            self.main.core.sort_downloads,
            on_done=self.on_sorted,
            busy=(self.plan_button, self.sort_button, self.undo_button),
        )

    def on_sorted(self, result: SortResult) -> None:
        self.main.log(f"Рассортировано файлов: {result.moved}")
        self.main.notify(f"Перемещено файлов: {result.moved}", "Готово")
        self.preview()

    def undo(self) -> None:
        undone, errors = self.main.core.undo_last_sort()
        if errors:
            self.main.notify("; ".join(errors), "Ошибка")
        else:
            self.main.notify(f"Отменено перемещений: {undone}", "Готово")
        self.main.log(f"Отмена сортировки: {undone} файлов")

    def set_pro(self, enabled: bool) -> None:
        self.plan_button.setEnabled(enabled)
        self.sort_button.setEnabled(enabled)
        self.undo_button.setEnabled(enabled)
        self.locked.setVisible(not enabled)
        if not enabled:
            self.list.clear()
            self.result = None


class LicensePage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Лицензия", "Активируйте PRO, чтобы открыть расширенные возможности")
        card, layout = make_card("Текущий статус")
        self.plan_label = QLabel("FREE")
        self.plan_label.setObjectName("metricValue")
        self.details_label = QLabel("Базовая версия: очистка и мониторинг")
        self.details_label.setObjectName("muted")
        layout.addWidget(self.plan_label)
        layout.addWidget(self.details_label)
        self.body.addWidget(card)

        form, form_layout = make_card("Активация")
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("PULSE-XXXXXXXXXXXXXXXX-XXXXXXXXXXXXX")
        self.key_input.returnPressed.connect(self.activate)
        form_layout.addWidget(self.key_input)
        buttons = QHBoxLayout()
        activate_button = QPushButton("Активировать")
        activate_button.setObjectName("primary")
        activate_button.clicked.connect(self.activate)
        deactivate_button = QPushButton("Деактивировать")
        deactivate_button.setObjectName("ghost")
        deactivate_button.clicked.connect(self.deactivate)
        copy_button = QPushButton("Скопировать ключ")
        copy_button.setObjectName("ghost")
        copy_button.clicked.connect(self.copy_key)
        for button in (activate_button, deactivate_button, copy_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(button)
        form_layout.addLayout(buttons)
        hint = QLabel("Ключ сохраняется локально в конфигурации пользователя.")
        hint.setObjectName("muted")
        form_layout.addWidget(hint)
        self.body.addWidget(form)

    def activate(self) -> None:
        key = self.key_input.text().strip()
        if not key:
            self.main.notify("Введите ключ", "Внимание")
            return
        license_info = activate(key)
        if license_info is None:
            self.main.notify("Ключ недействителен или срок его действия истёк", "Ошибка")
            return
        self.main.set_license(license_info)
        self.key_input.clear()
        self.main.log(f"Активирован план {license_info.plan.upper()}")
        self.main.notify("PRO-версия активирована", "Готово")

    def deactivate(self) -> None:
        if deactivate():
            self.main.set_license(None)
            self.main.log("Лицензия деактивирована")
            self.main.notify("Лицензия удалена с этого устройства", "Готово")
        else:
            self.main.notify("Активной лицензии нет", "Внимание")

    def copy_key(self) -> None:
        if self.main.license is None:
            self.main.notify("Нет активного ключа", "Внимание")
            return
        QApplication.clipboard().setText(self.main.license.key)
        self.main.notify("Ключ скопирован", "Готово")

    def set_pro(self, enabled: bool) -> None:
        if self.main.license is None:
            self.plan_label.setText("FREE")
            self.details_label.setText("Базовая версия: очистка и мониторинг")
            return
        license_info = self.main.license
        self.plan_label.setText(license_info.plan.upper())
        if license_info.expires_at == 0:
            term = "бессрочная лицензия"
        else:
            term = f"действует ещё {license_info.expires_in_days} дн."
        self.details_label.setText(f"{mask_key(license_info.key)} • {term}")


class SettingsPage(Page):
    def __init__(self, main: "MainWindow") -> None:
        super().__init__(main, "Настройки", "Поведение приложения сохраняется автоматически")
        card, layout = make_card("Очистка и подтверждения")
        self.confirm_checkbox = QCheckBox("Подтверждать удаление и закрытие процессов")
        self.confirm_checkbox.setChecked(main.confirm_actions())
        self.confirm_checkbox.toggled.connect(
            lambda value: main.settings.setValue("confirmActions", value)
        )
        self.tray_checkbox = QCheckBox("Сворачивать в трей при закрытии окна")
        self.tray_checkbox.setChecked(main.tray_enabled())
        self.tray_checkbox.toggled.connect(lambda value: main.settings.setValue("trayEnabled", value))
        age_row = QHBoxLayout()
        age_label = QLabel("Возраст файлов в кэше (часов):")
        age_label.setObjectName("muted")
        self.age_spin = QSpinBox()
        self.age_spin.setRange(0, 720)
        self.age_spin.setValue(main.cleanup_hours())
        self.age_spin.valueChanged.connect(lambda value: main.settings.setValue("cleanupHours", value))
        age_row.addWidget(age_label)
        age_row.addWidget(self.age_spin)
        age_row.addStretch()
        for widget in (self.confirm_checkbox, self.tray_checkbox):
            layout.addWidget(widget)
        layout.addLayout(age_row)
        self.body.addWidget(card)

        about, about_layout = make_card("О приложении")
        version = QLabel(f"{APP_TITLE} 1.0 • Python {sys.version.split()[0]} • PyQt6")
        version.setObjectName("muted")
        about_layout.addWidget(version)
        self.body.addWidget(about)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = QSettings("PulseCore", "PulseCore")
        self.core = SystemCore()
        self.license = load_activation()
        self.threads: set[QThread] = set()
        self.workers: set[Worker] = set()
        self.tray: QSystemTrayIcon | None = None
        self.force_quit = False
        self.setWindowTitle(APP_TITLE)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(940, 660)
        self.resize(1060, 740)
        self.setStyleSheet(STYLE)
        self.build_interface()
        self.center_on_screen()
        self.setup_tray()
        self.setup_shortcuts()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_stats)
        self.timer.start(2000)
        self.show_page(int(self.settings.value("lastPage", 0, type=int)))
        self.refresh_license()
        self.refresh_stats()
        self.log("PulseCore запущен")

    def build_interface(self) -> None:
        shell = QFrame()
        shell.setObjectName("shell")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(Qt.GlobalColor.black)
        shell.setGraphicsEffect(shadow)
        self.setCentralWidget(shell)
        root = QVBoxLayout(shell)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self.title_bar = TitleBar(self)
        root.addWidget(self.title_bar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(212)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(14, 18, 12, 16)
        side_layout.setSpacing(4)
        name = QLabel("PULSECORE")
        name.setObjectName("brand")
        side_layout.addWidget(name)
        tagline = QLabel("Система под контролем")
        tagline.setObjectName("version")
        side_layout.addWidget(tagline)
        side_layout.addSpacing(18)
        self.stack = QStackedWidget()
        labels = ("Обзор", "Очистка", "Игровой режим", "Загрузки", "Лицензия", "Настройки")
        self.nav_buttons = []
        for index, label in enumerate(labels):
            button = QPushButton(f"  {index + 1}.  {label}")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            side_layout.addWidget(button)
            self.nav_buttons.append(button)
        side_layout.addStretch()
        self.plan_label = QLabel("План: FREE")
        self.plan_label.setObjectName("version")
        side_layout.addWidget(self.plan_label)
        self.key_label = QLabel("Ключ не активирован")
        self.key_label.setObjectName("version")
        self.key_label.setWordWrap(True)
        side_layout.addWidget(self.key_label)
        body.addWidget(sidebar)
        body.addWidget(self.stack)
        root.addLayout(body)

        self.overview = OverviewPage(self)
        self.cleaner = CleanerPage(self)
        self.games = GameModePage(self)
        self.downloads = DownloadsPage(self)
        self.license_page = LicensePage(self)
        self.settings_page = SettingsPage(self)
        for page in (self.overview, self.cleaner, self.games, self.downloads, self.license_page, self.settings_page):
            self.stack.addWidget(page)

    def center_on_screen(self) -> None:
        geometry = self.frameGeometry()
        screen = QApplication.primaryScreen()
        if screen is not None:
            geometry.moveCenter(screen.availableGeometry().center())
            self.move(geometry.topLeft())

    def setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        self.tray = QSystemTrayIcon(icon, self)
        menu = self.tray.contextMenu()
        if menu is None:
            menu = QMenu()
            self.tray.setContextMenu(menu)
        show_action = QAction("Показать", self)
        show_action.triggered.connect(self.show_window)
        quit_action = QAction("Выход", self)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(show_action)
        menu.addAction(quit_action)
        self.tray.activated.connect(lambda reason: self.show_window() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()

    def setup_shortcuts(self) -> None:
        for index in range(6):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda i=index: self.show_page(i))
        refresh = QShortcut(QKeySequence("Ctrl+R"), self)
        refresh.activated.connect(self.refresh_stats)

    def show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def toggle_maximized(self) -> None:
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def show_page(self, index: int) -> None:
        if not 0 <= index < self.stack.count():
            index = 0
        self.stack.setCurrentIndex(index)
        for number, button in enumerate(self.nav_buttons):
            button.setChecked(number == index)
        self.settings.setValue("lastPage", index)

    def confirm_actions(self) -> bool:
        return bool(self.settings.value("confirmActions", True, type=bool))

    def tray_enabled(self) -> bool:
        return bool(self.settings.value("trayEnabled", True, type=bool))

    def cleanup_hours(self) -> int:
        return int(self.settings.value("cleanupHours", 24, type=int))

    def run_task(self, function, on_done, kwargs=None, args=(), busy=()) -> None:
        thread = QThread(self)
        worker = Worker(function, args, kwargs or {})
        worker.moveToThread(thread)
        for button in busy:
            button.setEnabled(False)
        self.threads.add(thread)
        self.workers.add(worker)

        def finish() -> None:
            for button in busy:
                button.setEnabled(True)
            self.workers.discard(worker)
            self.threads.discard(thread)
            thread.quit()

        def failed(message: str) -> None:
            self.log(f"Ошибка: {message.splitlines()[-1]}")
            self.notify("Операция завершилась ошибкой", "Ошибка")

        thread.started.connect(worker.run)
        worker.finished.connect(on_done)
        worker.failed.connect(failed)
        worker.done.connect(finish)
        worker.done.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    def set_license(self, license_info) -> None:
        self.license = license_info
        self.refresh_license()

    def refresh_license(self) -> None:
        is_pro = self.license is not None and self.license.is_pro and self.license.is_valid
        chip_text = "PRO" if is_pro else "FREE"
        chip_style = (
            "background: rgba(255,171,0,20); color: #FFAB00;"
            if is_pro else "background: rgba(0,229,255,16); color: #00E5FF;"
        )
        self.title_bar.status_chip.setText(chip_text)
        self.title_bar.status_chip.setStyleSheet(chip_style)
        self.plan_label.setText(f"План: {chip_text}")
        self.key_label.setText(
            f"Ключ: {mask_key(self.license.key)}" if self.license else "Ключ не активирован"
        )
        for page in (self.overview, self.games, self.downloads, self.license_page):
            page.set_pro(is_pro)

    def refresh_stats(self) -> None:
        try:
            self.overview.refresh()
        except OSError as error:
            self.log(f"Ошибка чтения статистики: {error}")

    def log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"{timestamp}  {message}"
        self.title_bar.status_label.setText(message)
        self.overview.log_list.insertItem(0, QListWidgetItem(entry))
        while self.overview.log_list.count() > 50:
            self.overview.log_list.takeItem(self.overview.log_list.count() - 1)

    def notify(self, message: str, title: str = APP_TITLE) -> None:
        self.log(message)
        if self.tray is not None and self.tray.isVisible():
            self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 2500)

    def confirm(self, message: str) -> bool:
        answer = QMessageBox.question(
            self, APP_TITLE, message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def closeEvent(self, event) -> None:
        if self.force_quit or self.tray is None or not self.tray_enabled():
            event.accept()
            return
        event.ignore()
        self.hide()
        self.tray.showMessage(APP_TITLE, "Приложение осталось в системном трее", QSystemTrayIcon.MessageIcon.Information, 2000)

    def quit_app(self) -> None:
        self.force_quit = True
        if self.tray is not None:
            self.tray.hide()
        self.close()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
