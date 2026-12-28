"""筛选弹窗：贴在按钮下方，支持范围滑块 & 多选按钮两种筛选。"""

from __future__ import annotations

from typing import Any, Sequence

from PyQt6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from .flow_layout import FlowLayout


# ============================================================
# 双端范围滑动条
# ============================================================

class RangeSlider(QWidget):
    """双端滑动条：两个圆形滑块，滑块正上方显示数值。"""

    valueChanged = pyqtSignal(int, int)

    _TOP_TEXT_H = 18
    _TRACK_H = 4
    _HANDLE_R = 8

    def __init__(self, minimum: int = 0, maximum: int = 100, parent=None):
        super().__init__(parent)
        self._minimum = minimum
        self._maximum = maximum
        self._low = minimum
        self._high = maximum
        self._dragging: str | None = None

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self._TOP_TEXT_H + 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def minimum(self) -> int:
        return self._minimum

    def maximum(self) -> int:
        return self._maximum

    def values(self) -> tuple[int, int]:
        return self._low, self._high

    def setRange(self, minimum: int, maximum: int) -> None:
        self._minimum = minimum
        self._maximum = maximum
        self._low = max(minimum, min(self._low, maximum))
        self._high = max(self._low, min(self._high, maximum))
        self.update()

    def setValues(self, low: int, high: int) -> None:
        low = max(self._minimum, min(int(low), self._maximum))
        high = max(self._minimum, min(int(high), self._maximum))
        if low > high:
            low, high = high, low
        if (low, high) == (self._low, self._high):
            return
        self._low, self._high = low, high
        self.update()
        self.valueChanged.emit(low, high)

    def _track_left(self) -> float:
        return self._HANDLE_R

    def _track_right(self) -> float:
        return self.width() - self._HANDLE_R

    def _track_y(self) -> float:
        return self._TOP_TEXT_H + (self.height() - self._TOP_TEXT_H) / 2

    def _value_to_x(self, value: int) -> float:
        span = self._maximum - self._minimum
        if span <= 0:
            return self._track_left()
        ratio = (value - self._minimum) / span
        return self._track_left() + ratio * (self._track_right() - self._track_left())

    def _x_to_value(self, x: float) -> int:
        span = self._maximum - self._minimum
        if span <= 0:
            return self._minimum
        w = max(1.0, self._track_right() - self._track_left())
        ratio = max(0.0, min(1.0, (x - self._track_left()) / w))
        return self._minimum + round(ratio * span)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        y = self._track_y()
        x_low = self._value_to_x(self._low)
        x_high = self._value_to_x(self._high)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(220, 220, 220))
        painter.drawRoundedRect(
            QRectF(self._track_left(), y - self._TRACK_H / 2,
                   self._track_right() - self._track_left(), self._TRACK_H),
            self._TRACK_H / 2, self._TRACK_H / 2,
        )

        if x_high > x_low:
            painter.setBrush(QColor(0, 120, 215))
            painter.drawRoundedRect(
                QRectF(x_low, y - self._TRACK_H / 2,
                       x_high - x_low, self._TRACK_H),
                self._TRACK_H / 2, self._TRACK_H / 2,
            )

        fm = painter.fontMetrics()
        for x, val in ((x_low, self._low), (x_high, self._high)):
            painter.setBrush(QColor(255, 255, 255))
            painter.setPen(QPen(QColor(0, 120, 215), 2))
            painter.drawEllipse(QPointF(x, y), self._HANDLE_R, self._HANDLE_R)

            text = str(val)
            tw = fm.horizontalAdvance(text)
            th = fm.height()
            tx = max(2.0, min(self.width() - tw - 2.0, x - tw / 2))
            ty = (self._TOP_TEXT_H - th) / 2
            painter.setPen(QColor(60, 60, 60))
            painter.drawText(
                QRectF(tx, ty, tw, th),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )

        painter.end()

    def _pick_handle(self, x: float) -> str:
        x_low = self._value_to_x(self._low)
        x_high = self._value_to_x(self._high)
        d_low = abs(x - x_low)
        d_high = abs(x - x_high)
        if d_low <= self._HANDLE_R + 4 and d_low <= d_high:
            return "low"
        if d_high <= self._HANDLE_R + 4:
            return "high"
        return "low" if d_low <= d_high else "high"

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._dragging = self._pick_handle(event.position().x())
        self._apply_drag(event.position().x())

    def mouseMoveEvent(self, event) -> None:
        if self._dragging is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._apply_drag(event.position().x())

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = None

    def _apply_drag(self, x: float) -> None:
        value = self._x_to_value(x)
        if self._dragging == "low":
            new_low = min(value, self._high)
            if new_low != self._low:
                self._low = new_low
                self.update()
                self.valueChanged.emit(self._low, self._high)
        elif self._dragging == "high":
            new_high = max(value, self._low)
            if new_high != self._high:
                self._high = new_high
                self.update()
                self.valueChanged.emit(self._low, self._high)


