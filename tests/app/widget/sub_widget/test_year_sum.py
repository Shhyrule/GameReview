import json
import os
import re
from datetime import date
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

import app.widget.sub_widget.year_sum_widget as ysw
from app.widget.component.flow_layout import FlowLayout
from app.widget.sub_widget.year_sum_widget import (
    DEFAULT_TEMPLATE_PATH,
    YearSumWidget,
    build_ai_prompts,
    build_year_summary_data,
    inject_annual_data,
)

app = QApplication.instance() or QApplication([])


def _game(game_id, name, genre, grade, score, hours, day):
    game = ysw.GameInfo()
    game.id = game_id
    game.name = name
    game.genre = genre
    game.grade = grade
    game.score = score
    game.game_time = hours
    game.last_game_time = day
    return game


def _games():
    return [
        _game("1", "G1", "ARPG", 0, 90.0, 10.0, date(2025, 1, 1)),
        _game("2", "G2", "ARPG", 1, 80.0, 30.0, date(2025, 2, 1)),
        _game("3", "G3", "RPG", -1, 0.0, 10.0, date(2025, 3, 1)),
        _game("4", "G4", "RPG", 2, 60.0, 5.0, date(2024, 1, 1)),
    ]


def test_build_year_summary_data_statistics_and_awards():
    data = build_year_summary_data(
        _games(),
        2025,
        [
            {
                "name": "最佳",
                "nominee_count": 2,
                "select_best": True,
                "nominees": ["1", "2", "4"],
                "best": "2",
            }
        ],
    )
    assert data["year"] == 2025
    assert [game["id"] for game in data["games"]] == ["1", "2", "3"]
    assert data["games"][0]["grade"] == "A"
    assert data["games"][2]["grade"] == ysw.UNRATED_LABEL
    assert "cover" in data["games"][0]
    stats = data["statistics"]
    assert stats["game_count"] == 3
    assert stats["rated_game_count"] == 2
    assert stats["unrated_game_count"] == 1
    assert stats["total_game_time"] == 50.0
    assert stats["average_score"] == 85.0
    assert stats["average_score_grade"] == "B"
    assert stats["weighted_average_score"] == 82.5
    assert stats["weighted_average_score_grade"] == "B"
    assert data["awards"] == [
        {
            "name": "最佳",
            "nominee_count": 2,
            "select_best": True,
            "nominees": ["1", "2"],
            "best": "2",
        }
    ]


def test_inject_annual_data_escapes_script_and_supports_field_replace():
    data = build_year_summary_data(
        [_game("1", "</script>", "RPG", 0, 90.0, 1.0, date(2025, 1, 1))],
        2025,
        [],
    )
    html = '<script id="annual-data" type="application/json">__DATA_JSON__</script>'
    output = inject_annual_data(html, data)
    match = re.search(
        r'<script id="annual-data" type="application/json">(.*?)</script>',
        output,
        re.S,
    )
    assert match is not None
    assert json.loads(match.group(1))["games"][0]["name"] == "</script>"

    html2 = '<script id="annual-data" type="application/json">old</script>'
    output2 = inject_annual_data(html2, data)
    match2 = re.search(
        r'<script id="annual-data" type="application/json">(.*?)</script>',
        output2,
        re.S,
    )
    assert match2 is not None
    assert json.loads(match2.group(1))["year"] == 2025


def test_game_cover_is_data_uri_and_missing_is_empty(tmp_path):
    image = tmp_path / "icon.png"
    image.write_bytes(b"fake-png")
    game = _game("1", "G1", "RPG", 0, 90.0, 1.0, date(2025, 1, 1))
    with patch.object(ysw, "find_icon", return_value=image):
        data = build_year_summary_data([game], 2025, [])
    cover = data["games"][0]["cover"]
    assert cover.startswith("data:image/png;base64,")

    with patch.object(ysw, "find_icon", return_value=None):
        data = build_year_summary_data([game], 2025, [])
    assert data["games"][0]["cover"] == ""


def test_build_ai_prompts_with_and_without_data():
    data = build_year_summary_data(_games(), 2025, [])
    with_data, schema_only = build_ai_prompts(data)
    assert "__DATA_JSON__" in with_data and "__DATA_JSON__" in schema_only
    assert "G1" in with_data
    assert "G1" not in schema_only


