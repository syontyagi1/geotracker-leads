// New-sites dashboard. Shows cases recently added to GeoTracker, with details for
// each one. Wide screens show the list and details side by side; narrow screens
// show one at a time. Older cases are reached through the search.
"use strict";

const NEW_URL = "data/new_sites.json";      // written by src/export_dashboard.py
const ALL_URL = "../data/sites.json";       // the county browser's file, 1.5 MB
const PROFILE_URL = "https://geotracker.waterboards.ca.gov/profile_report?global_id=";
const MAX_RESULTS = 50;
const HISTORY_PREVIEW = 400;                // characters
const TYPES = [
  ["", "All"],
  ["LUST Cleanup Site", "LUST"],
  ["Cleanup Program Site", "Cleanup Program"],
];

const $ = (id) => document.getElementById(id);
const wide = matchMedia("(min-width: 1024px)");   // same width as in style.css

let data = null;                            // new_sites.json
let filter = { type: "", county: "", all: false };   // all: list_days, not home_days
let firstShown = null;                      // id of the newest site in the list
let allCounties = false;                    // "Show all" pressed on the county buttons
let homeScroll = 0;
let lastLink = null;                        // the row link that opened the details
let openSite = null;                        // id of the site in the details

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
const shortMonth = (iso) => fmt(iso, { month: "short", year: "numeric" });

const daysBetween = (from, to) => Math.round((asDate(to) - asDate(from)) / 86400000);
const daysAgo = (iso) => daysBetween(iso, data.snapshot);

const titleCase = (s) => s.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase());
const isUnknown = (c) => !c || c === "UNKNOWN";
const countyLabel = (c) => (isUnknown(c) ? "Unknown" : titleCase(c));
const countyName = (c) => (isUnknown(c) ? "Unknown county" : `${titleCase(c)} County`);
const countyOf = (s) => countyName(s.county) + (s.county_inferred ? " (inferred from city)" : "");
const shortType = (type) => (TYPES.find(([t]) => t === type) || [null, type])[1];

// "CENTRAL VALLEY RWQCB (REGION 5F)" -> "Central Valley RWQCB (Region 5F)"
function agencyLabel(agency) {
  const city = agency.match(/^(.*), CITY OF$/);
  if (city) return `City of ${titleCase(city[1])}`;
  return titleCase(agency)
    .replace(/\b(Rwqcb|Lop|Dtsc)\b/g, (w) => w.toUpperCase())
    .replace(/Region (\d+)([a-z])/i, (_, n, letter) => `Region ${n}${letter.toUpperCase()}`);
}

const placeOf = (s) => [s.addr, s.city].filter(Boolean).join(", ");
const eventWord = (s) => (s.event === "REOPEN" ? "reopened" : "opened");
const isRange = (s) => s.added_how === "range";

// "Aug 10 and Dec 9, 2026", with both years only when they differ.
function rangeText(site) {
  const sameYear = site.added_after.slice(0, 4) === site.added.slice(0, 4);
  return `${(sameYear ? shortDate : fullDate)(site.added_after)} and ${fullDate(site.added)}`;
}

// How sure we are of the added date. See Block 4 of export_dashboard.py.
function addedLabel(site) {
  if (isRange(site)) return `Between ${rangeText(site)}`;
  return (site.added_how === "estimated" ? "About " : "") + fullDate(site.added);
}

// Opened long before it was added, so it isn't a fresh case. With only a date
// range, count from its start: the gap is at least that long.
function openedLongBefore(site) {
  return daysBetween(site.event_date, isRange(site) ? site.added_after : site.added) > data.list_days;
}

// ---------- new sites ----------

// A date range isn't recent news, so those sites wait in the longer list.
function inPeriod(site) {
  if (filter.all) return daysAgo(site.added) <= data.list_days;
  return !isRange(site) && daysAgo(site.added) <= data.home_days;
}

function choice(label, count, pressed, onClick) {
  const b = el("button", label);
  b.type = "button";
  b.setAttribute("aria-pressed", pressed);
  // The space keeps "Alameda 2" from being read as "Alameda2".
  if (count != null) b.append(" ", el("span", count, "count"));
  b.addEventListener("click", onClick);
  return b;
}