# ============================================================
# list_widget 风格的多选按钮
# ============================================================

_NO_DATA = object()   # 用于区分"未传入 data"和"显式传入 data=None"


class _FlowItemButton(QPushButton):
    """用 QStyle 绘制的按钮：外观与 QListWidget 的 item 一致，跟随系统主题。

    text   → 显示文本（只在 UI 上显示）
    data   → 底层数据值（用于 selected / setSelected / get_filters）
    """

    def __init__(self, text: str, data: Any = _NO_DATA, parent=None):
        super().__init__(text, parent)
        self._data: Any = text if data is _NO_DATA else data
        self.setCheckable(True)
        self.setFlat(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def data(self) -> Any:
        """返回该按钮绑定的底层数据值。"""
        return self._data

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        w = fm.horizontalAdvance(self.text()) + 24
        h = max(28, fm.height() + 8)
        return QSize(w, h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        opt = QStyleOptionViewItem()
        opt.initFrom(self)
        opt.rect = self.rect()
        opt.text = self.text()
        opt.displayAlignment = Qt.AlignmentFlag.AlignCenter
        opt.features = QStyleOptionViewItem.ViewItemFeature.HasDisplay

        if self.isChecked():
            opt.state |= QStyle.StateFlag.State_Selected
        if self.underMouse():
            opt.state |= QStyle.StateFlag.State_MouseOver
        if self.hasFocus():
            opt.state |= QStyle.StateFlag.State_HasFocus

        painter = QPainter(self)
        self.style().drawControl(
            QStyle.ControlElement.CE_ItemViewItem, opt, painter, self
        )
        painter.end()


# ============================================================
# 多选按钮筛选块（显示/数据解耦）
# ============================================================

class _MultiSelectSection(QWidget):
    """多选按钮筛选。

    options 支持两种形式：
        - list[str]                 → 显示文本 == 数据值
        - list[tuple[str, Any]]     → (显示文本, 底层数据值)
    """

    selectionChanged = pyqtSignal()

    ALL_TEXT = "全部"

    def __init__(
        self,
        title: str,
        options: Sequence[str | tuple[str, Any]],
        parent=None,
    ):
        super().__init__(parent)
        # [(display, data), ...] —— 与按钮顺序一致
        self._items: list[tuple[str, Any]] = []
        for opt in options:
            if isinstance(opt, tuple):
                display, data = opt
            else:
                display, data = opt, opt
            self._items.append((display, data))

        # [(data, button), ...]
        self._option_buttons: list[tuple[Any, _FlowItemButton]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        label = QLabel(title)
        layout.addWidget(label)

        self._flow = FlowLayout()
        layout.addLayout(self._flow)

        self._all_button = _FlowItemButton(self.ALL_TEXT)
        self._all_button.setChecked(True)
        self._all_button.clicked.connect(self._on_all_clicked)
        self._flow.addWidget(self._all_button)

        for display, data in self._items:
            btn = _FlowItemButton(display, data=data)
            btn.clicked.connect(self._on_option_clicked)
            self._option_buttons.append((data, btn))
            self._flow.addWidget(btn)

    def _on_all_clicked(self) -> None:
        self._all_button.setChecked(True)
        for _, btn in self._option_buttons:
            btn.setChecked(False)
        self.selectionChanged.emit()

    def _on_option_clicked(self) -> None:
        if any(btn.isChecked() for _, btn in self._option_buttons):
            self._all_button.setChecked(False)
        else:
            self._all_button.setChecked(True)
        self.selectionChanged.emit()

    # ---------- 对外（全部基于底层数据） ----------
    def selected(self) -> list[Any]:
        """返回选中的**数据值**列表。'全部' 选中时返回所有数据值。"""
        if self._all_button.isChecked():
            return [data for _, data in self._items]
        return [data for data, btn in self._option_buttons if btn.isChecked()]

    def setSelected(self, values: Sequence[Any]) -> None:
        """按**数据值**设置选中项。空序列等价于选中'全部'。"""
        if not values:
            self._all_button.setChecked(True)
            for _, btn in self._option_buttons:
                btn.setChecked(False)
            return
        self._all_button.setChecked(False)
        # data 可能是不可 hash 的对象，用 in 走 == 比较
        for data, btn in self._option_buttons:
            btn.setChecked(data in values)


# ============================================================
# 范围滑动条筛选块
# ============================================================

class _RangeSection(QWidget):
    """范围滑动条筛选。"""

    valueChanged = pyqtSignal(int, int)

    def __init__(self, title: str, minimum: int, maximum: int, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        label = QLabel(title)
        layout.addWidget(label)

        self._slider = RangeSlider(minimum, maximum)
        self._slider.valueChanged.connect(self.valueChanged.emit)
        layout.addWidget(self._slider)

    def values(self) -> tuple[int, int]:
        return self._slider.values()

    def setValues(self, low: int, high: int) -> None:
        self._slider.setValues(low, high)


# ============================================================
# FilterPopup
# ============================================================

class FilterPopup(QFrame):
    """贴在按钮下方的筛选弹窗，用 show() 弹出，emit ensured 表示确认。"""

    ensured = pyqtSignal()

    def __init__(self, anchor: QWidget, parent: QWidget | None = None):
        super().__init__(parent, Qt.WindowType.Popup)
        self._anchor = anchor
        self._sections: dict[str, QWidget] = {}

        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "FilterPopup {"
            " background-color: palette(window);"
            " border: 1px solid palette(mid);"
            " border-radius: 6px;"
            "}"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(8)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self._content = QWidget()
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(10)
        self._content_layout.addStretch(1)

        self._scroll.setWidget(self._content)
        outer.addWidget(self._scroll, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._btn_ensure = QPushButton("确认")
        self._btn_ensure.clicked.connect(self._on_ensure)
        btn_row.addWidget(self._btn_ensure)
        outer.addLayout(btn_row)

        self.setMinimumWidth(280)
        self.setMaximumHeight(520)

    # ---------- 动态管理筛选项 ----------
    def add_range_filter(
        self,
        name: str,
        minimum: int,
        maximum: int,
        default_low: int | None = None,
        default_high: int | None = None,
    ) -> None:
        if name in self._sections:
            return
        section = _RangeSection(name, minimum, maximum)
        if default_low is not None and default_high is not None:
            section.setValues(default_low, default_high)
        self._insert_section(name, section)

    def add_multi_filter(
        self,
        name: str,
        options: Sequence[str | tuple[str, Any]],
        default_selected: Sequence[Any] | None = None,
    ) -> None:
        """添加多选按钮筛选。

        options 支持两种形式：
            list[str]                    → 显示文本 == 数据值（向后兼容）
            list[tuple[str, Any]]        → (显示文本, 底层数据值)

        default_selected / 之后 get_filters() 返回的都是**数据值**（不是显示文本）。
        """
        if name in self._sections:
            return
        section = _MultiSelectSection(name, options)
        if default_selected:
            section.setSelected(default_selected)
        self._insert_section(name, section)

    def remove_filter(self, name: str) -> None:
        section = self._sections.pop(name, None)
        if section is None:
            return
        self._content_layout.removeWidget(section)
        section.deleteLater()

    def clear_filters(self) -> None:
        for name in list(self._sections.keys()):
            self.remove_filter(name)

    def _insert_section(self, name: str, section: QWidget) -> None:
        self._sections[name] = section
        self._content_layout.insertWidget(self._content_layout.count() - 1, section)

    # ---------- 获取结果 ----------
    def get_filters(self) -> dict[str, Any]:
        """返回 {name: 值}。
        - range 型 → (low, high)
        - multi 型 → list[数据值]（"全部" 选中时返回全部数据值）
        """
        result: dict[str, Any] = {}
        for name, section in self._sections.items():
            if isinstance(section, _RangeSection):
                result[name] = section.values()
            elif isinstance(section, _MultiSelectSection):
                result[name] = section.selected()
        return result

    # ---------- 事件 ----------
    def _on_ensure(self) -> None:
        self.ensured.emit()
        self.close()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._position_below_anchor()

    def _position_below_anchor(self) -> None:
        self.adjustSize()
        anchor = self._anchor

        button_bottom_right = anchor.mapToGlobal(
            QPoint(anchor.width(), anchor.height() + 2)
        )
        pos = QPoint(
            button_bottom_right.x() - self.width(),
            button_bottom_right.y(),
        )

        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()

        if pos.y() + self.height() > geo.bottom():
            button_top_right = anchor.mapToGlobal(QPoint(anchor.width(), 0))
            pos.setY(button_top_right.y() - self.height() - 2)
        if pos.x() < geo.left():
            pos.setX(geo.left())
        if pos.x() + self.width() > geo.right():
            pos.setX(geo.right() - self.width())

        self.move(pos)