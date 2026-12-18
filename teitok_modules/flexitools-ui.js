// flexitools-ui: the interface parts the flexi* tools share, so that their editors look and behave alike. Small pieces, loaded in this order:
//   flexitools-ui.js (this: elements, the toolbar, buttons, the message line, full screen, speaker colours), flexitools-ui-panel.js (a floating window),
//   flexitools-ui-keys.js (a key table and its handler), flexitools-ui-palette.js (the "actions and keys" window), flexitools-ui-menu.js (a list of choices under a place: FX.menu). Styles: flexitools-ui.css (classes fx-*).
// A tool keeps its own names (SE, TV, OE …) for what is its own, and uses FX for what every editor needs. Convention: dev/REPO-CONVENTIONS.md §16.
var FX = window.FX = window.FX || {};
(function () {
	// a DOM element with a class and a text
	FX.el = function ( tag, cls, text ) { var e = document.createElement(tag); if ( cls ) e.className = cls; if ( text !== undefined ) e.textContent = text; return e; };

	// a hover hint on an element: FX.tip's data-tip where flexitools-ui-tip.js is loaded (convention §18), else the title attribute
	FX.hint = function ( e, text ) {
		if ( !text ) { e.removeAttribute("data-tip"); e.removeAttribute("title"); return e; }
		if ( window.FX && FX.tip ) e.setAttribute("data-tip", text); else e.title = text;
		return e;
	};

	// the colours of the speakers: the same everywhere, by the order of the speakers of the document
	FX.PALETTE = ["#1f6feb", "#b8860b", "#2e7d32", "#8e24aa", "#c62828", "#00838f", "#6d4c41", "#455a64"];
	FX.color = function ( ids, id ) { var k = Math.max(0, ids.indexOf(id)); return FX.PALETTE[k % FX.PALETTE.length]; };

	// the state of a unit (a token, a cell) in a review or an edit: the same colours in every tool. FX.STATES: name -> [label, class]
	//   open: nothing decided yet · queued: waiting for a decision · decided: settled by hand · agree: nothing to decide · changed: edited, not saved · error: wrong · linked: has a link to the other side (alignment) · selected: picked · reviewed: a person has looked (FX.review) · doubtful: a reason to look, not yet looked at
	FX.STATES = { open: "open", queued: "queued", decided: "decided", agree: "agree", changed: "changed", error: "error", linked: "linked", selected: "selected", reviewed: "reviewed", doubtful: "doubtful" };
	// a token as a coloured chip: FX.token(form, { state, sub (small text under it), current, title, onclick, mark (text before the form), markClass })
	FX.token = function ( form, o ) {
		o = o || {};
		var t = FX.el("span", "fx-tok" + (o.state && FX.STATES[o.state] ? " fx-tok-" + o.state : "") + (o.current ? " fx-cur" : ""));
		if ( o.title ) FX.hint(t, o.title);
		if ( o.mark ) t.appendChild(FX.el("b", "fx-tok-mark" + (o.markClass ? " " + o.markClass : ""), o.mark));
		t.appendChild(document.createTextNode(form));
		if ( o.sub !== undefined && o.sub !== "" ) t.appendChild(FX.el("small", "", o.sub));
		if ( o.onclick ) t.addEventListener("click", o.onclick);
		return t;
	};

	// a plain table: FX.table(["a", "b"], [[1, 2], ...]); numbers and the like are shown as text
	FX.table = function ( head, rows ) {
		var t = FX.el("table", "fx-table"), h = FX.el("tr");
		head.forEach(function ( c ) { h.appendChild(FX.el("th", "", c)); }); t.appendChild(h);
		rows.forEach(function ( r ) { var tr = FX.el("tr"); r.forEach(function ( c ) { tr.appendChild(FX.el("td", "", String(c))); }); t.appendChild(tr); });
		return t;
	};

	// a toolbar in `app` (at the top, sticky): bar.button(label, hint, fn, opt), bar.sep(), bar.grow(), bar.link(label, href, title), bar.add(node)
	//   hint: the key, shown in the title: "Space" -> "(Space)"; opt.focus: give the focus back to the app after a click (default: yes)
	FX.bar = function ( app, opt ) {
		opt = opt || {};
		var el = FX.el("div", "fx-bar"), b = { el: el };
		b.add = function ( n ) { el.appendChild(n); return n; };
		b.button = function ( label, hint, fn, o ) {
			var x = FX.el("button", "", label); x.type = "button"; FX.hint(x, hint || "");
			if ( o && o.title ) FX.hint(x, o.title + (hint ? " (" + hint + ")" : ""));
			x.addEventListener("click", function () { fn(x); if ( !o || o.focus !== false ) app.focus(); });
			return b.add(x);
		};
		b.sep = function () { return b.add(FX.el("span", "fx-sep")); };
		b.grow = function () { return b.add(FX.el("span", "fx-grow")); };
		b.link = function ( label, href, title ) { var a = FX.el("a", "", label); a.href = href; if ( title ) FX.hint(a, title); return b.add(a); };
		b.note = function () { return b.add(FX.el("span", "fx-note")); };
		// a choice from a list: options [[value, label], ...]; onchange(value). Returns the select
		b.select = function ( options, value, onchange, title ) {
			var s = FX.el("select"); if ( title ) FX.hint(s, title);
			options.forEach(function ( o ) { var x = FX.el("option", "", o[1]); x.value = o[0]; if ( o[0] === value ) x.selected = true; s.appendChild(x); });
			s.addEventListener("change", function () { onchange(s.value); app.focus(); });
			return b.add(s);
		};
		// a button that is pressed or not: fn(on); title: what it says on hover (with the key); returns the button, with .set(on)
		b.toggle = function ( label, hint, fn, on, title ) {
			var x = b.button(label, hint, function () { x.set(!x.classList.contains("fx-pressed")); fn(x.classList.contains("fx-pressed")); }, title ? { title: title } : undefined);
			x.set = function ( v ) { x.classList.toggle("fx-pressed", !!v); }; x.set(on);
			return x;
		};
		if ( opt.parent !== false ) (opt.parent || app).appendChild(el);
		return b;
	};

	// the line of messages: say(text, kind) with kind error | ok | warn | info
	FX.message = function ( parent ) {
		var el = FX.el("div", "fx-msg"); if ( parent ) parent.appendChild(el);
		var m = { el: el, say: function ( text, kind ) { el.textContent = text || ""; el.className = "fx-msg" + (kind ? " fx-" + kind : ""); } };
		// something that takes a moment (a server that is busy): after `delay` ms the line says what is under way, with a spinner, so that a key press is seen to have been taken;
		// `app`, when given, shows the waiting cursor. Returns the function that ends it.
		m.working = function ( text, app, delay ) {
			var shown = false, t = setTimeout(function () { shown = true; m.say(text, "info"); el.classList.add("fx-working"); if ( app ) app.classList.add("fx-waiting"); }, delay === undefined ? 150 : delay);
			return function () { clearTimeout(t); if ( app ) app.classList.remove("fx-waiting"); if ( shown ) { el.classList.remove("fx-working"); m.say(""); } };
		};
		return m;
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
		api.button = FX.el("button", "", "⛶"); api.button.type = "button"; FX.hint(api.button, "full screen on / off (F)"); api.button.setAttribute("aria-label", "full screen");
		api.button.addEventListener("click", function () { api.toggle(); });
		var changed = function () { api.button.classList.toggle("fx-pressed", on()); if ( FX.panel ) FX.panel.mountAll(on() ? app : document.body); if ( onChange ) onChange(on()); app.focus(); };
		document.addEventListener("fullscreenchange", changed); document.addEventListener("webkitfullscreenchange", changed);
		return api;
	};
})();
