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
RECORDS_DIR = CONTENT / "records"
PLACES_DIR = CONTENT / "places"
MAP_PATH = ROOT / "quartz" / "static" / "places-map.html"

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


def kind_label(kind: str | None) -> str:
    if not kind:
        return ""
    return " ".join(word.capitalize() for word in kind.split())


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


def mermaid_id(prefix: str, person_id: str) -> str:
    return prefix + person_id.replace("-", "_")


def mermaid_label(name: str) -> str:
    return name.replace('"', "'").replace("[", "(").replace("]", ")")


CHILDREN_PER_ROW = 4
SURNAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
INDEX_FRONTMATTER = [
    "cssclasses:",
    "  - hide-folder-listing",
]


def typographic(text: str) -> str:
    text = text.replace("...", "…").replace(" -- ", " — ")
    converted: list[str] = []
    opening = True
    for char in text:
        if char == '"':
            converted.append("“" if opening else "”")
            opening = not opening
        else:
            converted.append(char)
    return "".join(converted)


def surname_of(name: str) -> str:
    cleaned = name.replace(".", " ").replace(",", " ")
    parts = [part for part in cleaned.split() if part]
    while parts and parts[-1].lower() in SURNAME_SUFFIXES:
        parts.pop()
    if len(parts) < 2:
        return ""
    return parts[-1]


def chart_node(node_id: str, person: dict) -> str:
    return f'{node_id}["{mermaid_label(person["name"])}"]'


def add_child_rows(
    lines: list[str],
    children: list[dict],
    group_prefix: str,
    link_from: str,
    title: str | None = None,
) -> None:
    if not children:
        return
    row_ids = []
    for row_index, start in enumerate(range(0, len(children), CHILDREN_PER_ROW), start=1):
        chunk = children[start : start + CHILDREN_PER_ROW]
        row_id = f"{group_prefix}r{row_index}"
        row_ids.append(row_id)
        label = title if title and row_index == 1 else " "
        lines.append(f'  subgraph {row_id}["{label}"]')
        lines.append("    direction LR")
        node_ids = []
        for child in chunk:
            node_id = mermaid_id("c_", child["id"])
            node_ids.append(node_id)
            lines.append(f"    {chart_node(node_id, child)}")
        if len(node_ids) > 1:
            lines.append("    " + " ~~~ ".join(node_ids))
        lines.append("  end")
        for child in chunk:
            lines.append(f'  click {mermaid_id("c_", child["id"])} "./{child["id"]}"')
    for row_id in row_ids:
        lines.append(f"  {link_from} --> {row_id}")
    for earlier, later in zip(row_ids, row_ids[1:]):
        lines.append(f"  {earlier} ~~~ {later}")


def family_chart(person: dict, families: list[dict], people: dict[str, dict]) -> list[str]:
    parents = parents_of(person["id"], families, people)
    unions = []
    for family in families:
        partners = family.get("partners", [])
        if person["id"] not in partners:
            continue
        spouse = next((people[pid] for pid in partners if pid != person["id"] and pid in people), None)
        children = [people[cid] for cid in family.get("children", []) if cid in people]
        if spouse or children:
            unions.append((spouse, children))

    if not parents and not unions:
        return []

    lines = ["```mermaid", "flowchart TB"]
    self_id = mermaid_id("self_", person["id"])

    if parents:
        lines.append('  subgraph parents["Parents"]')
        lines.append("    direction LR")
        parent_ids = []
        for parent in parents:
            node_id = mermaid_id("p_", parent["id"])
            parent_ids.append(node_id)
            lines.append(f"    {chart_node(node_id, parent)}")
        if len(parent_ids) == 2:
            lines.append(f"    {parent_ids[0]} --- {parent_ids[1]}")
        lines.append("  end")

    # One marriage can put the person beside the spouse. Extra marriages keep
    # the person outside so a later subgraph does not pull them off that row.
    single_marriage = len(unions) == 1 and unions[0][0] is not None
    if single_marriage:
        spouse, children = unions[0]
        spouse_id = mermaid_id("s_", spouse["id"])
        lines.append('  subgraph home[" "]')
        lines.append("    direction LR")
        lines.append(f"    {chart_node(self_id, person)} --- {chart_node(spouse_id, spouse)}")
        lines.append("  end")
        if parents:
            lines.append("  parents --> home")
        add_child_rows(lines, children, "kids", "home")
        lines.append(f'  click {spouse_id} "./{spouse["id"]}"')
    else:
        lines.append(f"  {chart_node(self_id, person)}")
        if parents:
            lines.append("  parents --> " + self_id)
        for index, (spouse, children) in enumerate(unions, start=1):
            if spouse:
                spouse_id = mermaid_id("s_", spouse["id"])
                lines.append(f"  {chart_node(spouse_id, spouse)}")
                lines.append(f"  {self_id} --- {spouse_id}")
                lines.append(f'  click {spouse_id} "./{spouse["id"]}"')
                add_child_rows(lines, children, f"u{index}", spouse_id)
            else:
                add_child_rows(
                    lines,
                    children,
                    f"u{index}",
                    self_id,
                    title="Other parent not recorded",
                )

    for parent in parents:
        lines.append(f'  click {mermaid_id("p_", parent["id"])} "./{parent["id"]}"')

    lines.append(f"  class {self_id} self")
    lines.append("  classDef self stroke-width:2px")
    lines.append("```")
    return lines


