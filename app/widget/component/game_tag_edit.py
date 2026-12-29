from enum import IntEnum
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QMessageBox, QDialog, QMenu,
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QIcon, QAction

from core.models.game_genre import GameTag

from app.widget.component.flow_layout import FlowLayout
from app.widget.config import (
    set_plain_text_edit_max_rows,
    create_h_line, create_h_spacer, create_v_line,
)
from app.resources.recource_path import get_res_path
from app.widget.component.dimension_select_dialog import DimensionSelectDialog


class GameTagEditMode(IntEnum):
    EDIT_MODE = 0,
    CREATE_MODE = 1,


class GameTagEdit(QWidget):
    """用于编辑单个游戏标签的窗口"""
    savingButtonClicked = pyqtSignal(GameTag)
    deletingButtonClicked = pyqtSignal(str)
    creatingButtonClicked = pyqtSignal()

    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._main_layout = QVBoxLayout(self)

        self._dimension_buttons: list[QPushButton] = []
        self._D_selector: DimensionSelectDialog = None

        self._editable: bool = False
        self._edit_mode: GameTagEditMode = None

        # ---- 顶部：名称 ----
        self._layout_up = QHBoxLayout()
        self._tag_name_edit = QLineEdit()
        self._layout_up.addWidget(self._tag_name_edit)
        self._tag_name_label = QLabel(self)
        self._layout_up.addWidget(self._tag_name_label)
        self._layout_up.addItem(create_h_spacer())
        self._main_layout.addLayout(self._layout_up)

        # ---- 描述 ----
        self._description_text_edit = QPlainTextEdit()
        set_plain_text_edit_max_rows(self._description_text_edit, 3)
        self._main_layout.addWidget(self._description_text_edit)

        # ---- 维度区域（所有维度均为同一层级）----
        self._dimension_button_layout = FlowLayout()
        self._main_layout.addLayout(self._dimension_button_layout)

        self._dimension_creating_button = QPushButton()
        self._dimension_creating_button.setToolTip("新增评价维度")
        self._dimension_creating_button.setText("")
        self._dimension_creating_button.setIconSize(QSize(20, 20))
        self._dimension_creating_button.setIcon(QIcon(get_res_path("icons", "Create.svg")))
        self._dimension_creating_button.clicked.connect(self._on_dimensionCreatingButton_clicked)
        self._dimension_button_layout.addWidget(self._dimension_creating_button)

        # ---- 底部按钮 ----
        self._layout_down = QHBoxLayout()
        from PyQt6.QtWidgets import QSpacerItem, QSizePolicy
        spacer_item = QSpacerItem(
            20, 20,
            hPolicy=QSizePolicy.Policy.Expanding,
            vPolicy=QSizePolicy.Policy.Minimum,
        )
        self._layout_down.addItem(spacer_item)

        self._saving_button = QPushButton()
        self._saving_button.setText("")
        self._saving_button.setToolTip("保存修改")
        self._saving_button.setIconSize(QSize(20, 20))
        self._saving_button.setIcon(QIcon(get_res_path("icons", "Save.svg")))
        self._saving_button.clicked.connect(
            lambda: self.savingButtonClicked.emit(self.get_game_tag())
        )
        self._layout_down.addWidget(self._saving_button)

        self._deleting_button = QPushButton()
        self._deleting_button.setText("")
        self._deleting_button.setToolTip("删除游戏标签")
        self._deleting_button.setIconSize(QSize(20, 20))
        self._deleting_button.setIcon(QIcon(get_res_path("icons", "Delete.svg")))
        self._deleting_button.clicked.connect(self._on_deletingButton_clicked)
        self._layout_down.addWidget(self._deleting_button)

        self._creating_button = QPushButton()
        self._creating_button.setText("确认创建")
        self._creating_button.clicked.connect(
            lambda: self.creatingButtonClicked.emit()
        )
        self._layout_down.addWidget(self._creating_button)

        self._main_layout.addLayout(self._layout_down)
        self._main_layout.addWidget(create_h_line())

    # ---------------- 对外接口 ----------------

    def set_tag_editable(self, editable: bool) -> None:
        """禁用模式下所有按钮置灰且点击无效"""
        self._editable = editable
        self._saving_button.setEnabled(editable)
        self._deleting_button.setEnabled(editable)
        self._creating_button.setEnabled(editable)
        self._dimension_creating_button.setEnabled(editable)
        for button in self._dimension_buttons:
            button.setEnabled(editable)

    def set_game_tag(
        self,
        tag: GameTag,
        editable: bool = False,
        edit_mode: GameTagEditMode = GameTagEditMode.EDIT_MODE,
    ) -> None:
        self._tag_name_label.setText(tag.name)
        self._tag_name_edit.setText(tag.name)
        self._description_text_edit.setPlainText(tag.description)
        for dimension in tag.dimensions:
            self._add_dimension_button(dimension)
        self.set_tag_editable(editable)
        self.set_edit_mode(edit_mode)

    def get_game_tag(self) -> GameTag:
        ans = GameTag()
        ans.name = (
            self._tag_name_label.text()
            if self._edit_mode == GameTagEditMode.EDIT_MODE
            else self._tag_name_edit.text()
        )
        ans.description = self._description_text_edit.toPlainText()
        ans.dimensions = [button.text() for button in self._dimension_buttons]
        return ans

    def set_dimension_selector(self, selector: DimensionSelectDialog) -> None:
        self._D_selector = selector

    def set_edit_mode(self, mode: GameTagEditMode) -> None:
        self._edit_mode = mode
        self._creating_button.setVisible(mode == GameTagEditMode.CREATE_MODE)
        self._deleting_button.setVisible(mode == GameTagEditMode.EDIT_MODE)
        self._saving_button.setVisible(mode == GameTagEditMode.EDIT_MODE)
        self._tag_name_edit.setVisible(mode == GameTagEditMode.CREATE_MODE)
        self._tag_name_label.setVisible(mode == GameTagEditMode.EDIT_MODE)

    # ---------------- 维度按钮 ----------------

    def _add_dimension_button(self, dimension: str) -> None:
        button = QPushButton()
        button.setText(dimension)
        button.setEnabled(self._editable)  # 之后 set_tag_editable 会再统一同步一次
        button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        button.customContextMenuRequested.connect(
            lambda pos, b=button: self._on_dimensionButton_contextMenu(b, pos)
        )
        button.clicked.connect(
            lambda checked=False, b=button: self._on_dimensionButton_clicked(b)
        )
        self._dimension_buttons.append(button)
        self._dimension_button_layout.addWidget(button)

    @pyqtSlot()
    def _on_dimensionButton_clicked(self, button: QPushButton) -> None:
        if not self._editable:
            return
        ans = self._D_selector.exec()
        if ans == QDialog.DialogCode.Accepted:
            new_dimension = self._D_selector.selected_dimension
            if button.text() == new_dimension:
                return
            if any(b.text() == new_dimension for b in self._dimension_buttons):
                QMessageBox.warning(
                    self, "警告", f"不能选择重复评价维度“{new_dimension}”"
                )
                return
            button.setText(new_dimension)

    def _on_dimensionButton_contextMenu(self, button: QPushButton, pos) -> None:
        if not self._editable:
            return
        menu = QMenu(self)
        action = QAction("删除该维度", self)
        action.triggered.connect(lambda: self._delete_dimension_button(button))
        menu.addAction(action)
        menu.exec(button.mapToGlobal(pos))

    def _delete_dimension_button(self, button: QPushButton) -> None:
        self._dimension_buttons.remove(button)
        self._dimension_button_layout.removeWidget(button)
        button.deleteLater()

    @pyqtSlot()
    def _on_dimensionCreatingButton_clicked(self) -> None:
        if not self._editable:
            return
        ans = self._D_selector.exec()
        if ans == QDialog.DialogCode.Accepted:
            new_dimension = self._D_selector.selected_dimension
            if any(b.text() == new_dimension for b in self._dimension_buttons):
                QMessageBox.warning(
                    self, "警告", f"尝试添加重复评价维度“{new_dimension}”"
                )
                return
            self._add_dimension_button(new_dimension)

    # ---------------- 删除整个标签 ----------------

    @pyqtSlot()
    def _on_deletingButton_clicked(self) -> None:
        tag_id = self._tag_name_label.text()
        ans = QMessageBox.question(self, "确定", f"确定要删除“{tag_id}”吗")
        if ans != QMessageBox.StandardButton.Yes:
            return
        self.deletingButtonClicked.emit(tag_id)
        self.close()