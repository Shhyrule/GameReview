import base64
import copy
import json
import mimetypes
import re
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import core.config as app_config
import core.models.config as model_config
from core.models.game_info import GameInfo
from app.widget.component.icon_manager import GAME_ICON_PREFIX, find_icon, load_pixmap
from app.widget.component.flow_layout import FlowLayout
from app.widget.component.image_utils import crop_to_ratio

from .sub_widget import GRSubWidget

DEFAULT_TEMPLATE_PATH = (
    Path(app_config.ROOT_PATH) / "data" / "init_data" / "year_sum" / "default.html"
)
YEAR_SUM_DATA_PATH = Path(app_config.USER_DATA_PATH) / "data" / "year_sum"
AWARDS_PATH = YEAR_SUM_DATA_PATH / "awards.json"
UNRATED_LABEL = "未评价"


def grade_letter(grade: int) -> str:
    if 0 <= grade < len(model_config.TIER_BOUNDS):
        return model_config.TIER_BOUNDS[grade].name
    return UNRATED_LABEL


def score_grade_letter(score: float | None) -> str | None:
    if score is None:
        return None
    index = model_config.score_to_grade(score)
    if index is None:
        return None
    return model_config.TIER_BOUNDS[index].name


@lru_cache(maxsize=256)
def _read_cover_data_uri(path_str: str, mtime_ns: int, size: int) -> str:
    data = Path(path_str).read_bytes()
    mime = mimetypes.guess_type(path_str)[0] or "image/png"
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _cover_data_uri(game_id: str) -> str:
    path = find_icon(game_id, GAME_ICON_PREFIX)
    if path is None:
        return ""
    try:
        stat = path.stat()
        return _read_cover_data_uri(str(path), stat.st_mtime_ns, stat.st_size)
    except OSError:
        return ""


def _cover_pixmap(game_id: str) -> QPixmap:
    return load_pixmap(find_icon(game_id, GAME_ICON_PREFIX))


def build_year_games(games: list[GameInfo], year: int) -> list[dict]:
    result: list[dict] = []
    for game in games:
        if game.last_game_time is None or game.last_game_time.year != year:
            continue
        result.append(
            {
                "id": game.id,
                "name": game.name or game.id,
                "genre": game.genre or "未分类",
                "game_time": float(game.game_time),
                "last_game_time": game.last_game_time.isoformat(),
                "grade": grade_letter(game.grade),
                "score": float(game.score),
                "cover": _cover_data_uri(game.id),
            }
        )
    return result


def build_statistics(games: list[dict]) -> dict:
    game_count = len(games)
    total_time = sum(float(game["game_time"]) for game in games)
    rated = [game for game in games if game["grade"] != UNRATED_LABEL]
    rated_time = sum(float(game["game_time"]) for game in rated)

    average_score = (
        sum(float(game["score"]) for game in rated) / len(rated) if rated else None
    )
    weighted_score = (
        sum(float(game["score"]) * float(game["game_time"]) for game in rated)
        / rated_time
        if rated and rated_time > 0
        else None
    )

    genre_map: dict[str, dict] = {}
    for game in games:
        genre = game["genre"]
        item = genre_map.setdefault(
            genre, {"genre": genre, "count": 0, "game_time": 0.0}
        )
        item["count"] += 1
        item["game_time"] += float(game["game_time"])
    genre_share = []
    for item in genre_map.values():
        genre_share.append(
            {
                "genre": item["genre"],
                "count": item["count"],
                "count_ratio": item["count"] / game_count if game_count else 0.0,
                "game_time": item["game_time"],
                "time_ratio": item["game_time"] / total_time if total_time > 0 else 0.0,
            }
        )
    genre_share.sort(key=lambda item: (-item["count"], -item["game_time"], item["genre"]))

    grade_order = [bound.name for bound in model_config.TIER_BOUNDS] + [UNRATED_LABEL]
    grade_counts = {grade: 0 for grade in grade_order}
    for game in games:
        grade = game["grade"]
        grade_counts[grade] = grade_counts.get(grade, 0) + 1
    grade_share = [
        {
            "grade": grade,
            "count": grade_counts.get(grade, 0),
            "ratio": grade_counts.get(grade, 0) / game_count if game_count else 0.0,
        }
        for grade in grade_order
    ]

    game_time_share = [
        {
            "id": game["id"],
            "name": game["name"],
            "game_time": float(game["game_time"]),
            "ratio": float(game["game_time"]) / total_time if total_time > 0 else 0.0,
        }
        for game in sorted(games, key=lambda item: float(item["game_time"]), reverse=True)
    ]

    return {
        "game_count": game_count,
        "rated_game_count": len(rated),
        "unrated_game_count": game_count - len(rated),
        "total_game_time": total_time,
        "average_game_time": total_time / game_count if game_count else 0.0,
        "average_score": average_score,
        "average_score_grade": score_grade_letter(average_score),
        "weighted_average_score": weighted_score,
        "weighted_average_score_grade": score_grade_letter(weighted_score),
        "genre_share": genre_share,
        "grade_share": grade_share,
        "game_time_share": game_time_share,
    }