def link_list(people: list[dict]) -> list[str]:
    if not people:
        return ["None recorded."]
    return [f"- {wiki_link(person)}" + (f" ({lifespan(person)})" if lifespan(person) else "") for person in people]


def source_lines(person: dict, sources: dict[str, dict]) -> list[str]:
    ids = person.get("sources") or []
    records = person.get("records") or []
    if not ids and not records:
        return ["None recorded."]
    lines = []
    for source_id in ids:
        source = sources.get(source_id)
        if not source:
            lines.append(f"- {source_id}")
            continue
        title = source["title"]
        kind = kind_label(source.get("kind"))
        label = f"{kind}: " if kind else ""
        line = f"- {label}[[records/{source_id}|{title}]]"
        if source.get("url"):
            line += f" — [open record]({source['url']})"
        elif source.get("notes") and "photograph" in source["notes"].lower():
            line += " — family document, not published"
        lines.append(line)
    for record in records:
        fact = record.get("fact")
        line = f"- [{record['title']}]({record['url']})"
        if fact:
            line += f" — {fact}"
        lines.append(line)
    return lines


def place_link(place_id: str | None, label: str | None, places: dict[str, dict]) -> str | None:
    if not label:
        return None
    if place_id and place_id in places:
        return f"[[places/{place_id}|{label}]]"
    return label


def person_page(person: dict, data: dict, people: dict[str, dict], name_counts: Counter) -> str:
    families = data["families"]
    sources = {source["id"]: source for source in data["sources"]}
    title = page_title(person, name_counts)
    lines = [
        "---",
        f"title: {yaml_quote(title)}",
        "---",
        "",
    ]

    span = lifespan(person)
    lines.append(f'<p class="lifespan">{span if span else "Dates not recorded."}</p>')
    places = {place["id"]: place for place in data.get("places", [])}
    birth = place_link(person.get("birthPlaceId"), person.get("birthPlace"), places)
    if birth:
        lines.append("")
        lines.append(f"Birth place: {birth}")
    burial = place_link(person.get("burialPlaceId"), person.get("burialPlace"), places)
    if burial:
        lines.append("")
        lines.append(f"Burial place: {burial}")
    if person.get("aka"):
        lines.append("")
        lines.append("Also recorded as " + ", ".join(person["aka"]) + ".")

    chart = family_chart(person, families, people)
    if chart:
        lines.append("")
        lines.extend(chart)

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
            lines.append(typographic(note))
            lines.append("")
        if lines[-1] == "":
            lines.pop()

    lines.extend(["", "## Sources", ""])
    lines.extend(source_lines(person, sources))
    lines.append("")
    return "\n".join(lines)


def home_page(data: dict, people: dict[str, dict]) -> str:
    home = people[data["meta"]["homePersonId"]]
    people_count = len(data["people"])
    place_count = len(data.get("places", []))
    source_count = len(data.get("sources", []))
    lines = [
        "---",
        f"title: {yaml_quote(data['meta']['title'])}",
        "---",
        "",
        "This archive follows the Davis, Combest, and related families. Each person has a page with dates, kin, places, and sources.",
        "",
        f"Start with {wiki_link(home)}.",
        "",
        f"The archive currently holds [[{'people/'}|{people_count} people]], [[{'places/'}|{place_count} places]], and [[sources|{source_count} sources]].",
        "",
        "Browse those indexes, or use search and the graph to move between relatives.",
        "",
    ]
    questions = data.get("openQuestions") or []
    if questions:
        lines.extend(["## Open Questions", ""])
        for question in questions:
            lines.append(f"- {typographic(question)}")
        lines.append("")
    return "\n".join(lines)


