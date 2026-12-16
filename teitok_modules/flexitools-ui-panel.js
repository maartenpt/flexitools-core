// flexitools-ui: a floating window (the "actions and keys" window of the editors, and any other): dragged by its title, closed with ×, its place
// and whether it is open remembered in the browser, always inside the screen, and moved into the full screen element when there is one.
//   var p = FX.panel({ id: "spoken-edit-palette", title: "Actions and keys", onClose: fn }); p.body (the content), p.toggle(on), p.open(), p.hidden
var FX = window.FX = window.FX || {};
FX.panel = (function () {
	var all = [];
	function make ( o ) {
		var key = o.id || "panel", pos = { x: null, y: null, open: false }, win = FX.el("div", "fx-panel"), head = FX.el("div", "fx-panel-head"), close = FX.el("button", "", "×"), api = {};
		try { var v = JSON.parse(localStorage.getItem(key) || "null"); if ( v ) pos = v; } catch ( e ) {}
		function store () { try { localStorage.setItem(key, JSON.stringify(pos)); } catch ( e ) {} }
		// inside the viewport also after a resize or full screen on / off; while dragged (loose) it may go partly off the screen, let go it snaps back
		function place ( loose ) {
			var w = win.offsetWidth || 300, h = win.offsetHeight || 200;
			var x = pos.x === null ? Math.max(8, window.innerWidth - w - 24) : pos.x, y = pos.y === null ? 80 : pos.y, fw = loose ? Math.min(w, 120) : w, fh = loose ? 40 : h;
			x = Math.min(Math.max(0, x), Math.max(0, window.innerWidth - fw)); y = Math.min(Math.max(0, y), Math.max(0, window.innerHeight - fh));
			pos.x = x; pos.y = y; win.style.left = x + "px"; win.style.top = y + "px";
		}
		win.hidden = true; win.setAttribute("role", "dialog"); win.setAttribute("aria-label", o.title || "");
		head.appendChild(FX.el("span", "", o.title || "")); close.type = "button"; close.title = "close" + (o.hint ? " (" + o.hint + ")" : ""); close.tabIndex = -1;
		close.addEventListener("click", function () { api.toggle(false); if ( o.onClose ) o.onClose(); });
		head.appendChild(close); win.appendChild(head);
		head.addEventListener("pointerdown", function ( ev ) {
			if ( ev.target.closest("button") ) return;
			var dx = ev.clientX - win.offsetLeft, dy = ev.clientY - win.offsetTop; head.setPointerCapture(ev.pointerId); ev.preventDefault();
			function move ( e ) { pos.x = e.clientX - dx; pos.y = e.clientY - dy; place(true); }
			function up () { head.removeEventListener("pointermove", move); head.removeEventListener("pointerup", up); head.removeEventListener("pointercancel", up); place(); store(); }
			head.addEventListener("pointermove", move); head.addEventListener("pointerup", up); head.addEventListener("pointercancel", up);
		});
		api.body = FX.el("div", "fx-panel-body"); win.appendChild(api.body);
		api.el = win; document.body.appendChild(win);
		window.addEventListener("resize", function () { if ( !win.hidden ) place(); });
		api.mount = function ( parent ) { if ( win.parentNode !== parent ) { parent.appendChild(win); if ( !win.hidden ) place(); } };
		api.toggle = function ( on ) { on = on === undefined ? win.hidden : !!on; win.hidden = !on; if ( on ) place(); pos.open = on; store(); if ( o.onToggle ) o.onToggle(on); };
		api.wasOpen = function () { return !!pos.open; };
		api.hidden = function () { return win.hidden; };
		all.push(api);
		return api;
	}
	make.mountAll = function ( parent ) { all.forEach(function ( p ) { p.mount(parent); }); };
	return make;
})();
