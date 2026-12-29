import json
from pathlib import Path

from core.db.database import GameRepo
from core.library.game_library import GameLibrary
from core.library.loader import load_game_library

DIMENSIONS_JSON = (
    Path(__file__).resolve().parents[3] / "data" / "init_data" / "dimensions.json"
)


def _dimensions_json() -> dict[str, str]:
    return json.loads(DIMENSIONS_JSON.read_text(encoding="utf-8"))


def test_new_db_loads_dimension_descriptions(tmp_path):
    expected = _dimensions_json()
    repo = GameRepo(tmp_path / "new.db")
    try:
        loaded = dict(repo.load_dimensions())
        for dimension_id, description in expected.items():
            assert loaded[dimension_id] == description

        library = GameLibrary()
        load_game_library(repo, library)
        for dimension_id, description in expected.items():
            dimension = library.get_dimension(dimension_id)
            assert dimension is not None
            assert dimension.description == description
    finally:
        repo.close()


def test_existing_db_fills_empty_descriptions_without_overwriting_custom(tmp_path):
    path = tmp_path / "existing.db"
    repo = GameRepo(path)
    try:
        expected = _dimensions_json()
        ids = list(expected)
        empty_id, custom_id = ids[0], ids[1]
        repo._connection.execute(
            "UPDATE Dimension SET description = '' WHERE id = ?", (empty_id,)
        )
        repo._connection.execute(
            "UPDATE Dimension SET description = '自定义描述' WHERE id = ?",
            (custom_id,),
        )
        repo._connection.commit()
    finally:
        repo.close()

    repo = GameRepo(path)
    try:
        loaded = dict(repo.load_dimensions())
        assert loaded[empty_id] == expected[empty_id]
        assert loaded[custom_id] == "自定义描述"
    finally:
        repo.close()
