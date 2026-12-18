// flexitools-ui: a floating window (the "actions and keys" window of the editors, and any other): dragged by its title, closed with ×, its place
// and whether it is open remembered in the browser, always inside the screen, and moved into the full screen element when there is one.
//   var p = FX.panel({ id: "spoken-edit-palette", title: "Actions and keys", onClose: fn }); p.body (the content), p.toggle(on), p.hidden(), p.isOpen()
//   options: width (pixels; default from the style), onToggle(on), onClose, hint (the key that closes it);
//   resizable: a grip in the corner (minWidth; onResize(bodyWidth, bodyHeight) while dragging, at most once a frame, and when let go);
//   aspect: for a panel that shows a picture: function () -> { dw, dh, r } = what the panel has around the picture (width, height, pixels) and the picture's height per width:
//     the panel then grows and shrinks in the picture's proportions, unless Shift is held while dragging (then any shape; kept until p.refit() finds the picture changed less)
//   p.refit(): after the picture changed (another page): the height that fits the width, unless a free shape was chosen
//   A mouse-down in the panel never takes the focus from the editor (except in a field).
var FX = window.FX = window.FX || {};
FX.panel = (function () {
	var all = [];
	function make ( o ) {
		var key = o.id || "panel", pos = { x: null, y: null, w: o.width || null, h: null, open: false, free: false }, win = FX.el("div", "fx-panel"), head = FX.el("div", "fx-panel-head"), close = FX.el("button", "", "×"), api = {};
		try { var v = JSON.parse(localStorage.getItem(key) || "null"); if ( v ) pos = v; } catch ( e ) {}
		var resizable = !!o.resizable, minW = o.minWidth || 160, minH = 120;
		function store () { try { localStorage.setItem(key, JSON.stringify(pos)); } catch ( e ) {} }
		// inside the viewport also after a resize or full screen on / off; while dragged (loose) it may go partly off the screen, let go it snaps back
		function place ( loose ) {
			var w = win.offsetWidth || 300, h = win.offsetHeight || 200;
			var x = pos.x === null ? Math.max(8, window.innerWidth - w - 24) : pos.x, y = pos.y === null ? 80 : pos.y, fw = loose ? Math.min(w, 120) : w, fh = loose ? 40 : h;
			x = Math.min(Math.max(0, x), Math.max(0, window.innerWidth - fw)); y = Math.min(Math.max(0, y), Math.max(0, window.innerHeight - fh));
			pos.x = x; pos.y = y; win.style.left = x + "px"; win.style.top = y + "px";
		}
		// the size: a resizable panel keeps its width and height; the others only the width they were given
		function size () {
			if ( resizable ) {
				win.style.width = Math.max(minW, Math.min(pos.w || o.width || 340, window.innerWidth - 16)) + "px";
				if ( pos.h ) win.style.height = Math.min(pos.h, window.innerHeight - 16) + "px";
			} else if ( o.width ) win.style.width = o.width + "px";
		}
		if ( resizable ) win.classList.add("fx-panel-resizable");
		win.addEventListener("mousedown", function ( ev ) { if ( !ev.target.closest("input, textarea, select") ) ev.preventDefault(); });
		win.hidden = true; win.setAttribute("role", "dialog"); win.setAttribute("aria-label", o.title || "");
		head.appendChild(FX.el("span", "", o.title || "")); close.type = "button"; FX.hint(close, "close" + (o.hint ? " (" + o.hint + ")" : "")); close.tabIndex = -1;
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
		if ( resizable ) {
			var grip = FX.el("div", "fx-panel-grip"), pending = false;
			grip.setAttribute("aria-label", "resize"); win.appendChild(grip);
			var changed = function () {
				if ( pending ) return;
				pending = true;
				(window.requestAnimationFrame || setTimeout)(function () { pending = false; if ( o.onResize ) o.onResize(api.body.clientWidth, api.body.clientHeight); });
			};
			grip.addEventListener("pointerdown", function ( ev ) {
				var sx = ev.clientX, sy = ev.clientY, w0 = win.offsetWidth, h0 = win.offsetHeight, base = o.aspect ? o.aspect() : null;
				try { grip.setPointerCapture(ev.pointerId); } catch ( e ) {} ev.preventDefault(); ev.stopPropagation();
				function move ( e ) {
					// at most the window; a panel that would grow past the window's edge moves left (or up) to make room
					var maxW = window.innerWidth - 8, maxH = window.innerHeight - 8;
					var nw = Math.max(minW, Math.min(maxW, w0 + e.clientX - sx)), nh = Math.max(minH, Math.min(maxH, h0 + e.clientY - sy));
					if ( base && !e.shiftKey ) {                      // the picture's proportions: the axis dragged most leads
						var byW = Math.abs(nw / w0 - 1) >= Math.abs(nh / h0 - 1);
						var W = byW ? nw : base.dw + (nh - base.dh) / base.r, H = byW ? base.dh + (nw - base.dw) * base.r : nh;
						if ( H > maxH ) { H = maxH; W = base.dw + (H - base.dh) / base.r; }
						if ( W > maxW ) { W = maxW; H = base.dh + (W - base.dw) * base.r; }
						if ( W < minW ) { W = minW; H = base.dh + (W - base.dw) * base.r; }
						nw = Math.round(W); nh = Math.max(minH, Math.round(H)); pos.free = false;
					} else if ( base ) pos.free = true;
					pos.w = nw; pos.h = nh;
					pos.x = Math.max(0, Math.min(win.offsetLeft, window.innerWidth - 4 - pos.w));
					pos.y = Math.max(0, Math.min(win.offsetTop, window.innerHeight - 4 - pos.h));
					win.style.width = pos.w + "px"; win.style.height = pos.h + "px"; win.style.left = pos.x + "px"; win.style.top = pos.y + "px";
					changed();
				}
				function up () {
					grip.removeEventListener("pointermove", move); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", up);
					store(); if ( o.onResize ) o.onResize(api.body.clientWidth, api.body.clientHeight);
				}
				grip.addEventListener("pointermove", move); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", up);
			});
		}
		api.el = win; document.body.appendChild(win);
		window.addEventListener("resize", function () { if ( !win.hidden ) { size(); place(); } });
		api.mount = function ( parent ) { if ( win.parentNode !== parent ) { parent.appendChild(win); if ( !win.hidden ) place(); } };
		api.toggle = function ( on ) { on = on === undefined ? win.hidden : !!on; win.hidden = !on; if ( on ) { size(); place(); } pos.open = on; store(); if ( o.onToggle ) o.onToggle(on); return on; };
		api.wasOpen = function () { return !!pos.open; };
		api.hidden = function () { return win.hidden; };
		api.isOpen = function () { return !win.hidden; };
		api.refit = function () {
			var base = o.aspect ? o.aspect() : null;
			if ( !base || pos.free || win.hidden ) return;
			pos.h = Math.max(minH, Math.round(base.dh + (win.offsetWidth - base.dw) * base.r)); win.style.height = Math.min(pos.h, window.innerHeight - 16) + "px"; store();
		};
		all.push(api);
		return api;
	}
	make.mountAll = function ( parent ) { all.forEach(function ( p ) { p.mount(parent); }); };
	return make;
})();
