from operator import attrgetter

from PyQt6.QtCore import Qt, pyqtSlot, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QMessageBox, QDialog, QVBoxLayout, QDialogButtonBox, QListWidgetItem

from app.ui.sub_widget.game_library_widget_ui import Ui_Form

from app.widget.component.game_info_label import GameInfoLabel
from .game_info_widget import GameInfoWidget
from app.widget.sub_widget.sub_widget import GRSubWidget
from core.services.library_service import LibraryService
from app.resources.recource_path import get_res_path
from app.widget.component.dimension_comment_editor import DimensionCommentEditor
from core.error.error import RecoverableError
from app.widget.component.dimension_ranking_widget import DimensionRankingWidget
from app.widget.component.filter_popup import FilterPopup
from app.widget.config import convert_text_to_key

GAME_SORT_OPTIONS = [
    ("名字", "name"),
    ("最后游玩日期", "date"),
    ("评价", "grade"),
    ("游玩时长", "time"),
    ("类型", "genre"),
]
SORT_KEYS = {
    "name":  lambda game: convert_text_to_key(game.name),
    "date":  attrgetter("last_game_time"),
    "grade": lambda game: (-game.grade if game.grade >= 0 else -4, game.score),
    "time":  attrgetter("game_time"),
    "genre": attrgetter("genre"),
}
GAME_FILTER_OPTIONS = {
    "游玩时长": "game time",
    "最后游玩年份": "last year",
    "最后游玩月份": "last month",
    "评价": "grade",
    "类型": "genre",
    "标签": "tag"
}
FILTER_INIT = {
    "last month": lambda service, games: [(str(m), m) for m in range(1, 13)],
    "last year": lambda service, games: [(str(y), y) for y in sorted(set([game.last_game_time.year for game in games]))],
    "grade": lambda service, games: [("A", 0), ("B", 1), ("C", 2), ("D", 3), ("未评分", -1)],
    "game time": lambda service, games: (min(games, key=attrgetter("game_time")).game_time - 1, max(games, key=attrgetter("game_time")).game_time + 1) if games else (0, 2077),
    "genre": lambda service, games: service.get_all_game_genre_ids(),
    "tag": lambda service, games: service.get_all_game_tag_ids(),
}
FILTER_METHODS = {
    "last month": lambda game, month: game.last_game_time.month == int(month),
    "last year": lambda game, year: game.last_game_time.year == int(year),
    "grade": lambda game, grade: game.grade == int(grade),
    "game time": lambda game, min, max: min < game.game_time < max,
    "genre": lambda game, genre: game.genre == str(genre),
    "tag": lambda game, tag: str(tag) in game.tags,
}


