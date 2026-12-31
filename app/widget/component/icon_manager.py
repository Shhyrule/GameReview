"""图标文件管理：路径解析、格式校验、读写与 MIME 文件提取。"""

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QMimeData
from PyQt6.QtGui import QImageReader, QImageWriter, QPixmap

from core.config import USER_DATA_PATH

ICON_PATH = os.path.join(USER_DATA_PATH, "data", "icons")
GAME_ICON_PREFIX = "GameIcon"
_INVALID_FILENAME_CHARS = set(r'<>:"/\|?*')


def _get_supported_suffixes() -> tuple[str, ...]:
    readable = {
        fmt.data().decode("ascii").lower()
        for fmt in QImageReader.supportedImageFormats()
    }
    writable = {
        fmt.data().decode("ascii").lower()
        for fmt in QImageWriter.supportedImageFormats()
    }
    return tuple(f".{suffix}" for suffix in sorted(readable & writable))


SUPPORTED_SUFFIXES = _get_supported_suffixes()
IMAGE_FILTER = "图片 (" + " ".join(f"*{suffix}" for suffix in SUPPORTED_SUFFIXES) + ")"


class IconError(Exception):
    """图标读写失败时抛出，消息可直接展示给用户。"""


@dataclass
class IconSaveResult:
    path: Path
    warning: str | None = None


def is_valid_icon_name(icon_name: str) -> bool:
    if not icon_name or icon_name in {".", ".."}:
        return False
    if Path(icon_name).name != icon_name:
        return False
    return not any(
        char in _INVALID_FILENAME_CHARS or ord(char) < 32 or ord(char) == 127
        for char in icon_name
    )


def build_icon_path(icon_name: str, icon_prefix: str, suffix: str) -> Path:
    filename = f"{icon_prefix}_{icon_name}{suffix.lower()}"
    return Path(ICON_PATH) / filename


def find_icon(icon_name: str, icon_prefix: str) -> Path | None:
    if not is_valid_icon_name(icon_name):
        return None
    for suffix in SUPPORTED_SUFFIXES:
        candidate = build_icon_path(icon_name, icon_prefix, suffix)
        if candidate.is_file():
            return candidate
    return None


def load_pixmap(path: Path | None) -> QPixmap:
    if path is None or not path.is_file():
        return QPixmap()
    return QPixmap(str(path))


def first_supported_path(mime_data: QMimeData | None) -> Path | None:
    if mime_data is None or not mime_data.hasUrls():
        return None
    for url in mime_data.urls():
        if not url.isLocalFile():
            continue
        path = Path(url.toLocalFile())
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            return path
    return None


def save_icon(
    source: Path,
    icon_name: str,
    icon_prefix: str,
    previous_path: Path | None = None,
) -> IconSaveResult:
    suffix = source.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise IconError("不支持的图片格式")
    if not is_valid_icon_name(icon_name):
        raise IconError("请先设置合法的 icon_name（不能为空或包含路径/非法字符）")

    destination = build_icon_path(icon_name, icon_prefix, suffix)
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
    except OSError as exc:
        raise IconError(f"保存图片失败：{exc}") from exc

    warning = None
    if previous_path is not None and previous_path.suffix.lower() != suffix:
        try:
            previous_path.unlink(missing_ok=True)
        except OSError as exc:
            warning = f"新图片已保存，但删除旧图片失败：{exc}"
    return IconSaveResult(destination, warning)
