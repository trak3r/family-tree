#!/usr/bin/env python3
"""Build a GEDCOM 5.5.1 file from data/family.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "family.json"
OUT = ROOT / "data" / "family.ged"

MONTHS = {
    "01": "JAN",
    "02": "FEB",
    "03": "MAR",
    "04": "APR",
    "05": "MAY",
    "06": "JUN",
    "07": "JUL",
    "08": "AUG",
    "09": "SEP",
    "10": "OCT",
    "11": "NOV",
    "12": "DEC",
}


def ged_date(value: str | None) -> str | None:
    if not value:
        return None
    if value.endswith("?"):
        value = value[:-1]
        prefix = "ABT "
    else:
        prefix = ""
    parts = value.split("-")
    if len(parts) == 1:
        return prefix + parts[0]
    if len(parts) == 2:
        year, month = parts
        return f"{prefix}{MONTHS.get(month, month)} {year}"
    year, month, day = parts
    return f"{prefix}{int(day)} {MONTHS.get(month, month)} {year}"


def xref(kind: str, ident: str) -> str:
    cleaned = ident.replace("-", "_").upper()
    if cleaned.startswith(kind):
        cleaned = cleaned[len(kind) :]
        cleaned = cleaned.lstrip("_")
    return f"@{kind}{cleaned}@"


def esc(text: str) -> str:
    return " ".join(text.replace("@", "@@").split())


def main() -> None:
    data = json.loads(DATA.read_text())
    people = {p["id"]: p for p in data["people"]}
    families = data["families"]

    fams_as_spouse: dict[str, list[str]] = {pid: [] for pid in people}
    fams_as_child: dict[str, list[str]] = {pid: [] for pid in people}
    for fam in families:
        for partner in fam.get("partners", []):
            fams_as_spouse.setdefault(partner, []).append(fam["id"])
        for child in fam.get("children", []):
            fams_as_child.setdefault(child, []).append(fam["id"])

    lines = [
        "0 HEAD",
        "1 SOUR FAMILY-TREE",
        "1 DEST ANY",
        "1 CHAR UTF-8",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
    ]

    for person in data["people"]:
        pid = person["id"]
        lines.append(f"0 {xref('I', pid)} INDI")
        name = person["name"]
        parts = name.split()
        if len(parts) >= 2:
            lines.append(f"1 NAME {' '.join(parts[:-1])} /{parts[-1]}/")
        else:
            lines.append(f"1 NAME {esc(name)}")
        if person.get("sex"):
            lines.append(f"1 SEX {person['sex']}")
        if person.get("birth") or person.get("birthPlace") or person.get("birthNote"):
            lines.append("1 BIRT")
            date = ged_date(person.get("birth"))
            if date:
                lines.append(f"2 DATE {date}")
            if person.get("birthPlace"):
                lines.append(f"2 PLAC {esc(person['birthPlace'])}")
            if person.get("birthNote"):
                lines.append(f"2 NOTE {esc(person['birthNote'])}")
        if person.get("death") or person.get("deathNote"):
            lines.append("1 DEAT")
            date = ged_date(person.get("death"))
            if date:
                lines.append(f"2 DATE {date}")
            if person.get("deathNote"):
                lines.append(f"2 NOTE {esc(person['deathNote'])}")
        if person.get("burialPlace"):
            lines.append("1 BURI")
            lines.append(f"2 PLAC {esc(person['burialPlace'])}")
        for note_key in ("notes",):
            if person.get(note_key):
                lines.append(f"1 NOTE {esc(person[note_key])}")
        for aka in person.get("aka", []):
            lines.append(f"1 NOTE Also known as {esc(aka)}")
        for source in person.get("sources", []):
            lines.append(f"1 SOUR {esc(source)}")
        for fam_id in fams_as_child.get(pid, []):
            lines.append(f"1 FAMC {xref('F', fam_id)}")
        for fam_id in fams_as_spouse.get(pid, []):
            lines.append(f"1 FAMS {xref('F', fam_id)}")

    for fam in families:
        lines.append(f"0 {xref('F', fam['id'])} FAM")
        partners = fam.get("partners", [])
        husbands = [p for p in partners if people.get(p, {}).get("sex") == "M"]
        wives = [p for p in partners if people.get(p, {}).get("sex") == "F"]
        others = [p for p in partners if p not in husbands and p not in wives]
        if husbands:
            lines.append(f"1 HUSB {xref('I', husbands[0])}")
        elif others:
            lines.append(f"1 HUSB {xref('I', others.pop(0))}")
        if wives:
            lines.append(f"1 WIFE {xref('I', wives[0])}")
        elif others:
            lines.append(f"1 WIFE {xref('I', others.pop(0))}")
        if fam.get("marriage"):
            lines.append("1 MARR")
            date = ged_date(fam["marriage"])
            if date:
                lines.append(f"2 DATE {date}")
        if fam.get("notes"):
            lines.append(f"1 NOTE {esc(fam['notes'])}")
        for child in fam.get("children", []):
            lines.append(f"1 CHIL {xref('I', child)}")

    lines.append("0 TRLR")
    OUT.write_text("\n".join(lines) + "\n")
    print(f"Wrote {OUT} ({len(data['people'])} people, {len(families)} families)")


if __name__ == "__main__":
    main()
