// County site browser. Loads data/sites.json once, then filters in the browser.
"use strict";

const DATA_URL = "data/sites.json";
const PROFILE_URL = "https://geotracker.waterboards.ca.gov/profile_report?global_id=";
const STORAGE_KEY = "county";
const BADGE_LABEL = { NEW_CASE: "New case", REOPEN: "Reopened" };

const els = {
  asOf: document.getElementById("as-of"),
  county: document.getElementById("county"),
  search: document.getElementById("search"),
  summary: document.getElementById("summary"),
  noMatch: document.getElementById("no-match"),
  noMatchHelp: document.getElementById("no-match-help"),
  clearSearch: document.getElementById("clear-search"),
  list: document.getElementById("list"),
  header: document.querySelector("header"),
};

let sites = [];

// ---------- formatting ----------

// "2026-09-10" -> "Sep 10, 2026". Parsed as local midnight so the day never shifts.
function formatDate(iso) {
  if (!iso) return "date unknown";
  return new Date(iso + "T00:00:00").toLocaleDateString("en-US", {
    month: "short", day: "numeric", year: "numeric",
  });
}

// "LOS ANGELES" -> "Los Angeles"; "UNKNOWN" -> "Unknown county".
function countyLabel(county) {
  if (county === "UNKNOWN") return "Unknown county";
  return county.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

// ---------- remembered county (per device, optional) ----------

function loadCounty() {
  try { return localStorage.getItem(STORAGE_KEY) || ""; } catch { return ""; }
}

function saveCounty(value) {
  try { localStorage.setItem(STORAGE_KEY, value); } catch { /* private mode */ }
}

// ---------- controls ----------

function buildCountyPicker() {
  const counts = new Map();
  for (const s of sites) counts.set(s.county, (counts.get(s.county) || 0) + 1);

  // Alphabetical, with "Unknown county" last.
  const names = [...counts.keys()].sort((a, b) =>
    (a === "UNKNOWN") - (b === "UNKNOWN") || a.localeCompare(b));

  for (const name of names) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = `${countyLabel(name)} (${counts.get(name).toLocaleString()})`;
    els.county.append(opt);
  }

  const saved = loadCounty();
  if (counts.has(saved)) els.county.value = saved;
}

// ---------- filtering ----------

// "7-Eleven #2123" -> " 7 eleven 2123". The space before every word lets
// includes(" arco") mean "some word starts with arco".
function searchable(text) {
  const words = text.toLowerCase().replace(/['’`]/g, "").split(/[^a-z0-9]+/);
  return words.filter(Boolean).map((w) => " " + w).join("");
}

// Every typed word must appear somewhere in the name, address or city.
//   2 = each one starts a word ("arco" in "ARCO #2123")
//   1 = at least one is mid-word ("mobil" in "ExxonMobil"); listed after the 2s
//   0 = no match
// One- and two-character words must start a word, or "76" matches any number.
function matchRank(site, queryWords) {
  let rank = 2;
  for (const w of queryWords) {
    if (site.searchText.includes(" " + w)) continue;
    if (w.length < 3 || !site.searchText.includes(w)) return 0;
    rank = 1;
  }
  return rank;
}

// Badged sites first (most recent event first), then by name.
function compareSites(a, b) {
  if (a.badge && !b.badge) return -1;
  if (!a.badge && b.badge) return 1;
  if (a.badge && b.badge && a.badge.date !== b.badge.date) {
    return a.badge.date < b.badge.date ? 1 : -1;
  }
  return a.name.localeCompare(b.name);
}

// ---------- rendering ----------

function line(tag, text, className) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) el.className = className;
  return el;
}

