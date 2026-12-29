import json
import re
from pathlib import Path

import pytest

from openprocedures.entries import entry_paths, load_entry, load_schema
from openprocedures.site import build, fee_text

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def dist(tmp_path_factory):
    out = tmp_path_factory.mktemp("dist")
    build([load_entry(p) for p in entry_paths(ROOT)], load_schema(ROOT), out)
    return out


def test_api_lists_every_entry(dist):
    index = json.loads((dist / "api/v0/index.json").read_text())
    assert len(index["procedures"]) == len(entry_paths(ROOT))
    for item in index["procedures"]:
        entry = json.loads((dist / "api/v0" / item["url"]).read_text())
        assert entry["id"] == item["id"]


def test_internal_links_exist(dist):
    for page in dist.rglob("*.html"):
        for link in re.findall(r'(?:href|src)="([^"]+)"', page.read_text()):
            if link.startswith("https://"):
                continue
            target, _, anchor = link.partition("#")
            path = (page.parent / target).resolve() if target else page
            assert path.is_file(), f"{page}: {link}"
            if anchor:
                assert f'id="{anchor}"' in path.read_text(), f"{page}: {link}"


def test_drafts_say_so(dist):
    for path in entry_paths(ROOT):
        entry = load_entry(path)
        if entry["verification"]["status"] == "draft":
            assert "not yet checked by a person" in (dist / "procedures" / entry["id"] / "index.html").read_text()


def test_html_is_escaped(tmp_path):
    entry = load_entry(ROOT / "data/procedures/fr/register-self-employed.yaml")
    entry["summary"] = "<script>alert(1)</script>"
    build([entry], load_schema(ROOT), tmp_path)
    assert "<script>alert" not in (tmp_path / "procedures" / entry["id"] / "index.html").read_text()


def test_fee_text():
    assert fee_text({"status": "fixed", "amount": 88.64, "currency": "EUR", "period": "month"}) == "EUR 88.64 per month"
    assert fee_text({"status": "range", "min": 10, "max": 40, "currency": "EUR", "period": "once"}) == "EUR 10 to 40"
    assert fee_text({"status": "not_stated"}) == "Not stated by the source"