def people_index(data: dict, name_counts: Counter) -> str:
    grouped: dict[str, list[dict]] = {}
    unnamed: list[dict] = []
    for person in data["people"]:
        surname = surname_of(person["name"])
        if surname:
            grouped.setdefault(surname, []).append(person)
        else:
            unnamed.append(person)

    lines = [
        "---",
        'title: "People"',
        "cssclasses:",
        "  - hide-folder-listing",
        "  - people-index",
        "---",
        "",
        "People are grouped by surname. Dates come from the same notes used on each person page.",
        "",
    ]

    def append_person(person: dict) -> None:
        label = page_title(person, name_counts)
        span = lifespan(person)
        suffix = f" — {span}" if span and name_counts[person["name"]] == 1 else ""
        lines.append(f"- [[people/{person['id']}|{label}]]{suffix}")

    for surname in sorted(grouped, key=str.lower):
        lines.extend([f"## {surname}", ""])
        for person in sorted(grouped[surname], key=lambda item: (item["name"].lower(), item["id"])):
            append_person(person)
        lines.append("")

    if unnamed:
        lines.extend(["## Names without a recorded surname", ""])
        for person in sorted(unnamed, key=lambda item: (item["name"].lower(), item["id"])):
            append_person(person)
        lines.append("")
    return "\n".join(lines)


def sources_page(data: dict) -> str:
    lines = [
        "---",
        'title: "Sources"',
        "---",
        "",
        "These notes identify the documents and later checks used for the tree. The original photographs are not published here.",
        "",
    ]
    for source in data["sources"]:
        title = source["title"]
        kind = kind_label(source.get("kind"))
        heading = f"[[records/{source['id']}|{title}]]"
        if kind:
            heading = f"{kind}: {heading}"
        lines.append(f"## {heading}")
        lines.append("")
        if source.get("url"):
            lines.append(f"[Open the public record]({source['url']})")
            lines.append("")
        elif source.get("notes") and "photograph" in source["notes"].lower():
            lines.append("Family document. The photograph is not published.")
            lines.append("")
        if source.get("notes"):
            lines.append(typographic(source["notes"]))
            lines.append("")
    return "\n".join(lines)


def cited_by(source: dict, people: list[dict]) -> list[dict]:
    cited = []
    for person in people:
        if source["id"] in (person.get("sources") or []):
            cited.append(person)
            continue
        if source.get("url") and any(record.get("url") == source["url"] for record in person.get("records") or []):
            cited.append(person)
    return cited


def record_page(source: dict, people: list[dict], name_counts: Counter) -> str:
    lines = [
        "---",
        f"title: {yaml_quote(source['title'])}",
        "---",
        "",
    ]
    if source.get("kind"):
        lines.append(f'<p class="record-kind">{kind_label(source["kind"])}</p>')
        lines.append("")
    if source.get("url"):
        lines.append(f"[Open the public record]({source['url']})")
        lines.append("")
    elif source.get("notes") and "photograph" in source["notes"].lower():
        lines.append("Family document. The photograph is not published.")
        lines.append("")
    if source.get("notes"):
        lines.append(typographic(source["notes"]))
        lines.append("")
    lines.extend(["## People Who Cite This Record", ""])
    cited = cited_by(source, people)
    if not cited:
        lines.append("None recorded.")
    else:
        for person in sorted(cited, key=lambda item: item["name"].lower()):
            lines.append(f"- [[{'people/' + person['id']}|{page_title(person, name_counts)}]]")
    lines.append("")
    return "\n".join(lines)


def people_at_place(place_id: str, people: list[dict]) -> tuple[list[dict], list[dict]]:
    born = [person for person in people if person.get("birthPlaceId") == place_id]
    buried = [person for person in people if person.get("burialPlaceId") == place_id]
    return born, buried


def places_index(data: dict) -> str:
    lines = [
        "---",
        'title: "Places"',
        *INDEX_FRONTMATTER,
        "---",
        "",
        "These are birthplaces and burial places already named by a source. A country or county marker is the center of that area, not a street address. People with no recorded place are left off the map.",
        "",
        '<iframe class="place-map" src="../static/places-map.html" title="Map of recorded birthplaces and cemeteries"></iframe>',
        "",
    ]
    for place in data.get("places", []):
        lines.append(f"- [[places/{place['id']}|{place['name']}]]")
    lines.append("")
    return "\n".join(lines)


