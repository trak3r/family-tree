const state = {
  data: null,
  people: new Map(),
  selectedId: null,
};

const MONTHS = [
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
];

function formatDate(value) {
  if (!value) return "";
  const parts = value.split("-");
  if (parts.length === 1) return parts[0];
  if (parts.length === 2) return `${MONTHS[Number(parts[1]) - 1]} ${parts[0]}`;
  return `${MONTHS[Number(parts[1]) - 1]} ${Number(parts[2])}, ${parts[0]}`;
}

function lifespan(person) {
  const birth = formatDate(person.birth);
  const death = formatDate(person.death);
  if (birth && death) return `${birth} – ${death}`;
  if (birth) return `b. ${birth}`;
  if (death) return `d. ${death}`;
  return "";
}

function familiesFor(personId) {
  return state.data.families.filter(
    (family) =>
      family.partners.includes(personId) || family.children.includes(personId)
  );
}

function parentsOf(personId) {
  const family = state.data.families.find((item) => item.children.includes(personId));
  if (!family) return [];
  return family.partners
    .map((id) => state.people.get(id))
    .filter(Boolean)
    .sort((a, b) => (a.sex === "M" ? -1 : 1) - (b.sex === "M" ? -1 : 1));
}

function spousesOf(personId) {
  return state.data.families
    .filter((family) => family.partners.includes(personId))
    .flatMap((family) =>
      family.partners
        .filter((id) => id !== personId)
        .map((id) => ({ person: state.people.get(id), family }))
    )
    .filter((item) => item.person);
}

function childrenOf(personId) {
  const seen = new Set();
  const children = [];
  for (const family of state.data.families) {
    if (!family.partners.includes(personId)) continue;
    for (const childId of family.children) {
      if (seen.has(childId)) continue;
      seen.add(childId);
      const child = state.people.get(childId);
      if (child) children.push(child);
    }
  }
  return children;
}

function sourceTitle(id) {
  return state.data.sources.find((source) => source.id === id)?.title || id;
}

function personButton(person, extraClass = "") {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `card ${extraClass}`.trim();
  if (person.id === state.selectedId) button.classList.add("selected");
  button.innerHTML = `<span class="name">${person.name}</span><span class="meta">${lifespan(person)}</span>`;
  button.addEventListener("click", () => selectPerson(person.id));
  return button;
}

function renderPedigree(personId) {
  const root = state.people.get(personId);
  const container = document.getElementById("pedigree");
  container.innerHTML = "";
  document.getElementById("pedigree-title").textContent = `${root.name}'s pedigree`;

  const generations = [[root]];
  for (let depth = 0; depth < 4; depth += 1) {
    const next = [];
    for (const person of generations[depth]) {
      if (!person) {
        next.push(null, null);
        continue;
      }
      const parents = parentsOf(person.id);
      next.push(parents[0] || null, parents[1] || null);
    }
    if (next.every((person) => !person)) break;
    generations.push(next);
  }

  const labels = ["Selected person", "Parents", "Grandparents", "Great-grandparents", "2nd great-grandparents"];
  generations.forEach((generation, index) => {
    const wrap = document.createElement("div");
    wrap.className = "generation";
    const label = document.createElement("div");
    label.className = "generation-label";
    label.textContent = labels[index];
    const row = document.createElement("div");
    row.className = "row";
    generation.forEach((person, personIndex) => {
      if (!person) {
        const empty = document.createElement("div");
        empty.className = "card muted";
        empty.textContent = "Unknown";
        row.appendChild(empty);
        return;
      }
      const side = index === 0 ? "" : personIndex % 2 === 0 ? "father" : "mother";
      row.appendChild(personButton(person, side));
    });
    wrap.append(label, row);
    container.appendChild(wrap);
  });
}

function linkList(people) {
  if (!people.length) return "<p class='muted'>None recorded</p>";
  return people
    .map(
      (person) =>
        `<button type="button" class="linkish" data-person="${person.id}">${person.name}</button>`
    )
    .join(", ");
}

function renderPerson(personId) {
  const person = state.people.get(personId);
  const parents = parentsOf(personId);
  const spouses = spousesOf(personId).map((item) => item.person);
  const children = childrenOf(personId);
  const sources = (person.sources || []).map(sourceTitle);
  const notes = [person.notes, person.birthNote, person.deathNote].filter(Boolean);

  document.getElementById("person").innerHTML = `
    <p class="person-name">${person.name}</p>
    <p class="person-meta">${lifespan(person) || "Dates not recorded"}</p>
    ${person.birthPlace ? `<p class="person-meta">${person.birthPlace}</p>` : ""}
    ${person.aka ? `<p class="person-meta">Also recorded as ${person.aka.join(", ")}</p>` : ""}
    <div class="person-block"><h3>Parents</h3>${linkList(parents)}</div>
    <div class="person-block"><h3>Spouses</h3>${linkList(spouses)}</div>
    <div class="person-block"><h3>Children</h3>${linkList(children)}</div>
    <div class="person-block"><h3>Sources</h3><p class="person-meta">${sources.join("; ") || "None"}</p></div>
    ${notes.length ? `<div class="person-block"><h3>Notes</h3><p class="person-meta">${notes.join(" ")}</p></div>` : ""}
  `;

  document.querySelectorAll("#person [data-person]").forEach((button) => {
    button.addEventListener("click", () => selectPerson(button.dataset.person));
  });
}

function renderMatches(query) {
  const list = document.getElementById("matches");
  const needle = query.trim().toLowerCase();
  const matches = state.data.people
    .filter((person) => {
      if (!needle) return person.id === state.data.meta.homePersonId;
      const haystack = [person.name, person.birth, person.death, person.birthPlace, ...(person.aka || [])]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(needle);
    })
    .slice(0, 12);

  list.innerHTML = "";
  if (!matches.length) {
    list.innerHTML = "<li>No matches</li>";
    return;
  }
  for (const person of matches) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "linkish";
    button.textContent = `${person.name}${lifespan(person) ? ` (${lifespan(person)})` : ""}`;
    button.addEventListener("click", () => selectPerson(person.id));
    item.appendChild(button);
    list.appendChild(item);
  }
}

function selectPerson(personId) {
  state.selectedId = personId;
  renderPedigree(personId);
  renderPerson(personId);
  renderMatches(document.getElementById("search").value);
}

async function start() {
  const response = await fetch("data/family.json");
  state.data = await response.json();
  state.people = new Map(state.data.people.map((person) => [person.id, person]));

  document.getElementById("questions").innerHTML = state.data.openQuestions
    .map((question) => `<li>${question}</li>`)
    .join("");

  document.getElementById("search").addEventListener("input", (event) => {
    renderMatches(event.target.value);
  });
  document.getElementById("home").addEventListener("click", () => {
    selectPerson(state.data.meta.homePersonId);
  });

  selectPerson(state.data.meta.homePersonId);
}

start().catch((error) => {
  document.getElementById("person").textContent = `Could not load family data: ${error.message}`;
});
