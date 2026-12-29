from enum import IntEnum
from PyQt6.QtWidgets import (
    QMenu,
    QWidget, 
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QMessageBox,
    QDialog,
    QSpacerItem,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QIcon

from core.models.game_genre import GameGenre

from app.widget.component.flow_layout import FlowLayout
from app.widget.config import BLUE_ROUNDED_LINE_EDIT_STYLESHEET, set_plain_text_edit_max_rows, create_v_line, create_h_line, create_h_spacer,create_v_spacer
from app.resources.recource_path import get_res_path
from app.widget.component.dimension_select_dialog import DimensionSelectDialog
from app.widget.component.filter_popup import FilterPopup

class GameGenreEditMode(IntEnum):
    EDIT_MODE = 0,
    CREATE_MODE = 1,

class GameGenreEdit(QWidget):
    """用于编辑单个游戏类型的窗口"""
    savingButtonClicked = pyqtSignal(GameGenre)
    deletingButtonClicked = pyqtSignal(str)
    creatingButtonClicked = pyqtSignal()

    def __init__(self, /, parent = None, flags = Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._main_layout = QVBoxLayout(self)

        self._dLineEditS:list[QLineEdit] = []
        self._subDButtons:list[QPushButton] = []
        self._mainDButtons:list[QPushButton] = []
        self._D_selector:DimensionSelectDialog = None

        self._editable:bool = False
        self._edit_mode:GameGenreEditMode = None
        #上端编辑区域
        self._layout_up = QHBoxLayout()
        self._genre_name_edit = QLineEdit()
        self._layout_up.addWidget(self._genre_name_edit)
        self._genre_name_label = QLabel(self)
        self._layout_up.addWidget(self._genre_name_label)
        self._layout_up.addItem(create_h_spacer())
        self._layout_up.addItem(create_h_spacer())
        self._layout_up.addWidget(create_v_line())
        for i in range(3):
            button = QPushButton()
            button.setToolTip("点击选择评价维度")
            self._mainDButtons.append(button)
            self._layout_up.addWidget(button)
            button.clicked.connect(lambda checked = False, index = i: self._on_mainDButton_clicked(index))
        self._layout_up.addItem(create_h_spacer())
        self._main_layout.addLayout(self._layout_up)

        #编辑描述区域
        self._description_text_edit = QPlainTextEdit()
        set_plain_text_edit_max_rows(self._description_text_edit, 3)
        self._main_layout.addWidget(self._description_text_edit)

        #中心编辑可选维度区域
        self._subD_button_layout = FlowLayout()
        self._main_layout.addLayout(self._subD_button_layout)

        self._subD_creating_button = QPushButton()
        self._subD_creating_button.setToolTip("新增评价维度")
        self._subD_creating_button.setText("")
        self._subD_creating_button.setIconSize(QSize(20, 20))
        self._subD_creating_button.setIcon(QIcon(get_res_path("icons", "Create.svg")))
        self._subD_creating_button.clicked.connect(self._on_subDCreatingButton_clicked)
        self._subD_button_layout.addWidget(self._subD_creating_button)

        #底部按钮区域
        self._layout_down = QHBoxLayout()

        spacer_item = QSpacerItem(20, 20, hPolicy=QSizePolicy.Policy.Expanding, vPolicy = QSizePolicy.Policy.Minimum)
        self._layout_down.addItem(spacer_item)

        self._saving_button = QPushButton()
        self._saving_button.setText("")
        self._saving_button.setToolTip("保存修改")
        self._saving_button.setIconSize(QSize(20, 20))
        self._saving_button.setIcon(QIcon(get_res_path("icons", "Save.svg")))
        self._saving_button.clicked.connect(lambda:self.savingButtonClicked.emit(self.get_game_genre()))
        self._layout_down.addWidget(self._saving_button)

        self._deleting_button = QPushButton()
        self._deleting_button.setText("")
        self._deleting_button.setToolTip("删除游戏类型")
        self._deleting_button.setIconSize(QSize(20, 20))
        self._deleting_button.setIcon(QIcon(get_res_path("icons", "Delete.svg")))
        self._deleting_button.clicked.connect(self._on_deletingButton_clicked)
        self._layout_down.addWidget(self._deleting_button)

        self._creating_button = QPushButton()
        self._creating_button.setText("确认创建")
        self._creating_button.clicked.connect(lambda:self.creatingButtonClicked.emit())
        self._layout_down.addWidget(self._creating_button)

        self._main_layout.addLayout(self._layout_down)
        
        self._main_layout.addWidget(create_h_line())

    def set_genre_editable(self, editable: bool) -> None:
        "设置编辑器的可编辑性，只影响编辑模式"
        self._editable = editable
        self._saving_button.setEnabled(editable)
        self._deleting_button.setEnabled(editable)
        self._creating_button.setEnabled(editable)

    def set_game_genre(self, genre: GameGenre, editable = False, edit_mode:GameGenreEditMode = GameGenreEditMode.EDIT_MODE) -> None:
        """设置编辑器的数据，请保证genre不为None"""
        self._genre_name_label.setText(genre.name)
        for i, button in enumerate(self._mainDButtons):
            button.setText(genre.main_dimensions[i])
        self._description_text_edit.setPlainText(genre.description)
        for dimension in genre.sub_dimensions:
            self._add_subDButton(dimension)

        self.set_genre_editable(editable)
        self.set_edit_mode(edit_mode)

    def get_game_genre(self) -> GameGenre:
        """获取当前的类型数据"""
        ans:GameGenre = GameGenre()
        ans.name = self._genre_name_label.text() if self._edit_mode == GameGenreEditMode.EDIT_MODE else self._genre_name_edit.text()
        ans.main_dimensions = [button.text() for button in self._mainDButtons]
        ans.description = self._description_text_edit.toPlainText()
        for button in self._subDButtons:
            ans.sub_dimensions.append(button.text())
        return ans

    def set_dimension_selector(self, selector) -> None:
        """当程序中有大量的维度选择器时，用唯一的选择器来优化性能"""
        self._D_selector = selector

    def set_edit_mode(self, mode: GameGenreEditMode) -> None:
        """设置编辑器的模式（或者说用途）"""
        self._edit_mode = mode
        self._creating_button.setVisible(mode == GameGenreEditMode.CREATE_MODE)
        self._deleting_button.setVisible(mode == GameGenreEditMode.EDIT_MODE)
        self._saving_button.setVisible(mode == GameGenreEditMode.EDIT_MODE)
        self._genre_name_edit.setVisible(mode == GameGenreEditMode.CREATE_MODE)
        self._genre_name_label.setVisible(mode == GameGenreEditMode.EDIT_MODE)

    def _check_editable(self) -> bool:
        """检查是否可编辑，如果不可编辑，发出警告"""
        if not self._editable:
            QMessageBox.warning(
                self, 
                "警告", 
                f"无法编辑“{self._genre_name_label.text()}”"
            )
            return False
        return True

    pyqtSlot()
    def _on_deletingButton_clicked(self) -> None:
        id = self._genre_name_label.text()
        ans = QMessageBox.question(
            self, 
            "确定",
            f"确定要删除“{id}”吗"
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        self.deletingButtonClicked.emit(id)
        self.close()

    pyqtSlot(str)
    def _on_mainDButton_clicked(self, index: int) -> None:
        if not self._check_editable():
            return
        
        ans = self._D_selector.exec()
        if ans == QDialog.DialogCode.Accepted:
            button = self._mainDButtons[index]
            new_dimension:str = self._D_selector.selected_dimension
            if button.text() == new_dimension:
                return
            if any([button for button in self._mainDButtons + self._subDButtons if button.text() == new_dimension]):
                QMessageBox.warning(
                    self,
                    "警告",
                    f"不能选择重复评价维度“{new_dimension}”"
                )
                return
            button.setText(new_dimension)

    pyqtSlot()
    def _on_subDCreatingButton_clicked(self) -> None:
        ans = self._D_selector.exec()
        if ans == QDialog.DialogCode.Accepted:
            new_dimension:str = self._D_selector.selected_dimension
            if any([button for button in self._mainDButtons + self._subDButtons if button.text() == new_dimension]):
                QMessageBox.warning(
                    self,
                    "警告",
                    f"尝试添加重复评价维度“{new_dimension}”"
                )
                return
            self._add_subDButton(new_dimension)

    def _add_subDButton(self, dimension: str) -> None:
        """创建一个子维度按钮，并挂上右键删除"""
        button = QPushButton()
        button.setText(dimension)
        button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        button.customContextMenuRequested.connect(
            lambda pos, b=button: self._on_subDButton_contextMenu(b, pos)
        )
        self._subDButtons.append(button)
        self._subD_button_layout.addWidget(button)

    def _on_subDButton_contextMenu(self, button: QPushButton, pos) -> None:
        """右键子维度按钮：弹出菜单，点击 Action 直接删除（无 MessageBox 确认）"""
        if not self._check_editable():
            return
        menu = QMenu(self)
        action = QAction("删除", self)
        action.triggered.connect(lambda: self._delete_subDButton(button))
        menu.addAction(action)
        menu.exec(button.mapToGlobal(pos))

    def _delete_subDButton(self, button: QPushButton) -> None:
        if button not in self._subDButtons:
            return
        self._subDButtons.remove(button)
        self._subD_button_layout.removeWidget(button)
        button.deleteLater()

    def _make_styled_line_edit(self) -> QLineEdit:
        line_edit = QLineEdit(self)
        line_edit.setStyleSheet(BLUE_ROUNDED_LINE_EDIT_STYLESHEET)
        return line_edit