def normalize_award(config: dict, year_games: list[dict]) -> dict:
    valid_ids = [game["id"] for game in year_games]
    valid_set = set(valid_ids)
    nominee_count = config.get("nominee_count", 1)
    try:
        nominee_count = int(nominee_count)
    except (TypeError, ValueError):
        nominee_count = 1
    nominee_count = max(1, min(nominee_count, max(1, len(valid_ids))))

    nominees: list[str] = []
    raw_nominees = config.get("nominees", [])
    if isinstance(raw_nominees, list):
        for game_id in raw_nominees:
            if game_id in valid_set and game_id not in nominees:
                nominees.append(game_id)
    nominees = nominees[:nominee_count]

    select_best = bool(config.get("select_best", False))
    best = config.get("best")
    if not select_best:
        best = None
    elif nominees:
        if best not in nominees:
            best = nominees[0]
    else:
        best = None

    name = str(config.get("name", "")).strip() or "未命名奖项"
    return {
        "name": name,
        "nominee_count": nominee_count,
        "select_best": select_best,
        "nominees": nominees,
        "best": best,
    }


def build_year_summary_data(
    games: list[GameInfo], year: int, awards: list[dict]
) -> dict:
    year_games = build_year_games(games, year)
    normalized_awards = [
        normalize_award(award, year_games)
        for award in awards
        if isinstance(award, dict)
    ]
    return {
        "year": year,
        "games": year_games,
        "statistics": build_statistics(year_games),
        "awards": normalized_awards,
    }


def load_awards(path: Path | None = None) -> dict[str, list[dict]]:
    target = AWARDS_PATH if path is None else Path(path)
    if not target.is_file():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(year): value
        for year, value in data.items()
        if isinstance(value, list)
    }


