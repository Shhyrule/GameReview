from PyQt6.QtCore import Qt, QSize, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import(
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QPlainTextEdit,
    QLabel,
    QWidget,
    QMessageBox,
    QSizePolicy,
)
from PyQt6.QtGui import QIcon

from app.widget.config import create_h_spacer, set_plain_text_edit_max_rows, create_h_line, create_v_spacer
from .sub_widget import GRSubWidget
from app.resources.recource_path import get_res_path
from core.services.library_service import LibraryService
from app.widget.component.dimension_ranking_widget import DimensionRankingWidget

class _DimensionEdit(QWidget):
    """用于编辑单个评价维度"""
    savingButtonClicked = pyqtSignal(str, str)
    editingButtonClicked = pyqtSignal(str)
    deletingButtonClicked = pyqtSignal(str)

    def __init__(self, /, parent = None, flags = Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._main_layout = QVBoxLayout(self)

        self._layout_up = QHBoxLayout()

        self._nameLabel = QLabel()
        self._layout_up.addWidget(self._nameLabel)
        
        self._editingButton = QPushButton()
        self._editingButton.setIconSize(QSize(20, 20))
        self._editingButton.setIcon(QIcon(get_res_path("icons", "Edit.svg")))
        self._editingButton.setToolTip("重新排名")
        self._editingButton.clicked.connect(lambda:self.editingButtonClicked.emit(self._nameLabel.text()))
        self._layout_up.addWidget(self._editingButton)

        self._deletingButton = QPushButton()
        self._deletingButton.setIconSize(QSize(20, 20))
        self._deletingButton.setIcon(QIcon(get_res_path("icons", "Delete.svg")))
        self._deletingButton.setToolTip("删除该评价维度")
        self._deletingButton.setEnabled(False)
        self._deletingButton.clicked.connect(lambda:self.deletingButtonClicked.emit(self._nameLabel.text()))
        self._layout_up.addWidget(self._deletingButton)

        self._layout_up.addItem(create_h_spacer())

        self._savingButton = QPushButton()
        self._savingButton.setIconSize(QSize(20, 20))
        self._savingButton.setIcon(QIcon(get_res_path("icons", "Save.svg")))
        self._savingButton.setToolTip("保存评价维度的描述")
        self._savingButton.clicked.connect(lambda:self.savingButtonClicked.emit(self._nameLabel.text(), self._despLineEdit.toPlainText()))
        self._layout_up.addWidget(self._savingButton)

        self._main_layout.addLayout(self._layout_up)

        self._despLineEdit = QPlainTextEdit()
        set_plain_text_edit_max_rows(self._despLineEdit, 3)
        self._main_layout.addWidget(self._despLineEdit)

        self._layout_down = QHBoxLayout()
        self._layout_down.addItem(create_h_spacer())

        self._main_layout.addLayout(self._layout_down)

        self._main_layout.addWidget(create_h_line())
        self._main_layout.addItem(create_v_spacer())

        self._removable:bool = False

    def get_dimension_id(self) -> str:
        return self._nameLabel.text()

    def set_data(self, dimension_id: str, description: str, removable = False) -> None:
        self._nameLabel.setText(dimension_id)
        self._despLineEdit.setPlainText(description)

    def set_removable(self, new_state:bool) -> None:
        self._removable = new_state
        self._deletingButton.setEnabled(new_state)

class _DimensionCreator(QDialog):
    """用于创建评价维度的弹窗"""
    def __init__(self, /, parent = None, flags = Qt.WindowType.Dialog):
        super().__init__(parent, flags)

        self.setWindowTitle("创建评价维度")

        self._main_layout = QVBoxLayout(self)
        
        self._layout_up = QHBoxLayout()
        label1 = QLabel()
        label1.setText("维度名")
        self._layout_up.addWidget(label1)
        self._nameLineEdit = QLineEdit()
        self._layout_up.addWidget(self._nameLineEdit)
        self._main_layout.addLayout(self._layout_up)

        self._desTextEditCreating = QPlainTextEdit()
        set_plain_text_edit_max_rows(self._desTextEditCreating, 3)
        self._desTextEditCreating.setPlaceholderText("评价维度的描述")
        self._main_layout.addWidget(self._desTextEditCreating)

        self._ensuringButton = QPushButton()
        self._ensuringButton.setText("确认")
        self._ensuringButton.clicked.connect(self.accept)
        self._main_layout.addWidget(self._ensuringButton)

    def showEvent(self, a0):
        super().showEvent(a0)

        self._nameLineEdit.clear()
        self._desTextEditCreating.clear()

    def get_dimension_id(self) -> str:
        return self._nameLineEdit.text()

    def get_description(self) -> str:
        return self._desTextEditCreating.toPlainText()



class DimensionWidget(GRSubWidget):
    """用于管理评价维度的子窗口"""
    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._main_layout = QVBoxLayout(self)

        self._service:LibraryService = None
        self._dEdits:list[_DimensionEdit] = []

        self._creatingDialog = _DimensionCreator(self)

        #搜索和创建维度部分
        self._layout_up = QHBoxLayout()

        self._searchingLineEdit = QLineEdit()
        self._layout_up.addWidget(self._searchingLineEdit)

        self._searchingButton = QPushButton()
        self._searchingButton.setIconSize(QSize(20, 20))
        self._searchingButton.setIcon(QIcon(get_res_path("icons", "Search.svg")))
        self._searchingButton.setToolTip("搜索")
        self._searchingButton.clicked.connect(self._on_searchingButton_clicked)
        self._layout_up.addWidget(self._searchingButton)

        self._layout_up.addItem(create_h_spacer())

        self._creatingButton = QPushButton()
        self._creatingButton.setIconSize(QSize(20, 20))
        self._creatingButton.setIcon(QIcon(get_res_path("icons", "Create.svg")))
        self._creatingButton.setToolTip("创建评价维度")
        self._creatingButton.clicked.connect(self._on_creatingButton_clicked)
        self._layout_up.addWidget(self._creatingButton)

        self._main_layout.addLayout(self._layout_up)

        #管理维度部分
        self._scrollAreaContent = QWidget()
        self._scroll_layout = QVBoxLayout(self._scrollAreaContent)
        self._edit_layout = QVBoxLayout()
        self._scroll_layout.addLayout(self._edit_layout)
        self._scroll_layout.addItem(create_v_spacer())

        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setWidget(self._scrollAreaContent)
        self._main_layout.addWidget(self._scroll_area)

        #
        self._dimension_ranking_dialog = QDialog(self)
        self._dimension_ranking_dialog.setMinimumSize(QSize(800, 600))
        dRanking_layout = QVBoxLayout(self._dimension_ranking_dialog)
        self._dRanking_widget = DimensionRankingWidget(self)
        dRanking_layout.addWidget(self._dRanking_widget)
        dialog_buttoms = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
        )
        dialog_buttoms.accepted.connect(self._dimension_ranking_dialog.accept)
        dRanking_layout.addWidget(dialog_buttoms)
        self._dimension_ranking_dialog.setLayout(dRanking_layout)

    def init_sub_widget(self, service:LibraryService):
        super().init_sub_widget(service)

        self._service = service

        for edit in self._dEdits:
            edit.close()
        self._dEdits.clear()

        dimensions = self._service.get_all_dimension_ids()
        for id in dimensions:
            self.add_edit(id, service.get_dimension(id).description, service.check_dimension_removable(id))
            

    def add_edit(self, id:str, des:str, removable:bool) -> None:
        edit = _DimensionEdit()
        edit.set_data(id, des)
        edit.set_removable(removable)
        edit.savingButtonClicked.connect(self._on_savingButton_clicked)
        edit.editingButtonClicked.connect(self._on_editingButton_clicked)
        edit.deletingButtonClicked.connect(self._on_deletingButton_clicked)
        self._dEdits.append(edit)
        self._edit_layout.addWidget(edit)

    @pyqtSlot(str)
    def _on_deletingButton_clicked(self, dimension_id:str) -> None:
        self._service.remove_dimension(dimension_id)

        for edit in self._dEdits:
            if edit.get_dimension_id() == dimension_id:
                edit.close()
                self._dEdits.remove(edit)

    @pyqtSlot(str, str)
    def _on_savingButton_clicked(self, dimension_id:str, dimension_desc:str) -> None:
        dimension = self._service.get_dimension(dimension_id)
        dimension.description = dimension_desc
        self._service.update_dimension(dimension)

    @pyqtSlot(str)
    def _on_editingButton_clicked(self, dimension_id:str) -> None:
        dimension = self._service.get_dimension(dimension_id)
        self._dRanking_widget.init_ranking(dimension, self._service.get_all_games())
        self._dRanking_widget.setWindowTitle(dimension_id)
        ans = self._dimension_ranking_dialog.exec()

        if ans == QDialog.DialogCode.Accepted:
            changes = self._dRanking_widget.write_dimension(dimension)
            self._service.apply_dimension_changes(changes)

    @pyqtSlot()
    def _on_creatingButton_clicked(self) -> None:
        ans = self._creatingDialog.exec()
        if ans != QDialog.DialogCode.Accepted:
            return

        id:str = self._creatingDialog.get_dimension_id()
        if not id:
            QMessageBox.warning(
                self,
                "警告",
                "名字不能为空"
            )
            return
        if not self._service.get_dimension(id) is None:
            QMessageBox.warning(
                self,
                "警告",
                "存在重名评价维度"
            )
            return
        des = self._creatingDialog.get_description()
        self._service.build_dimension(id, des)
        QMessageBox.information(
            self,
            "成功",
            f"{id}创建成功"
        )
        self.add_edit(id, des, True)

    @pyqtSlot()
    def _on_searchingButton_clicked(self) -> None:
        target_name = self._searchingLineEdit.text()
        for edit in self._dEdits:
            edit.setVisible(target_name in edit.get_dimension_id())




