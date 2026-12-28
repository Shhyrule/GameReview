"""图片绘制公共工具：按比例裁剪 + 居中圆角绘制（自动适配 DPR）。"""

from PyQt6.QtCore import QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QPainter, QPainterPath, QPixmap


def crop_to_ratio(pixmap: QPixmap, ratio: float) -> QPixmap:
    """按长边/短边最大比例 ratio 居中裁剪 pixmap。"""
    width = pixmap.width()
    height = pixmap.height()
    if width <= 0 or height <= 0:
        return pixmap

    limit = max(float(ratio), 1.0)
    if width > height:
        max_width = max(1, min(width, round(height * limit)))
        if max_width < width:
            return pixmap.copy((width - max_width) // 2, 0, max_width, height)
    elif height > width:
        max_height = max(1, min(height, round(width * limit)))
        if max_height < height:
            return pixmap.copy(0, (height - max_height) // 2, width, max_height)
    return pixmap


def draw_rounded_pixmap(
    painter: QPainter,
    pixmap: QPixmap,
    rect: QRect,
    ratio: float,
    corner_radius: float,
) -> None:
    """在 rect（逻辑坐标）内居中绘制按 ratio 裁剪后的圆角图片，自动适配 DPR。

    - ratio: 长边/短边最大比例，仅显示裁剪
    - corner_radius: 圆角半径（逻辑像素）
    """
    pixmap = crop_to_ratio(pixmap, ratio)

    dpr = painter.device().devicePixelRatioF()
    target_physical = QSize(
        max(1, round(rect.width() * dpr)),
        max(1, round(rect.height() * dpr)),
    )

    scaled = pixmap.scaled(
        target_physical,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    scaled.setDevicePixelRatio(dpr)

    logical_w = scaled.width() / dpr
    logical_h = scaled.height() / dpr
    x = rect.x() + (rect.width() - logical_w) / 2
    y = rect.y() + (rect.height() - logical_h) / 2
    image_rect = QRectF(x, y, logical_w, logical_h)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    clip_path = QPainterPath()
    clip_path.addRoundedRect(image_rect, corner_radius, corner_radius)
    painter.setClipPath(clip_path)
    painter.drawPixmap(image_rect, scaled, QRectF(scaled.rect()))
    painter.restore()