def place_page(place: dict, people: list[dict], name_counts: Counter) -> str:
    born, buried = people_at_place(place["id"], people)
    lines = [
        "---",
        f"title: {yaml_quote(place['name'])}",
        "---",
        "",
    ]
    if place.get("notes"):
        lines.append(typographic(place["notes"]))
        lines.append("")
    if place.get("precision") in {"country", "county"}:
        lines.append("The map marker is the center of this area. The source does not name a smaller place.")
        lines.append("")
    if born:
        lines.extend(["## Born Here", ""])
        for person in sorted(born, key=lambda item: item["name"].lower()):
            lines.append(f"- [[people/{person['id']}|{page_title(person, name_counts)}]]")
        lines.append("")
    if buried:
        lines.extend(["## Buried Here", ""])
        for person in sorted(buried, key=lambda item: item["name"].lower()):
            lines.append(f"- [[people/{person['id']}|{page_title(person, name_counts)}]]")
        lines.append("")
    if not born and not buried:
        lines.append("No person is attached to this place yet.")
        lines.append("")
    return "\n".join(lines)


def records_index(data: dict) -> str:
    lines = [
        "---",
        'title: "Records"',
        *INDEX_FRONTMATTER,
        "---",
        "",
        "Each source has its own page. Private family documents are named here, and their photographs are not published.",
        "",
    ]
    for source in data["sources"]:
        kind = kind_label(source.get("kind"))
        prefix = f"{kind}: " if kind else ""
        lines.append(f"- {prefix}[[records/{source['id']}|{source['title']}]]")
    lines.append("")
    return "\n".join(lines)


def places_map(data: dict) -> str:
    markers = []
    for place in data.get("places", []):
        if place.get("lat") is None or place.get("lon") is None:
            continue
        markers.append(
            {
                "name": place["name"],
                "lat": place["lat"],
                "lon": place["lon"],
                "href": f"../places/{place['id']}",
            }
        )
    payload = json.dumps(markers, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Recorded places</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
  <style>
    html, body, #map {{ height: 100%; margin: 0; }}
    body {{
      background: #f3e6c4;
      color: #3a2c1c;
      font: 15px/1.4 "Source Serif 4", "Iowan Old Style", Palatino, serif;
    }}
    .leaflet-container {{ background: #ead7ad; }}
    .leaflet-bar a {{
      background: #f6edd8;
      color: #3a2c1c;
      border-color: #d7c199;
    }}
    .leaflet-bar a:hover {{ background: #efe1c0; }}
    .leaflet-popup-content-wrapper,
    .leaflet-popup-tip {{
      background: #f6edd8;
      color: #3a2c1c;
      box-shadow: 0 1px 2px rgba(70, 46, 18, 0.12), 0 8px 18px rgba(70, 46, 18, 0.14);
    }}
    .leaflet-popup-content a {{
      color: #6b3f1d;
      text-underline-offset: 0.15em;
    }}
    .leaflet-control-attribution {{
      background: rgba(246, 237, 216, 0.88);
      color: #5c4a32;
    }}
    .leaflet-control-attribution a {{ color: #6b3f1d; }}
  </style>
</head>
<body>
  <div id="map"></div>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const places = {payload};
    const map = L.map("map");
    L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap"
    }}).addTo(map);
    const bounds = [];
    for (const place of places) {{
      const marker = L.marker([place.lat, place.lon]).addTo(map);
      marker.bindPopup('<a href="' + place.href + '" target="_top">' + place.name + '</a>');
      bounds.push([place.lat, place.lon]);
    }}
    if (bounds.length) map.fitBounds(bounds, {{ padding: [24, 24] }});
    else map.setView([32.5, -89], 5);
  </script>
</body>
</html>
"""


def main() -> None:
    data = json.loads(DATA.read_text())
    people = {person["id"]: person for person in data["people"]}
    name_counts = Counter(person["name"] for person in data["people"])

    for folder in (PEOPLE_DIR, RECORDS_DIR, PLACES_DIR):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)

    (CONTENT / "index.md").write_text(home_page(data, people))
    (CONTENT / "sources.md").write_text(sources_page(data))
    (PEOPLE_DIR / "index.md").write_text(people_index(data, name_counts))
    (PLACES_DIR / "index.md").write_text(places_index(data))
    (RECORDS_DIR / "index.md").write_text(records_index(data))

    for person in data["people"]:
        (PEOPLE_DIR / f"{person['id']}.md").write_text(person_page(person, data, people, name_counts))
    for source in data["sources"]:
        (RECORDS_DIR / f"{source['id']}.md").write_text(record_page(source, data["people"], name_counts))
    for place in data.get("places", []):
        (PLACES_DIR / f"{place['id']}.md").write_text(place_page(place, data["people"], name_counts))

    MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    MAP_PATH.write_text(places_map(data))

    print(f"Wrote {len(data['people'])} person pages to {PEOPLE_DIR}")


if __name__ == "__main__":
    main()