class GameLibraryWidget(GRSubWidget):
    """用于管理游戏库中的游戏"""

    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self._ui = Ui_Form()
        self._ui.setupUi(self)

        self.gi_labels: list[GameInfoLabel] = []  # 用于显示游戏信息的窗口
        self._ui.gameLabelScrollArea.setMinimumWidth(400)

        self.editor = GameInfoWidget(self)
        self.editor.gameEdited.connect(self._on_editor_gameEdited)
        self._ui.editorVerticalLayout.addWidget(self.editor)

        self._ui.contentWidget.hide()

        self._cur_sort_key: str = ""
        self._reverse_sort: bool = True

        # 排序与筛选缓存
        # _all_games 始终保持加载顺序（永不重排），_game_index 指向 _all_games 的索引
        self._all_games: list = []
        self._game_index: list[int] = []
        self._key_value_cache: dict[str, list] = {}           # sort_key -> 每个 game 的 key 值
        self._order_cache: dict[tuple[str, bool], list[int]] = {}  # (sort_key, reverse) -> 完整排序索引

        # 排序选择
        for display_text, sort_key in GAME_SORT_OPTIONS:
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole + 1, sort_key)
            self._ui.sortListWidget.addItem(item)
        self._ui.sortListWidget.itemClicked.connect(self._on_sortingListWidgetItem_changed)

        # 名字搜索按钮
        self._name_searching_target:str = ""

        self._ui.searchingPushButton.setIcon(QIcon(get_res_path("icons", "Search.svg")))
        self._ui.searchingPushButton.clicked.connect(self._on_searchingButton_clicked)

        # 排序和筛选按钮
        self._ui.upSortingButton.setIcon(QIcon(get_res_path("icons", "SortUp.svg")))
        self._ui.upSortingButton.setToolTip("从小到大")
        self._ui.upSortingButton.clicked.connect(lambda: self._on_reverseButton_clicked(True))
        self._ui.downSortingButton.setIcon(QIcon(get_res_path("icons", "SortDown.svg")))
        self._ui.downSortingButton.setToolTip("从大到小")
        self._ui.downSortingButton.clicked.connect(lambda: self._on_reverseButton_clicked(False))
        self._ui.filteringButton.setIcon(QIcon(get_res_path("icons", "Filter.svg")))
        self._ui.filteringButton.setToolTip("筛选")
        self._filterPopup = FilterPopup(self._ui.filteringButton, self)
        self._filterPopup.ensured.connect(self._on_filterPopup_ensured)
        self._ui.filteringButton.clicked.connect(self._on_filteringButton_clicked)

        # 删除按钮和返回按钮
        self._ui.deletePushButton.setIcon(QIcon(get_res_path("icons", "Delete.svg")))
        self._ui.deletePushButton.setText("")
        self._ui.deletePushButton.clicked.connect(self._on_deletePushButtom_clicked)
        self._ui.rightArrowPushButtom.setIcon(QIcon(get_res_path("icons", "RightArrow.svg")))
        self._ui.rightArrowPushButtom.setText("")
        self._ui.rightArrowPushButtom.clicked.connect(self._on_rightArrowButtom_clicked)

        self._ui.dimensiionScrollArea.setMinimumWidth(300)
        self._ui.dimensiionScrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._dmsc_editors: list[DimensionCommentEditor] = []

        # 创建用于维度内排序的弹窗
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

        self.service: LibraryService = None

    def init_sub_widget(self, service: LibraryService) -> None:
        self.service = service

        self._ui.sortListWidget.clearSelection()
        self._cur_sort_key = "name"
        self._set_sort_reverse(True)

        self._all_games = service.get_all_games()
        self._key_value_cache.clear()
        self._order_cache.clear()
        # 初始无筛选：直接取当前排序状态对应的完整顺序
        self._game_index = list(self._get_order(self._cur_sort_key, self._reverse_sort))
        self._refresh_game_list()

        self._filterPopup.clear_filters()
        for display_name, key_name in GAME_FILTER_OPTIONS.items():
            value = FILTER_INIT[key_name](service, self._all_games)
            if isinstance(value, list):
                self._filterPopup.add_multi_filter(display_name, value)
            elif isinstance(value, tuple):
                min, max = value
                self._filterPopup.add_range_filter(display_name, min, max)

        self.editor.init_sub_widget(service)
        self._ui.contentWidget.hide()
        self._ui.gameLabelScrollArea.show()
        self._set_game_list_visible(True)

    def _set_sort_reverse(self, reverse: bool) -> None:
        self._reverse_sort = reverse
        self._ui.downSortingButton.setVisible(reverse)
        self._ui.upSortingButton.setVisible(not reverse)

    def _refresh_game_list(self) -> None:
        """刷新游戏列表"""
        for label in self.gi_labels:
            label.close()
            label.deleteLater()
        self.gi_labels.clear()
        games = [self._all_games[i] for i in self._game_index]
        #以名字筛选游戏
        games = [game for game in games if self._name_searching_target in game.name]
        for game in games:
            label = GameInfoLabel(self)
            label.set_game_info(game)
            label.clicked.connect(self._on_label_clicked)
            self._ui.gameLabelVerticalLayout.addWidget(label)
            self.gi_labels.append(label)

    def _refresh_dimension_list(self) -> None:
        """刷新维度列表，请确保编辑器的game_info已更新"""
        for editor in self._dmsc_editors:
            editor.close()
            editor.deleteLater()
        self._dmsc_editors.clear()

        game = self.editor.game_info.copy()
        game.tags.append("game")
        dimensions: list[str] = self.service.get_game_dimensions(game) or []
        main_dimensions: list[str] = self.service.get_game_main_dimensions(game) or []
        dSelected_num = len(game.selected_dimensions)

        for dimension_id in dimensions:
            editor = DimensionCommentEditor()

            dimension = self.service.get_dimension(dimension_id)
            tier = -1
            cluster = -1
            comment = ""
            if dimension is not None:
                review = dimension.get_game_evaluation(game.id)
                if review is not None:
                    tier, cluster, _ = review
                comment = dimension.comments.get(game.id, "")
            editor.set_comment(
                dimension_id,
                tier,
                cluster,
                comment,
                dimension_id in game.selected_dimensions,
                dimension_id in main_dimensions
            )
            editor.saveButtomClicked.connect(
                lambda dim_id, tier_index, cluster_index, text, gid=game.id: (
                    self._on_dimension_comment_saved(gid, dim_id, text)
                )
            )
            editor.editingButtomClicked.connect(self._on_dimensionEditingButtom_clicked)
            if dSelected_num == 5 and dimension_id not in game.selected_dimensions:
                editor.set_selectable(False)
            editor.dimensionSelected.connect(self._on_dCommentEditor_dimensionSelected)

            self._dmsc_editors.append(editor)
            self._ui.dimensionVerticalLayout.addWidget(editor)

    def _set_game_list_visible(self, visible: bool) -> None:
        self._ui.gameLabelScrollArea.setVisible(visible)
        self._ui.sortListWidget.setVisible(visible)
        self._ui.upSortingButton.setVisible(visible and not self._reverse_sort)
        self._ui.downSortingButton.setVisible(visible and self._reverse_sort)
        self._ui.filteringButton.setVisible(visible)
        self._ui.searchingLineEdit.setVisible(visible)
        self._ui.searchingPushButton.setVisible(visible)
        self._ui.searchingLabel.setVisible(visible)
        self._ui.line.setVisible(visible)

    @pyqtSlot(str)
    def _on_label_clicked(self, game_id: str) -> None:
        self.editor.set_game_info(self.service.get_game(game_id))
        self._set_game_list_visible(False)
        self._ui.contentWidget.show()
        self._refresh_dimension_list()

    @pyqtSlot(str, str, str)
    def _on_dimension_comment_saved(self, game_id: str, dimension_id: str, comment: str) -> None:
        try:
            self.service.set_dimension_comment(dimension_id, game_id, comment)
        except RecoverableError as exc:
            QMessageBox.warning(self, "错误", str(exc))
            return
        #QTimer.singleShot(0, self._refresh_dimension_list)

    @pyqtSlot()
    def _on_editor_gameEdited(self) -> None:
        game_id: str = self.editor.game_info.id
        game = self.service.get_game(game_id)
        for label in self.gi_labels:
            if label.get_game_id() == game_id:
                label.set_game_info(game)
                break
        for i, agame in enumerate(self._all_games):
            if agame.id == game_id:
                self._all_games[i] = game
                break
        # 游戏数据变了，清空排序缓存（下次排序/筛选时重算）
        self._invalidate_sort_cache()
        self._refresh_dimension_list()

    @pyqtSlot()
    def _on_rightArrowButtom_clicked(self) -> None:
        self._ui.contentWidget.hide()
        self._set_game_list_visible(True)

    @pyqtSlot()
    def _on_deletePushButtom_clicked(self) -> None:
        result = QMessageBox.question(
            self,
            "question",
            f"确认要删除{self.editor.game_info.name}吗？"
        )
        if result != QMessageBox.StandardButton.Yes:
            return
        self.service.remove_game(self.editor.game_info.id)
        self.init_sub_widget(self.service)

    @pyqtSlot(str)
    def _on_dimensionEditingButtom_clicked(self, dimension_id: str):
        self._dRanking_widget.init_ranking(self.service.get_dimension(dimension_id), self.service.get_all_games())
        self._dimension_ranking_dialog.setWindowTitle(dimension_id)
        result = self._dimension_ranking_dialog.exec()
        if result == QDialog.DialogCode.Accepted:
            dimension = self.service.get_dimension(dimension_id)
            changes = self._dRanking_widget.write_dimension(dimension)
            self.service.apply_dimension_changes(changes)
            scroll_value = self._ui.dimensiionScrollArea.verticalScrollBar().value()
            self._refresh_dimension_list()
            self._ui.dimensiionScrollArea.verticalScrollBar().setValue(scroll_value)
            self._refresh_game_list()

    @pyqtSlot(str, Qt.CheckState)
    def _on_dCommentEditor_dimensionSelected(self, dimension_id: str, new_state: Qt.CheckState) -> None:
        if new_state == Qt.CheckState.Checked:
            self.editor.game_info.selected_dimensions.append(dimension_id)
        elif new_state == Qt.CheckState.Unchecked:
            self.editor.game_info.selected_dimensions.remove(dimension_id)
        if len(self.editor.game_info.selected_dimensions) == 5:
            for comment_editor in self._dmsc_editors:
                if comment_editor.dimension_id not in self.editor.game_info.selected_dimensions:
                    comment_editor.set_selectable(False)
        elif len(self.editor.game_info.selected_dimensions) == 4:
            for comment_editor in self._dmsc_editors:
                comment_editor.set_selectable(True)

    @pyqtSlot()
    def _on_filteringButton_clicked(self) -> None:
        self._filterPopup.setFixedWidth(self._ui.gameLabelScrollArea.width())
        self._filterPopup.show()

    def _get_key_values(self, sort_key: str) -> list:
        """获取（并缓存）每个游戏的排序键值，按 _all_games 加载顺序"""
        if sort_key not in self._key_value_cache:
            key_func = SORT_KEYS[sort_key]
            self._key_value_cache[sort_key] = [key_func(game) for game in self._all_games]
        return self._key_value_cache[sort_key]

    def _get_order(self, sort_key: str, reverse: bool) -> list[int]:
        """获取（并缓存）完整排序顺序（_all_games 的索引列表）"""
        state = (sort_key, reverse)
        if state not in self._order_cache:
            key_values = self._get_key_values(sort_key)
            order = list(range(len(self._all_games)))
            order.sort(key=lambda idx: key_values[idx], reverse=reverse)
            self._order_cache[state] = order
        return self._order_cache[state]

    def _invalidate_sort_cache(self) -> None:
        """游戏数据变动后清空排序缓存"""
        self._key_value_cache.clear()
        self._order_cache.clear()

    def _resort_games(self) -> None:
        """按当前排序状态重排筛选结果（查缓存，保留筛选子集）"""
        order = self._get_order(self._cur_sort_key, self._reverse_sort)
        selected = set(self._game_index)
        self._game_index = [idx for idx in order if idx in selected]

    def _filter_games(self) -> None:
        """从全部有序数据中筛选（结果天然保持当前排序顺序）"""
        self._game_index = list(self._get_order(self._cur_sort_key, self._reverse_sort))
        for name, value in self._filterPopup.get_filters().items():
            if isinstance(value, tuple):
                min, max = value
                self._game_index = [
                    idx for idx in self._game_index
                    if FILTER_METHODS[GAME_FILTER_OPTIONS[name]](self._all_games[idx], min, max)
                ]
            elif isinstance(value, list):
                self._game_index = [
                    idx for idx in self._game_index
                    if any(FILTER_METHODS[GAME_FILTER_OPTIONS[name]](self._all_games[idx], v) for v in value)
                ]

    @pyqtSlot()
    def _on_filterPopup_ensured(self):
        self._filter_games()
        self._refresh_game_list()

    @pyqtSlot(QListWidgetItem)
    def _on_sortingListWidgetItem_changed(self, item: QListWidgetItem) -> None:
        self._cur_sort_key = str(item.data(Qt.ItemDataRole.UserRole + 1))
        self._resort_games()
        self._refresh_game_list()

    def _on_reverseButton_clicked(self, reverse: bool) -> None:
        self._set_sort_reverse(reverse)
        self._resort_games()
        self._refresh_game_list()

    @pyqtSlot()
    def _on_searchingButton_clicked(self) -> None:
        self._name_searching_target = self._ui.searchingLineEdit.text()
        self._refresh_game_list()