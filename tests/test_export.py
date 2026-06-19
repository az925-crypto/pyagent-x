import json
import csv

from tools.export import export_result, _records, _to_markdown


FOLLOWERS_RESULT = {
    "success": True,
    "data": {
        "target": "x",
        "total_followers": 2,
        "followers": [
            {"username": "a", "pk": 1, "full_name": "Alice", "is_private": False},
            {"username": "b", "pk": 2, "full_name": "Bob", "is_private": True},
        ],
    },
}

PROFILE_RESULT = {
    "success": True,
    "data": {"profile": {"username": "x", "followerCount": 10}, "followerList": [], "followingList": []},
}


def test_records_finds_list():
    rows = _records(FOLLOWERS_RESULT)
    assert rows and len(rows) == 2
    assert rows[0]["username"] == "a"


def test_export_json(tmp_path):
    out = export_result(FOLLOWERS_RESULT, "json", str(tmp_path / "r.json"))
    data = json.loads(open(out, encoding="utf-8").read())
    assert data["data"]["total_followers"] == 2


def test_export_csv(tmp_path):
    out = export_result(FOLLOWERS_RESULT, "csv", str(tmp_path / "r.csv"))
    with open(out, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    assert {"username", "pk", "full_name", "is_private"} <= set(rows[0].keys())


def test_export_markdown(tmp_path):
    out = export_result(PROFILE_RESULT, "md", str(tmp_path / "r.md"))
    text = open(out, encoding="utf-8").read()
    assert "# OSINT Export" in text
    assert "## Profile" in text
    assert "followerCount" in text


def test_markdown_alias_and_default_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = export_result(FOLLOWERS_RESULT, "markdown")
    assert out.endswith(".md")


def test_invalid_format(tmp_path):
    try:
        export_result(FOLLOWERS_RESULT, "xml", str(tmp_path / "r.xml"))
        assert False, "should raise"
    except ValueError:
        pass
