// The moon turns through its 28 phases (01 new, 15 full), starting from tonight's.
(() => {
	const synodic = 29.530588853;
	const knownNew = Date.UTC(2000, 0, 6, 18, 14) / 864e5;
	const age = (((Date.now() / 864e5 - knownNew) % synodic) + synodic) % synodic;
	const tonight = Math.min(27, Math.floor((age / synodic) * 28));
	const srcs = Array.from({ length: 28 }, (_, i) => `/assets/moon/${String(i + 1).padStart(2, '0')}.png`);
	const icon = document.getElementById('moon-icon');
	const moons = document.querySelectorAll('img.moon');

	const show = (i) => {
		icon.href = srcs[i];
		for (const img of moons) img.src = srcs[i];
	};
	show(tonight);

	if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
	for (const src of srcs) new Image().src = src;
	let frame = tonight;
	setInterval(() => show((frame = (frame + 1) % 28)), 200);
})();