// The name is the link and style.css stretches it over the whole row.
function siteLink(site) {
  const link = el("a", site.name);
  link.href = "#site=" + encodeURIComponent(site.id);
  link.dataset.id = site.id;
  link.addEventListener("click", () => { lastLink = link; });
  const name = el("h3", null, "name");
  name.append(link);
  return name;
}

function metaLine(site) {
  const p = el("p", `${countyOf(site)} · `, "meta");
  p.append(el("span", shortType(site.type), "type"));
  return p;
}

function dateColumn(site) {
  const p = el("p", null, "dates");
  p.append(el("span", "Added ", "sr-only"));
  if (isRange(site)) {
    p.append(el("strong", `${shortDate(site.added_after)} – ${shortDate(site.added)}`, "range"), " ");
  } else {
    if (site.added_how === "estimated") p.append(el("span", "about"), " ");
    p.append(el("strong", shortDate(site.added), "added"), " ");
  }
  if (site.event_date) {
    p.append(el("span", eventWord(site)), " ",
      el(openedLongBefore(site) ? "strong" : "span", shortMonth(site.event_date), "opened"));
  }
  return p;
}

function renderRow(site) {
  const li = el("li", null, "site");
  li.append(siteLink(site), dateColumn(site), el("p", placeOf(site), "place"),
    metaLine(site));
  return li;
}

// One card per month, newest first. Sites with only a date range go last.
function renderList(shown) {
  const groups = new Map();
  for (const s of [...shown.filter((s) => !isRange(s)), ...shown.filter(isRange)]) {
    const heading = isRange(s) ? `Added between ${rangeText(s)}` : monthName(s.added);
    if (!groups.has(heading)) groups.set(heading, []);
    groups.get(heading).push(s);
  }
  $("list").replaceChildren(...[...groups].flatMap(([heading, sites]) => {
    const ol = el("ol", null, "rows");
    ol.setAttribute("role", "list");
    ol.append(...sites.map(renderRow));
    const note = isRange(sites[0])
      ? [el("p", "Exact day unknown, so these sit below the dated ones.", "note")] : [];
    return [el("h2", heading), ...note, ol];
  }));
  firstShown = groups.size ? [...groups.values()][0][0].id : null;
}

function showNotice(title, text, button, onClick) {
  $("notice").hidden = false;
  $("notice-title").textContent = title;
  $("notice-text").textContent = text;
  $("notice-button").hidden = !button;
  $("notice-button").textContent = button || "";
  $("notice-button").onclick = onClick;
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
  const days = filter.all ? data.list_days : data.home_days;

  $("period").replaceChildren(...[false, true].map((all) =>
    choice(`Last ${all ? data.list_days : data.home_days} days`, null,
      filter.all === all, () => update({ all }, "period"))));

  $("types").replaceChildren(...TYPES.map(([type, label]) =>
    choice(label, period.filter((s) => !type || s.type === type).length,
      filter.type === type, () => update({ type }, "types"))));

  // Most new sites first, but the chosen county sits next to "All counties" so it
  // can't end up out of sight.
  const ordered = [...counties].sort((a, b) => (b[0] === filter.county) - (a[0] === filter.county)
    || b[1] - a[1] || a[0].localeCompare(b[0]));
  const more = el("button", null, "more");
  more.type = "button";
  more.addEventListener("click", () => { allCounties = !allCounties; fitCounties(); });
  $("counties").replaceChildren(
    choice("All counties", null, !filter.county, () => update({ county: "" }, "counties")),
    ...ordered.map(([county, n]) =>
      choice(countyLabel(county), n, filter.county === county, () => update({ county }, "counties"))),
    more);
  $("counties").scrollLeft = 0;
  $("county-heading").textContent = `${counties.size} ${counties.size === 1 ? "county" : "counties"} with new sites`;
  $("county-section").hidden = counties.size === 0;

  const what = filter.type ? shortType(filter.type) + " " : "";
  const where = filter.county ? ` in ${countyName(filter.county)}` : "";
  $("summary").textContent = shown.length
    ? `${shown.length} new ${what}${shown.length === 1 ? "site" : "sites"}${where}, newest first`
    : `No new ${what}sites in the last ${days} days`;

  // Nothing at all in this period: say so in place of filters that can't help.
  $("filters").hidden = period.length === 0;
  $("notice").hidden = true;
  if (!period.length) {
    const since = asDate(data.snapshot);
    since.setDate(since.getDate() - days);
    const day = since.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    showNotice(`Nothing new since ${day}`,
      `No LUST or Cleanup Program cases were added to GeoTracker in the last ${days} days.`,
      filter.all ? null : `Show the last ${data.list_days} days`,
      () => update({ all: true }, "period"));
  }

  renderList(shown);
  fitCounties();
}

