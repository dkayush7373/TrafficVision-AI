from src.config import load, save_geometry
from src.reports import report


def test_geometry(tmp_path):
    p = tmp_path / "view.yaml"
    save_geometry(load(), "rules.stop", [[0, 0], [1, 1]], p)
    assert load(p).rules.stop == ((0, 0), (1, 1))
    assert report([]).startswith(b"%PDF")
