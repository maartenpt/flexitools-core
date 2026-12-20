// flexitools-ui: a list of choices under a place on the page: the "mark as …" menu of spoken-edit, the type menu of oldmap. Opened from a key or a button, picked with the
// mouse, the arrows + Enter or the key of an entry, closed with Escape or by clicking away. The entries are declared by the tool: it brings the list, the menu does the rest.
//   var close = FX.menu({ items: [{ id, label, color, key, data }, ...], rect, current, onPick(item), onClose() });
//   items: id and label are required; color (a CSS colour) puts a swatch before the label; key (one letter or digit) picks the entry from the keyboard; data is the tool's own.
//   rect: where it opens, under { left, bottom } in client coordinates (an element's getBoundingClientRect() will do); current: the id of the entry to start on.
//   onPick(item) is called after the menu is closed; onClose() whenever it closes (to give the focus back). Returns the function that closes it.
//   FX.menu.popup(node, rect, o): the box alone, for anything else that has to float under a place (a text field): returns the close function; o: { onClose, cls }.
var FX = window.FX = window.FX || {};
(function () {
	// a box with `node` in it under rect, kept inside the window; one at a time
	function popup ( node, rect, o ) {
		o = o || {};
		var old = document.querySelector(".fx-pop"); if ( old && old._fxClose ) old._fxClose(); else if ( old ) old.remove();
		var box = FX.el("div", "fx-pop" + (o.cls ? " " + o.cls : "")), r = rect && rect.getBoundingClientRect ? rect.getBoundingClientRect() : (rect || { left: 20, bottom: 100 }), done = false;
		// fixed, in the full screen element when there is one (the page behind it is not shown), above the floating windows (FX.panel: 100000) and the map's panes and controls
		box.appendChild(node); (document.fullscreenElement || document.webkitFullscreenElement || document.body).appendChild(box);
		box.style.position = "fixed"; box.style.zIndex = "100001";
		box.style.left = Math.max(8, Math.min(r.left, document.documentElement.clientWidth - box.offsetWidth - 8)) + "px";
		box.style.top = Math.max(8, Math.min(r.bottom + 4, window.innerHeight - box.offsetHeight - 8)) + "px";
		function close () { if ( done ) return; done = true; box.remove(); if ( o.onClose ) o.onClose(); }
		box._fxClose = close;
		return close;
	}

	FX.menu = function ( o ) {
		var items = o.items || [], list = FX.el("div", "fx-menu"), rows = [], at = 0, close;
		list.tabIndex = -1; list.setAttribute("role", "listbox");
		items.forEach(function ( it, k ) {
			var row = FX.el("div", "fx-menu-item"); row.setAttribute("role", "option");
			if ( it.color ) { var sw = FX.el("i", "fx-sw"); sw.style.background = it.color; row.appendChild(sw); }
			row.appendChild(FX.el("span", "fx-pl", it.label));
			if ( it.key ) row.appendChild(FX.el("kbd", "", it.key));
			row.addEventListener("mousedown", function ( ev ) { ev.preventDefault(); });
			row.addEventListener("mouseover", function () { mark(k); });
			row.addEventListener("click", function () { pick(k); });
			rows.push(row); list.appendChild(row);
			if ( o.current !== undefined && it.id === o.current ) at = k;
		});
		function mark ( k ) { rows[at].classList.remove("fx-menu-on"); at = Math.max(0, Math.min(rows.length - 1, k)); rows[at].classList.add("fx-menu-on"); }
		function pick ( k ) { var it = items[k]; close(); if ( o.onPick && it ) o.onPick(it); }
		list.addEventListener("keydown", function ( ev ) {
			ev.stopPropagation();
			if ( ev.key === "Escape" ) { ev.preventDefault(); close(); }
			else if ( ev.key === "Enter" ) { ev.preventDefault(); pick(at); }
			else if ( ev.key === "ArrowDown" ) { ev.preventDefault(); mark(at + 1); }
			else if ( ev.key === "ArrowUp" ) { ev.preventDefault(); mark(at - 1); }
			else if ( ev.key === "Home" ) { ev.preventDefault(); mark(0); }
			else if ( ev.key === "End" ) { ev.preventDefault(); mark(rows.length - 1); }
			else if ( ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey ) {
				for ( var k = 0; k < items.length; k++ ) if ( items[k].key && items[k].key.toLowerCase() === ev.key.toLowerCase() ) { ev.preventDefault(); pick(k); return; }
			}
		});
		list.addEventListener("blur", function () { setTimeout(function () { if ( document.activeElement !== list && list.isConnected ) close(); }, 150); });
		close = popup(list, o.rect, { onClose: o.onClose, cls: "fx-menu-pop" });
		if ( rows.length ) mark(at);
		list.focus();
		return close;
	};
	FX.menu.popup = popup;
})();