// Where the county buttons wrap, keep them to two rows until "Show all" is
// pressed. On phones style.css puts them in one row that scrolls sideways.
function fitCounties() {
  const box = $("counties");
  const more = box.lastElementChild;
  if (!more) return;
  const buttons = [...box.children].slice(0, -1);
  for (const b of buttons) b.hidden = false;
  more.hidden = true;
  if (getComputedStyle(box).flexWrap === "nowrap") return;
  const tops = [...new Set(buttons.map((b) => b.offsetTop))];
  if (tops.length <= 2) return;

  more.hidden = false;
  more.textContent = allCounties ? "Show fewer" : `Show all ${buttons.length - 1}`;
  more.setAttribute("aria-expanded", allCounties);
  if (allCounties) return;
  while (more.offsetTop > tops[1]) buttons.pop().hidden = true;
}

// Re-render replaces the buttons, so put focus back on the one that was pressed.
function update(change, group) {
  filter = { ...filter, ...change };
  renderHome();
  showView();
  if (group) $(group).querySelector("[aria-pressed=true]").focus({ preventScroll: true });
}

// ---------- details ----------

function fact(list, label, value, note) {
  const row = el("div");
  const dd = el("dd");
  dd.append(value);
  if (note) dd.append(el("span", note, "note"));
  row.append(el("dt", label), dd);
  $(list).append(row);
}

function lines(items) {
  const ul = el("ul");
  ul.setAttribute("role", "list");
  ul.append(...items.map((item) => el("li", item)));
  return ul;
}

// Long backgrounds start shortened, with a button to read the rest.
function historyNode(text) {
  if (text.length <= HISTORY_PREVIEW * 1.25) return text;
  const box = el("div");
  const cut = text.lastIndexOf(" ", HISTORY_PREVIEW);
  const body = el("p", text.slice(0, cut > 0 ? cut : HISTORY_PREVIEW) + "…");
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
  for (const part of ["detail-type", "detail-address", "detail-place", "detail-missing"]) {
    $(part).textContent = "";
  }
  $("detail-key").replaceChildren();
  $("detail-facts").replaceChildren();
  $("detail-link").href = PROFILE_URL + encodeURIComponent(id);

  // An old bookmark or shared link, after the site has left the list.
  if (!site) {
    $("detail-name").textContent = "No longer on the new sites list";
    $("detail-address").textContent = `Case ${id} may have closed or been added more than ${data.list_days} days ago.`;
    return;
  }

  $("detail-type").textContent = site.type === "LUST Cleanup Site"
    ? "LUST cleanup site · leaking underground tank" : site.type;
  $("detail-name").textContent = site.name;
  $("detail-address").textContent = site.addr || "";
  $("detail-place").textContent = [site.city, countyOf(site)].filter(Boolean).join(" · ");

  if (site.event_date) fact("detail-key", `Case ${eventWord(site)}`, fullDate(site.event_date));
  fact("detail-key", "Added to GeoTracker", addedLabel(site), isRange(site) ? "Exact day unknown" : null);
  fact("detail-key", "Status", site.status, site.status_date ? `since ${fullDate(site.status_date)}` : null);

  const missing = [];
  if (site.lead_agency) fact("detail-facts", "Lead agency", agencyLabel(site.lead_agency));
  else missing.push("lead agency");
  if (site.contaminants) fact("detail-facts", "Contaminants", lines(site.contaminants.split(", ")));
  else missing.push("contaminants");
  if (site.history) fact("detail-facts", "Background", historyNode(site.history));
  else missing.push("background");
  fact("detail-facts", "Case ID", site.id);

  // The case is on GeoTracker; only these fields are blank in the download.
  if (missing.length) {
    const names = new Intl.ListFormat("en-US").format(missing);
    const verb = missing.length > 1 || missing[0] === "contaminants" ? "aren’t" : "isn’t";
    $("detail-missing").textContent =
      `${names[0].toUpperCase()}${names.slice(1)} ${verb} in the state’s download. Check the full record.`;
  }
}

