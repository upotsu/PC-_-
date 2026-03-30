import os
import sys
import sqlite3
import calendar
from datetime import datetime

import pandas as pd
from PySide6.QtCore import Qt, QDate, QSize, Signal, QPoint
from PySide6.QtGui import QColor, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QMainWindow,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QComboBox,
    QTextEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFormLayout,
    QDialog,
    QDialogButtonBox,
    QSpinBox,
    QGroupBox,
    QDateEdit,
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QSizePolicy,
    QColorDialog,
    QGridLayout,
    QFrame,
    QMenu,
    QLineEdit,
)

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib import rcParams

APP_TITLE = "家計簿くん"
DB_NAME = "kakeibo.db"

rcParams["font.family"] = ["Yu Gothic", "Meiryo", "MS Gothic", "Noto Sans CJK JP", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False

DEFAULT_CATEGORIES = [
    ("給料", "income"),
    ("副業", "income"),
    ("賞与", "income"),
    ("家賃", "expense"),
    ("食費", "expense"),
    ("交通費", "expense"),
    ("通信費", "expense"),
    ("光熱費", "expense"),
    ("娯楽費", "expense"),
    ("学費", "expense"),
]

INCOME_COLOR_PALETTE = [
    "#4a90e2", "#5b9bd5", "#2f74c0", "#6ea8e5", "#3a7bd5", "#7db7f0", "#4c7ed9", "#64a6ff"
]
EXPENSE_COLOR_PALETTE = [
    "#e35d5d", "#e57373", "#d9534f", "#f08080", "#dc6b6b", "#ff8a80", "#d66a6a", "#f28b82"
]
ENTRY_TEXT_COLOR = {"income": "#1f66d1", "expense": "#c93d3d"}


def normalize_hex_color(color: str, fallback: str = "#999999") -> str:
    if not color:
        return fallback
    c = str(color).strip()
    if not c.startswith("#"):
        c = "#" + c
    if len(c) == 7:
        return c
    return fallback


def pick_auto_color(tx_type: str, used_colors: list[str] | None = None) -> str:
    palette = INCOME_COLOR_PALETTE if tx_type == "income" else EXPENSE_COLOR_PALETTE
    used = {normalize_hex_color(c).lower() for c in (used_colors or [])}
    for c in palette:
        if c.lower() not in used:
            return c
    return palette[0]


def app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.path.join(app_dir(), DB_NAME)
ICON_PATH = os.path.join(app_dir(), "kakeibo.ico")


def jp_type(tx_type: str) -> str:
    return "収入" if tx_type == "income" else "支出"


class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self.connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                    color_hex TEXT NOT NULL DEFAULT '#999999',
                    is_active INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                    category_id INTEGER NOT NULL,
                    amount INTEGER NOT NULL CHECK(amount >= 0),
                    note TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (category_id) REFERENCES categories(id)
                )
                """
            )
            cur.execute("PRAGMA table_info(categories)")
            category_cols = [r["name"] for r in cur.fetchall()]
            if "color_hex" not in category_cols:
                cur.execute("ALTER TABLE categories ADD COLUMN color_hex TEXT NOT NULL DEFAULT '#999999'")

            cur.execute("SELECT COUNT(*) AS cnt FROM categories")
            if cur.fetchone()["cnt"] == 0:
                used_income = []
                used_expense = []
                for name, tx_type in DEFAULT_CATEGORIES:
                    used_list = used_income if tx_type == "income" else used_expense
                    color_hex = pick_auto_color(tx_type, used_list)
                    used_list.append(color_hex)
                    cur.execute(
                        "INSERT INTO categories(name, type, color_hex) VALUES(?, ?, ?)",
                        (name, tx_type, color_hex),
                    )
            else:
                rows = cur.execute("SELECT id, type, color_hex FROM categories").fetchall()
                used_income = []
                used_expense = []
                for row in rows:
                    color_hex = normalize_hex_color(row["color_hex"], "")
                    used_list = used_income if row["type"] == "income" else used_expense
                    if not color_hex or color_hex == "#999999":
                        color_hex = pick_auto_color(row["type"], used_list)
                        cur.execute("UPDATE categories SET color_hex = ? WHERE id = ?", (color_hex, row["id"]))
                    used_list.append(color_hex)
            conn.commit()

    def get_categories(self, tx_type: str | None = None):
        query = "SELECT id, name, type, color_hex FROM categories WHERE is_active = 1"
        params = []
        if tx_type:
            query += " AND type = ?"
            params.append(tx_type)
        query += " ORDER BY name"
        with self.connect() as conn:
            return conn.execute(query, params).fetchall()

    def get_used_category_colors(self, tx_type: str):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT color_hex FROM categories WHERE type = ? AND is_active = 1 ORDER BY id",
                (tx_type,),
            ).fetchall()
            return [normalize_hex_color(r["color_hex"]) for r in rows]

    def add_category(self, name: str, tx_type: str, color_hex: str | None = None):
        color_hex = normalize_hex_color(color_hex or pick_auto_color(tx_type, self.get_used_category_colors(tx_type)))
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO categories(name, type, color_hex) VALUES(?, ?, ?)", (name.strip(), tx_type, color_hex)
            )
            conn.commit()

    def update_category(self, category_id: int, name: str, tx_type: str, color_hex: str):
        color_hex = normalize_hex_color(color_hex, pick_auto_color(tx_type, self.get_used_category_colors(tx_type)))
        with self.connect() as conn:
            conn.execute(
                "UPDATE categories SET name = ?, type = ?, color_hex = ? WHERE id = ?",
                (name.strip(), tx_type, color_hex, category_id),
            )
            conn.commit()

    def deactivate_category(self, category_id: int):
        with self.connect() as conn:
            conn.execute("UPDATE categories SET is_active = 0 WHERE id = ?", (category_id,))
            conn.commit()

    def add_transaction(self, date_str: str, tx_type: str, category_id: int, amount: int, note: str):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO transactions(date, type, category_id, amount, note, created_at, updated_at)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (date_str, tx_type, category_id, amount, note.strip(), now, now),
            )
            conn.commit()

    def update_transaction(self, tx_id: int, date_str: str, tx_type: str, category_id: int, amount: int, note: str):
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE transactions
                SET date = ?, type = ?, category_id = ?, amount = ?, note = ?, updated_at = ?
                WHERE id = ?
                """,
                (date_str, tx_type, category_id, amount, note.strip(), now, tx_id),
            )
            conn.commit()

    def delete_transaction(self, tx_id: int):
        with self.connect() as conn:
            conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
            conn.commit()

    def get_transactions_by_date(self, date_str: str):
        with self.connect() as conn:
            return conn.execute(
                """
                SELECT t.id, t.date, t.type, t.category_id, c.name AS category_name, c.color_hex AS category_color, t.amount, t.note
                FROM transactions t
                JOIN categories c ON t.category_id = c.id
                WHERE t.date = ?
                ORDER BY t.id DESC
                """,
                (date_str,),
            ).fetchall()

    def get_transactions_by_month(self, year: int, month: int):
        last_day = calendar.monthrange(year, month)[1]
        start = f"{year:04d}-{month:02d}-01"
        end = f"{year:04d}-{month:02d}-{last_day:02d}"
        return self.get_all_transactions(start, end)

    def get_all_transactions(self, start_date: str | None = None, end_date: str | None = None,
                             tx_type: str | None = None, category_id: int | None = None):
        query = (
            """
            SELECT t.id, t.date, t.type, t.category_id, c.name AS category_name, c.color_hex AS category_color, t.amount, t.note
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE 1=1
            """
        )
        params = []
        if start_date:
            query += " AND t.date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND t.date <= ?"
            params.append(end_date)
        if tx_type and tx_type != "all":
            query += " AND t.type = ?"
            params.append(tx_type)
        if category_id:
            query += " AND t.category_id = ?"
            params.append(category_id)
        query += " ORDER BY t.date DESC, t.id DESC"
        with self.connect() as conn:
            return conn.execute(query, params).fetchall()

    def get_summary_for_month(self, year: int, month: int):
        rows = self.get_transactions_by_month(year, month)
        income = sum(r["amount"] for r in rows if r["type"] == "income")
        expense = sum(r["amount"] for r in rows if r["type"] == "expense")
        return income, expense, income - expense


