import os
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QMimeData, QUrl
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import QApplication

from app.widget.component import icon_manager
from app.widget.component.icon_manager import (
    GAME_ICON_PREFIX,
    IMAGE_FILTER,
    SUPPORTED_SUFFIXES,
    IconError,
    find_icon,
    first_supported_path,
    is_valid_icon_name,
    load_pixmap,
    save_icon,
)
from app.widget.component.icon_selector import IconSelector

app = QApplication.instance() or QApplication([])


def _make_image(path) -> None:
    pixmap = QPixmap(40, 20)
    pixmap.fill(QColor(255, 0, 0))
    assert pixmap.save(str(path))


def test_supported_formats_and_name_validation():
    assert ".png" in SUPPORTED_SUFFIXES
    assert ".jpg" in SUPPORTED_SUFFIXES
    assert "*.png" in IMAGE_FILTER
    assert is_valid_icon_name("game-1")
    assert not is_valid_icon_name("")
    assert not is_valid_icon_name("a/b")
    assert not is_valid_icon_name("a*b")


def test_save_find_load_and_old_suffix_cleanup(tmp_path):
    png = tmp_path / "source.png"
    jpg = tmp_path / "source.jpg"
    bad = tmp_path / "source.txt"
    _make_image(png)
    _make_image(jpg)
    bad.write_text("x", encoding="utf-8")
    icon_dir = tmp_path / "icons"

    with patch.object(icon_manager, "ICON_PATH", str(icon_dir)):
        result = save_icon(png, "G", GAME_ICON_PREFIX)
        assert result.path.name == "GameIcon_G.png"
        assert result.path.is_file()
        assert find_icon("G", GAME_ICON_PREFIX) == result.path
        assert not load_pixmap(result.path).isNull()

        result2 = save_icon(
            jpg, "G", GAME_ICON_PREFIX, previous_path=result.path
        )
        assert result2.path.name == "GameIcon_G.jpg"
        assert result2.path.is_file()
        assert not result.path.exists()
        assert find_icon("G", GAME_ICON_PREFIX) == result2.path

        result3 = save_icon(
            jpg, "G", GAME_ICON_PREFIX, previous_path=result2.path
        )
        assert result3.warning is None
        assert result3.path.is_file()

        try:
            save_icon(bad, "G", GAME_ICON_PREFIX)
        except IconError:
            pass
        else:
            raise AssertionError("unsupported suffix should raise")
        try:
            save_icon(png, "../bad", GAME_ICON_PREFIX)
        except IconError:
            pass
        else:
            raise AssertionError("invalid icon name should raise")


def test_first_supported_path_from_mime(tmp_path):
    png = tmp_path / "a.png"
    _make_image(png)
    other = tmp_path / "a.txt"
    other.write_text("x", encoding="utf-8")
    mime = QMimeData()
    mime.setUrls(
        [QUrl.fromLocalFile(str(other)), QUrl.fromLocalFile(str(png))]
    )
    assert first_supported_path(mime) == png


def test_icon_selector_uses_manager(tmp_path):
    png = tmp_path / "source.png"
    _make_image(png)
    icon_dir = tmp_path / "icons"
    with patch.object(icon_manager, "ICON_PATH", str(icon_dir)):
        selector = IconSelector()
        selector.icon_name = "G"
        selector.icon_prefix = GAME_ICON_PREFIX
        assert selector._apply_icon(png) is True
        assert (icon_dir / "GameIcon_G.png").is_file()
        selector.refresh_icon()
        assert selector._icon_path == icon_dir / "GameIcon_G.png"
