"use strict";

const faces = document.getElementById("faces");
const picker = document.getElementById("picker");
const search = document.getElementById("search");
const results = document.getElementById("results");
const selected = ["NVDA", "TSLA", "ANT", "SPCX"];
const companies = new Map(listings);

// Daily percentage change, volume relative to usual, high–low range in percent.
// Simulated observations stay fixed when a stock is selected again.
const examples = {
  NVDA: [-4, 1.7, 6],
  TSLA: [0, 3, 9],
  ANT: [0, 0.5, 1],
  SPCX: [3.7, 1, 3.8],
  AAPL: [3, 1, 3.5],
  MSFT: [0, 0.5, 1],
  AMZN: [4.5, 0.7, 6.6],
  GOOGL: [-1.9, 1.4, 3.2],
  META: [0.9, 2.4, 1.65],
  AMD: [-3.5, 0.48, 5.3],
  NFLX: [5.4, 1.95, 8.5],
  JPM: [-0.9, 1, 2.6],
  "BRK.B": [0, 0.9, 0.65],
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
  const spread = random();
  const change = (random() - 0.5) * 10;
  const volume = Math.exp((random() - 0.5) * 2.2);
  const range = Math.min(10, 0.25 + Math.abs(change) + 6 * spread ** 2);
  return [change, volume, range];
}

function faceColour(range) {
  const clipped = Math.max(0, Math.min(10, range));
  const [low, high] = clipped <= 5 ? ["--pale", "--yellow"] : ["--yellow", "--orange"];
  const percent = (clipped <= 5 ? clipped : clipped - 5) * 20;
  return `color-mix(in srgb, var(${low}), var(${high}) ${percent.toFixed(1)}%)`;
}

function portrait(change, volume, range) {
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
    <g fill="${faceColour(range)}">
      <path d="M17 64C-1 55 0 86 19 89M115 64C133 55 132 86 113 89"/>
      <path d="M66 5C101 5 119 28 118 64C117 103 96 138 66 138S15 103 14 64C13 28 31 5 66 5Z"/>
    </g>
    ${eye(43)}
    ${eye(89)}
    <path d="M65 67L59 84Q64 87.5 72 85" stroke-width="2.55"/>
    <path d="M44 ${edge} Q66 ${center} 88 ${edge}" stroke-width="4.35"/>
  </svg>`;
}

function describe(change, volume, range) {
  const move = Math.abs(change) < 0.2 ? "flat" : change > 0 ? "up" : "down";
  const activity = volume < 0.8 ? "below average" : volume > 1.2 ? "above average" : "typical";
  const span = range < 2 ? "narrow" : range < 5 ? "moderate" : "wide";
  return `${move}, ${activity} volume, ${span} day range`;
}

const caret = `<svg aria-hidden="true" viewBox="0 0 20 20" fill="none" stroke="currentColor"
  stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 5 5 5-5"/></svg>`;

function renderFace(index) {
  const symbol = selected[index];
  const readings = sample(symbol);
  const button = faces.children[index] || document.createElement("button");
  button.className = "stock";
  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-label", `Replace ${symbol} (${companies.get(symbol)})`);
  button.setAttribute("aria-description", describe(...readings));
  button.innerHTML = `<span class="stage">${portrait(...readings)}</span><span class="ticker">${caret}</span>`;
  button.querySelector(".ticker").prepend(symbol);
  button.onclick = () => openPicker(index);
  if (!button.isConnected) faces.append(button);
}

// Ignore punctuation and spaces so BRK-B finds BRK.B and Space X finds SpaceX.
function normalize(text) {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "");
}

const popular =
  "NVDA TSLA ANT SPCX AAPL MSFT AMZN GOOGL META AMD GME NFLX JPM BRK.B AVGO WMT DIS PLTR COST ORCL IBM BAC KO V MA LLY XOM NKE".split(
    " ",
  );
const aliases = {
  META: "Facebook",
  TSM: "TSMC",
  MSTR: "MicroStrategy",
  SPCX: "Space Exploration Technologies",
  GOOG: "Google",
  GOOGL: "Google",
};
const directory = [...new Set([...popular, ...companies.keys()])]
  .filter((symbol) => companies.has(symbol))
  .map((symbol) => ({
    symbol,
    code: normalize(symbol),
    name: normalize(companies.get(symbol)),
    alias: normalize(aliases[symbol] || ""),
  }));

function findStocks(text) {
  const raw = text.trim().toUpperCase().replace(/^\$/, "");
  const q = normalize(raw);
  const buckets = [[], [], [], [], [], [], []];
  for (const { symbol, code, name, alias } of directory) {
    if (!raw) buckets[selected.includes(symbol) ? 6 : 0].push(symbol);
    else if (symbol === raw) buckets[0].push(symbol);
    else if (!q) continue;
    else if (code === q || name === q || alias === q) buckets[1].push(symbol);
    else if (name.startsWith(q) || alias.startsWith(q)) buckets[2].push(symbol);
    else if (code.startsWith(q)) buckets[3].push(symbol);
    else if (name.includes(q) || alias.includes(q)) buckets[4].push(symbol);
    else if (code.includes(q)) buckets[5].push(symbol);
  }
  return buckets.flat();
}

let editing;
let matches = [];
let shown = 0;

// Search the full directory, but only add more rows as the user scrolls.
function appendResults() {
  const fragment = document.createDocumentFragment();
  const limit = Math.min(shown + 60, matches.length);
  while (shown < limit) {
    const symbol = matches[shown++];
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
  results.append(fragment);
}

function updateResults() {
  matches = findStocks(search.value);
  shown = 0;
  results.replaceChildren();
  results.scrollTop = 0;
  if (matches.length) return appendResults();
  const empty = document.createElement("p");
  empty.id = "empty";
  empty.textContent = "No matches";
  results.append(empty);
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

document.getElementById("close").onclick = () => picker.close();
picker.addEventListener("click", (event) => {
  if (event.target !== picker) return;
  const box = picker.getBoundingClientRect();
  if (
    event.clientX < box.left ||
    event.clientX > box.right ||
    event.clientY < box.top ||
    event.clientY > box.bottom
  )
    picker.close();
});
picker.addEventListener("close", () => faces.children[editing].focus({ preventScroll: true }));
results.onclick = (event) => choose(event.target.closest(".result"));
results.addEventListener("scroll", () => {
  if (
    shown < matches.length &&
    results.scrollTop + results.clientHeight >= results.scrollHeight - 320
  )
    appendResults();
});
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
  if (
    event.key === "ArrowDown" &&
    event.target === results.lastElementChild &&
    shown < matches.length
  )
    appendResults();
  const entries = [search, ...results.querySelectorAll(".result:enabled")];
  const next = entries.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : -1);
  entries[Math.max(0, Math.min(entries.length - 1, next))].focus();
});

selected.forEach((_, index) => renderFace(index));
