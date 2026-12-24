// RG Spare: in a box on an item line, Backspace erases letters while the user is typing there (or clicked into the
// text to edit it). Once a line has been picked from the list, or on just moving into a box, Backspace goes back to the
// previous box as before (vibe_keys4.js), and also when the box is empty. This listens on window, so it is asked before that script.
(() => {
	if (window.vibe_backspace_edit) return;
	window.vibe_backspace_edit = true;

	let editing = null; // the box whose text the user is working on

	document.addEventListener("focusin", () => (editing = null), true);
	document.addEventListener("input", (e) => {
		if (e.target === document.activeElement) editing = e.target;
	}, true);
	// a second click inside the box: the user is editing its text
	document.addEventListener("mousedown", (e) => {
		if (e.target === document.activeElement) editing = e.target;
	}, true);
	// picked from the list (click or Enter)
	document.addEventListener("awesomplete-selectcomplete", () => (editing = null), true);

	window.addEventListener("keydown", (e) => {
		const t = e.target;
		if (e.key !== "Backspace" || t !== editing || !t.closest(".grid-row")) return;
		if (!t.value) return; // nothing left to erase: go back
		// keep the browser's own erase; only stop the "go back" handling
		e.stopPropagation();
	}, true);
})();
