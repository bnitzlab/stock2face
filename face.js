"use strict";

function validReading(data) {
  return Number.isFinite(data?.change) && Number.isFinite(data.volume) && data.volume >= 0 &&
    (data.position === null || (Number.isFinite(data.position) && data.position >= 0 && data.position <= 100));
}

function mouth(position) {
  if (position == null) return "";
  // Keep the curve centred at y=105 as it turns from a frown into a smile.
  const bend = (position - 50) * .18;
  const edge = (105 - bend).toFixed(2);
  const control = (105 + 3 * bend).toFixed(2);
  return `<path d="M42 ${edge} Q66 ${control} 90 ${edge}" stroke-width="4.5"/>`;
}

function portrait({ change, volume, position }) {
  const hue = change < 0 ? "var(--down)" : "var(--up)";
  const intensity = Math.min(Math.abs(change) / 3, 1);
  const colour = `color-mix(in srgb, var(--flat), ${hue} ${intensity * 100}%)`;
  const radius = 9.25 + 5.4 * Math.tanh(Math.log(volume) * 1.65);
  const eye = (x) => `
    <path stroke-width="4.1" d="M${x - 12} 37q12 -6 24 0"/>
    <ellipse cx="${x}" cy="60" rx="${(radius * 1.04).toFixed(2)}" ry="${radius.toFixed(2)}" fill="white"/>
    <circle cx="${x}" cy="60" r="${(2 + radius * 0.23).toFixed(2)}" stroke="none" fill="currentColor"/>`;

  return `<svg class="face" aria-hidden="true" viewBox="0 0 132 144" fill="none"
      stroke="currentColor" stroke-width="2.65" stroke-linecap="round" stroke-linejoin="round">
    <g fill="${colour}">
      <path d="M17 64C-1 55 0 86 19 89M115 64C133 55 132 86 113 89"/>
      <path d="M66 5C101 5 119 28 118 64C117 103 96 138 66 138S15 103 14 64C13 28 31 5 66 5Z"/>
    </g>
    ${eye(43)}
    ${eye(89)}
    <path d="M65 67L59 84Q64 87.5 72 85" stroke-width="2.55"/>
    ${mouth(position)}
  </svg>`;
}
