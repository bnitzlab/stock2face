"use strict";

const faces = document.getElementById("faces");
const details = document.getElementById("details");
const picker = document.getElementById("picker");
const search = document.getElementById("search");
const results = document.getElementById("results");
const logoSources = Object.fromEntries(
  Array.from(document.querySelectorAll("link[data-symbol]"), (link) => [link.dataset.symbol, link.href]),
);
const selected = Object.keys(logoSources);
const companies = new Map(listings);
let market = JSON.parse(document.getElementById("market-data").textContent);
let detailSymbol;

function formatDate(value) {
  return new Date(value).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

function updateTimestamp() {
  document.getElementById("market-time").textContent =
    `Price and volume · ${formatDate(market.date)} · ${market.time} ET`;
  document.getElementById("interest-time").textContent =
    `Short interest · ${formatDate(market.shortInterestDate)}`;
  document.getElementById("as-of").hidden = false;
}

async function refreshMarket() {
  if (document.hidden) return;
  try {
    const minute = Math.floor(Date.now() / 60000);
    const response = await fetch(`market.json?v=${minute}`, { cache: "no-store" });
    if (!response.ok) return;
    const next = await response.json();
    if (!next.date || !next.time || !next.shortInterestDate || !next.faces) return;
    const priceTime = next.date + next.time;
    const currentTime = market.date + market.time;
    if (priceTime < currentTime || next.shortInterestDate < market.shortInterestDate) return;
    if (priceTime === currentTime && next.shortInterestDate === market.shortInterestDate) return;
    market = next;
    updateTimestamp();
    selected.forEach((_, index) => renderFace(index));
    if (details.open) {
      const readings = market.faces[detailSymbol];
      if (readings) showDetails(detailSymbol, readings);
      else details.close();
    }
  } catch {
    // A network failure leaves the last good readings and their timestamp visible.
  }
}

// Daily percentage change, volume relative to usual, short interest as a percent of float.
// Simulated observations stay fixed when a stock is selected again.
const examples = {
  NVDA: [-4, 1.7, 1.44],
  TSLA: [0, 3, 2.24],
  ANT: [0, 0.5, 12.8],
  SPCX: [3.7, 1, 5.17],
  AAPL: [3, 1, 3.5],
  MSFT: [0, 0.5, 1],
  AMZN: [4.5, 0.7, 6.6],
  GOOGL: [-1.9, 1.4, 3.2],
  META: [0.9, 2.4, 1.65],
  AMD: [-3.5, 0.48, 5.3],
  NFLX: [5.4, 1.95, 8.5],
  AVGO: [-2.4, 2.3, 5.1],
};

function sample(symbol) {
  if (Object.hasOwn(examples, symbol)) return examples[symbol];
  let seed = 2166136261;
  for (const ch of symbol) seed = Math.imul(seed ^ ch.charCodeAt(0), 16777619);
  function random() {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 4294967296;
  }
  const shortInterest = 0.5 + 10 * random() ** 2;
  const change = (random() - 0.5) * 10;
  const volume = Math.exp((random() - 0.5) * 2.2);
  return [change, volume, shortInterest];
}

function faceColour(shortInterest) {
  const clipped = Math.max(0, Math.min(8, shortInterest));
  const [low, high] = clipped <= 3 ? ["--pale", "--lavender"] : ["--lavender", "--violet"];
  const percent = clipped <= 3 ? (clipped / 3) * 100 : (clipped - 3) * 20;
  return `color-mix(in srgb, var(${low}), var(${high}) ${percent.toFixed(1)}%)`;
}

function portrait(change, volume, shortInterest) {
  const curve = Math.abs(change) < 0.2 ? 0 : 15.7 * Math.tanh(change / 2.9);
  const edge = (104 - curve * 0.53).toFixed(1);
  const center = (104 + curve * 1.63).toFixed(1);
  const radius = 9.25 + 5.4 * Math.tanh(Math.log(volume) * 1.65);
  const eye = (x) => `
    <path stroke-width="4.1" d="M${x - 12} 37q12 -6 24 0"/>
    <ellipse cx="${x}" cy="60" rx="${(radius * 1.04).toFixed(2)}" ry="${radius.toFixed(2)}" fill="white"/>
    <circle cx="${x}" cy="60" r="${(2 + radius * 0.23).toFixed(2)}" stroke="none" fill="currentColor"/>`;

  return `<svg class="face" aria-hidden="true" viewBox="0 0 132 144" fill="none"
      stroke="currentColor" stroke-width="2.65" stroke-linecap="round" stroke-linejoin="round">
    <g fill="${faceColour(shortInterest)}">
      <path d="M17 64C-1 55 0 86 19 89M115 64C133 55 132 86 113 89"/>
      <path d="M66 5C101 5 119 28 118 64C117 103 96 138 66 138S15 103 14 64C13 28 31 5 66 5Z"/>
    </g>
    ${eye(43)}
    ${eye(89)}
    <path d="M65 67L59 84Q64 87.5 72 85" stroke-width="2.55"/>
    <path d="M44 ${edge} Q66 ${center} 88 ${edge}" stroke-width="4.35"/>
  </svg>`;
}

function describe(change, volume, shortInterest) {
  const move = Math.abs(change) < 0.2 ? "flat" : change > 0 ? "up" : "down";
  const activity = volume < 0.8 ? "below average" : volume > 1.2 ? "above average" : "typical";
  return `${move}, ${activity} volume, short interest ${shortInterest.toFixed(2)}% of float`;
}

const caret = `<svg aria-hidden="true" viewBox="0 0 20 20" fill="none" stroke="currentColor"
  stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 5 5 5-5"/></svg>`;

const pngLogos = new Set(["CMCSA", "FANG", "MDLN", "ORLY", "PDD", "VRTX", "XEL"]);

function companyLogo(symbol) {
  const key = symbol === "GOOG" ? "GOOGL" : symbol;
  const logo = new Image();
  logo.className = "company-logo";
  logo.alt = "";
  logo.onerror = () => logo.remove();
  logo.src = logoSources[key] || `assets/logos/${key}.${pngLogos.has(key) ? "png" : "svg"}`;
  return logo;
}

function showDetails(symbol, [change, volume, shortInterest]) {
  detailSymbol = symbol;
  const thumbnail = document.getElementById("thumbnail");
  thumbnail.innerHTML = portrait(change, volume, shortInterest);
  thumbnail.append(companyLogo(symbol));
  document.getElementById("stock-name").textContent = companies.get(symbol);
  document.getElementById("stock-symbol").textContent = market ? symbol : `${symbol} · Demo`;
  document.getElementById("change").textContent = new Intl.NumberFormat("en-US", {
    style: "percent",
    signDisplay: "exceptZero",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(change / 100);
  document.getElementById("volume").textContent = `${volume.toFixed(2)}×`;
  document.getElementById("short-interest").textContent = `${shortInterest.toFixed(2)}%`;
  if (!details.open) details.showModal();
}

function renderFace(index) {
  const symbol = selected[index];
  const readings = market ? market.faces[symbol] : sample(symbol);
  const stock = faces.children[index] || document.createElement("div");
  if (!stock.isConnected) {
    stock.className = "stock";
    stock.innerHTML = `<button class="stage" aria-haspopup="dialog"></button>
      <button class="ticker" aria-haspopup="dialog"></button>`;
    faces.append(stock);
  }
  const [face, ticker] = stock.children;
  face.disabled = !readings;
  const name = `${symbol} (${companies.get(symbol)})`;
  if (readings) {
    face.setAttribute("aria-label", `Show data for ${name}`);
    face.setAttribute("aria-description", describe(...readings));
    face.innerHTML = portrait(...readings);
    face.onclick = () => showDetails(symbol, readings);
  } else {
    face.innerHTML = '<span class="missing">Insufficient data</span>';
    face.removeAttribute("aria-label");
    face.removeAttribute("aria-description");
    face.onclick = null;
  }
  if (ticker.textContent !== symbol) {
    ticker.setAttribute("aria-label", `Replace ${name}`);
    ticker.innerHTML = caret;
    ticker.prepend(companyLogo(symbol), symbol);
    ticker.onclick = () => openPicker(index);
  }
}

// Ignore punctuation and spaces so Space X finds SpaceX.
function normalize(text) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "");
}

const aliases = {
  META: "Facebook",
  MSTR: "MicroStrategy",
  SPCX: "Space Exploration Technologies",
  GOOG: "Google",
  GOOGL: "Google",
};
const directory = listings.map(([symbol, name]) => ({
  symbol,
  name: normalize(name),
  alias: normalize(aliases[symbol] || ""),
}));

function findStocks(text) {
  if (!text.trim())
    return [...companies.keys()].sort((a, b) => selected.includes(a) - selected.includes(b));
  const q = normalize(text);
  if (!q) return [];
  const buckets = [[], [], [], [], [], []];
  for (const { symbol, name, alias } of directory) {
    if (symbol === q) buckets[0].push(symbol);
    else if (name === q || alias === q) buckets[1].push(symbol);
    else if (name.startsWith(q) || alias.startsWith(q)) buckets[2].push(symbol);
    else if (symbol.startsWith(q)) buckets[3].push(symbol);
    else if (name.includes(q) || alias.includes(q)) buckets[4].push(symbol);
    else if (symbol.includes(q)) buckets[5].push(symbol);
  }
  return buckets.flat();
}

let editing;

function updateResults() {
  const matches = findStocks(search.value);
  const fragment = document.createDocumentFragment();
  for (const symbol of matches) {
    const row = document.createElement("button");
    const ticker = document.createElement("b");
    const name = document.createElement("span");
    row.className = "result";
    row.dataset.ticker = symbol;
    ticker.textContent = symbol;
    name.textContent = companies.get(symbol);
    row.append(ticker, name);
    if (selected.includes(symbol)) {
      row.disabled = true;
      row.insertAdjacentHTML(
        "beforeend",
        `<svg aria-hidden="true" viewBox="0 0 20 20" fill="none"
        stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="m3.5 10 4 4L17 5"/></svg>`,
      );
    }
    fragment.append(row);
  }
  if (!matches.length) {
    const empty = document.createElement("p");
    empty.id = "empty";
    empty.textContent = "No matches in the Nasdaq-100";
    fragment.append(empty);
  }
  results.replaceChildren(fragment);
  results.scrollTop = 0;
}

function openPicker(index) {
  editing = index;
  document.getElementById("title").textContent = `Replace ${selected[index]}`;
  search.value = "";
  updateResults();
  picker.showModal();
  search.focus();
}

function choose(row) {
  if (!row || row.disabled) return;
  selected[editing] = row.dataset.ticker;
  renderFace(editing);
  picker.close();
}

document.getElementById("shuffle").onclick = () => {
  const pool = [...companies.keys()].filter(
    (symbol) => !selected.includes(symbol) && (!market || market.faces[symbol]),
  );
  if (pool.length < selected.length) return;
  selected.forEach((_, index) => {
    const pick = Math.floor(Math.random() * pool.length);
    selected[index] = pool.splice(pick, 1)[0];
    renderFace(index);
  });
};

for (const dialog of [picker, details]) {
  dialog.querySelector(".close").onclick = () => dialog.close();
  dialog.addEventListener("click", (event) => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (
      event.clientX < box.left ||
      event.clientX > box.right ||
      event.clientY < box.top ||
      event.clientY > box.bottom
    )
      dialog.close();
  });
}
picker.addEventListener("close", () => {
  faces.children[editing].querySelector(".ticker").focus({ preventScroll: true });
});
results.onclick = (event) => choose(event.target.closest(".result"));
search.oninput = updateResults;
picker.addEventListener("keydown", (event) => {
  if (event.isComposing) return;
  if (event.key === "Enter" && event.target === search) {
    event.preventDefault();
    if (search.value.trim()) choose(results.querySelector(".result"));
    return;
  }
  if (!["ArrowUp", "ArrowDown"].includes(event.key) || event.target.id === "close") return;
  event.preventDefault();
  const entries = [search, ...results.querySelectorAll(".result:enabled")];
  const next = entries.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : -1);
  entries[Math.max(0, Math.min(entries.length - 1, next))].focus();
});

selected.forEach((_, index) => renderFace(index));
if (market) updateTimestamp();
if (market?.time && location.protocol !== "file:") {
  // Keep the first render independent of the remaining logos.
  fetch("assets/logos.json", { priority: "low" })
    .then((response) => response.json())
    .then((logos) => Object.assign(logoSources, logos))
    .catch(() => {}); // Individual files still work if the bundle is unavailable.
  refreshMarket();
  setInterval(refreshMarket, 60000);
  document.addEventListener("visibilitychange", refreshMarket);
}
