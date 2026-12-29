"""Build the static website and the JSON API."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined

from . import __version__

REPOSITORY = "https://github.com/lorenzoautomazione-dev/openprocedures"
CHANNELS = {"online": "Online", "in_person": "In person", "post": "By post", "email": "By email", "not_stated": "Channel not stated"}
PERIODS = {"once": "", "month": " per month", "year": " per year"}
STATUS = {
    "draft": "Draft, not yet checked by a person",
    "verified": "Checked by a person",
    "outdated": "Out of date",
}


def money(value: float) -> str:
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"


def fee_text(fee: dict[str, Any]) -> str:
    if fee["status"] == "free":
        return "Free"
    if fee["status"] == "not_stated":
        return "Not stated by the source"
    if fee["status"] == "fixed":
        amount = money(fee["amount"])
    else:
        amount = f"{money(fee['min'])} to {money(fee['max'])}"
    return f"{fee['currency']} {amount}{PERIODS[fee['period']]}"


def last_read(entry: dict[str, Any]) -> str:
    """Oldest source date, so the page never looks fresher than it is."""
    return min(source["accessed"] for source in entry["sources"])


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(entries: list[dict[str, Any]], schema: dict[str, Any], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    env = Environment(loader=PackageLoader("openprocedures"), autoescape=True, undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["fee"] = fee_text
    env.globals.update(channels=CHANNELS, statuses=STATUS, repository=REPOSITORY, last_read=last_read)
    entries = sorted(entries, key=lambda e: (e["procedure"], e["country"]["name"]))

    (out / "index.html").write_text(env.get_template("index.html").render(entries=entries, base=""), encoding="utf-8")
    for entry in entries:
        folder = out / "procedures" / entry["id"]
        folder.mkdir(parents=True, exist_ok=True)
        numbers = {source["id"]: n for n, source in enumerate(entry["sources"], 1)}
        page = env.get_template("entry.html").render(
            entry=entry, base="../../", numbers=numbers,
            authorities={a["id"]: a for a in entry["authorities"]},
            steps={s["id"]: s for s in entry["steps"]},
        )
        (folder / "index.html").write_text(page, encoding="utf-8")
        _write_json(out / "api" / "v0" / "procedures" / f"{entry['id']}.json", entry)

    _write_json(out / "api" / "v0" / "index.json", {
        "generator": f"openprocedures {__version__}",
        "license": "CC-BY-4.0",
        "procedures": [
            {
                "id": e["id"], "procedure": e["procedure"], "country": e["country"], "title": e["title"],
                "status": e["verification"]["status"], "oldest_source_read": last_read(e),
                "url": f"procedures/{e['id']}.json",
            }
            for e in entries
        ],
    })
    _write_json(out / "api" / "v0" / "schema.json", schema)
    shutil.copy(Path(__file__).parent / "static" / "style.css", out / "style.css")
    (out / ".nojekyll").touch()