def test_nominee_area_wraps_with_flow_layout():
    games = [
        _game(str(i), f"G{i}", "RPG", 0, 90.0, 1.0, date(2025, 1, 1))
        for i in range(12)
    ]
    card = ysw._AwardCard(
        games,
        {
            "name": "A",
            "nominee_count": 3,
            "select_best": False,
            "nominees": [],
            "best": None,
        },
    )
    assert isinstance(card.nominee_flow, FlowLayout)
    card.resize(360, 400)
    card.show()
    for _ in range(3):
        app.processEvents()
    widgets = [
        card.nominee_flow.itemAt(i).widget()
        for i in range(card.nominee_flow.count())
    ]
    ys = {widget.y() for widget in widgets if widget is not None}
    assert len(ys) >= 2
    card.close()


def test_award_card_shows_cover_above_name(tmp_path):
    image = tmp_path / "icon.png"
    pixmap = ysw.QPixmap(40, 20)
    pixmap.fill(QColor(255, 0, 0))
    assert pixmap.save(str(image))
    game = _game("1", "G1", "RPG", 0, 90.0, 1.0, date(2025, 1, 1))
    with patch.object(ysw, "find_icon", return_value=image):
        card = ysw._AwardCard(
            [game],
            {
                "name": "A",
                "nominee_count": 1,
                "select_best": False,
                "nominees": [],
                "best": None,
            },
        )
    label = card._cover_labels["1"]
    displayed = label.pixmap()
    assert displayed is not None and not displayed.isNull()
    assert card._checkbox_by_id["1"].text() == "G1"


def test_ai_prompt_omits_full_cover_data(tmp_path):
    image = tmp_path / "icon.png"
    image.write_bytes(b"fake-png")
    game = _game("1", "G1", "RPG", 0, 90.0, 1.0, date(2025, 1, 1))
    with patch.object(ysw, "find_icon", return_value=image):
        data = build_year_summary_data([game], 2025, [])
    with_data, _ = build_ai_prompts(data)
    assert "base64,<省略>" in with_data
    assert data["games"][0]["cover"] not in with_data


def test_default_template_has_placeholder_and_is_injectable():
    template = DEFAULT_TEMPLATE_PATH.read_text(encoding="utf-8")
    assert 'id="annual-data"' in template
    assert "__DATA_JSON__" in template
    data = build_year_summary_data(_games(), 2025, [])
    output = inject_annual_data(template, data)
    match = re.search(
        r'<script id="annual-data" type="application/json">(.*?)</script>',
        output,
        re.S,
    )
    assert match is not None
    assert json.loads(match.group(1))["year"] == 2025


class _FakeService:
    def get_all_games(self):
        return [game.copy() for game in _games()]


def test_widget_persists_awards_and_generates_html(tmp_path):
    awards_path = tmp_path / "awards.json"
    output_dir = tmp_path / "out"
    template_path = tmp_path / "template.html"
    template_path.write_text(
        '<script id="annual-data" type="application/json">__DATA_JSON__</script>',
        encoding="utf-8",
    )
    with patch.object(ysw, "AWARDS_PATH", awards_path), patch.object(
        ysw, "YEAR_SUM_DATA_PATH", output_dir
    ):
        widget = YearSumWidget()
        widget.init_sub_widget(_FakeService())
        assert widget._current_year == 2025
        assert [
            widget._year_combo.itemText(i)
            for i in range(widget._year_combo.count())
        ] == ["2025", "2024"]

        widget._on_add_award()
        assert len(widget._award_cards) == 1
        card = widget._award_cards[0]
        card.name_edit.setText("年度最佳")
        card.count_spin.setValue(1)
        card.best_check.setChecked(True)
        check = card._checkbox_by_id["1"]
        assert check.text() == "G1"
        assert "1" in card._cover_labels
        check.setChecked(True)
        app.processEvents()

        config = card.get_config()
        assert config["nominees"] == ["1"]
        assert config["best"] == "1"
        saved = json.loads(awards_path.read_text(encoding="utf-8"))
        assert saved["2025"][0]["name"] == "年度最佳"
        assert saved["2025"][0]["nominees"] == ["1"]

        reloaded = YearSumWidget()
        reloaded.init_sub_widget(_FakeService())
        assert len(reloaded._award_cards) == 1
        assert reloaded._award_cards[0].name_edit.text() == "年度最佳"
        assert reloaded._award_cards[0].get_config()["nominees"] == ["1"]

        reloaded._template_path = template_path
        with patch.object(ysw.QDesktopServices, "openUrl", return_value=True), patch.object(
            ysw.QMessageBox, "warning", return_value=None
        ), patch.object(ysw.QMessageBox, "information", return_value=None):
            reloaded._on_generate_html()

        output_path = output_dir / "2025_summary.html"
        assert output_path.is_file()
        content = output_path.read_text(encoding="utf-8")
        match = re.search(
            r'<script id="annual-data" type="application/json">(.*?)</script>',
            content,
            re.S,
        )
        assert match is not None
        assert json.loads(match.group(1))["year"] == 2025
