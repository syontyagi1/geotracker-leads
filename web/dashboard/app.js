// New-sites dashboard. Shows cases recently added to GeoTracker, with a details
// view for each one. Older cases are reached through the search at the bottom.
"use strict";

const NEW_URL = "data/new_sites.json";      // written by src/export_dashboard.py
const ALL_URL = "../data/sites.json";       // the county browser's file, 1.5 MB
const PROFILE_URL = "https://geotracker.waterboards.ca.gov/profile_report?global_id=";
const MAX_RESULTS = 50;
const HISTORY_PREVIEW = 400;                // characters
const TYPES = [
  ["", "All new sites"],
  ["LUST Cleanup Site", "LUST"],
  ["Cleanup Program Site", "Cleanup Program"],
];

const $ = (id) => document.getElementById(id);

let data = null;                            // new_sites.json
let filter = { type: "", county: "", all: false };   // all: list_days, not home_days
let homeScroll = 0;
let lastOpened = null;                      // id of the site whose details were open

// ---------- formatting ----------

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// Parsed as local midnight so the day never shifts.
const asDate = (iso) => new Date(iso + "T00:00:00");
const fmt = (iso, options) => asDate(iso).toLocaleDateString("en-US", options);
const fullDate = (iso) => fmt(iso, { month: "short", day: "numeric", year: "numeric" });
const shortDate = (iso) => fmt(iso, { month: "short", day: "numeric" });
const monthName = (iso) => fmt(iso, { month: "long", year: "numeric" });

function daysAgo(iso) {
  return Math.round((asDate(data.snapshot) - asDate(iso)) / 86400000);
}

const titleCase = (s) => s.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase());
const countyLabel = (c) => (c === "UNKNOWN" ? "Unknown county" : titleCase(c));

// "CENTRAL VALLEY RWQCB (REGION 5F)" -> "Central Valley RWQCB (Region 5F)"
function agencyLabel(agency) {
  const city = agency.match(/^(.*), CITY OF$/);
  if (city) return `City of ${titleCase(city[1])}`;
  return titleCase(agency)
    .replace(/\b(Rwqcb|Lop|Dtsc)\b/g, (w) => w.toUpperCase())
    .replace(/Region (\d+)([a-z])/i, (_, n, letter) => `Region ${n}${letter.toUpperCase()}`);
}

const placeOf = (s) => [s.addr, s.city].filter(Boolean).join(", ");
const eventLabel = (s) => (s.event === "REOPEN" ? "Reopened" : "Opened");

// How sure we are of the added date. See Block 4 of export_dashboard.py.
function addedLabel(site, date) {
  if (site.added_how === "range") {
    return `between ${date(site.added_after)} and ${date(site.added)}`;
  }
  return (site.added_how === "estimated" ? "about " : "") + date(site.added);
}

// ---------- new sites ----------

// A date range isn't recent news, so those sites wait in the longer list.
function inPeriod(site) {
  if (filter.all) return daysAgo(site.added) <= data.list_days;
  return site.added_how !== "range" && daysAgo(site.added) <= data.home_days;
}

function choice(label, count, pressed, onClick) {
  const b = el("button");
  b.type = "button";
  b.setAttribute("aria-pressed", pressed);
  // The space keeps "Alameda 2" from being read as "Alameda2".
  b.append(el("span", label, "label"), " ", el("span", count, "count"));
  b.addEventListener("click", onClick);
  return b;
}

function renderRow(site) {
  const li = el("li", null, "site");
  const link = el("a", site.name);
  link.href = "#site=" + encodeURIComponent(site.id);
  link.dataset.id = site.id;
  const name = el("h3", null, "name");
  name.append(link);
  li.append(name);

  li.append(el("p", [placeOf(site), `${countyLabel(site.county)} County`]
    .filter(Boolean).join(" · "), "place"));
  const opened = site.event_date ? ` · ${eventLabel(site)} ${fullDate(site.event_date)}` : "";
  li.append(el("p", site.type + opened, "type"));
  if (site.added_how !== "range") {
    li.append(el("p", `Added ${addedLabel(site, shortDate)}`, "added"));
  }
  return li;
}

