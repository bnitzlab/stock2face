"use strict";

const companies = new Map(listings);
let market = JSON.parse(document.getElementById("market-data").textContent);

function formatDate(value) {
  return new Date(value).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function watchMarket() {
  async function refreshMarket() {
    if (document.hidden) return;
    try {
      const minute = Math.floor(Date.now() / 60000);
      const response = await fetch(`market.json?v=${minute}`, { cache: "no-store" });
      if (!response.ok) return;
      const next = await response.json();
      if (!next.date || !next.time || next.date + next.time <= market.date + market.time) return;
      if (!listings.every(([symbol]) => validReading(next.faces?.[symbol]))) return;
      market = next;
      render();
    } catch {
      // A network failure leaves the last good readings and their timestamp visible.
    }
  }

  refreshMarket();
  setInterval(refreshMarket, 60000);
  document.addEventListener("visibilitychange", refreshMarket);
}

const pngLogos = new Set(["CMCSA", "FANG", "MDLN", "ORLY", "PDD", "VRTX", "XEL"]);

function companyLogo(symbol) {
  const logo = new Image();
  logo.className = "company-logo";
  logo.alt = "";
  logo.onerror = () => logo.remove();
  logo.src = `assets/logos/${symbol}.${pngLogos.has(symbol) ? "png" : "svg"}`;
  return logo;
}

const map = document.getElementById("heatmap");
const details = document.getElementById("details");
let selected;

function percent(change) {
  return (change > 0 ? "+" : change < 0 ? "−" : "") + Math.abs(change).toFixed(2) + "%";
}

function showDetails(stock) {
  selected = stock;
  const { symbol } = stock;
  const data = market.faces[symbol];
  const thumbnail = document.getElementById("thumbnail");
  thumbnail.innerHTML = portrait(data);
  thumbnail.append(companyLogo(symbol));
  document.getElementById("stock-name").textContent = companies.get(symbol);
  document.getElementById("stock-symbol").textContent = symbol;
  document.getElementById("change").textContent = percent(data.change);
  document.getElementById("volume").textContent = data.volume.toFixed(2) + "×";
  document.getElementById("detail-mouth").innerHTML = mouth(data.position);
  document.getElementById("position").textContent = data.position == null ? "—" : data.position.toFixed(1) + "%";
  const bar = document.getElementById("range-bar");
  bar.hidden = data.position == null;
  if (!bar.hidden) bar.style.setProperty("--price", data.position + "%");
  if (!details.open) details.showModal();
}

// Each band keeps its sectors together. The two largest sectors share
// the first band and wrap into more rows on portrait screens.
const wide = [
  ["Electronic technology", "Technology services", "Health technology"],
  ["Retail trade", "Consumer services", "Producer manufacturing"],
  ["Consumer non-durables", "Commercial services", "Communications", "Consumer durables", "Process industries"],
  ["Utilities", "Transportation", "Industrial services", "Distribution services", "Energy minerals", "Finance"],
];
const portraitRows = [
  ["Electronic technology", "Technology services"],
  ["Health technology", "Commercial services"],
  ["Retail trade", "Utilities"],
  ["Consumer services", "Consumer non-durables"],
  ["Producer manufacturing", "Communications", "Consumer durables", "Finance"],
  ["Transportation", "Industrial services", "Process industries", "Distribution services", "Energy minerals"],
];
const phone = [
  ["Electronic technology", "Technology services"],
  ["Health technology", "Finance"],
  ["Retail trade", "Communications"],
  ["Consumer services", "Utilities"],
  ["Consumer non-durables", "Consumer durables", "Transportation"],
  ["Producer manufacturing", "Commercial services", "Industrial services"],
  ["Process industries", "Distribution services", "Energy minerals"],
];

const shortNames = {
  "Consumer non-durables": "Non-durables", "Consumer durables": "Durables",
  "Commercial services": "Commercial", "Communications": "Comms",
  "Transportation": "Transport", "Industrial services": "Industrial",
  "Process industries": "Process", "Distribution services": "Distribution",
  "Energy minerals": "Energy", "Producer manufacturing": "Manufacturing",
};

const stocks = [];
function createSector(name) {
  const section = document.createElement("section");
  const title = document.createElement("h2");
  title.textContent = name;
  section.setAttribute("aria-label", name);
  const grid = document.createElement("div");
  grid.className = "stocks";
  section.append(title, grid);
  for (const symbol of sectors[name]) {
    const button = document.createElement("button");
    button.setAttribute("aria-haspopup", "dialog");
    const ticker = document.createElement("span");
    ticker.textContent = symbol;
    button.append(ticker);
    const stock = { symbol, button };
    stocks.push(stock);
    button.onclick = () => showDetails(stock);
    grid.append(button);
  }
  return section;
}

const groups = new Map(Object.keys(sectors).map(name => [name, createSector(name)]));
let arrangement;
function layout() {
  const { clientWidth: w, clientHeight: h } = map;
  if (!w || !h) return;
  const rows = w / h >= 1.4 ? wide : w / h < .72 ? phone : portraitRows;
  const lines = rows === wide ? 3 : rows === phone ? 5 : 4;
  if (rows !== arrangement) {
    arrangement = rows;
    const focused = map.contains(document.activeElement) ? document.activeElement : null;
    map.replaceChildren();
    for (const [index, names] of rows.entries()) {
      const row = document.createElement("div");
      row.className = "row";
      for (const name of names) {
        const group = groups.get(name);
        const count = sectors[name].length;
        const columns = index === 0 ? Math.ceil(count / lines) : count;
        group.style.setProperty("--columns", columns);
        row.append(group);
      }
      map.append(row);
    }
    focused?.focus({ preventScroll: true });
  }

  const pitch = w / (rows === wide ? 20.6 : rows === phone ? 10.9 : 12.9);
  const caption = Math.min(14, pitch * .245, h * .022);
  const heading = Math.max(9, Math.min(17, pitch * (rows === phone ? .30 : .23), h * .026));
  const gap = Math.min(pitch * .17, h * .011);
  const lineCount = rows.length + lines - 1;
  const available = (h - rows.length * (heading * 1.2 + gap * 2.6) - (lines - 1) * gap) / lineCount;
  // Set a single size for the whole map, independent of the company and sector.
  const size = Math.min(86, pitch * .9, available - caption * 1.15 - 2);
  for (const [key, value] of Object.entries({ pitch, caption, heading, gap, size })) {
    map.style.setProperty("--" + key, value + "px");
  }
  // Use the full sector name wherever the available column width permits.
  for (const [name, section] of groups) section.firstElementChild.textContent = name;
  const compact = [...groups].filter(([name, section]) =>
    shortNames[name] && section.firstElementChild.scrollWidth > section.clientWidth);
  for (const [name, section] of compact) section.firstElementChild.textContent = shortNames[name];
}

function render() {
  document.getElementById("as-of").textContent = formatDate(market.date) + " · " + market.time + " ET";
  for (const stock of stocks) {
    const { button, symbol } = stock;
    const data = market.faces[symbol];
    button.querySelector("svg")?.remove();
    button.insertAdjacentHTML("afterbegin", portrait(data));
    button.setAttribute("aria-label", symbol + ", " + companies.get(symbol) + ", " + percent(data.change));
  }
  if (details.open) showDetails(selected);
}

// Use the same face renderer as the map, changing one feature at a time.
const guide = document.getElementById("guide");
function examples(id, key, values) {
  const scale = document.getElementById(id);
  for (const [value, label] of values) {
    const example = document.createElement("div");
    example.innerHTML = portrait({ change: 0, volume: 1, position: 50, [key]: value });
    example.append(label);
    scale.append(example);
  }
}
examples("colours", "change", [[-3, "≤ −3%"], [-1.5, "−1.5%"], [0, "0%"], [1.5, "+1.5%"], [3, "≥ +3%"]]);
examples("eyes", "volume", [[0.5, "0.5×"], [1, "1×"], [2, "2×"]]);
examples("mouths", "position", [[0, "0% · Low"], [50, "50% · Midpoint"], [100, "100% · High"]]);
document.querySelector(".key").onclick = () => guide.showModal();

for (const dialog of [details, guide]) {
  dialog.querySelector(".close").onclick = () => dialog.close();
  dialog.onclick = event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  };
}
render();
layout();
new ResizeObserver(layout).observe(map);
if (!market.snapshot && location.protocol !== "file:") watchMarket();
