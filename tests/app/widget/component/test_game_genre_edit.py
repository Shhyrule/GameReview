def main():
    import sys
    from PyQt6.QtWidgets import QApplication

    from app.widget.component.game_genre_edit import GameGenreEdit
    from core.models.game_genre import GameGenre

    app = QApplication(sys.argv)
    edit = GameGenreEdit()
    edit.show()

    genre = GameGenre()
    genre.name = "ARPG"
    genre.main_dimensions = ["1", "2", "3"]
    edit.set_game_genre(genre)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
