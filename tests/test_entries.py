import copy
from datetime import date
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from openprocedures.entries import check_rules, entry_paths, load_entry, load_schema, validate_all, validate_file

ROOT = Path(__file__).parents[1]
TODAY = date(2027, 1, 10)


@pytest.fixture
def entry():
    return copy.deepcopy(load_entry(ROOT / "data/procedures/fr/register-self-employed.yaml"))


def schema_errors(entry):
    return list(Draft202012Validator(load_schema(ROOT)).iter_errors(entry))


def test_schema_is_valid():
    Draft202012Validator.check_schema(load_schema(ROOT))


def test_every_published_entry_is_valid():
    reports = list(validate_all(ROOT))
    assert reports
    assert {str(p): r.errors for p, r in reports if r.errors} == {}


def test_ids_are_unique():
    ids = [load_entry(p)["id"] for p in entry_paths(ROOT)]
    assert len(ids) == len(set(ids))


def test_unknown_source_is_rejected(entry):
    entry["fees"][0]["sources"] = ["nope"]
    assert "fees[0]: unknown source 'nope'" in check_rules(entry, today=TODAY).errors


def test_fact_without_source_is_rejected(entry):
    entry["deadlines"][0]["sources"] = []
    assert schema_errors(entry)


def test_unused_source_is_rejected(entry):
    entry["sources"].append({**entry["sources"][0], "id": "extra"})
    assert "sources: 'extra' is never cited" in check_rules(entry, today=TODAY).errors


def test_step_cycle_is_rejected(entry):
    entry["steps"][0]["depends_on"] = [entry["steps"][1]["id"]]
    assert "steps: depends_on contains a cycle" in check_rules(entry, today=TODAY).errors


def test_wrong_folder_is_rejected(entry):
    path = Path("data/procedures/it/register-self-employed.yaml")
    assert any("file must be" in e for e in check_rules(entry, path, TODAY).errors)


def test_future_source_is_rejected(entry):
    entry["sources"][0]["accessed"] = "2030-01-01"
    assert any("future" in e for e in check_rules(entry, today=TODAY).errors)


@pytest.mark.parametrize("fee", [
    {"status": "fixed"},
    {"status": "free", "amount": 10},
    {"status": "not_stated", "min": 1},
    {"status": "range", "min": 1, "currency": "EUR", "period": "once"},
])
def test_inconsistent_fee_is_rejected(entry, fee):
    entry["fees"] = [{"label": "Fee", "sources": ["sp-register"], **fee}]
    assert schema_errors(entry)


def test_verified_needs_a_person(entry):
    entry["verification"]["status"] = "verified"
    assert any("check by a person" in e for e in check_rules(entry, today=TODAY).errors)


def test_verified_cannot_have_open_questions(entry):
    entry["verification"] = {"status": "verified", "checks": [{"by": "someone", "date": "2027-01-05"}]}
    assert check_rules(entry, today=TODAY).errors == []
    entry["open_questions"] = ["Is it free?"]
    assert any("open questions" in e for e in check_rules(entry, today=TODAY).errors)


def test_check_older_than_sources_is_rejected(entry):
    entry["verification"] = {"status": "verified", "checks": [{"by": "someone", "date": "2026-01-01"}]}
    assert any("check the entry again" in e for e in check_rules(entry, today=TODAY).errors)


def test_old_check_gives_a_warning(entry):
    entry["verification"] = {"status": "verified", "checks": [{"by": "someone", "date": "2027-01-05"}]}
    assert check_rules(entry, today=date(2028, 1, 1)).warnings


def test_duplicate_yaml_key_is_rejected(tmp_path):
    path = tmp_path / "x.yaml"
    path.write_text("id: a\nid: b\n")
    assert "duplicate key" in validate_file(path, load_schema(ROOT)).errors[0]
