from PyQt6.QtWidgets import QLayout, QWidget
from PyQt6.QtCore import Qt, QRect, QSize, QPoint, QTimer

class FlowLayout(QLayout):
    def __init__(
        self,
        parent: QWidget | None = None,
        margin: int = 0,
        spacing: int = 4,
        grow_parent_window: bool = True,
    ):
        super().__init__(parent)
        self._items = []
        self._height_grow_attempts = 0
        self._grow_parent_window = grow_parent_window
        self.setContentsMargins(margin, margin, margin, margin)
        self.setSpacing(spacing)

    def _target_widget(self) -> QWidget | None:
        widget = self.parentWidget()
        if widget is not None:
            return widget
        parent = self.parent()
        while parent is not None:
            widget = parent.parentWidget()
            if widget is not None:
                return widget
            parent = parent.parent()
        return None

    def _available_width(self) -> int:
        width = self.geometry().width()
        if width > 0:
            return width
        widget = self._target_widget()
        if widget is None or widget.width() <= 0:
            return 0
        width = widget.width()
        parent = self.parent()
        if isinstance(parent, QLayout):
            margins = parent.contentsMargins()
            width -= margins.left() + margins.right()
        return max(0, width)

    def _notify_parent(self) -> None:
        widget = self._target_widget()
        if widget is not None:
            widget.updateGeometry()

    def addItem(self, item) -> None:
        self._items.append(item)
        self._height_grow_attempts = 0
        self.invalidate()
        self._notify_parent()

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            item = self._items.pop(index)
            self._height_grow_attempts = 0
            self.invalidate()
            self._notify_parent()
            return item
        return None

    def expandingDirections(self):
        return Qt.Orientation.Horizontal

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        old_width = self.geometry().width()
        super().setGeometry(rect)
        self._do_layout(rect, False)
        if rect.width() != old_width:
            self._height_grow_attempts = 0
            self._notify_parent()
        required = self.heightForWidth(rect.width())
        if required > rect.height():
            self._request_parent_height(required - rect.height())

    def set_grow_parent_window(self, enabled: bool) -> None:
        self._grow_parent_window = enabled

    def _request_parent_height(self, missing: int) -> None:
        if not self._grow_parent_window:
            return
        if self._height_grow_attempts >= 3:
            return
        widget = self._target_widget()
        if widget is None:
            return
        window = widget.window()
        if window is None or not window.isVisible():
            return
        self._height_grow_attempts += 1
        target_height = window.height() + missing

        def grow() -> None:
            if window.height() < target_height:
                window.resize(window.width(), target_height)

        QTimer.singleShot(0, grow)

    def sizeHint(self) -> QSize:
        min_size = self.minimumSize()
        width = self._available_width()
        if width <= 0:
            return min_size
        width = max(width, min_size.width())
        return QSize(
            width,
            max(min_size.height(), self.heightForWidth(width)),
        )

    def minimumSize(self) -> QSize:
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(
            margins.left() + margins.right(),
            margins.top() + margins.bottom(),
        )
        width = self._available_width()
        if width > 0:
            width = max(width, size.width())
            size.setHeight(max(size.height(), self.heightForWidth(width)))
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective_rect = rect.adjusted(
            margins.left(),
            margins.top(),
            -margins.right(),
            -margins.bottom(),
        )
        x = effective_rect.x()
        y = effective_rect.y()
        line_height = 0
        for item in self._items:
            widget = item.widget()
            if item.isEmpty() or (
                widget is not None and widget.isHidden()
            ):
                continue
            hint = item.sizeHint()
            next_x = x + hint.width() + self.spacing()
            if (
                next_x - self.spacing() > effective_rect.right()
                and line_height > 0
            ):
                x = effective_rect.x()
                y = y + line_height + self.spacing()
                next_x = x + hint.width() + self.spacing()
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + margins.bottom()