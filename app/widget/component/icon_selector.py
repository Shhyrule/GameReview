from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QMouseEvent,
    QPaintEvent,
    QPainter,
    QPen,
)
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QWidget

from .icon_manager import (
    IMAGE_FILTER,
    IconError,
    find_icon,
    first_supported_path,
    load_pixmap,
    save_icon,
)
from .image_utils import draw_rounded_pixmap


class IconSelector(QWidget):
    """用于选择、保存并显示游戏图标的窗口组件。"""

    def __init__(
        self,
        parent=None,
        flags: Qt.WindowType = Qt.WindowType.Widget,
    ):
        super().__init__(parent, flags)  # type: ignore[arg-type]
        self.icon_name: str = ""  # 保存和加载时的图片名
        self.icon_prefix: str = "icon_"  # 保存和加载图片时额外添加的前缀
        self.width_height_radio: float = 2  # 显示时允许的长边/短边最大比例，仅显示裁剪
        self._icon_path: Path | None = None

        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(80, 80)
        self.setToolTip("点击选择图片，或将图片拖到此处")

    def refresh_icon(self) -> None:
        """根据 icon_name 重新读取图标路径，供外部调用。"""
        self._icon_path = find_icon(self.icon_name, self.icon_prefix)
        self.update()

    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        if event is not None and event.button() == Qt.MouseButton.LeftButton:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "选择图片",
                "",
                IMAGE_FILTER,
            )
            if file_path:
                self._apply_icon(Path(file_path))
            event.accept()
            return
        if event is not None:
            super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent | None) -> None:
        if event is not None and first_supported_path(event.mimeData()) is not None:
            event.acceptProposedAction()
        elif event is not None:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent | None) -> None:
        if event is not None and first_supported_path(event.mimeData()) is not None:
            event.acceptProposedAction()
        elif event is not None:
            event.ignore()

    def dropEvent(self, event: QDropEvent | None) -> None:
        if event is None:
            return
        source = first_supported_path(event.mimeData())
        if source is None:
            event.ignore()
            return
        if self._apply_icon(source):
            event.acceptProposedAction()
        else:
            event.ignore()

    def paintEvent(self, event: QPaintEvent | None) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = self.rect().adjusted(1, 1, -1, -1)

        if self._icon_path is not None and self._icon_path.is_file():
            pixmap = load_pixmap(self._icon_path)
            if not pixmap.isNull():
                draw_rounded_pixmap(
                    painter,
                    pixmap,
                    rect,
                    self.width_height_radio,
                    6
                )

                painter.end()
                return

        painter.setPen(QPen(QColor(150, 150, 150), 1, Qt.PenStyle.DashLine))
        painter.drawRoundedRect(rect, 6, 6)
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            "+",
        )
        painter.end()

    def _apply_icon(self, source: Path) -> bool:
        try:
            result = save_icon(
                source,
                self.icon_name,
                self.icon_prefix,
                self._icon_path,
            )
        except IconError as exc:
            self._show_error(str(exc))
            return False
        if result.warning:
            self._show_error(result.warning)
        self._icon_path = result.path
        self.update()
        return True

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "图片选择", message)