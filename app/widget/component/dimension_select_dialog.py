from PyQt6.QtWidgets import (
    QDialog,
    QListWidgetItem,
    QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSlot

from app.ui.component.dimension_select_dialog_ui import Ui_Dialog

class DimensionSelectDialog(QDialog):
    """用于选择已有的评价维度"""
    def __init__(self, /, parent = None, flags = Qt.WindowType.Dialog):
        super().__init__(parent, flags)

        self._ui = Ui_Dialog()
        self._ui.setupUi(self)

        self._ui.dimensionListWidget.itemClicked.connect(self._on_dimensionListWidget_itemClicked)

        self._ui.descriptionTextEdit.setEnabled(False)

        self._ui.ensuringPushButton.clicked.connect(lambda: self._on_ensuringPushButton_clicked())
        self._ui.searchingPushButton.clicked.connect(self._on_searchingButton_clicked)

        self.selected_dimension:str = ""

        #用于存储所有的维度信息，分别为维度id和维度介绍
        self._dimensions:dict[str, str] = {} 

    def init_dimensions(self, dimensions:dict[str, str]) -> None:
        self._dimensions = dimensions

        self._ui.dimensionListWidget.clear()
        self._ui.dimensionListWidget.addItems(dimensions.keys()) 

    def showEvent(self, a0):
        super().showEvent(a0)

        self._ui.dimensionListWidget.scrollToTop()
        self._ui.searchingLineEdit.setText("")
        self._ui.dimensionListWidget.addItems(self._dimensions.keys())
        self.selected_dimension = ""

    @pyqtSlot()
    def _on_searchingButton_clicked(self) -> None:
        self._ui.dimensionListWidget.clear()
        self._ui.dimensionListWidget.addItems([dimension for dimension in self._dimensions.keys() if self._ui.searchingLineEdit.text() in dimension])
    
    @pyqtSlot(QListWidgetItem)
    def _on_dimensionListWidget_itemClicked(self, item: QListWidgetItem) -> None:
        self.selected_dimension:str = str(item.data(Qt.ItemDataRole.DisplayRole))
        self._ui.descriptionTextEdit.setPlainText(self._dimensions[self.selected_dimension])

    @pyqtSlot()
    def _on_ensuringPushButton_clicked(self):
        if self.selected_dimension == "":
            QMessageBox.warning(
                self,
                "警告",
                "请选择一个评价维度"
            )
            return
        self.accept()
