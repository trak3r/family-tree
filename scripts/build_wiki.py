#!/usr/bin/env python3
"""Write Quartz wiki pages from data/family.json."""

from __future__ import annotations

import json
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "family.json"
CONTENT = ROOT / "content"
PEOPLE_DIR = CONTENT / "people"

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def format_date(value: str | None) -> str:
    if not value:
        return ""
    parts = value.split("-")
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}"
    return f"{MONTHS[int(parts[1]) - 1]} {int(parts[2])}, {parts[0]}"


def lifespan(person: dict) -> str:
    birth = format_date(person.get("birth"))
    death = format_date(person.get("death"))
    if birth and death:
        return f"{birth} – {death}"
    if birth:
        return f"b. {birth}"
    if death:
        return f"d. {death}"
    return ""


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def wiki_link(person: dict) -> str:
    return f"[[people/{person['id']}|{person['name']}]]"


def page_title(person: dict, name_counts: Counter) -> str:
    if name_counts[person["name"]] > 1:
        span = lifespan(person)
        if span:
            return f"{person['name']} ({span})"
        return f"{person['name']} ({person['id']})"
    return person["name"]


def parents_of(person_id: str, families: list[dict], people: dict[str, dict]) -> list[dict]:
    family = next((item for item in families if person_id in item.get("children", [])), None)
    if not family:
        return []
    parents = [people[pid] for pid in family.get("partners", []) if pid in people]
    parents.sort(key=lambda person: 0 if person.get("sex") == "M" else 1)
    return parents


def spouses_of(person_id: str, families: list[dict], people: dict[str, dict]) -> list[tuple[dict, dict]]:
    spouses: list[tuple[dict, dict]] = []
    for family in families:
        partners = family.get("partners", [])
        if person_id not in partners:
            continue
        for partner_id in partners:
            if partner_id != person_id and partner_id in people:
                spouses.append((people[partner_id], family))
    return spouses


def children_of(person_id: str, families: list[dict], people: dict[str, dict]) -> list[dict]:
    seen: set[str] = set()
    children: list[dict] = []
    for family in families:
        if person_id not in family.get("partners", []):
            continue
        for child_id in family.get("children", []):
            if child_id in seen or child_id not in people:
                continue
            seen.add(child_id)
            children.append(people[child_id])
    return children


def link_list(people: list[dict]) -> list[str]:
    if not people:
        return ["None recorded."]
    return [f"- {wiki_link(person)}" + (f" ({lifespan(person)})" if lifespan(person) else "") for person in people]


def source_lines(person: dict, sources: dict[str, dict]) -> list[str]:
    ids = person.get("sources") or []
    if not ids:
        return ["None recorded."]
    lines = []
    for source_id in ids:
        source = sources.get(source_id)
        if not source:
            lines.append(f"- {source_id}")
            continue
        title = source["title"]
        if source.get("url"):
            lines.append(f"- [{title}]({source['url']})")
        else:
            lines.append(f"- {title}")
    return lines


def person_page(person: dict, data: dict, people: dict[str, dict], name_counts: Counter) -> str:
    families = data["families"]
    sources = {source["id"]: source for source in data["sources"]}
    title = page_title(person, name_counts)
    lines = [
        "---",
        f"title: {yaml_quote(title)}",
        "---",
        "",
        f"# {person['name']}",
        "",
    ]

    span = lifespan(person)
    lines.append(span if span else "Dates not recorded.")
    if person.get("birthPlace"):
        lines.append("")
        lines.append(f"Birth place: {person['birthPlace']}")
    if person.get("aka"):
        lines.append("")
        lines.append("Also recorded as " + ", ".join(person["aka"]) + ".")

    lines.extend(["", "## Parents", ""])
    lines.extend(link_list(parents_of(person["id"], families, people)))

    lines.extend(["", "## Spouses", ""])
    spouses = spouses_of(person["id"], families, people)
    if not spouses:
        lines.append("None recorded.")
    else:
        for spouse, family in spouses:
            extra = []
            if lifespan(spouse):
                extra.append(lifespan(spouse))
            if family.get("marriage"):
                extra.append(f"married {format_date(family['marriage'])}")
            suffix = f" ({'; '.join(extra)})" if extra else ""
            lines.append(f"- {wiki_link(spouse)}{suffix}")
            if family.get("notes"):
                lines.append(f"  - {family['notes']}")

    lines.extend(["", "## Children", ""])
    lines.extend(link_list(children_of(person["id"], families, people)))

    notes = [person.get("notes"), person.get("birthNote"), person.get("deathNote")]
    notes = [note for note in notes if note]
    if notes:
        lines.extend(["", "## Notes", ""])
        for note in notes:
            lines.append(note)
            lines.append("")
        if lines[-1] == "":
            lines.pop()

    lines.extend(["", "## Sources", ""])
    lines.extend(source_lines(person, sources))
    lines.append("")
    return "\n".join(lines)


def home_page(data: dict, people: dict[str, dict]) -> str:
    home = people[data["meta"]["homePersonId"]]
    lines = [
        "---",
        f"title: {yaml_quote(data['meta']['title'])}",
        "---",
        "",
        f"# {data['meta']['title']}",
        "",
        "This wiki is a navigable family tree. Each person has a page with dates, parents, spouses, children, and sources.",
        "",
        f"Start with {wiki_link(home)}.",
        "",
        "Browse [[people/|all people]], or use search and the graph to move between relatives.",
        "",
        "## Open questions",
        "",
    ]
    for question in data.get("openQuestions", []):
        lines.append(f"- {question}")
    lines.append("")
    return "\n".join(lines)


def people_index(data: dict, name_counts: Counter) -> str:
    lines = [
        "---",
        'title: "People"',
        "---",
        "",
        "# People",
        "",
    ]
    for person in sorted(data["people"], key=lambda item: (item["name"].lower(), item["id"])):
        label = page_title(person, name_counts)
        span = lifespan(person)
        suffix = f" — {span}" if span and name_counts[person["name"]] == 1 else ""
        lines.append(f"- [[people/{person['id']}|{label}]]{suffix}")
    lines.append("")
    return "\n".join(lines)


def sources_page(data: dict) -> str:
    lines = [
        "---",
        'title: "Sources"',
        "---",
        "",
        "# Sources",
        "",
        "These notes identify the documents and later checks used for the tree. The original photographs are not published here.",
        "",
    ]
    for source in data["sources"]:
        title = source["title"]
        if source.get("url"):
            lines.append(f"## [{title}]({source['url']})")
        else:
            lines.append(f"## {title}")
        lines.append("")
        if source.get("notes"):
            lines.append(source["notes"])
            lines.append("")
    return "\n".join(lines)


def main() -> None:
    data = json.loads(DATA.read_text())
    people = {person["id"]: person for person in data["people"]}
    name_counts = Counter(person["name"] for person in data["people"])

    if PEOPLE_DIR.exists():
        shutil.rmtree(PEOPLE_DIR)
    PEOPLE_DIR.mkdir(parents=True)

    (CONTENT / "index.md").write_text(home_page(data, people))
    (CONTENT / "sources.md").write_text(sources_page(data))
    (PEOPLE_DIR / "index.md").write_text(people_index(data, name_counts))

    for person in data["people"]:
        (PEOPLE_DIR / f"{person['id']}.md").write_text(person_page(person, data, people, name_counts))

    print(f"Wrote {len(data['people'])} person pages to {PEOPLE_DIR}")


if __name__ == "__main__":
    main()
