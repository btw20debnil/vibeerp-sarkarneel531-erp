// Tally-style screen movement on item lines: the line being typed stays at one level on the screen and the page moves
// under it, so the item search list always has room below the line and the highlighted suggestion stays in view.
(() => {
	const LEVEL = 0.35; // the typed line sits at 35% of the screen height
	const GRID = ".form-grid .grid-row";

	// the element that really scrolls (in v16 desk this is .main-section, not the window)
	const scroller = (el) => {
		for (let e = el && el.parentElement; e && e !== document.body; e = e.parentElement) {
			const oy = getComputedStyle(e).overflowY;
			if ((oy === "auto" || oy === "scroll") && e.scrollHeight > e.clientHeight + 1) return e;
		}
		return null; // window
	};
	const viewTop = (sc) => (sc ? Math.max(0, sc.getBoundingClientRect().top) : 0);
	const viewBottom = (sc) => (sc ? Math.min(window.innerHeight, sc.getBoundingClientRect().bottom) : window.innerHeight);
	const move = (sc, dy) => {
		if (Math.abs(dy) < 4) return;
		if (sc) sc.scrollTop += dy;
		else window.scrollBy(0, dy);
	};

	const inGrid = (t) => t && t.matches && t.matches("input, textarea") && t.closest(GRID);

	// the open suggestion list for this input (v16 moves it out of the .awesomplete wrapper)
	const listOf = (input) => {
		const id = input.getAttribute("aria-owns") || input.getAttribute("aria-controls");
		let ul = id && document.getElementById(id);
		if (!ul && input.parentElement) ul = input.parentElement.querySelector("ul");
		if (!ul || ul.hidden || !ul.children.length || !ul.getBoundingClientRect().height) return null;
		return ul;
	};

	const keepLevel = (input) => {
		const row = input.closest(".grid-row");
		if (!row) return;
		const sc = scroller(row);
		const top = row.getBoundingClientRect().top;
		const want = window.innerHeight * LEVEL;
		if (top > want) move(sc, top - want); // only moves the page up as lines go down, like Tally
	};

	const fitList = (input) => {
		const ul = listOf(input);
		if (!ul) return;
		const sc = scroller(input.closest(".grid-row"));
		const over = ul.getBoundingClientRect().bottom - (viewBottom(sc) - 8);
		if (over > 0) {
			// make room for the list, but never push the typed line under the top bar
			const room = input.getBoundingClientRect().top - (viewTop(sc) + 70);
			move(sc, Math.min(over, Math.max(0, room)));
		}
		showHighlight(ul);
	};

	// keep the highlighted suggestion inside the list's own scroll box (without moving the page)
	const showHighlight = (ul) => {
		const li = ul.querySelector("[aria-selected='true']");
		if (!li) return;
		const r = li.getBoundingClientRect(), u = ul.getBoundingClientRect();
		if (r.top < u.top) ul.scrollTop -= u.top - r.top;
		else if (r.bottom > u.bottom) ul.scrollTop += r.bottom - u.bottom;
	};

	const later = (fn) => requestAnimationFrame(() => requestAnimationFrame(fn));

	document.addEventListener("focusin", (e) => {
		if (inGrid(e.target)) later(() => document.activeElement === e.target && keepLevel(e.target));
	});
	document.addEventListener("awesomplete-open", (e) => {
		const t = e.target;
		if (inGrid(t)) later(() => { keepLevel(t); fitList(t); });
	}, true);
	document.addEventListener("awesomplete-highlight", (e) => {
		const t = e.target;
		if (!inGrid(t)) return;
		later(() => { const ul = listOf(t); if (ul) showHighlight(ul); });
	}, true);
})();
