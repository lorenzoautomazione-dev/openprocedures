"""Load entries and check them against the schema and the editorial rules."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterator

import yaml
from jsonschema import Draft202012Validator

# A verified entry older than this gets a warning.
MAX_VERIFIED_AGE_DAYS = 180
FACT_SECTIONS = ("eligibility", "documents", "steps", "fees", "deadlines", "good_to_know")


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys and keeps dates as text."""


def _mapping(loader: UniqueKeyLoader, node: yaml.MappingNode) -> dict:
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate key '{key}'", key_node.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep=True)


UniqueKeyLoader.add_constructor("tag:yaml.org,2002:map", _mapping)
UniqueKeyLoader.add_constructor("tag:yaml.org,2002:timestamp", yaml.SafeLoader.construct_yaml_str)


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def entry_paths(root: Path) -> list[Path]:
    folder = root / "data" / "procedures"
    return sorted([*folder.rglob("*.yaml"), *folder.rglob("*.yml")])


def load_entry(path: Path) -> dict[str, Any]:
    entry = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    if not isinstance(entry, dict):
        raise ValueError("the file must contain a mapping")
    return entry


def load_schema(root: Path) -> dict[str, Any]:
    return json.loads((root / "schema" / "procedure.schema.json").read_text(encoding="utf-8"))


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _duplicates(ids: list[str]) -> list[str]:
    return sorted({i for i in ids if ids.count(i) > 1})


def _cycle(steps: list[dict]) -> bool:
    waiting = {s["id"]: set(s.get("depends_on", [])) for s in steps}
    while waiting:
        ready = {key for key, needs in waiting.items() if not needs & waiting.keys()}
        if not ready:
            return True
        for key in ready:
            del waiting[key]
    return False


def check_rules(entry: dict[str, Any], path: Path | None = None, today: date | None = None) -> Report:
    """Rules that JSON Schema cannot express. The entry must already match the schema."""
    today = today or date.today()
    report = Report()
    error = report.errors.append
    code = entry["country"]["code"].lower()

    if entry["id"] != f"{code}-{entry['procedure']}":
        error(f"id must be '{code}-{entry['procedure']}'")
    if path and (path.parent.name != code or path.name != f"{entry['procedure']}.yaml"):
        error(f"file must be data/procedures/{code}/{entry['procedure']}.yaml")

    for section in ("sources", "steps", "authorities"):
        for duplicate in _duplicates([item["id"] for item in entry[section]]):
            error(f"{section}: duplicate id '{duplicate}'")

    source_ids = {s["id"] for s in entry["sources"]}
    used: set[str] = set()
    for section in FACT_SECTIONS:
        for index, item in enumerate(entry.get(section, [])):
            used.update(item["sources"])
            for missing in sorted(set(item["sources"]) - source_ids):
                error(f"{section}[{index}]: unknown source '{missing}'")
    for unused in sorted(source_ids - used):
        error(f"sources: '{unused}' is never cited")

    authority_ids = {a["id"] for a in entry["authorities"]}
    step_ids = {s["id"] for s in entry["steps"]}
    unknown_step = False
    for step in entry["steps"]:
        if step["authority"] not in authority_ids:
            error(f"steps: '{step['id']}' has unknown authority '{step['authority']}'")
        for missing in sorted(set(step.get("depends_on", [])) - step_ids):
            unknown_step = True
            error(f"steps: '{step['id']}' depends on unknown step '{missing}'")
    if not unknown_step and _cycle(entry["steps"]):
        error("steps: depends_on contains a cycle")

    for fee in entry["fees"]:
        if fee["status"] == "range" and fee["min"] >= fee["max"]:
            error(f"fees: '{fee['label']}' needs min lower than max")

    accessed: list[date] = []
    for source in entry["sources"]:
        day = _parse_date(source["accessed"])
        if day is None:
            error(f"sources: '{source['id']}' has an invalid accessed date")
        elif day > today:
            error(f"sources: '{source['id']}' was accessed in the future")
        else:
            accessed.append(day)

    checks = entry["verification"]["checks"]
    check_days: list[date] = []
    for check in checks:
        day = _parse_date(check["date"])
        if day is None or day > today:
            error(f"verification: invalid check date '{check['date']}'")
        else:
            check_days.append(day)

    if entry["verification"]["status"] == "verified":
        if not checks:
            error("verification: a verified entry needs at least one check by a person")
        if entry["open_questions"]:
            error("verification: a verified entry cannot have open questions")
        if check_days and accessed and max(check_days) < max(accessed):
            error("verification: a source was read after the last check, so check the entry again")
        if check_days and (today - max(check_days)).days > MAX_VERIFIED_AGE_DAYS:
            report.warnings.append(f"last checked more than {MAX_VERIFIED_AGE_DAYS} days ago")
    return report


def validate_file(path: Path, schema: dict[str, Any], today: date | None = None) -> Report:
    try:
        entry = load_entry(path)
    except (yaml.YAMLError, ValueError, UnicodeDecodeError) as exc:
        return Report(errors=[f"cannot read the file: {exc}"])
    problems = sorted(Draft202012Validator(schema).iter_errors(entry), key=lambda e: list(map(str, e.path)))
    if problems:
        return Report(errors=[f"{'.'.join(map(str, p.path)) or 'entry'}: {p.message}" for p in problems])
    return check_rules(entry, path, today)


def validate_all(root: Path, today: date | None = None) -> Iterator[tuple[Path, Report]]:
    schema = load_schema(root)
    for path in entry_paths(root):
        yield path, validate_file(path, schema, today)
