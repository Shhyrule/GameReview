from PyQt6.QtCore import Qt, QSize, pyqtSlot
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QMessageBox

from app.ui.sub_widget.game_genre_widget_ui import Ui_Form

from app.resources.recource_path import  get_res_path

from core.models.game_genre import GameGenre
from core.services.library_service import LibraryService
from app.widget.component.dimension_select_dialog import DimensionSelectDialog
from app.widget.component.game_genre_edit import GameGenreEdit, GameGenreEditMode
from app.widget.sub_widget.sub_widget import GRSubWidget

class _GameGenreCreatingDialog(QDialog):
    """嵌套了一个GameGenreEdit的Dialog"""
    def __init__(self, /, parent = None, flags = Qt.WindowType.Dialog):
        super().__init__(parent, flags)

        self._layout = QVBoxLayout(self)
        self.edit = GameGenreEdit()
        self.edit.set_genre_editable(True)
        self.edit.set_edit_mode(GameGenreEditMode.CREATE_MODE)
        self.edit.creatingButtonClicked.connect(self.accept)
        self._layout.addWidget(self.edit)

class GameGenreWidget(GRSubWidget):
    """用于管理游戏类型"""
    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._ui = Ui_Form()
        self._ui.setupUi(self)

        self._ui.searchingButton.setToolTip("搜索")
        self._ui.searchingButton.setIconSize(QSize(20, 20))
        self._ui.searchingButton.setIcon(QIcon(get_res_path("icons", "Search.svg")))
        self._ui.searchingButton.clicked.connect(self._on_searchingButton_clicked)

        self._ui.creatingPushButton.setToolTip("新建游戏类型")
        self._ui.creatingPushButton.setIconSize(QSize(20, 20))
        self._ui.creatingPushButton.setIcon(QIcon(get_res_path("icons", "Create.Svg")))
        self._ui.creatingPushButton.clicked.connect(self._on_creatingButton_clicked)

        self._service:LibraryService = None
        self._D_selector:DimensionSelectDialog = None#所有组件共享的维度选择器
        self._genre_edits:list[GameGenreEdit] = []#所有游戏类型的编辑器
        self._creating_dialog = _GameGenreCreatingDialog(self)#用于创建游戏类型的弹窗

    def init_sub_widget(self, service:LibraryService) -> None:
        self._service = service

        if not self._D_selector is None:
            self._D_selector.close()
        self._D_selector = DimensionSelectDialog(self)
        dimensions = [service.get_dimension(id) for id in service.get_all_dimension_ids()]
        self._D_selector.init_dimensions({d.name: d.description for d in dimensions})
        self._creating_dialog.edit.set_dimension_selector(self._D_selector)


        for edit in self._genre_edits:
            edit.close()
        self._genre_edits.clear()
        games = service.get_all_games()
        for id in service.get_all_game_genre_ids():
            genre = service.get_game_genre(id)
            self._add_genre(genre, not any([game for game in games if game.genre == id]))

        self._ui.searchingLineEdit.setText("")

    def _add_genre(self, new_genre:GameGenre, editable:bool = False) -> None:
        """在ui中添加游戏类型"""
        edit = GameGenreEdit(self)
        edit.set_game_genre(new_genre, editable)
        edit.set_dimension_selector(self._D_selector)
        edit.savingButtonClicked.connect(lambda genre: self._service.update_game_genre(genre))
        edit.deletingButtonClicked.connect(self._on_genreDeletingButton_clicked)
        self._genre_edits.append(edit)
        self._ui.genreVerticalLayout.addWidget(edit)

    @pyqtSlot()
    def _on_searchingButton_clicked(self):
        target_name = self._ui.searchingLineEdit.text()
        for edit in self._genre_edits:
            edit.setVisible(target_name in edit.get_game_genre().name)

    @pyqtSlot()
    def _on_creatingButton_clicked(self):
        ans = self._creating_dialog.exec()
        if ans == QDialog.DialogCode.Accepted:
            genre = self._creating_dialog.edit.get_game_genre()
            if genre.name == "":
                QMessageBox.warning(
                    self,
                    "警告",
                    "名字不能为空"
                )
                return
            if "" in genre.main_dimensions:
                QMessageBox.warning(
                    self,
                    "警告",
                    "存在空的必选评价维度"
                )
                return
            if genre.name in self._service.get_all_game_genre_ids():
                QMessageBox.warning(
                    self,
                    "警告",
                    "已存在同名游戏类型"
                )
                return
            self._add_genre(genre, True)
            self._service.add_game_genre(genre)

    @pyqtSlot(str)
    def _on_genreDeletingButton_clicked(self, genre_id: str):
        for i, edit in enumerate(self._genre_edits):
            if edit.get_game_genre().name == genre_id:
                self._genre_edits.pop(i)
                break
                
        self._service.remove_game_genre(genre_id)