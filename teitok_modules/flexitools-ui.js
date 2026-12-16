// flexitools-ui: the interface parts the flexi* tools share, so that their editors look and behave alike. Small pieces, loaded in this order:
//   flexitools-ui.js (this: elements, the toolbar, buttons, the message line, full screen, speaker colours), flexitools-ui-panel.js (a floating window),
//   flexitools-ui-keys.js (a key table and its handler), flexitools-ui-palette.js (the "actions and keys" window). Styles: flexitools-ui.css (classes fx-*).
// A tool keeps its own names (SE, TV, OE …) for what is its own, and uses FX for what every editor needs. Convention: dev/REPO-CONVENTIONS.md §16.
var FX = window.FX = window.FX || {};
(function () {
	// a DOM element with a class and a text
	FX.el = function ( tag, cls, text ) { var e = document.createElement(tag); if ( cls ) e.className = cls; if ( text !== undefined ) e.textContent = text; return e; };

	// the colours of the speakers: the same everywhere, by the order of the speakers of the document
	FX.PALETTE = ["#1f6feb", "#b8860b", "#2e7d32", "#8e24aa", "#c62828", "#00838f", "#6d4c41", "#455a64"];
	FX.color = function ( ids, id ) { var k = Math.max(0, ids.indexOf(id)); return FX.PALETTE[k % FX.PALETTE.length]; };

	// a toolbar in `app` (at the top, sticky): bar.button(label, hint, fn, opt), bar.sep(), bar.grow(), bar.link(label, href, title), bar.add(node)
	//   hint: the key, shown in the title: "Space" -> "(Space)"; opt.focus: give the focus back to the app after a click (default: yes)
	FX.bar = function ( app, opt ) {
		opt = opt || {};
		var el = FX.el("div", "fx-bar"), b = { el: el };
		b.add = function ( n ) { el.appendChild(n); return n; };
		b.button = function ( label, hint, fn, o ) {
			var x = FX.el("button", "", label); x.type = "button"; x.title = hint || "";
			if ( o && o.title ) x.title = o.title + (hint ? " (" + hint + ")" : "");
			x.addEventListener("click", function () { fn(x); if ( !o || o.focus !== false ) app.focus(); });
			return b.add(x);
		};
		b.sep = function () { return b.add(FX.el("span", "fx-sep")); };
		b.grow = function () { return b.add(FX.el("span", "fx-grow")); };
		b.link = function ( label, href, title ) { var a = FX.el("a", "", label); a.href = href; if ( title ) a.title = title; return b.add(a); };
		b.note = function () { return b.add(FX.el("span", "fx-note")); };
		if ( opt.parent !== false ) (opt.parent || app).appendChild(el);
		return b;
	};

	// the line of messages: say(text, kind) with kind error | ok | warn | info
	FX.message = function ( parent ) {
		var el = FX.el("div", "fx-msg"); if ( parent ) parent.appendChild(el);
		return { el: el, say: function ( text, kind ) { el.textContent = text || ""; el.className = "fx-msg" + (kind ? " fx-" + kind : ""); } };
	};

	// full screen for `app`: returns the button for the toolbar (null where the browser cannot), and toggle(). onChange(on) after a change; panels
	// have to live inside the full screen element to be seen, FX.panel.mount does that.
	FX.fullscreen = function ( app, onChange, say ) {
		var fn = app.requestFullscreen || app.webkitRequestFullscreen, on = function () { return (document.fullscreenElement || document.webkitFullscreenElement) === app; };
		var api = { on: on };
		api.toggle = function () {
			if ( document.fullscreenElement || document.webkitFullscreenElement ) return (document.exitFullscreen || document.webkitExitFullscreen).call(document);
			if ( !fn ) { if ( say ) say("This browser cannot show this full screen.", "error"); return; }
			var r = fn.call(app); if ( r && r.catch ) r.catch(function () { if ( say ) say("The browser did not allow full screen here.", "error"); });
		};
		if ( !fn ) return api;
		api.button = FX.el("button", "", "⛶"); api.button.type = "button"; api.button.title = "full screen on / off (F)"; api.button.setAttribute("aria-label", "full screen");
		api.button.addEventListener("click", function () { api.toggle(); });
		var changed = function () { api.button.classList.toggle("fx-pressed", on()); if ( FX.panel ) FX.panel.mountAll(on() ? app : document.body); if ( onChange ) onChange(on()); app.focus(); };
		document.addEventListener("fullscreenchange", changed); document.addEventListener("webkitfullscreenchange", changed);
		return api;
	};
})();