function renderCard(site) {
  const li = document.createElement("li");
  li.className = "site";

  if (site.badge) {
    const label = BADGE_LABEL[site.badge.event] || site.badge.event;
    li.append(line("p", `${label} · ${formatDate(site.badge.date)}`, "badge"));
  }

  const place = [site.addr, site.city].filter(Boolean).join(", ");

  // The name is the link. style.css stretches it over the whole card, so a tap
  // anywhere opens the profile, with one link per site for the keyboard.
  const link = line("a", site.name);
  link.href = PROFILE_URL + encodeURIComponent(site.id);
  link.target = "_blank";
  link.rel = "noopener";
  // Includes the address because some sites in a county share a name.
  link.setAttribute("aria-label",
    [site.name, place, "GeoTracker profile, opens in a new tab"].filter(Boolean).join(", "));
  const name = line("h2", "", "name");
  name.append(link);
  li.append(name);

  if (place) li.append(line("p", place, "place"));

  li.append(line("p", site.type, "type"));
  // No-break spaces (\u00a0) keep "since Oct 16, 2026" together on one line.
  const since = `since ${formatDate(site.status_date)}`.replaceAll(" ", "\u00a0");
  li.append(line("p", `${site.status}\u00a0· ${since}`, "status"));

  if (site.county_inferred) {
    li.append(line("p", "County inferred from city", "note"));
  }

  // Says where the link goes on wide screens; phones show a chevron instead.
  const go = line("span", "GeoTracker profile", "go");
  go.setAttribute("aria-hidden", "true");
  li.append(go);

  return li;
}

function render() {
  const county = els.county.value;
  const queryWords = searchable(els.search.value).split(" ").filter(Boolean);

  els.list.replaceChildren();
  els.noMatch.hidden = true;

  if (!county) {
    els.summary.textContent = `${sites.length.toLocaleString()} active cases statewide. Choose a county.`;
    return;
  }

  const shown = sites
    .filter((s) => s.county === county)
    .map((site) => ({ site, rank: matchRank(site, queryWords) }))
    .filter((m) => m.rank > 0)
    .sort((a, b) => b.rank - a.rank || compareSites(a.site, b.site))
    .map((m) => m.site);

  // A search with no results says what was searched, so "nothing found" isn't
  // mistaken for "no such site".
  if (!shown.length) {
    const place = countyLabel(county);
    els.summary.textContent = `No active cases in ${place} match “${els.search.value.trim()}”.`;
    els.noMatchHelp.textContent =
      `Only ${place} was searched, and closed cases aren’t listed. Check the spelling or choose another county.`;
    els.noMatch.hidden = false;
    return;
  }

  const badged = shown.filter((s) => s.badge).length;
  let text = `${shown.length.toLocaleString()} active ${shown.length === 1 ? "case" : "cases"} in ${countyLabel(county)}`;
  if (queryWords.length) text += ` matching “${els.search.value.trim()}”`;
  if (badged) text += `, ${badged} new or reopened`;
  els.summary.textContent = text + ".";

  const frag = document.createDocumentFragment();
  for (const s of shown) frag.append(renderCard(s));
  els.list.append(frag);
}

// New results start at the top of the list. Without this the page stays at the
// old scroll position, which hides the summary, the badged sites and the best
// match. Stops where the controls pin, so the title doesn't take the space back.
function showNewResults() {
  render();
  window.scrollTo(0, Math.min(window.scrollY, els.header.offsetHeight));
}

// ---------- start ----------

async function init() {
  try {
    const res = await fetch(DATA_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    sites = data.sites;
    for (const s of sites) {
      s.searchText = searchable([s.name, s.addr, s.city].filter(Boolean).join(" "));
    }
    els.asOf.textContent =
      `Data as of ${formatDate(data.snapshot)} · new or reopened badge covers the last ${data.badge_window_days} days`;
  } catch (err) {
    els.asOf.textContent = "Data unavailable";
    // In the summary because screen readers announce changes there.
    els.summary.textContent = "Couldn’t load site data. Try reloading the page.";
    console.error(err);
    return;
  }

  buildCountyPicker();
  els.county.disabled = false;
  els.search.disabled = false;

  els.county.addEventListener("change", () => {
    saveCounty(els.county.value);
    showNewResults();
  });
  els.search.addEventListener("input", showNewResults);
  els.clearSearch.addEventListener("click", () => {
    els.search.value = "";
    showNewResults();
    // The button is gone, so move focus to the summary. Focusing the search box
    // instead would open the phone keyboard over the list.
    els.summary.focus({ preventScroll: true });
  });

  render();
}

init();