class DayEntryLabel(QLabel):
    clicked = Signal(dict)
    contextRequested = Signal(dict, QPoint)

    def __init__(self, row_dict: dict, parent=None):
        super().__init__(parent)
        self.row_dict = row_dict
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{jp_type(row_dict['type'])}\n{row_dict['category_name']}\n{row_dict['amount']:,}円\n{row_dict.get('note') or '-'}")
        self.setWordWrap(False)
        self.setFixedHeight(20)
        self.setTextFormat(Qt.PlainText)
        color = ENTRY_TEXT_COLOR.get(row_dict["type"], normalize_hex_color(row_dict.get("category_color"), "#444444"))
        self.setStyleSheet(
            f"QLabel {{ color:{color}; background:transparent; padding-left:2px; border:none; border-radius:3px; font-size:11px; font-weight:600; }}"
            " QLabel:hover { background:#f2f6ff; }"
        )
        self.setText(f"{row_dict['category_name']} {int(row_dict['amount']):,}円")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.row_dict)
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        self.contextRequested.emit(self.row_dict, event.globalPos())
        event.accept()


class DayCell(QFrame):
    clicked = Signal(str)
    doubleClicked = Signal(str)
    entryClicked = Signal(dict)
    entryContextRequested = Signal(dict, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.date_str = None
        self.setFrameShape(QFrame.NoFrame)
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._build_ui()
        self._apply_default_style()

    def _apply_default_style(self, selected: bool = False):
        bg = "#fff7ea" if selected else "#ffffff"
        border = "#d9a441" if selected else "#c9c9c9"
        width = 2 if selected else 2
        self.setStyleSheet(
            f"QFrame {{ background:{bg}; border:{width}px solid {border}; border-radius:8px; }}"
        )

    def _build_ui(self):
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(5, 5, 5, 5)
        self.outer.setSpacing(3)

        self.day_label = QLabel("")
        self.day_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.day_label.setStyleSheet(
            "font-weight:700; color:#333; font-size:12px; background:transparent; border:none; padding:0; margin:0;"
        )
        self.day_label.setMaximumHeight(16)
        self.outer.addWidget(self.day_label, 0, Qt.AlignLeft | Qt.AlignTop)

        self.entry_holder = QVBoxLayout()
        self.entry_holder.setContentsMargins(0, 2, 0, 0)
        self.entry_holder.setSpacing(1)
        self.outer.addLayout(self.entry_holder)
        self.outer.addStretch()

    def clear_entries(self):
        while self.entry_holder.count():
            item = self.entry_holder.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def set_empty(self):
        self.date_str = None
        self.day_label.setText("")
        self.clear_entries()
        self.setStyleSheet("background:transparent; border:none;")

    def set_day(self, qdate: QDate, rows: list[dict], selected: bool):
        self.date_str = qdate.toString("yyyy-MM-dd")
        self.day_label.setText(str(qdate.day()))
        self._apply_default_style(selected)
        self.clear_entries()
        max_items = 4
        for row in rows[:max_items]:
            label = DayEntryLabel(row)
            label.clicked.connect(self.entryClicked.emit)
            label.contextRequested.connect(self.entryContextRequested.emit)
            self.entry_holder.addWidget(label)
        remaining = len(rows) - max_items
        if remaining > 0:
            more = QLabel(f"…他 {remaining} 件")
            more.setStyleSheet("color:#666; font-size:10px; padding-left:2px; background:transparent;")
            self.entry_holder.addWidget(more)

    def mousePressEvent(self, event):
        if self.date_str and event.button() == Qt.LeftButton:
            self.clicked.emit(self.date_str)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.date_str and event.button() == Qt.LeftButton:
            self.doubleClicked.emit(self.date_str)
        super().mouseDoubleClickEvent(event)


class MonthCalendarWidget(QWidget):
    daySelected = Signal(str)
    dayDoubleClicked = Signal(str)
    monthChanged = Signal(int, int)
    entryClicked = Signal(dict)
    entryContextRequested = Signal(dict, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        today = QDate.currentDate()
        self._year = today.year()
        self._month = today.month()
        self._selected_date = today
        self.annotations = {}
        self._build_ui()
        self.refresh_view()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        nav = QHBoxLayout()
        self.prev_btn = QPushButton("← 前月")
        self.next_btn = QPushButton("次月 →")
        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-size:18px; font-weight:700;")
        self.prev_btn.clicked.connect(lambda: self.change_month(-1))
        self.next_btn.clicked.connect(lambda: self.change_month(1))
        nav.addWidget(self.prev_btn)
        nav.addWidget(self.title_label)
        nav.addWidget(self.next_btn)
        nav.addStretch()
        root.addLayout(nav)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(4)
        self.grid.setVerticalSpacing(4)
        weekday_names = ["日", "月", "火", "水", "木", "金", "土"]
        for c, name in enumerate(weekday_names):
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignCenter)
            color = "#b63a3a" if c == 0 else ("#2f5bd1" if c == 6 else "#333333")
            lbl.setStyleSheet(f"font-weight:700; color:{color}; padding:4px;")
            self.grid.addWidget(lbl, 0, c)

        self.day_cells = []
        for r in range(6):
            for c in range(7):
                cell = DayCell()
                cell.clicked.connect(self.set_selected_date_str)
                cell.doubleClicked.connect(self._handle_day_double_clicked)
                cell.entryClicked.connect(self._handle_entry_clicked)
                cell.entryContextRequested.connect(self.entryContextRequested.emit)
                self.grid.addWidget(cell, r + 1, c)
                self.day_cells.append(cell)
        root.addLayout(self.grid)

    def _handle_entry_clicked(self, row_dict: dict):
        self.set_selected_date_str(row_dict["date"])
        self.entryClicked.emit(row_dict)

    def _handle_day_double_clicked(self, date_str: str):
        self.set_selected_date_str(date_str)
        self.dayDoubleClicked.emit(date_str)

    def sizeHint(self):
        return QSize(980, 640)

    def yearShown(self):
        return self._year

    def monthShown(self):
        return self._month

    def selectedDate(self):
        return self._selected_date

    def setSelectedDate(self, qdate: QDate):
        self._year = qdate.year()
        self._month = qdate.month()
        self._selected_date = qdate
        self.refresh_view()
        self.daySelected.emit(qdate.toString("yyyy-MM-dd"))

    def set_selected_date_str(self, date_str: str):
        qdate = QDate.fromString(date_str, "yyyy-MM-dd")
        if not qdate.isValid():
            return
        self.setSelectedDate(qdate)

    def change_month(self, offset: int):
        month = self._month + offset
        year = self._year
        if month <= 0:
            month = 12
            year -= 1
        elif month >= 13:
            month = 1
            year += 1
        self._year, self._month = year, month
        if self._selected_date.year() != year or self._selected_date.month() != month:
            self._selected_date = QDate(year, month, 1)
        self.refresh_view()
        self.monthChanged.emit(year, month)
        self.daySelected.emit(self._selected_date.toString("yyyy-MM-dd"))

    def set_annotations(self, annotations: dict[str, list[dict]]):
        self.annotations = annotations
        self.refresh_view()

    def refresh_view(self):
        self.title_label.setText(f"{self._year}年{self._month}月")
        month_days = calendar.monthrange(self._year, self._month)[1]
        first_weekday_mon0 = calendar.monthrange(self._year, self._month)[0]
        start_col = (first_weekday_mon0 + 1) % 7  # Sunday-first
        for cell in self.day_cells:
            cell.set_empty()
        for day in range(1, month_days + 1):
            index = start_col + (day - 1)
            qdate = QDate(self._year, self._month, day)
            rows = self.annotations.get(qdate.toString("yyyy-MM-dd"), [])
            selected = qdate == self._selected_date
            self.day_cells[index].set_day(qdate, rows, selected)


class MplCanvas(FigureCanvas):
    def __init__(self):
        self.figure = Figure(figsize=(6, 4), dpi=100)
        self.ax = self.figure.add_subplot(111)
        super().__init__(self.figure)
        self._hover_annotation = None
        self._hover_points = []
        self.mpl_connect("motion_notify_event", self._on_hover)

    def clear_plot(self):
        self.figure.clear()
        self.ax = self.figure.add_subplot(111)
        self.ax.grid(True, axis="y", linestyle="--", alpha=0.35)
        self._hover_points = []
        self._hover_annotation = None

    def set_hover_points(self, points):
        self._hover_points = points
        if self._hover_annotation is None:
            self._hover_annotation = self.ax.annotate(
                "",
                xy=(0, 0),
                xytext=(12, 12),
                textcoords="offset points",
                bbox=dict(boxstyle="round,pad=0.3", fc="#fffef7", ec="#888", alpha=0.95),
                arrowprops=dict(arrowstyle="->", color="#666"),
            )
            self._hover_annotation.set_visible(False)

    def _on_hover(self, event):
        if not self._hover_points or event.inaxes != self.ax or event.xdata is None or event.ydata is None:
            if self._hover_annotation is not None and self._hover_annotation.get_visible():
                self._hover_annotation.set_visible(False)
                self.draw_idle()
            return

        nearest = None
        best = None
        for point in self._hover_points:
            px, py = point["x"], point["y"]
            try:
                dx = abs(event.xdata - px)
            except TypeError:
                continue
            dy = abs(event.ydata - py)
            score = dx * 5 + dy
            if best is None or score < best:
                best = score
                nearest = point

        if nearest is None or self._hover_annotation is None:
            return

        threshold_y = max(self.ax.get_ylim()[1] * 0.05, 1)
        if abs(event.ydata - nearest["y"]) > threshold_y:
            if self._hover_annotation.get_visible():
                self._hover_annotation.set_visible(False)
                self.draw_idle()
            return

        self._hover_annotation.xy = (nearest["x"], nearest["y"])
        self._hover_annotation.set_text(nearest["label"])
        self._hover_annotation.set_visible(True)
        self.draw_idle()


class TransactionEditDialog(QDialog):
    def __init__(self, db: DatabaseManager, tx_row=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.tx_row = tx_row
        self.setWindowTitle("取引編集" if tx_row else "新規取引")
        self.resize(420, 300)
        self._build_ui()
        if tx_row:
            self._load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())

        self.type_combo = QComboBox()
        self.type_combo.addItem("収入", "income")
        self.type_combo.addItem("支出", "expense")
        self.type_combo.currentIndexChanged.connect(self.refresh_categories)

        self.category_combo = QComboBox()

        self.amount_spin = QSpinBox()
        self.amount_spin.setMaximum(10**9)
        self.amount_spin.setSuffix(" 円")

        self.note_edit = QTextEdit()
        self.note_edit.setMaximumHeight(80)

        form.addRow("日付", self.date_edit)
        form.addRow("区分", self.type_combo)
        form.addRow("カテゴリ", self.category_combo)
        form.addRow("金額", self.amount_spin)
        form.addRow("メモ", self.note_edit)

        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.refresh_categories()

    def refresh_categories(self):
        current_type = self.type_combo.currentData()
        categories = self.db.get_categories(current_type)
        self.category_combo.clear()
        for c in categories:
            self.category_combo.addItem(c["name"], c["id"])

    def _load_values(self):
        self.date_edit.setDate(QDate.fromString(self.tx_row["date"], "yyyy-MM-dd"))
        idx = self.type_combo.findData(self.tx_row["type"])
        self.type_combo.setCurrentIndex(max(idx, 0))
        self.refresh_categories()
        cidx = self.category_combo.findData(self.tx_row["category_id"])
        self.category_combo.setCurrentIndex(max(cidx, 0))
        self.amount_spin.setValue(int(self.tx_row["amount"]))
        self.note_edit.setPlainText(self.tx_row["note"] or "")

    def get_values(self):
        return {
            "date": self.date_edit.date().toString("yyyy-MM-dd"),
            "type": self.type_combo.currentData(),
            "category_id": self.category_combo.currentData(),
            "amount": self.amount_spin.value(),
            "note": self.note_edit.toPlainText(),
        }


class KakeiboApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager(DB_PATH)
        today = QDate.currentDate()
        self.dashboard_year = today.year()
        self.dashboard_month = today.month()
        self.setWindowTitle(APP_TITLE)
        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))
        self.resize(1400, 920)
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.entry_tab = QWidget()
        self.dashboard_tab = QWidget()
        self.report_tab = QWidget()
        self.history_tab = QWidget()
        self.category_tab = QWidget()

        self.tabs.addTab(self.entry_tab, "カレンダー入力")
        self.tabs.addTab(self.dashboard_tab, "ダッシュボード")
        self.tabs.addTab(self.report_tab, "集計・グラフ")
        self.tabs.addTab(self.history_tab, "履歴一覧")
        self.tabs.addTab(self.category_tab, "カテゴリ管理")

        self._build_entry_tab()
        self._build_dashboard_tab()
        self._build_report_tab()
        self._build_history_tab()
        self._build_category_tab()

    def _build_dashboard_tab(self):
        layout = QVBoxLayout(self.dashboard_tab)
        cards_layout = QHBoxLayout()
        self.income_label = QLabel("今月の収入: 0 円")
        self.expense_label = QLabel("今月の支出: 0 円")
        self.balance_label = QLabel("今月の収支: 0 円")
        for label in [self.income_label, self.expense_label, self.balance_label]:
            label.setStyleSheet("font-size:20px; font-weight:bold; padding:16px; border:1px solid #ccc; border-radius:8px; background:#fffaf4;")
            cards_layout.addWidget(label)
        layout.addLayout(cards_layout)

        nav = QHBoxLayout()
        prev_btn = QPushButton("← 前月")
        prev_btn.clicked.connect(lambda: self.change_dashboard_month(-1))
        next_btn = QPushButton("次月 →")
        next_btn.clicked.connect(lambda: self.change_dashboard_month(1))
        self.dashboard_month_label = QLabel()
        self.dashboard_month_label.setStyleSheet("font-size:18px; font-weight:bold;")
        nav.addWidget(prev_btn)
        nav.addWidget(self.dashboard_month_label)
        nav.addWidget(next_btn)
        nav.addStretch()
        layout.addLayout(nav)

        self.dashboard_chart = MplCanvas()
        layout.addWidget(self.dashboard_chart, 1)

    def _build_entry_tab(self):
        layout = QHBoxLayout(self.entry_tab)
        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)

        left_widget = QWidget()
        left = QVBoxLayout(left_widget)
        self.calendar = MonthCalendarWidget()
        self.calendar.daySelected.connect(self.on_calendar_selection_changed)
        self.calendar.dayDoubleClicked.connect(self.on_calendar_day_double_clicked)
        self.calendar.monthChanged.connect(self.on_calendar_page_changed)
        self.calendar.entryContextRequested.connect(self.show_calendar_entry_menu)
        left.addWidget(self.calendar)
        splitter.addWidget(left_widget)

        right_widget = QWidget()
        right = QVBoxLayout(right_widget)

        detail_group = QGroupBox("選択日の詳細")
        detail_layout = QVBoxLayout(detail_group)
        self.selected_date_label = QLabel("日付: -")
        self.selected_summary_label = QLabel("収入 0 円 / 支出 0 円")
        self.detail_list = QListWidget()
        self.detail_list.setMaximumHeight(180)
        detail_layout.addWidget(self.selected_date_label)
        detail_layout.addWidget(self.selected_summary_label)
        detail_layout.addWidget(self.detail_list)
        right.addWidget(detail_group)

        pie_group = QGroupBox("選択月のカテゴリ別内訳")
        pie_group.setStyleSheet("QGroupBox{font-size:14px; font-weight:600; margin-top:8px;} QGroupBox::title{subcontrol-origin: margin; left:10px; padding:0 4px;}")
        pie_layout = QVBoxLayout(pie_group)
        self.entry_month_pie = MplCanvas()
        self.entry_month_pie.figure.set_size_inches(6.4, 5.4)
        pie_layout.addWidget(self.entry_month_pie)
        right.addWidget(pie_group)

        self.entry_month_pie.figure.set_size_inches(7.0, 6.0)
        self.entry_month_pie.setMinimumHeight(440)
        right.addStretch()
        splitter.addWidget(right_widget)
        splitter.setSizes([960, 520])

    def _build_history_tab(self):
        layout = QVBoxLayout(self.history_tab)

        filters = QHBoxLayout()
        self.history_start = QDateEdit()
        self.history_start.setCalendarPopup(True)
        self.history_start.setDate(QDate.currentDate().addMonths(-1))
        self.history_end = QDateEdit()
        self.history_end.setCalendarPopup(True)
        self.history_end.setDate(QDate.currentDate())

        self.history_type = QComboBox()
        self.history_type.addItem("すべて", "all")
        self.history_type.addItem("収入", "income")
        self.history_type.addItem("支出", "expense")
        self.history_type.currentIndexChanged.connect(self.refresh_history_category_filter)

        self.history_category = QComboBox()
        self.history_category.addItem("すべて", None)

        search_btn = QPushButton("絞り込み")
        search_btn.clicked.connect(self.refresh_history)
        edit_btn = QPushButton("選択行を編集")
        edit_btn.clicked.connect(self.edit_selected_transaction)
        delete_btn = QPushButton("選択行を削除")
        delete_btn.clicked.connect(self.delete_selected_transaction)

        filters.addWidget(QLabel("開始日"))
        filters.addWidget(self.history_start)
        filters.addWidget(QLabel("終了日"))
        filters.addWidget(self.history_end)
        filters.addWidget(QLabel("区分"))
        filters.addWidget(self.history_type)
        filters.addWidget(QLabel("カテゴリ"))
        filters.addWidget(self.history_category)
        filters.addWidget(search_btn)
        filters.addWidget(edit_btn)
        filters.addWidget(delete_btn)
        layout.addLayout(filters)

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(["ID", "日付", "区分", "カテゴリ", "金額", "メモ"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.history_table)
        self.refresh_history_category_filter()

    def _build_report_tab(self):
        layout = QVBoxLayout(self.report_tab)
        top = QHBoxLayout()
        self.report_unit = QComboBox()
        self.report_unit.addItems(["週ごと", "月ごと", "年ごと"])
        self.report_type = QComboBox()
        self.report_type.addItem("支出", "expense")
        self.report_type.addItem("収入", "income")
        self.report_category = QComboBox()
        self.report_category.addItem("全カテゴリ", None)
        self.report_year_combo = QComboBox()
        refresh_btn = QPushButton("グラフ更新")
        refresh_btn.clicked.connect(self.refresh_reports)
        self.report_type.currentIndexChanged.connect(self.refresh_report_categories)
        self.report_year_combo.currentIndexChanged.connect(self.refresh_reports)
        top.addWidget(QLabel("集計単位"))
        top.addWidget(self.report_unit)
        top.addWidget(QLabel("区分"))
        top.addWidget(self.report_type)
        top.addWidget(QLabel("カテゴリ"))
        top.addWidget(self.report_category)
        top.addWidget(QLabel("年別円グラフ"))
        top.addWidget(self.report_year_combo)
        top.addWidget(refresh_btn)
        top.addStretch()
        layout.addLayout(top)

        charts = QHBoxLayout()
        self.report_chart = MplCanvas()
        self.report_year_pie = MplCanvas()
        charts.addWidget(self.report_chart, 3)
        charts.addWidget(self.report_year_pie, 2)
        layout.addLayout(charts)

    def _build_category_tab(self):
        layout = QVBoxLayout(self.category_tab)
        form = QHBoxLayout()
        self.cat_name_edit = QLineEdit()
        self.cat_type_combo = QComboBox()
        self.cat_type_combo.addItem("収入", "income")
        self.cat_type_combo.addItem("支出", "expense")
        self.cat_type_combo.currentIndexChanged.connect(self._set_default_category_color)
        self.cat_color_preview = QLabel("      ")
        self.cat_color_preview.setFixedWidth(70)
        self.cat_color_preview.setStyleSheet("border:1px solid #999; background:#4a90e2;")
        color_btn = QPushButton("配色を選ぶ")
        color_btn.clicked.connect(self.choose_new_category_color)
        add_btn = QPushButton("カテゴリ追加")
        add_btn.clicked.connect(self.add_category)

        form.addWidget(QLabel("カテゴリ名"))
        form.addWidget(self.cat_name_edit)
        form.addWidget(QLabel("区分"))
        form.addWidget(self.cat_type_combo)
        form.addWidget(QLabel("配色"))
        form.addWidget(self.cat_color_preview)
        form.addWidget(color_btn)
        form.addWidget(add_btn)
        layout.addLayout(form)

        action_row = QHBoxLayout()
        edit_btn = QPushButton("選択カテゴリを編集")
        edit_btn.clicked.connect(self.edit_selected_category)
        disable_btn = QPushButton("選択カテゴリを無効化")
        disable_btn.clicked.connect(self.disable_selected_category)
        action_row.addWidget(edit_btn)
        action_row.addWidget(disable_btn)
        layout.addLayout(action_row)

        self.category_table = QTableWidget(0, 4)
        self.category_table.setHorizontalHeaderLabels(["ID", "カテゴリ名", "区分", "配色"])
        self.category_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.category_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.category_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.category_table)
        self._set_default_category_color()

    def _set_default_category_color(self):
        tx_type = self.cat_type_combo.currentData()
        if not hasattr(self, "cat_selected_color"):
            self.cat_selected_color = "#4a90e2"
        self.cat_selected_color = pick_auto_color(tx_type, self.db.get_used_category_colors(tx_type))
        if hasattr(self, "cat_color_preview"):
            self.cat_color_preview.setStyleSheet(f"border:1px solid #999; background:{self.cat_selected_color};")

    def choose_new_category_color(self):
        color = QColorDialog.getColor(QColor(self.cat_selected_color), self, "カテゴリ配色を選択")
        if color.isValid():
            self.cat_selected_color = color.name()
            self.cat_color_preview.setStyleSheet(f"border:1px solid #999; background:{self.cat_selected_color};")

    def refresh_all(self):
        self.refresh_dashboard()
        self.refresh_calendar_annotations()
        self.refresh_selected_date_detail()
        self.refresh_month_pie()
        self.refresh_history_category_filter()
        self.refresh_history()
        self.refresh_report_categories()
        self.refresh_reports()
        self.refresh_categories_table()
        self.refresh_entry_categories()

    def show_error(self, message: str):
        QMessageBox.critical(self, "エラー", message)

    def show_info(self, message: str):
        QMessageBox.information(self, "完了", message)

    def current_dashboard_rows(self):
        return self.db.get_transactions_by_month(self.dashboard_year, self.dashboard_month)

    def refresh_dashboard(self):
        income, expense, balance = self.db.get_summary_for_month(self.dashboard_year, self.dashboard_month)
        self.income_label.setText(f"{self.dashboard_year}年{self.dashboard_month}月の収入: {income:,} 円")
        self.expense_label.setText(f"{self.dashboard_year}年{self.dashboard_month}月の支出: {expense:,} 円")
        self.balance_label.setText(f"{self.dashboard_year}年{self.dashboard_month}月の収支: {balance:,} 円")
        self.dashboard_month_label.setText(f"表示中: {self.dashboard_year}年{self.dashboard_month}月")

        self.dashboard_chart.clear_plot()
        month_rows = self.current_dashboard_rows()
        df = pd.DataFrame([dict(r) for r in month_rows])
        ax = self.dashboard_chart.ax
        if not df.empty:
            grouped = df.groupby(["category_name", "type"])["amount"].sum().unstack(fill_value=0)
            if "income" not in grouped.columns:
                grouped["income"] = 0
            if "expense" not in grouped.columns:
                grouped["expense"] = 0
            grouped = grouped[["income", "expense"]]
            x = list(range(len(grouped.index)))
            width = 0.38
            income_bars = ax.bar([i - width / 2 for i in x], grouped["income"], width=width, label="収入", color="#5b9bd5")
            expense_bars = ax.bar([i + width / 2 for i in x], grouped["expense"], width=width, label="支出", color="#e57373")
            ax.set_title(f"{self.dashboard_year}年{self.dashboard_month}月 カテゴリ別集計")
            ax.set_xlabel("カテゴリ")
            ax.set_ylabel("金額")
            ax.set_xticks(x)
            ax.set_xticklabels(list(grouped.index), rotation=20, ha="right")
            ax.legend()
            ax.grid(True, axis="y", linestyle="--", alpha=0.35)
            ymax = max(max(grouped["income"].max(), grouped["expense"].max()) * 1.25, 1000)
            ax.set_ylim(0, ymax)
            for bars in [income_bars, expense_bars]:
                for bar in bars:
                    h = bar.get_height()
                    if h > 0:
                        ax.text(bar.get_x() + bar.get_width() / 2, h, f"{int(h):,}円", ha="center", va="bottom", fontsize=8)
            self.dashboard_chart.figure.tight_layout()
        else:
            ax.text(0.5, 0.5, "この月のデータがありません", ha="center", va="center")
        self.dashboard_chart.draw()

    def change_dashboard_month(self, offset: int):
        month = self.dashboard_month + offset
        year = self.dashboard_year
        if month <= 0:
            month = 12
            year -= 1
        elif month >= 13:
            month = 1
            year += 1
        self.dashboard_year, self.dashboard_month = year, month
        self.refresh_dashboard()

    def refresh_calendar_annotations(self):
        rows = self.db.get_transactions_by_month(self.calendar.yearShown(), self.calendar.monthShown())
        annotations: dict[str, list[dict]] = {}
        for row in rows:
            annotations.setdefault(row["date"], []).append(dict(row))
        for date_key in annotations:
            annotations[date_key].sort(key=lambda r: (r["type"], r["category_name"], -int(r["amount"])))
        self.calendar.set_annotations(annotations)

    def _render_pie_with_legend(self, canvas: MplCanvas, grouped: dict, title: str, title_size: int = 11,
                                pct_size: int = 12, legend_size: int = 9):
        canvas.clear_plot()
        ax = canvas.ax
        if not grouped:
            ax.text(0.5, 0.5, "対象データがありません", ha="center", va="center")
            canvas.draw()
            return
        labels = list(grouped.keys())
        values = [grouped[k]["amount"] for k in labels]
        colors = [grouped[k]["color"] for k in labels]
        wedges, _texts, autotexts = ax.pie(
            values,
            labels=None,
            autopct=lambda p: f"{p:.1f}%" if p >= 4 else "",
            startangle=90,
            colors=colors,
            pctdistance=0.72,
            wedgeprops={"linewidth": 1, "edgecolor": "white"},
            textprops={"fontsize": pct_size},
        )
        for t in autotexts:
            t.set_color("#222")
            t.set_fontsize(pct_size)
            t.set_fontweight("bold")
        legend_labels = [f"{lbl}  {grouped[lbl]['amount']:,}円" for lbl in labels]
        ax.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=legend_size)
        ax.set_title(title, fontsize=title_size)
        canvas.figure.tight_layout()
        canvas.draw()

    def refresh_month_pie(self):
        year = self.calendar.yearShown()
        month = self.calendar.monthShown()
        rows = self.db.get_transactions_by_month(year, month)
        grouped = {}
        for row in rows:
            key = row["category_name"]
            if key not in grouped:
                grouped[key] = {"amount": 0, "color": normalize_hex_color(row["category_color"], "#999999")}
            grouped[key]["amount"] += int(row["amount"])
        self._render_pie_with_legend(self.entry_month_pie, grouped, f"{year}年{month}月 カテゴリ別内訳", title_size=10, pct_size=13, legend_size=10)

    def refresh_selected_date_detail(self):
        date_str = self.calendar.selectedDate().toString("yyyy-MM-dd")
        rows = self.db.get_transactions_by_date(date_str)
        self.selected_date_label.setText(f"日付: {date_str}")
        income = sum(r["amount"] for r in rows if r["type"] == "income")
        expense = sum(r["amount"] for r in rows if r["type"] == "expense")
        self.selected_summary_label.setText(f"収入 {income:,} 円 / 支出 {expense:,} 円")
        self.detail_list.clear()
        if not rows:
            self.detail_list.addItem("この日の登録はありません。")
            return
        for row in rows:
            item = QListWidgetItem(f"{jp_type(row['type'])} | {row['category_name']} | {row['amount']:,}円 | {row['note'] or '-'}")
            item.setBackground(QColor("#d8ecff") if row["type"] == "income" else QColor("#ffdede"))
            self.detail_list.addItem(item)

    def on_calendar_selection_changed(self, _date_str: str | None = None):
        self.refresh_selected_date_detail()

    def on_calendar_day_double_clicked(self, date_str: str):
        qdate = QDate.fromString(date_str, "yyyy-MM-dd")
        if qdate.isValid():
            self.calendar.setSelectedDate(qdate)

        dialog = TransactionEditDialog(self.db, parent=self)
        dialog.date_edit.setDate(qdate if qdate.isValid() else QDate.currentDate())

        if dialog.exec() == QDialog.Accepted:
            values = dialog.get_values()
            self.db.add_transaction(
                values["date"],
                values["type"],
                values["category_id"],
                values["amount"],
                values["note"],
            )
            self.refresh_all()
            self.calendar.setSelectedDate(QDate.fromString(values["date"], "yyyy-MM-dd"))

    def on_calendar_page_changed(self, year: int, month: int):
        current = self.calendar.selectedDate()
        if current.year() != year or current.month() != month:
            self.calendar.setSelectedDate(QDate(year, month, 1))
        self.refresh_calendar_annotations()
        self.refresh_selected_date_detail()
        self.refresh_month_pie()

    def show_calendar_entry_menu(self, row_dict: dict, global_pos: QPoint):
        menu = QMenu(self)
        edit_action = menu.addAction("編集")
        delete_action = menu.addAction("削除")
        action = menu.exec(global_pos)
        if action == edit_action:
            self.edit_transaction_by_id(int(row_dict["id"]))
        elif action == delete_action:
            self.delete_transaction_by_id(int(row_dict["id"]))

    def refresh_entry_categories(self):
        # 右側入力フォームを削除した版では、このウィジェットが存在しない
        if not hasattr(self, "entry_type_combo") or not hasattr(self, "entry_category_combo"):
            return
        current_type = self.entry_type_combo.currentData()
        categories = self.db.get_categories(current_type)
        self.entry_category_combo.clear()
        for c in categories:
            self.entry_category_combo.addItem(c["name"], c["id"])

    def add_entry(self):
        # 右側入力フォームを削除した版では未使用
        if not all(hasattr(self, name) for name in ["entry_type_combo", "entry_category_combo", "entry_amount_spin", "entry_note_edit"]):
            return
        date_str = self.calendar.selectedDate().toString("yyyy-MM-dd")
        tx_type = self.entry_type_combo.currentData()
        category_id = self.entry_category_combo.currentData()
        amount = self.entry_amount_spin.value()
        note = self.entry_note_edit.toPlainText()

        if not category_id:
            QMessageBox.warning(self, "入力エラー", "カテゴリを選択してください。")
            return
        if amount <= 0:
            QMessageBox.warning(self, "入力エラー", "金額は1円以上を入力してください。")
            return

        self.db.add_transaction(date_str, tx_type, category_id, amount, note)
        self.entry_amount_spin.setValue(0)
        self.entry_note_edit.clear()
        self.refresh_all()

    def refresh_history_category_filter(self):
        current_type = self.history_type.currentData()
        self.history_category.clear()
        self.history_category.addItem("すべて", None)
        tx_type = None if current_type == "all" else current_type
        for c in self.db.get_categories(tx_type):
            self.history_category.addItem(c["name"], c["id"])

    def refresh_history(self):
        rows = self.db.get_all_transactions(
            self.history_start.date().toString("yyyy-MM-dd"),
            self.history_end.date().toString("yyyy-MM-dd"),
            self.history_type.currentData(),
            self.history_category.currentData(),
        )
        self.history_table.setRowCount(0)
        for row in rows:
            r = self.history_table.rowCount()
            self.history_table.insertRow(r)
            values = [row["id"], row["date"], jp_type(row["type"]), row["category_name"], f"{row['amount']:,}", row["note"] or ""]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col == 0:
                    item.setData(Qt.UserRole, row["id"])
                self.history_table.setItem(r, col, item)

    def _selected_history_id(self):
        row = self.history_table.currentRow()
        if row < 0:
            return None
        return int(self.history_table.item(row, 0).text())

    def edit_transaction_by_id(self, tx_id: int):
        rows = self.db.get_all_transactions()
        tx_row = next((r for r in rows if r["id"] == tx_id), None)
        if tx_row is None:
            self.show_error("対象データが見つかりません。")
            return
        dialog = TransactionEditDialog(self.db, tx_row, self)
        if dialog.exec():
            values = dialog.get_values()
            try:
                if values["amount"] <= 0:
                    raise ValueError("金額は1円以上を入力してください。")
                self.db.update_transaction(tx_id, values["date"], values["type"], values["category_id"], values["amount"], values["note"])
                self.refresh_all()
                self.show_info("更新しました。")
            except Exception as e:
                self.show_error(str(e))

    def edit_selected_transaction(self):
        tx_id = self._selected_history_id()
        if tx_id is None:
            self.show_error("編集する行を選択してください。")
            return
        self.edit_transaction_by_id(tx_id)

    def delete_transaction_by_id(self, tx_id: int):
        ret = QMessageBox.question(self, "確認", "選択した取引を削除しますか？")
        if ret == QMessageBox.Yes:
            self.db.delete_transaction(tx_id)
            self.refresh_all()
            self.show_info("削除しました。")

    def delete_selected_transaction(self):
        tx_id = self._selected_history_id()
        if tx_id is None:
            self.show_error("削除する行を選択してください。")
            return
        self.delete_transaction_by_id(tx_id)

    def refresh_report_categories(self):
        tx_type = self.report_type.currentData()
        self.report_category.clear()
        self.report_category.addItem("全カテゴリ", None)
        for c in self.db.get_categories(tx_type):
            self.report_category.addItem(c["name"], c["id"])

    def refresh_reports(self):
        rows = self.db.get_all_transactions(tx_type=self.report_type.currentData(), category_id=self.report_category.currentData())
        self.report_chart.clear_plot()
        df = pd.DataFrame([dict(r) for r in rows])
        ax = self.report_chart.ax
        if df.empty:
            ax.text(0.5, 0.5, "対象データがありません", ha="center", va="center")
            self.report_chart.draw()
            self.report_year_combo.blockSignals(True)
            self.report_year_combo.clear()
            self.report_year_combo.blockSignals(False)
            self._render_pie_with_legend(self.report_year_pie, {}, "収入・支出総計")
            return

        df["date"] = pd.to_datetime(df["date"])
        unit_text = self.report_unit.currentText()
        if unit_text == "週ごと":
            grouped = df.groupby(df["date"].dt.normalize())["amount"].sum().sort_index()
            title = "週ごとの推移（入力日のみ）"
            labels = [d.strftime('%Y-%m-%d') for d in grouped.index]
        elif unit_text == "月ごと":
            grouped = df.set_index("date").resample("ME")[["amount"]].sum()["amount"]
            title = "月ごとの推移"
            labels = [f"{d.year}/{d.month:02d}" for d in grouped.index]
        else:
            grouped = df.set_index("date").resample("YE")[["amount"]].sum()["amount"]
            title = "年ごとの推移"
            labels = [f"{d.year}年" for d in grouped.index]

        x = list(range(len(grouped.index)))
        y = pd.Series(grouped).astype(float).tolist()
        ax.plot(x, y, marker="o", linewidth=2)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=45 if unit_text != "年ごと" else 0, ha="right" if unit_text != "年ごと" else "center")
        ax.set_title(title)
        ax.set_xlabel("期間")
        ax.set_ylabel("金額")
        ax.grid(True, which="major", linestyle="--", linewidth=0.7, alpha=0.45)
        ax.minorticks_on()
        ax.grid(True, which="minor", linestyle=":", linewidth=0.4, alpha=0.2)
        hover_points = []
        for i, (d, v) in enumerate(zip(grouped.index, y)):
            if unit_text == "年ごと":
                label = f"{d.year}年\n{int(v):,}円"
            elif unit_text == "月ごと":
                label = f"{d.year}年{d.month}月\n{int(v):,}円"
            else:
                label = f"{d.strftime('%Y-%m-%d')}\n{int(v):,}円"
            hover_points.append({"x": i, "y": float(v), "label": label})
        self.report_chart.set_hover_points(hover_points)
        self.report_chart.figure.tight_layout()
        self.report_chart.draw()

        all_rows = self.db.get_all_transactions()
        all_df = pd.DataFrame([dict(r) for r in all_rows])
        if all_df.empty:
            self._render_pie_with_legend(self.report_year_pie, {}, "収入・支出総計")
            return
        all_df["date"] = pd.to_datetime(all_df["date"])
        years = sorted(all_df["date"].dt.year.unique().tolist())
        selected_year = self.report_year_combo.currentData()
        self.report_year_combo.blockSignals(True)
        self.report_year_combo.clear()
        for year in years:
            self.report_year_combo.addItem(f"{year}年", int(year))
        idx = self.report_year_combo.findData(selected_year)
        if idx < 0:
            idx = len(years) - 1
        self.report_year_combo.setCurrentIndex(max(idx, 0))
        self.report_year_combo.blockSignals(False)

        year_value = self.report_year_combo.currentData()
        year_df = all_df[all_df["date"].dt.year == year_value]
        grouped_year = {}
        for _, row in year_df.iterrows():
            key = row["category_name"]
            if key not in grouped_year:
                grouped_year[key] = {"amount": 0, "color": normalize_hex_color(row.get("category_color"), "#999999")}
            grouped_year[key]["amount"] += int(row["amount"])
        self._render_pie_with_legend(self.report_year_pie, grouped_year, f"{year_value}年 カテゴリ別総計", title_size=11, pct_size=12, legend_size=9)
    def refresh_categories_table(self):
        rows = self.db.get_categories(None)
        self.category_table.setRowCount(0)
        for row in rows:
            r = self.category_table.rowCount()
            self.category_table.insertRow(r)
            values = [row["id"], row["name"], jp_type(row["type"]), normalize_hex_color(row["color_hex"])]
            for col, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                if col == 3:
                    item.setBackground(QColor(normalize_hex_color(row["color_hex"])))
                self.category_table.setItem(r, col, item)

    def add_category(self):
        name = self.cat_name_edit.text().strip()
        tx_type = self.cat_type_combo.currentData()
        if not name:
            self.show_error("カテゴリ名を入力してください。")
            return
        try:
            self.db.add_category(name, tx_type, self.cat_selected_color)
            self.cat_name_edit.clear()
            self._set_default_category_color()
            self.refresh_all()
            self.show_info("カテゴリを追加しました。")
        except Exception as e:
            self.show_error(f"カテゴリ追加に失敗しました: {e}")

    def _selected_category_id(self):
        row = self.category_table.currentRow()
        if row < 0:
            return None
        return int(self.category_table.item(row, 0).text())

    def edit_selected_category(self):
        category_id = self._selected_category_id()
        if category_id is None:
            self.show_error("編集するカテゴリを選択してください。")
            return
        current_name = self.category_table.item(self.category_table.currentRow(), 1).text()
        current_type_jp = self.category_table.item(self.category_table.currentRow(), 2).text()
        current_color = self.category_table.item(self.category_table.currentRow(), 3).text()

        dialog = QDialog(self)
        dialog.setWindowTitle("カテゴリ編集")
        layout = QFormLayout(dialog)
        name_edit = QLineEdit(current_name)
        type_combo = QComboBox()
        type_combo.addItem("収入", "income")
        type_combo.addItem("支出", "expense")
        type_combo.setCurrentIndex(0 if current_type_jp == "収入" else 1)

        color_preview = QLabel("      ")
        color_preview.setFixedWidth(70)
        selected_color = {"value": normalize_hex_color(current_color)}

        def sync_default_color():
            if selected_color["value"] in ("#999999", ""):
                selected_color["value"] = pick_auto_color(type_combo.currentData(), self.db.get_used_category_colors(type_combo.currentData()))
            color_preview.setStyleSheet(f"border:1px solid #999; background:{selected_color['value']};")

        def choose_color():
            color = QColorDialog.getColor(QColor(selected_color["value"]), self, "カテゴリ配色を選択")
            if color.isValid():
                selected_color["value"] = color.name()
                color_preview.setStyleSheet(f"border:1px solid #999; background:{selected_color['value']};")

        color_btn = QPushButton("配色を選ぶ")
        color_btn.clicked.connect(choose_color)

        layout.addRow("カテゴリ名", name_edit)
        layout.addRow("区分", type_combo)
        row = QHBoxLayout()
        row.addWidget(color_preview)
        row.addWidget(color_btn)
        holder = QWidget()
        holder.setLayout(row)
        layout.addRow("配色", holder)

        type_combo.currentIndexChanged.connect(sync_default_color)
        sync_default_color()

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            try:
                self.db.update_category(category_id, name_edit.text(), type_combo.currentData(), selected_color["value"])
                self.refresh_all()
                self.show_info("カテゴリを更新しました。")
            except Exception as e:
                self.show_error(f"カテゴリ更新に失敗しました: {e}")

    def disable_selected_category(self):
        category_id = self._selected_category_id()
        if category_id is None:
            self.show_error("無効化するカテゴリを選択してください。")
            return
        ret = QMessageBox.question(self, "確認", "選択したカテゴリを無効化しますか？")
        if ret == QMessageBox.Yes:
            self.db.deactivate_category(category_id)
            self.refresh_all()
            self.show_info("カテゴリを無効化しました。")


def main():
    app = QApplication(sys.argv)
    if os.path.exists(ICON_PATH):
        app.setWindowIcon(QIcon(ICON_PATH))
    win = KakeiboApp()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
