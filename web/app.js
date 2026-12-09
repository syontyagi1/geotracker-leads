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
  list: document.getElementById("list"),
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

function matches(site, query) {
  if (!query) return true;
  return [site.name, site.addr, site.city]
    .some((field) => field && field.toLowerCase().includes(query));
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

  li.append(line("h2", site.name, "name"));

  const place = [site.addr, site.city].filter(Boolean).join(", ");
  if (place) li.append(line("p", place, "place"));

  li.append(line("p", site.type, "type"));
  li.append(line("p", `${site.status} · since ${formatDate(site.status_date)}`, "status"));

  if (site.county_inferred) {
    li.append(line("p", "County inferred from city", "note"));
  }

  const link = document.createElement("a");
  link.href = PROFILE_URL + encodeURIComponent(site.id);
  link.target = "_blank";
  link.rel = "noopener";
  link.className = "profile";
  link.textContent = "GeoTracker profile";
  link.setAttribute("aria-label", `GeoTracker profile for ${site.name}`);
  li.append(link);

  return li;
}

function render() {
  const county = els.county.value;
  const query = els.search.value.trim().toLowerCase();

  els.list.replaceChildren();

  if (!county) {
    els.summary.textContent = `${sites.length.toLocaleString()} active cases statewide. Choose a county.`;
    return;
  }

  const shown = sites
    .filter((s) => s.county === county && matches(s, query))
    .sort(compareSites);

  const badged = shown.filter((s) => s.badge).length;
  let text = `${shown.length.toLocaleString()} active ${shown.length === 1 ? "case" : "cases"} in ${countyLabel(county)}`;
  if (query) text += ` matching “${els.search.value.trim()}”`;
  if (badged) text += `, ${badged} new or reopened`;
  els.summary.textContent = text + ".";

  const frag = document.createDocumentFragment();
  for (const s of shown) frag.append(renderCard(s));
  els.list.append(frag);
}

// ---------- start ----------

async function init() {
  try {
    const res = await fetch(DATA_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    sites = data.sites;
    els.asOf.textContent =
      `Data as of ${formatDate(data.snapshot)} · new or reopened badge covers the last ${data.badge_window_days} days`;
  } catch (err) {
    els.asOf.textContent = "Couldn’t load site data. Try reloading the page.";
    console.error(err);
    return;
  }

  buildCountyPicker();
  els.county.disabled = false;
  els.search.disabled = false;

  els.county.addEventListener("change", () => {
    saveCounty(els.county.value);
    render();
  });
  els.search.addEventListener("input", render);

  render();
}

init();
