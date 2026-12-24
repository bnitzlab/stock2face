// Exercise the site's own SVG renderer on the local snapshot or a Pages build.
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const directory = process.argv[2] || ".";
const read = file => fs.readFileSync(path.join(directory, file), "utf8");
const page = read("index.html");
const data = JSON.parse(page.match(/id="market-data">([^<]+)<\/script>/)[1]);
if (process.argv[2]) {
  assert.deepEqual(data, JSON.parse(read("market.json")));
  assert.equal(data.snapshot, undefined);
}

const context = vm.createContext({});
for (const file of ["stocks.js", "sectors.js", "face.js"]) vm.runInContext(read(file), context);
new vm.Script(read("app.js"));
const { listings, sectors, validReading, portrait, mouth } = vm.runInContext(
  "({ listings, sectors, validReading, portrait, mouth })", context
);
const symbols = Object.values(sectors).flat().sort();
assert.equal(symbols.length, 100);
assert.deepEqual(symbols, Array.from(listings, ([symbol]) => symbol).sort());
assert.deepEqual(symbols, Object.keys(data.faces).sort());
for (const symbol of symbols) {
  const value = data.faces[symbol];
  assert.ok(validReading(value), symbol);
  const svg = portrait(value);
  assert.doesNotMatch(svg, /NaN|Infinity|undefined/);
  assert.equal(svg.match(/<ellipse /g).length, 2);
  assert.equal(svg.includes("M42 "), value.position !== null);
}

// Changing one input must leave the other features alone.
const face = (change, volume, position) => portrait({ change, volume, position });
assert.match(face(-4, 1, 100), /var\(--down\) 100%/);
assert.match(face(1.5, 1, 0), /var\(--up\) 50%/);
const eye = volume => Number(face(0, volume, 50).match(/ry="([\d.]+)"/)[1]);
assert.ok(eye(0.5) < eye(1) && eye(1) < eye(2));
assert.equal(mouth(null), "");
for (const position of [0, 50, 100]) {
  const [, edge, control] = mouth(position).match(/M42 ([\d.]+) Q66 ([\d.]+)/);
  assert.equal(Math.sign(control - edge), Math.sign(position - 50));
  assert.ok(face(-3, 2, position).includes(mouth(position)));
}
console.log(symbols.length, "faces verified across", Object.keys(sectors).length, "sectors");
