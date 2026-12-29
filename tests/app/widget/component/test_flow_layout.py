import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QVBoxLayout, QWidget

from app.widget.component.game_genre_edit import GameGenreEdit, GameGenreEditMode
from core.models.game_genre import GameGenre

app = QApplication.instance() or QApplication([])


def _assert_no_overlap(edit: GameGenreEdit) -> None:
    max_button_bottom = max(
        button.y() + button.height() for button in edit._subDButtons
    )
    assert max_button_bottom <= edit._saving_button.y()


def test_flow_layout_grows_parent_for_dynamic_buttons():
    window = QWidget()
    layout = QVBoxLayout(window)
    edit = GameGenreEdit()
    edit.set_genre_editable(True)
    edit.set_edit_mode(GameGenreEditMode.CREATE_MODE)
    layout.addWidget(edit)

    window.resize(400, 220)
    window.show()
    app.processEvents()
    old_height = window.height()

    genre = GameGenre()
    genre.name = "G"
    genre.description = "desc"
    genre.main_dimensions = ["A", "B", "C"]
    genre.sub_dimensions = [f"D{i}" for i in range(20)]
    edit.set_game_genre(genre, True)
    for _ in range(5):
        app.processEvents()

    assert window.height() > old_height
    _assert_no_overlap(edit)

    window.resize(340, window.height())
    for _ in range(5):
        app.processEvents()
    _assert_no_overlap(edit)
    window.close()