// ---------- which view ----------

function siteInAddress() {
  const match = location.hash.match(/^#site=(.+)$/);
  if (!match) return null;
  try { return decodeURIComponent(match[1]); } catch { return match[1]; }
}

const isSearching = () => searchable($("search").value).replaceAll(" ", "").length >= 2;

// Wide: the search box sits in the header and its results replace the list.
// Narrow: the search box and results sit below the list.
function placeSearch() {
  const field = $("search-field");
  const home = wide.matches ? $("top") : $("search-section");
  if (field.parentElement !== home) {
    const hadFocus = document.activeElement === $("search");
    if (wide.matches) home.append(field); else home.prepend(field);
    if (hadFocus) $("search").focus({ preventScroll: true });
  }
  document.body.classList.toggle("searching", isSearching());   // see "two panes" in style.css
  fitCounties();
}

function showView() {
  const asked = siteInAddress();
  const id = asked || (wide.matches ? firstShown : null);
  const alone = Boolean(id) && !wide.matches;   // details cover the whole screen
  const wasAlone = document.body.classList.contains("detail-only");

  if (alone && !wasAlone) homeScroll = window.scrollY;
  if (id && id !== openSite) {
    renderDetail(id);
    $("detail").scrollTop = 0;
  }
  openSite = id;
  document.body.classList.toggle("detail-only", alone);
  $("detail").hidden = !id;
  // On a narrow screen the name is the only title showing.
  $("detail-name").setAttribute("aria-level", alone ? 1 : 2);
  document.title = asked ? `${$("detail-name").textContent} – New Cleanup Sites` : "New Cleanup Sites";
  for (const link of document.querySelectorAll("a[data-id]")) {
    if (wide.matches && link.dataset.id === id) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
  placeSearch();

  if (alone && !wasAlone) {
    window.scrollTo(0, 0);
    $("detail-name").focus({ preventScroll: true });
  } else if (!alone && wasAlone && !wide.matches) {
    // Back from details: same place in the list, with the same site in focus.
    window.scrollTo(0, homeScroll);
    if (lastLink?.isConnected) lastLink.focus({ preventScroll: true });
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
  const li = el("li", null, "site result");
  const isNew = data && data.sites.some((s) => s.id === site.id);
  const name = siteLink(site);
  li.append(name);
  // Only new sites have details here. The rest open on GeoTracker.
  if (!isNew) {
    const link = name.firstChild;
    delete link.dataset.id;
    link.href = PROFILE_URL + encodeURIComponent(site.id);
    link.target = "_blank";
    link.rel = "noopener";
    link.setAttribute("aria-label",
      [site.name, placeOf(site), "GeoTracker profile, opens in a new tab"].filter(Boolean).join(", "));
  }
  li.append(el("p", placeOf(site), "place"),
    metaLine(site),
    el("p", site.status, "meta"));
  if (!isNew) li.append(el("p", "GeoTracker profile", "go"));
  return li;
}

async function runSearch() {
  const typed = $("search").value;
  const words = searchable(typed).split(" ").filter(Boolean);
  placeSearch();
  if (!isSearching()) {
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
  if (data) showView();                     // marks the open site if it's among them
}

// ---------- start ----------

async function init() {
  placeSearch();
  $("search").addEventListener("input", runSearch);
  $("search-jump").addEventListener("click", (event) => {
    event.preventDefault();
    $("search-section").scrollIntoView();
    $("search").focus({ preventScroll: true });
  });
  wide.addEventListener("change", () => (data ? showView() : placeSearch()));

  try {
    const res = await fetch(NEW_URL, { cache: "no-cache" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    data = await res.json();
  } catch (err) {
    $("as-of").textContent = "California";
    showNotice("Couldn’t load the new sites", "Check your connection and try again.",
      "Reload", () => location.reload());
    console.error(err);
    return;
  }

  $("as-of").textContent = `California · Data as of ${fullDate(data.snapshot)}`;
  $("search-label").textContent = `Search all ${data.active_count.toLocaleString()} active cases`;
  $("dashboard").hidden = false;
  window.addEventListener("hashchange", showView);
  window.addEventListener("resize", fitCounties);
  renderHome();
  showView();
}

init();
