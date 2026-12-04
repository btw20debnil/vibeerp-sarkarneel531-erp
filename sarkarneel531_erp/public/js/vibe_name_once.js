// Item name once (Viberp): code and name are the same here. Hides the repeats that the property settings can't reach:
// the code line over the alias panel's rows, the name under item code in search suggestions, the counter's name line.
(() => {
	if (!document.getElementById("vibe-name-once-css")) {
		const st = document.createElement("style");
		st.id = "vibe-name-once-css";
		st.textContent = [
			// grid rows: never show the hidden name column
			'.grid-row [data-fieldname="item_name"] { display: none !important; }',
			// Item search suggestions: second line repeats the name
			'.awesomplete ul li p:nth-of-type(2) { display: none; }',
		].join("\n");
		document.head.appendChild(st);
	}
	// alias panel: the header repeats the first row ("actual name"); keep only the stock figure
	const fixPanel = () => {
		const p = document.getElementById("vibe-alias-panel");
		if (!p) return;
		p.querySelectorAll(":scope > div:not([data-once])").forEach((el) => {
			const spans = el.querySelectorAll(":scope > span");
			if (spans.length && el.style.fontWeight === "600") {
				el.setAttribute("data-once", "1");
				spans[0].style.display = "none";
				if (spans.length === 1) el.style.display = "none";
			}
		});
	};
	new MutationObserver(fixPanel).observe(document.body, { childList: true, subtree: true });
})();
