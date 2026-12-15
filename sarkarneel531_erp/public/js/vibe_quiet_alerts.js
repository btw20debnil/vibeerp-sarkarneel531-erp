// Quiet corner pop-ups: the small messages that slide in at the corner of the screen.
// Kept: Saved, Submitted, Cancelled, and every red (error) or orange (warning) message. Any other one is taken off
// the page the moment it appears. Dialogs that need an answer (message boxes, confirm boxes) are not touched.
(function () {
	var KEEP = /saved|submitted|cancelled|canceled/i;

	function check(node) {
		if (!node || node.nodeType !== 1) return;
		var alerts = node.matches && node.matches(".desk-alert") ? [node] : node.querySelectorAll ? node.querySelectorAll(".desk-alert") : [];
		Array.prototype.forEach.call(alerts, function (el) {
			var important = el.querySelector(".indicator.red, .indicator.orange, .indicator-pill.red, .indicator-pill.orange") ||
				/\b(red|orange)\b/.test(el.className);
			if (important || KEEP.test(el.textContent || "")) return;
			el.style.display = "none";
		});
	}

	function start() {
		var seen = new MutationObserver(function (list) {
			list.forEach(function (m) {
				Array.prototype.forEach.call(m.addedNodes, check);
			});
		});
		seen.observe(document.body, { childList: true, subtree: true });
	}

	if (document.body) start();
	else document.addEventListener("DOMContentLoaded", start);
})();