def save_awards(data: dict[str, list[dict]], path: Path | None = None) -> None:
    target = AWARDS_PATH if path is None else Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def inject_annual_data(html: str, data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    payload = (
        payload.replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    if "__DATA_JSON__" in html:
        return html.replace("__DATA_JSON__", payload)

    pattern = re.compile(
        r'(<script\b[^>]*\bid\s*=\s*["\']annual-data["\'][^>]*>)(.*?)(</script>)',
        re.IGNORECASE | re.DOTALL,
    )
    if pattern.search(html):
        return pattern.sub(
            lambda match: f"{match.group(1)}\n{payload}\n{match.group(3)}",
            html,
            count=1,
        )
    raise ValueError("HTML 模板缺少 annual-data 脚本或 __DATA_JSON__ 占位符")


def _schema_example(year: object) -> dict:
    return {
        "year": year,
        "games": [
            {
                "id": "game_id",
                "name": "游戏名",
                "genre": "游戏类型",
                "game_time": 0.0,
                "last_game_time": "YYYY-MM-DD",
                "grade": "A",
                "score": 0.0,
                "cover": "data:image/png;base64,...",
            }
        ],
        "statistics": {
            "game_count": 0,
            "rated_game_count": 0,
            "unrated_game_count": 0,
            "total_game_time": 0.0,
            "average_game_time": 0.0,
            "average_score": 0.0,
            "average_score_grade": "B",
            "weighted_average_score": 0.0,
            "weighted_average_score_grade": "B",
            "genre_share": [
                {
                    "genre": "游戏类型",
                    "count": 0,
                    "count_ratio": 0.0,
                    "game_time": 0.0,
                    "time_ratio": 0.0,
                }
            ],
            "grade_share": [
                {"grade": "A", "count": 0, "ratio": 0.0},
            ],
            "game_time_share": [
                {
                    "id": "game_id",
                    "name": "游戏名",
                    "game_time": 0.0,
                    "ratio": 0.0,
                }
            ],
        },
        "awards": [
            {
                "name": "奖项名",
                "nominee_count": 1,
                "select_best": True,
                "nominees": ["game_id"],
                "best": "game_id",
            }
        ],
    }


def build_ai_prompts(data: dict | None) -> tuple[str, str]:
    schema = _schema_example(data.get("year", "YYYY") if data else "YYYY")
    schema_json = json.dumps(schema, ensure_ascii=False, indent=2)
    requirements = f"""你是一名资深前端设计师。请生成一个完整的单文件 HTML 年度游戏总结页面。

硬性要求：
1. 输出完整 HTML 文档（内联 CSS 与 JS），不要依赖外部网络资源或图片链接。
2. HTML 中必须包含下面这个节点，保持 id 和 type 不变：
<script id="annual-data" type="application/json">__DATA_JSON__</script>
3. 页面 JS 必须通过 document.getElementById("annual-data").textContent 解析 JSON 并渲染，不要写死数据。
4. 展示年份、游戏列表（id/name/genre/时长/最后游玩时间/评价字母/评分）、统计信息（游戏数、总时长、平均评分与评价、时长加权平均评分与评价、类型占比、评价占比、游玩时长占比等）和年度奖项（奖项名称、提名、最佳）。
5. 评价使用字母 A/B/C/D，未评价显示“未评价”。
6. 请保证页面美观、响应式，并能处理空列表或缺失字段。

JSON 结构说明：
{schema_json}
"""
    prompt_data = copy.deepcopy(data) if data is not None else None
    if prompt_data is not None:
        for game in prompt_data.get("games", []):
            if game.get("cover"):
                game["cover"] = "data:image/...;base64,<省略>"
    with_data = (
        requirements
        + "\n当前年度数据如下（仅供你理解结构，不要写死到页面；cover 为 base64 data URI，提示词中省略图片内容）：\n"
        + json.dumps(prompt_data, ensure_ascii=False, indent=2)
    )
    return with_data, requirements


class _NomineeFlowContainer(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)  # type: ignore[arg-type]
        self.flow = FlowLayout(
            self,
            margin=4,
            spacing=8,
            grow_parent_window=False,
        )
        policy = QSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self.flow.heightForWidth(width)


class _AwardCard(QFrame):
    def __init__(
        self,
        games: list[GameInfo],
        config: dict,
        parent: QWidget | None = None,
        on_changed: Callable[[], None] | None = None,
        on_delete: Callable[["_AwardCard"], None] | None = None,
    ):
        super().__init__(parent)  # type: ignore[arg-type]
        self._games = games
        self._game_by_id = {game.id: game for game in games}
        self._on_changed = on_changed
        self._on_delete = on_delete
        self._loading = True
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(QLabel("奖项名"))
        self.name_edit = QLineEdit(config.get("name", "新奖项"))
        self.name_edit.setPlaceholderText("奖项名称")
        header.addWidget(self.name_edit, 1)

        header.addWidget(QLabel("提名数"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, max(1, len(games)))
        self.count_spin.setValue(int(config.get("nominee_count", 1)))
        header.addWidget(self.count_spin)

        self.best_check = QCheckBox("选出最佳")
        self.best_check.setChecked(bool(config.get("select_best", False)))
        header.addWidget(self.best_check)

        self.delete_button = QPushButton("删除")
        header.addWidget(self.delete_button)
        layout.addLayout(header)

        self.selection_label = QLabel()
        layout.addWidget(self.selection_label)

        self.nominee_scroll = QScrollArea()
        self.nominee_scroll.setWidgetResizable(True)
        self.nominee_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.nominee_scroll.setMinimumHeight(130)
        self.nominee_scroll.setMaximumHeight(230)
        self.nominee_container = _NomineeFlowContainer()
        self.nominee_flow = self.nominee_container.flow

        nominees = set(config.get("nominees", []))
        self._nominee_checks: list[tuple[str, QCheckBox]] = []
        self._checkbox_by_id: dict[str, QCheckBox] = {}
        self._cover_labels: dict[str, QLabel] = {}
        for game in games:
            cell = QWidget()
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(0, 0, 0, 0)
            cell_layout.setSpacing(4)

            cover_label = QLabel()
            cover_label.setFixedSize(200, 100)
            cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pixmap = _cover_pixmap(game.id)
            if pixmap.isNull():
                name = game.name or game.id
                cover_label.setText(name[:1] if name else "?")
                cover_label.setStyleSheet(
                    "background:#1e293b; color:#94a3b8; font-weight:bold; border-radius:6px;"
                )
            else:
                screen = self.screen()
                dpr = (
                    screen.devicePixelRatio()
                    if screen is not None
                    else self.devicePixelRatioF()
                )
                if dpr <= 0:
                    dpr = 1.0
                cropped = crop_to_ratio(pixmap, 2.0)
                scaled = cropped.scaled(
                    max(1, round(200 * dpr)),
                    max(1, round(100 * dpr)),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                scaled.setDevicePixelRatio(dpr)
                cover_label.setPixmap(scaled)
            self._cover_labels[game.id] = cover_label

            check = QCheckBox(game.name or game.id)
            check.setChecked(game.id in nominees)
            check.toggled.connect(
                lambda checked, game_id=game.id: self._on_nominee_toggled(
                    game_id, checked
                )
            )
            self._nominee_checks.append((game.id, check))
            self._checkbox_by_id[game.id] = check
            cell_layout.addWidget(cover_label, 0, Qt.AlignmentFlag.AlignHCenter)
            cell_layout.addWidget(check)
            self.nominee_flow.addWidget(cell)

        if not games:
            empty_label = QLabel("该年份暂无游戏")
            empty_label.setStyleSheet("color: gray;")
            self.nominee_flow.addWidget(empty_label)
        self.nominee_scroll.setWidget(self.nominee_container)
        layout.addWidget(self.nominee_scroll)

        best_row = QHBoxLayout()
        best_row.addWidget(QLabel("最佳"))
        self.best_combo = QComboBox()
        self.best_combo.setMinimumWidth(180)
        best_row.addWidget(self.best_combo, 1)
        layout.addLayout(best_row)

        self._refresh_best_combo(config.get("best"))
        self._update_selection_label()

        self.name_edit.editingFinished.connect(self._emit_changed)
        self.count_spin.valueChanged.connect(self._on_count_changed)
        self.best_check.toggled.connect(self._on_best_check_toggled)
        self.delete_button.clicked.connect(
            lambda: self._on_delete(self) if self._on_delete is not None else None
        )
        self.best_combo.currentIndexChanged.connect(self._on_best_changed)
        self._loading = False

    def _selected_ids(self) -> list[str]:
        return [
            game_id
            for game_id, check in self._nominee_checks
            if check.isChecked()
        ]

    def _update_selection_label(self) -> None:
        self.selection_label.setText(
            f"提名（已选 {len(self._selected_ids())} / 最多 {self.count_spin.value()}）"
        )

    def _refresh_best_combo(self, preferred: str | None = None) -> None:
        selected = self._selected_ids()
        self.best_combo.blockSignals(True)
        self.best_combo.clear()
        for game_id in selected:
            game = self._game_by_id[game_id]
            self.best_combo.addItem(game.name or game.id, game_id)
        if selected:
            index = selected.index(preferred) if preferred in selected else 0
            self.best_combo.setCurrentIndex(index)
        else:
            self.best_combo.setCurrentIndex(-1)
        self.best_combo.blockSignals(False)
        self.best_combo.setEnabled(self.best_check.isChecked() and bool(selected))

    def _emit_changed(self) -> None:
        if not self._loading and self._on_changed is not None:
            self._on_changed()

    def _on_nominee_toggled(self, game_id: str, checked: bool) -> None:
        if self._loading:
            return
        selected = self._selected_ids()
        if checked and len(selected) > self.count_spin.value():
            self._loading = True
            self._checkbox_by_id[game_id].setChecked(False)
            self._loading = False
            self._update_selection_label()
            return
        self._refresh_best_combo(self.best_combo.currentData())
        self._update_selection_label()
        self._emit_changed()

    def _on_count_changed(self, value: int) -> None:
        if self._loading:
            return
        selected = self._selected_ids()
        if len(selected) > value:
            keep = set(selected[:value])
            self._loading = True
            for game_id, check in self._nominee_checks:
                if check.isChecked() and game_id not in keep:
                    check.setChecked(False)
            self._loading = False
        self._refresh_best_combo(self.best_combo.currentData())
        self._update_selection_label()
        self._emit_changed()

    def _on_best_check_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self.best_combo.setEnabled(checked and self.best_combo.count() > 0)
        if checked and self.best_combo.count() > 0 and self.best_combo.currentIndex() < 0:
            self.best_combo.blockSignals(True)
            self.best_combo.setCurrentIndex(0)
            self.best_combo.blockSignals(False)
        self._emit_changed()

    def _on_best_changed(self, index: int) -> None:
        if not self._loading:
            self._emit_changed()

    def get_config(self) -> dict:
        selected = self._selected_ids()
        select_best = self.best_check.isChecked()
        best = self.best_combo.currentData() if select_best and selected else None
        if best not in selected:
            best = selected[0] if select_best and selected else None
        return {
            "name": self.name_edit.text().strip() or "未命名奖项",
            "nominee_count": self.count_spin.value(),
            "select_best": select_best,
            "nominees": selected,
            "best": best,
        }


class YearSumWidget(GRSubWidget):
    def __init__(self, /, parent=None, flags=Qt.WindowType.Widget):
        super().__init__(parent, flags)

        self.service = None
        self._all_games: list[GameInfo] = []
        self._years: list[int] = []
        self._current_year: int | None = None
        self._awards_data: dict[str, list[dict]] = {}
        self._award_cards: list[_AwardCard] = []
        self._loading = False
        self._template_path = DEFAULT_TEMPLATE_PATH

        self._build_ui()
        self._build_connection()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        self._content_layout = QVBoxLayout(content)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        year_group = QGroupBox("1. 选择年份")
        year_layout = QHBoxLayout(year_group)
        year_layout.addWidget(QLabel("年份"))
        self._year_combo = QComboBox()
        self._year_combo.setMinimumWidth(120)
        year_layout.addWidget(self._year_combo)
        self._year_hint = QLabel("年份来自游戏库中游戏的最后游玩时间")
        self._year_hint.setStyleSheet("color: gray;")
        year_layout.addWidget(self._year_hint, 1)
        self._content_layout.addWidget(year_group)

        award_group = QGroupBox("2. 年度奖项")
        award_group_layout = QVBoxLayout(award_group)
        award_top = QHBoxLayout()
        self._add_award_button = QPushButton("添加奖项")
        award_top.addWidget(self._add_award_button)
        self._awards_hint = QLabel("可自定义奖项名、提名数量以及是否选出最佳")
        self._awards_hint.setStyleSheet("color: gray;")
        award_top.addWidget(self._awards_hint, 1)
        award_group_layout.addLayout(award_top)

        self._awards_container = QWidget()
        self._awards_layout = QVBoxLayout(self._awards_container)
        self._awards_layout.setContentsMargins(0, 0, 0, 0)
        award_group_layout.addWidget(self._awards_container)
        self._content_layout.addWidget(award_group)

        html_group = QGroupBox("3. 生成年度总结 HTML")
        html_layout = QVBoxLayout(html_group)

        template_row = QHBoxLayout()
        template_row.addWidget(QLabel("HTML 模板"))
        self._template_edit = QLineEdit()
        self._template_edit.setReadOnly(True)
        self._template_edit.setText(str(self._template_path))
        template_row.addWidget(self._template_edit, 1)
        self._choose_template_button = QPushButton("选择自定义 HTML")
        template_row.addWidget(self._choose_template_button)
        self._reset_template_button = QPushButton("使用默认模板")
        template_row.addWidget(self._reset_template_button)
        html_layout.addLayout(template_row)

        generate_row = QHBoxLayout()
        self._generate_button = QPushButton("生成年度总结 HTML 并打开")
        generate_row.addWidget(self._generate_button)
        self._output_hint = QLabel("")
        self._output_hint.setStyleSheet("color: gray;")
        generate_row.addWidget(self._output_hint, 1)
        html_layout.addLayout(generate_row)

        prompt_hint = QLabel(
            "AI 提示词：可复制给 AI 生成自定义 HTML；模板必须包含 "
            '<script id="annual-data" type="application/json">__DATA_JSON__</script>'
        )
        prompt_hint.setWordWrap(True)
        prompt_hint.setStyleSheet("color: gray;")
        html_layout.addWidget(prompt_hint)

        self._prompt_tabs = QTabWidget()
        tab1, self._prompt_with_data_edit, self._prompt_with_data_copy = (
            self._build_prompt_tab()
        )
        tab2, self._prompt_without_data_edit, self._prompt_without_data_copy = (
            self._build_prompt_tab()
        )
        self._prompt_tabs.addTab(tab1, "含当前游戏数据")
        self._prompt_tabs.addTab(tab2, "仅数据结构（不含游戏数据）")
        html_layout.addWidget(self._prompt_tabs)

        self._prompt_status_label = QLabel("")
        self._prompt_status_label.setStyleSheet("color: green;")
        html_layout.addWidget(self._prompt_status_label)

        self._content_layout.addWidget(html_group)
        self._content_layout.addStretch(1)

    def _build_prompt_tab(self) -> tuple[QWidget, QPlainTextEdit, QPushButton]:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        edit = QPlainTextEdit()
        edit.setReadOnly(True)
        edit.setMinimumHeight(180)
        layout.addWidget(edit)
        button = QPushButton("复制提示词")
        layout.addWidget(button)
        return widget, edit, button

    def _build_connection(self) -> None:
        self._year_combo.currentIndexChanged.connect(self._on_year_changed)
        self._add_award_button.clicked.connect(self._on_add_award)
        self._choose_template_button.clicked.connect(self._on_choose_template)
        self._reset_template_button.clicked.connect(self._on_reset_template)
        self._generate_button.clicked.connect(self._on_generate_html)
        self._prompt_with_data_copy.clicked.connect(
            lambda: self._on_copy_prompt(self._prompt_with_data_edit)
        )
        self._prompt_without_data_copy.clicked.connect(
            lambda: self._on_copy_prompt(self._prompt_without_data_edit)
        )

    def init_sub_widget(self, service) -> None:
        super().init_sub_widget(service)
        self.service = service
        self._loading = True
        self._all_games = service.get_all_games() if service is not None else []
        self._awards_data = load_awards(AWARDS_PATH)
        self._years = sorted(
            {
                game.last_game_time.year
                for game in self._all_games
                if game.last_game_time is not None
            },
            reverse=True,
        )
        previous_year = self._current_year
        self._year_combo.blockSignals(True)
        self._year_combo.clear()
        for year in self._years:
            self._year_combo.addItem(str(year), year)
        if self._years:
            if previous_year in self._years:
                self._year_combo.setCurrentIndex(self._years.index(previous_year))
            else:
                self._year_combo.setCurrentIndex(0)
            self._current_year = self._year_combo.currentData()
        else:
            self._current_year = None
        self._year_combo.blockSignals(False)
        self._loading = False

        self._rebuild_award_cards()
        self._update_controls()
        self._refresh_ai_prompts()

    def hideEvent(self, event) -> None:
        if not self._loading and self._current_year is not None:
            self._save_current_awards()
        super().hideEvent(event)

    def _year_games(self, year: int) -> list[GameInfo]:
        return [
            game
            for game in self._all_games
            if game.last_game_time is not None and game.last_game_time.year == year
        ]

    def _on_year_changed(self, index: int) -> None:
        if self._loading:
            return
        self._save_current_awards()
        self._current_year = self._year_combo.currentData()
        self._rebuild_award_cards()
        self._update_controls()
        self._refresh_ai_prompts()

    def _clear_award_cards(self) -> None:
        self._loading = True
        while self._awards_layout.count():
            item = self._awards_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._award_cards.clear()
        self._loading = False

    def _rebuild_award_cards(self) -> None:
        self._loading = True
        self._clear_award_cards()
        if self._current_year is not None:
            year = self._current_year
            games = self._year_games(year)
            summary_games = build_year_games(self._all_games, year)
            configs = self._awards_data.get(str(year), [])
            if not isinstance(configs, list):
                configs = []
            for config in configs:
                if not isinstance(config, dict):
                    continue
                normalized = normalize_award(config, summary_games)
                card = _AwardCard(
                    games,
                    normalized,
                    self,
                    on_changed=self._on_awards_changed,
                    on_delete=self._on_delete_award,
                )
                self._awards_layout.addWidget(card)
                self._award_cards.append(card)
        self._loading = False
        self._update_awards_hint()

    def _collect_awards(self) -> list[dict]:
        return [card.get_config() for card in self._award_cards]

    def _save_current_awards(self) -> None:
        if self._current_year is None:
            return
        summary_games = build_year_games(self._all_games, self._current_year)
        configs = [
            normalize_award(config, summary_games)
            for config in self._collect_awards()
        ]
        self._awards_data[str(self._current_year)] = configs
        try:
            save_awards(self._awards_data, AWARDS_PATH)
        except OSError as exc:
            QMessageBox.warning(self, "保存失败", f"无法保存奖项配置：{exc}")

    def _on_awards_changed(self) -> None:
        if self._loading or self._current_year is None:
            return
        self._save_current_awards()
        self._update_awards_hint()
        self._refresh_ai_prompts()

    def _update_awards_hint(self) -> None:
        count = len(self._award_cards)
        self._awards_hint.setText(
            f"共 {count} 个奖项" if count else "暂无奖项，点击“添加奖项”"
        )

    def _on_add_award(self) -> None:
        if self._current_year is None:
            return
        games = self._year_games(self._current_year)
        config = {
            "name": "新奖项",
            "nominee_count": min(3, max(1, len(games))),
            "select_best": False,
            "nominees": [],
            "best": None,
        }
        self._awards_data.setdefault(str(self._current_year), []).append(config)
        self._rebuild_award_cards()
        self._save_current_awards()
        self._refresh_ai_prompts()

    def _on_delete_award(self, card: _AwardCard) -> None:
        if card in self._award_cards:
            self._award_cards.remove(card)
            self._awards_layout.removeWidget(card)
            card.deleteLater()
        self._save_current_awards()
        self._update_awards_hint()
        self._refresh_ai_prompts()

    def _update_controls(self) -> None:
        has_year = self._current_year is not None
        self._year_combo.setEnabled(bool(self._years))
        self._add_award_button.setEnabled(has_year)
        self._generate_button.setEnabled(has_year)
        if not self._years:
            self._year_hint.setText("游戏库中暂无带最后游玩日期的游戏")
        else:
            self._year_hint.setText("年份来自游戏库中游戏的最后游玩时间")

    def _set_template_path(self, path: Path) -> None:
        self._template_path = Path(path)
        self._template_edit.setText(str(self._template_path))

    def _on_choose_template(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择年度总结 HTML 模板",
            str(DEFAULT_TEMPLATE_PATH.parent),
            "HTML 文件 (*.html *.htm);;所有文件 (*)",
        )
        if path:
            self._set_template_path(Path(path))

    def _on_reset_template(self) -> None:
        self._set_template_path(DEFAULT_TEMPLATE_PATH)

    def _build_current_data(self) -> dict:
        year = self._current_year
        if year is None:
            year = self._years[0] if self._years else 0
        awards = self._collect_awards() if self._current_year is not None else []
        return build_year_summary_data(self._all_games, year, awards)

    def _refresh_ai_prompts(self) -> None:
        if self._current_year is None:
            _, schema_only = build_ai_prompts(None)
            with_data = schema_only
        else:
            with_data, schema_only = build_ai_prompts(self._build_current_data())
        self._prompt_with_data_edit.setPlainText(with_data)
        self._prompt_without_data_edit.setPlainText(schema_only)
        self._prompt_status_label.setText("")

    def _on_copy_prompt(self, edit: QPlainTextEdit) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(edit.toPlainText())
        self._prompt_status_label.setText("已复制到剪贴板")

    def _on_generate_html(self) -> None:
        if self._current_year is None:
            QMessageBox.warning(self, "提示", "请先选择年份")
            return
        year = self._current_year
        awards = self._collect_awards()
        warnings: list[str] = []
        for award in awards:
            nominees = award.get("nominees", [])
            if len(nominees) < int(award.get("nominee_count", 0)):
                warnings.append(
                    f"奖项“{award.get('name', '未命名奖项')}”只有 "
                    f"{len(nominees)} / {award.get('nominee_count')} 个提名。"
                )
            if award.get("select_best") and not nominees:
                warnings.append(
                    f"奖项“{award.get('name', '未命名奖项')}”选择了选出最佳，但暂无提名。"
                )
        if warnings:
            QMessageBox.warning(
                self,
                "提示",
                "以下奖项信息不完整，仍可继续生成：\n" + "\n".join(warnings),
            )

        data = build_year_summary_data(self._all_games, year, awards)
        try:
            template = self._template_path.read_text(encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "错误", f"无法读取 HTML 模板：{exc}")
            return
        try:
            html = inject_annual_data(template, data)
        except ValueError as exc:
            QMessageBox.warning(self, "错误", str(exc))
            return

        output_path = YEAR_SUM_DATA_PATH / f"{year}_summary.html"
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html, encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "错误", f"无法写入 HTML 文件：{exc}")
            return

        self._output_hint.setText(f"已生成：{output_path}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(output_path)))
        QMessageBox.information(self, "完成", f"年度总结已生成：\n{output_path}")
