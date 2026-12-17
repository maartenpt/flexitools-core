// Part of flexitools core: replaced on every install. For local changes see https://github.com/ufal/flexitools-core
// FX.tip: the one hover hint for every tool (convention §18: never the title attribute, which browsers show after a second and draw over our own popups).
// An element gets a hint with the attribute data-tip="text" (or FX.tip.set(element, text)). The hint shows after a short delay on hover and at once on keyboard
// focus, goes away when the pointer leaves, on Escape, on a click and on scrolling, and is TEXT (a newline is a line break; nothing is read as HTML).
// It is shown in TEITOK's own hover box (#tokinfo, showinfo() of TEITOK's functions.js, the box a token's table uses) where there is one, and in a box of its own
// where there is not (a standalone page), so the look and the placement are TEITOK's and only what is missing is here: the attribute, the delay and the focus.
(function () {
	window.FX = window.FX || {};
	if ( FX.tip ) return;
	var DELAY = 120, cur = null, timer = null, shown = false;
	function esc ( s ) { return String(s).replace(/[&<>"]/g, function ( c ) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
	function hide () {
		clearTimeout(timer); timer = null; cur = null;
		if ( !shown ) return;
		shown = false;
		var b = document.getElementById('tokinfo');
		if ( b ) { b.style.display = 'none'; b.style.zIndex = ''; }    // only our own showing is hidden; a token's table is TEITOK's to hide
	}
	function show ( t ) {
		var txt = t.getAttribute('data-tip'); if ( !txt ) return;
		var r = t.getBoundingClientRect(); if ( !r.width && !r.height ) return;    // not on screen (a closed dialog)
		hide(); cur = t;
		var html = '<div style="white-space:pre-line;padding:4px 7px;font-size:12.5px;line-height:1.4">' + esc(txt) + '</div>';
		if ( typeof window.showinfo === 'function' ) showinfo(null, t, html);
		else {    // a page without TEITOK's functions.js: the same box, placed the same way (below the element, inside the window)
			var b = document.getElementById('tokinfo');
			if ( !b ) {
				b = document.createElement('div'); b.id = 'tokinfo';
				b.style.cssText = 'position:absolute;width:300px;background:#ffffee;border:1px solid #ffddaa';
				document.body.appendChild(b);
			}
			b.innerHTML = html; b.style.display = 'block';
			b.style.left = Math.max(0, Math.min(r.left + window.pageXOffset, window.innerWidth - b.offsetWidth + window.pageXOffset)) + 'px';
			b.style.top = (r.bottom + window.pageYOffset + 3) + 'px';
		}
		var box = document.getElementById('tokinfo'); if ( box ) box.style.zIndex = '100000';    // above a dialog; cleared again in hide()
		shown = true;
	}
	function target ( ev ) { var n = ev.target; return n && n.closest ? n.closest('[data-tip]') : null; }
	document.addEventListener('mouseover', function ( ev ) {
		var t = target(ev); if ( t === cur ) return;
		hide(); if ( t ) { cur = t; timer = setTimeout(function () { show(t); }, DELAY); }
	});
	document.addEventListener('mouseout', function ( ev ) { if ( !ev.relatedTarget ) hide(); });
	document.addEventListener('focusin', function ( ev ) { var t = target(ev); if ( t ) show(t); });
	document.addEventListener('focusout', hide);
	document.addEventListener('mousedown', hide);
	document.addEventListener('scroll', hide, true);
	document.addEventListener('keydown', function ( ev ) { if ( ev.key == 'Escape' ) hide(); });
	FX.tip = {
		set: function ( el, text ) { if ( text ) el.setAttribute('data-tip', text); else el.removeAttribute('data-tip'); return el; },
		show: show, hide: hide
	};
})();