function renderHome() {
  const period = data.sites.filter(inPeriod);
  const ofType = period.filter((s) => !filter.type || s.type === filter.type);
  const counties = new Map();
  for (const s of ofType) counties.set(s.county, (counties.get(s.county) || 0) + 1);
  // A county with nothing left under this case type or period isn't listed, so
  // staying on it would show an empty list with no way to see why.
  if (!counties.has(filter.county)) filter.county = "";
  const shown = ofType.filter((s) => !filter.county || s.county === filter.county);

  $("types").replaceChildren(...TYPES.map(([type, label]) =>
    choice(label, period.filter((s) => !type || s.type === type).length,
      filter.type === type, () => update({ type }, "types"))));

  const ordered = [...counties].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  $("counties").replaceChildren(...[["", ofType.length], ...ordered].map(([county, n]) =>
    choice(county ? countyLabel(county) : "All counties", n,
      filter.county === county, () => update({ county }, "counties"))));
  $("county-section").hidden = counties.size === 0;

  const days = filter.all ? data.list_days : data.home_days;
  const what = filter.type ? TYPES.find(([t]) => t === filter.type)[1] + " " : "";
  const where = filter.county ? ` in ${countyLabel(filter.county)} County` : "";
  $("summary").textContent = shown.length
    ? `${shown.length} new ${what}${shown.length === 1 ? "site" : "sites"}${where}, added in the last ${days} days.`
    : `No new ${what}sites in the last ${days} days.`;

  // Newest first, under a heading per month. Sites with only a date range go last.
  const groups = new Map();
  const isRange = (s) => s.added_how === "range";
  for (const s of [...shown.filter((s) => !isRange(s)), ...shown.filter(isRange)]) {
    const heading = isRange(s)
      ? `Added ${addedLabel(s, shortDate)}, exact date unknown` : monthName(s.added);
    if (!groups.has(heading)) groups.set(heading, []);
    groups.get(heading).push(s);
  }
  $("list").replaceChildren(...[...groups].flatMap(([heading, sites]) => {
    const ol = el("ol");
    ol.setAttribute("role", "list");
    ol.append(...sites.map(renderRow));
    return [el("h2", heading), ol];
  }));

  $("period").textContent = filter.all
    ? `Show only the last ${data.home_days} days` : `Show the last ${data.list_days} days`;
}

// Re-render replaces the buttons, so put focus back on the one that was pressed.
function update(change, group) {
  filter = { ...filter, ...change };
  renderHome();
  if (group) $(group).querySelector("[aria-pressed=true]").focus({ preventScroll: true });
}

// ---------- details ----------

function fact(label, value) {
  const dd = el("dd");
  dd.append(value);
  $("detail-facts").append(el("dt", label), dd);
}

// Long backgrounds start shortened, with a button to read the rest.
function historyNode(text) {
  if (text.length <= HISTORY_PREVIEW * 1.25) return text;
  const box = el("span");
  const cut = text.lastIndexOf(" ", HISTORY_PREVIEW);
  const body = el("span", text.slice(0, cut > 0 ? cut : HISTORY_PREVIEW) + "… ");
  const more = el("button", "Show all");
  more.type = "button";
  more.addEventListener("click", () => {
    body.textContent = text;
    more.remove();
    body.tabIndex = -1;
    body.focus({ preventScroll: true });
  });
  box.append(body, more);
  return box;
}

function renderDetail(id) {
  const site = data.sites.find((s) => s.id === id);
  const missing = "Not listed on GeoTracker yet";
  $("detail-facts").replaceChildren();
  $("detail-link").href = PROFILE_URL + encodeURIComponent(id);

  // An old bookmark or shared link, after the site has left the list.
  if (!site) {
    $("detail-name").textContent = "No longer on the new sites list";
    $("detail-place").textContent = `Case ${id} may have closed or been added more than ${data.list_days} days ago.`;
    return;
  }

  $("detail-name").textContent = site.name;
  $("detail-place").textContent = placeOf(site);
  fact("Added to GeoTracker", addedLabel(site, fullDate));
  if (site.event_date) fact(eventLabel(site), fullDate(site.event_date));
  fact("Case type", site.type);
  fact("Status", site.status + (site.status_date ? `, since ${fullDate(site.status_date)}` : ""));
  fact("County", countyLabel(site.county) + (site.county_inferred ? " (inferred from city)" : ""));
  fact("Lead agency", site.lead_agency ? agencyLabel(site.lead_agency) : missing);
  fact("Contaminants", site.contaminants || missing);
  fact("Background", site.history ? historyNode(site.history) : missing);
  fact("Case ID", site.id);
}

// ---------- which view ----------

