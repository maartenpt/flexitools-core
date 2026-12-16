// flexitools-ui: a key table and what handles it. The table is a list of [key, action, text]: the key as event.key (" " for the space bar), written
// "mod+z" for ctrl/⌘, "shift+ArrowLeft" and "alt+ArrowLeft" (also "alt+shift+ArrowLeft") for the arrows with shift or alt; the name of an action of the tool; a description (shown in the actions window).
//   var keys = FX.keys.create(TABLE, { digits: "who" });   // 1-9 call the actions who1 … who9
//   keys.bind(actions, { when: function ( ev ) { return true; } });   // actions: name -> function; not while a field has the focus
//   keys.info("undo") -> { key, text };  keys.label("mod+z") -> "Ctrl/⌘ z"
var FX = window.FX = window.FX || {};
FX.keys = (function () {
	function name ( ev, digits ) {
		var k = ev.key, mod = ev.ctrlKey || ev.metaKey;
		if ( digits && /^[1-9]$/.test(k) && !mod ) return "digit:" + k;
		if ( ev.altKey && !mod && /^Arrow(Left|Right|Up|Down)$/.test(k) ) return "alt+" + (ev.shiftKey ? "shift+" : "") + k;       // alt with the arrows (the other keys change with alt on a Mac)
		if ( ev.shiftKey && /^Arrow(Left|Right|Up|Down)$/.test(k) && !mod ) return "shift+" + k;
		if ( mod ) return "mod+" + (ev.shiftKey ? "shift+" : "") + k.toLowerCase();
		return k;
	}
	function label ( key ) {
		var names = { " ": "Space", ArrowLeft: "←", ArrowRight: "→", ArrowUp: "↑", ArrowDown: "↓" };
		return key.replace(/^(mod\+)?(alt\+)?(shift\+)?(.*)$/, function ( m, a, al, b, c ) { return (a ? "Ctrl/⌘ " : "") + (al ? "Alt " : "") + (b ? "Shift " : "") + (names[c] || c); });
	}
	function create ( table, opts ) {
		opts = opts || {};
		return {
			table: table,
			bind: function ( actions, o ) {
				o = o || {};
				document.addEventListener("keydown", function ( ev ) {
					var t = ev.target;
					if ( t && (t.tagName === "INPUT" || t.tagName === "SELECT" || t.tagName === "TEXTAREA") ) return;
					if ( o.when && !o.when(ev) ) return;
					var n = name(ev, opts.digits), act = null;
					if ( n.indexOf("digit:") === 0 ) act = opts.digits + n.slice(6);
					else table.forEach(function ( row ) { if ( row[0] === n ) act = row[1]; });
					if ( !act || !actions[act] ) return;
					ev.preventDefault(); actions[act](ev);
				});
			},
			info: function ( action ) { var r = null; table.forEach(function ( row ) { if ( !r && row[1] === action && row[2] ) r = { key: row[0], text: row[2] }; }); return r; },
			label: label
		};
	}
	return { create: create, label: label };
})();
