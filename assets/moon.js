// Show tonight's moon: frames 01 (new) to 28 (waning crescent), one per lunar day.
(() => {
	const synodic = 29.530588853;
	const knownNew = Date.UTC(2000, 0, 6, 18, 14) / 864e5;
	const age = (((Date.now() / 864e5 - knownNew) % synodic) + synodic) % synodic;
	const frame = String(Math.min(28, Math.floor((age / synodic) * 28) + 1)).padStart(2, '0');
	const src = `/assets/moon/${frame}.png`;
	document.getElementById('moon-icon').href = src;
	for (const img of document.querySelectorAll('img.moon')) img.src = src;
})();
