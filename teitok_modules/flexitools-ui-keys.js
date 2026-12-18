// flexitools-ui: a key table and what handles it. The table is a list of [key, action, text]: the key as event.key (" " for the space bar), written
// "mod+z" for ctrl/⌘, "shift+ArrowLeft" and "alt+ArrowLeft" (also "alt+shift+ArrowLeft") for the arrows with shift or alt; the name of an action of the tool; a description (shown in the actions window).
//   var keys = FX.keys.create(TABLE, { digits: "who" });   // 1-9 call the actions who1 … who9
//   keys.bind(actions, { when: function ( ev ) { return true; }, canwrite: function () { return true; } });   // actions: name -> function; not while a field has the focus
//   A row may have a fourth element, 1: the key needs write access, and is dead where canwrite() (or opts.canwrite) is false (a viewer).
//   Letters: "r" is the key r, "R" and "shift+r" are r with shift; "alt+l" and "alt+shift+l" are found by the key's place (on a Mac alt+letter types a symbol).
//   keys.info("undo") -> { key, text };  keys.label("mod+z") -> "Ctrl/⌘ z"
var FX = window.FX = window.FX || {};
FX.keys = (function () {
	// the names a key press can have, most specific first (a tool's table uses any of them)
	function names ( ev, digits ) {
		var k = ev.key, mod = ev.ctrlKey || ev.metaKey, out = [];
		if ( ev.altKey && !mod && ev.code && ev.code.indexOf("Key") === 0 ) out.push("alt+" + (ev.shiftKey ? "shift+" : "") + ev.code.slice(3).toLowerCase());
		if ( !(ev.altKey && !mod && ev.code && ev.code.indexOf("Key") === 0) ) out.push(name(ev, digits));      // alt+letter is only what its place says, never the symbol it types
		if ( ev.shiftKey && !mod && !ev.altKey && k.length === 1 && k.toLowerCase() !== k.toUpperCase() ) out.push("shift+" + k.toLowerCase());
		return out;
	}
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
					var ns = names(ev, opts.digits), act = null, write = o.canwrite ? o.canwrite() : (opts.canwrite ? opts.canwrite() : true);
					ns.forEach(function ( n ) {
						if ( act ) return;
						if ( n.indexOf("digit:") === 0 ) act = opts.digits + n.slice(6);
						else table.forEach(function ( row ) { if ( !act && row[0] === n && (write || !row[3]) ) act = row[1]; });
					});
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
