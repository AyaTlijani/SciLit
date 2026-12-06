import pytest

from scilit.evaluation.frozen import check


def test_frozen_files_did_not_change():
    """A test file edited after its freeze date invalidates every number measured on it."""
    rows = [r for r in check(quiet=True) if not r["missing"]]       # data/ files are not in git
    changed = [r["file"] for r in rows if not r["ok"]]
    assert rows, "configs/frozen.json lists no file"
    assert not changed, f"frozen files changed after their freeze: {changed}"


@pytest.mark.parametrize("path", ["labels/queries.tsv", "labels/qrels_chatgpt.tsv", "configs/splits.json"])
def test_core_test_files_are_frozen(path):
    assert path in {r["file"] for r in check(quiet=True)}
