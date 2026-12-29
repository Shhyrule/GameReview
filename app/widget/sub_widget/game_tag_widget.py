from PyQt6.QtCore import Qt, QSize, pyqtSlot
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QMessageBox

from app.ui.sub_widget.game_genre_widget_ui import Ui_Form
from app.resources.recource_path import get_res_path

from core.models.game_genre import GameTag
from core.services.library_service import LibraryService
from app.widget.component.dimension_select_dialog import DimensionSelectDialog
from app.widget.component.game_tag_edit import GameTagEdit, GameTagEditMode
from app.widget.sub_widget.sub_widget import GRSubWidget


class _GameTagCreatingDialog(QDialog):
    """嵌套了一个 GameTagEdit 的 Dialog"""
    def __init__(self, /, parent=None, flags=Qt.WindowType.Dialog):
        super().__init__(parent, flags)

        self._layout = QVBoxLayout(self)
        self.edit = GameTagEdit()
        self.edit.set_tag_editable(True)
        self.edit.set_edit_mode(GameTagEditMode.CREATE_MODE)
        self.edit.creatingButtonClicked.connect(self.accept)
        self._layout.addWidget(self.edit)


class GameTagWidget(GRSubWidget):
    """用于管理游戏标签"""
    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._ui = Ui_Form()
        self._ui.setupUi(self)

        self._ui.searchingButton.setToolTip("搜索")
        self._ui.searchingButton.setIconSize(QSize(20, 20))
        self._ui.searchingButton.setIcon(QIcon(get_res_path("icons", "Search.svg")))
        self._ui.searchingButton.clicked.connect(self._on_searchingButton_clicked)

        self._ui.creatingPushButton.setToolTip("新建游戏标签")
        self._ui.creatingPushButton.setIconSize(QSize(20, 20))
        self._ui.creatingPushButton.setIcon(QIcon(get_res_path("icons", "Create.svg")))
        self._ui.creatingPushButton.clicked.connect(self._on_creatingButton_clicked)

        self._service: LibraryService = None
        self._D_selector: DimensionSelectDialog = None  # 所有组件共享的维度选择器
        self._tag_edits: list[GameTagEdit] = []
        self._creating_dialog = _GameTagCreatingDialog(self)

    def init_sub_widget(self, service: LibraryService) -> None:
        self._service = service

        if self._D_selector is not None:
            self._D_selector.close()
        self._D_selector = DimensionSelectDialog(self)
        dimensions = [service.get_dimension(id) for id in service.get_all_dimension_ids()]
        self._D_selector.init_dimensions({d.name: d.description for d in dimensions})
        self._creating_dialog.edit.set_dimension_selector(self._D_selector)

        for edit in self._tag_edits:
            edit.close()
        self._tag_edits.clear()

        games = service.get_all_games()
        for tag_id in service.get_all_game_tag_ids():
            tag = service.get_game_tag(tag_id)
            used = any(tag_id in game.tags for game in games)
            self._add_tag(tag, not used)

        self._ui.searchingLineEdit.setText("")

    def _add_tag(self, new_tag: GameTag, editable: bool = False) -> None:
        """在 ui 中添加游戏标签"""
        edit = GameTagEdit(self)
        edit.set_dimension_selector(self._D_selector)
        edit.set_game_tag(new_tag, editable)
        edit.savingButtonClicked.connect(
            lambda tag: self._service.update_game_tag(tag)
        )
        edit.deletingButtonClicked.connect(self._on_tagDeletingButton_clicked)
        self._tag_edits.append(edit)
        self._ui.genreVerticalLayout.addWidget(edit)

    @pyqtSlot()
    def _on_searchingButton_clicked(self):
        target_name = self._ui.searchingLineEdit.text()
        for edit in self._tag_edits:
            edit.setVisible(target_name in edit.get_game_tag().name)

    @pyqtSlot()
    def _on_creatingButton_clicked(self):
        ans = self._creating_dialog.exec()
        if ans == QDialog.DialogCode.Accepted:
            tag = self._creating_dialog.edit.get_game_tag()
            if tag.name == "":
                QMessageBox.warning(self, "警告", "名字不能为空")
                return
            if tag.name in self._service.get_all_game_tag_ids():
                QMessageBox.warning(self, "警告", "已存在同名游戏标签")
                return
            self._add_tag(tag, True)
            self._service.add_game_tag(tag)

    @pyqtSlot(str)
    def _on_tagDeletingButton_clicked(self, tag_id: str):
        for i, edit in enumerate(self._tag_edits):
            if edit.get_game_tag().name == tag_id:
                self._tag_edits.pop(i)
                break
        self._service.remove_game_tag(tag_id)