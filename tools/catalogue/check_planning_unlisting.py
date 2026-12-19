#!/usr/bin/env python3
"""Replay the 2026-12-19 Planning privacy decision from the reviewed base.

The independent review found personal metadata in 24 of 26 workbooks.
Delegated approval covers unlisting three catalogue rows in this draft only.
This read-only proof is for that change. The normal preservation checks still
enforce a single exact baseline. Run with the base commit available locally.
"""
import ast
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
BASE = "993452710cfa2615cd33542f8f0e9990f3c42242"
BEFORE = "cb518f3c47e7cbbb7685aa3fbc7e320ee3a7fe39dc5f0087fbef4780ba13e434"
AFTER = "903ce79d0fc090cd076fd61a2047befec8a5b14eb8c4022003dc8a252f609bea"
UNLISTED = (
    "0bcb7677fb196c56b6b7016abe1091c33d7d3994f5529533c5f59a831af859f3",
    "2ddb1c922f4f4e3e665d42959ac8e0019c4117502f21a813e8ae8f64bd176d00",
    "dc9d4d226b11fb8a1930dbeea87ad013f6352bfaacaedec66b6ddeac35e20dc2",
)


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def row_pin(rows):
    return digest(compact([{k: v for k, v in row.items() if k not in ("halfTerm", "unit")}
                           for row in rows]))


def verify_pins(before, after):
    for script, count, pin in (
        ("tools/verify_cross_estate_unification.py", "CATALOGUE_ORIGINAL_ROWS", "CATALOGUE_ORIGINAL_ROWS_SHA256"),
        ("tools/catalogue/pin_catalogue_contract.py", "ORIGINAL_ROW_COUNT", "ORIGINAL_ROWS_SHA256"),
    ):
        expected = {"PRE_UNLISTING_" + count: 755, "PRE_UNLISTING_" + pin: row_pin(before[:755]),
                    count: 752, pin: row_pin(after[:752])}
        if count == "CATALOGUE_ORIGINAL_ROWS":
            expected.update(CATALOGUE_SHELF_ROWS=881, CATALOGUE_SHELF_ROWS_SHA256=row_pin(before[755:]))
        tree = ast.parse((ROOT / script).read_text(encoding="utf-8"))
        for key, value in expected.items():
            assigned = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                        for name in node.targets if isinstance(name, ast.Name) and name.id == key]
            require(assigned == [value], f"Unexpected preservation pin in {script}")


def verify_projections(removed):
    for path in ("assets/catalogue/lesson-order.json", "assets/catalogue/terms-and-styles.json",
                 "tools/catalogue/TERM_AND_STYLE_EVIDENCE.json"):
        expected = json.loads(previous(path))
        entries = expected["entries"]
        require(len(entries) == 1776, "Unexpected projection length")
        for row in removed:
            require(entries.pop(row["file"], None) is not None, "Missing base record")
        if path.endswith("/lesson-order.json"):
            for ordinal, entry in enumerate(entries.values()):
                entry["ordinal"] = ordinal
        actual = json.loads((ROOT / path).read_bytes())
        require(compact(actual) == compact(expected), f"Unexpected change in {path}")


def main():
    source = previous("resources.json")
    current = (ROOT / "resources.json").read_bytes()
    require(digest(source) == BEFORE and digest(current) == AFTER, "Unexpected manifest bytes")
    before, after = json.loads(source), json.loads(current)
    require(len(before) == 1636 and len(after) == 1633, "Unexpected row counts")
    removed = before[143:146]
    require(tuple(digest(compact(row)) for row in removed) == UNLISTED, "Unexpected removal")
    # This comparison includes every tag and field, in order, across both segments.
    require(compact(before[:143] + before[146:]) == compact(after), "Another row changed")
    verify_pins(before, after)
    verify_projections(removed)
    print("PASS. Three unlisted. All 752 remaining originals and 881 appended rows preserved.")


if __name__ == "__main__":
    main()