function siteInAddress() {
  const match = location.hash.match(/^#site=(.+)$/);
  if (!match) return null;
  try { return decodeURIComponent(match[1]); } catch { return match[1]; }
}

function showView() {
  const id = siteInAddress();
  const wasHome = !$("home").hidden;
  if (id) {
    if (wasHome) homeScroll = window.scrollY;
    renderDetail(id);
    lastOpened = id;
  }
  $("home").hidden = Boolean(id);
  $("detail").hidden = !id;
  document.title = id ? `${$("detail-name").textContent} – New Cleanup Sites` : "New Cleanup Sites";

  if (id) {
    window.scrollTo(0, 0);
    $("detail-name").focus({ preventScroll: true });
  } else if (!wasHome) {
    // Back from details: same place in the list, with the same site in focus.
    window.scrollTo(0, homeScroll);
    const row = document.querySelector(`a[data-id="${CSS.escape(lastOpened)}"]`);
    if (row) row.focus({ preventScroll: true });
  }
}

// ---------- search all active cases ----------

// Same matching as the county browser: every typed word must appear, and words
// that start a word rank above words found mid-word.
function searchable(text) {
  const words = text.toLowerCase().replace(/['’`]/g, "").split(/[^a-z0-9]+/);
  return words.filter(Boolean).map((w) => " " + w).join("");
}

function matchRank(site, queryWords) {
  let rank = 2;
  for (const w of queryWords) {
    if (site.searchText.includes(" " + w)) continue;
    if (w.length < 3 || !site.searchText.includes(w)) return 0;
    rank = 1;
  }
  return rank;
}

let allSites = null;                        // promise, so the file loads once

// Loaded only when someone searches; most visits never need it.
function loadAll() {
  allSites ??= fetch(ALL_URL, { cache: "no-cache" })
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    })
    .then(({ sites }) => {
      for (const s of sites) {
        s.searchText = searchable([s.name, s.addr, s.city, s.county].filter(Boolean).join(" "));
      }
      return sites;
    })
    .catch((err) => {
      allSites = null;                      // so the next try can work
      throw err;
    });
  return allSites;
}

function renderResult(site) {
  const li = el("li", null, "site");
  const isNew = data && data.sites.some((s) => s.id === site.id);
  const link = el("a", site.name);
  if (isNew) {
    link.href = "#site=" + encodeURIComponent(site.id);
  } else {
    link.href = PROFILE_URL + encodeURIComponent(site.id);
    link.target = "_blank";
    link.rel = "noopener";
    link.setAttribute("aria-label",
      [site.name, placeOf(site), "GeoTracker profile, opens in a new tab"].filter(Boolean).join(", "));
  }
  const name = el("h3", null, "name");
  name.append(link);
  li.append(name);
  li.append(el("p", [placeOf(site), `${countyLabel(site.county)} County`]
    .filter(Boolean).join(" · "), "place"));
  li.append(el("p", `${site.type} · ${site.status}`, "type"));
  return li;
}

async function runSearch() {
  const typed = $("search").value;
  const words = searchable(typed).split(" ").filter(Boolean);
  if (words.join("").length < 2) {
    $("search-summary").textContent = "";
    $("search-results").replaceChildren();
    return;
  }

  let sites;
  try {
    if (!allSites) $("search-summary").textContent = "Loading all cases…";
    sites = await loadAll();
  } catch (err) {
    $("search-summary").textContent = "Couldn’t load the full list. Check your connection and try again.";
    $("search-results").replaceChildren();
    console.error(err);
    return;
  }
  if ($("search").value !== typed) return;  // more was typed while loading

  const found = sites
    .map((site) => ({ site, rank: matchRank(site, words) }))
    .filter((m) => m.rank > 0)
    .sort((a, b) => b.rank - a.rank || a.site.name.localeCompare(b.site.name))
    .map((m) => m.site);

  const count = found.length.toLocaleString();
  if (!found.length) {
    $("search-summary").textContent =
      `No active cases match “${typed.trim()}”. Closed cases aren’t listed. Check the spelling or try fewer words.`;
  } else if (found.length > MAX_RESULTS) {
    $("search-summary").textContent =
      `Showing ${MAX_RESULTS} of ${count} active cases. Add a city or county to narrow it down.`;
  } else {
    $("search-summary").textContent = `${count} active ${found.length === 1 ? "case" : "cases"} found.`;
  }
  $("search-results").replaceChildren(...found.slice(0, MAX_RESULTS).map(renderResult));
}

// ---------- start ----------

async function init() {
  $("search").addEventListener("input", runSearch);
  try {
    const res = await fetch(NEW_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
  } catch (err) {
    $("as-of").textContent = "Couldn’t load the new sites. Try reloading the page.";
    console.error(err);
    return;
  }

  $("as-of").textContent = `Data as of ${fullDate(data.snapshot)}`;
  $("dashboard").hidden = false;
  $("period").addEventListener("click", () => update({ all: !filter.all }));
  window.addEventListener("hashchange", showView);
  renderHome();
  showView();
}

init();
