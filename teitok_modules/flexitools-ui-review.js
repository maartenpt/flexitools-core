// flexitools-ui: what has been looked at. The data side is dev/TOKEN-REVIEW-MARKS.md (`reviewed="1"` on a token, a line or utterance, a file); this is the part every
// editor shares: the three states of a unit, marking one, walking to the next one that still needs a person, and a count to show. The tool says what its units are:
//   var rv = FX.review({
//     units:     function () { return [unit, ...]; },        // the units in document order (a token, a pair, a decision, ...)
//     id:        function ( u ) { return u.id; },
//     reviewed:  function ( u ) { return !!u.reviewed; },    // looked at, by itself or by what contains it (a reviewed line covers its words)
//     doubtful:  function ( u ) { return u.conf < 0.7; },    // optional: a reason to look (low confidence, a difference, a disagreement)
//     set:       function ( u, on ) { u.reviewed = on; },    // optional: write the mark (the tool saves, and records it for undo)
//     onChange:  function () { render(); }                   // optional: after a mark or a walk
//   });
//   rv.state(u) -> "reviewed" | "doubtful" | "open"   (reviewed wins; doubtful needs a reason; open: nobody has looked, no reason to)
//   rv.mark(u, on) / rv.toggle(u)   rv.next(from, dir, opt) -> the next unit that needs a person: opt.only "doubtful" (default) | "open" (also those without a reason)
//   rv.counts() -> { total, reviewed, doubtful, open }      rv.label() -> "12 of 40 reviewed · 3 doubtful"      rv.badge(): a span for the bar, kept up to date by rv.sync()
// The state names are those of FX.STATES, so FX.token(form, { state: rv.state(u) }) colours it the same in every tool. FX.review.KEYS: the key rows a tool may add to its table.
var FX = window.FX = window.FX || {};
FX.review = (function () {
	function create ( o ) {
		var api = {}, badge = null;
		function list () { return o.units() || []; }
		api.state = function ( u ) { return o.reviewed(u) ? "reviewed" : (o.doubtful && o.doubtful(u) ? "doubtful" : "open"); };
		api.mark = function ( u, on ) {
			if ( !o.set ) return false;
			on = on === undefined ? true : !!on;
			if ( o.reviewed(u) === on ) return false;
			o.set(u, on); api.sync(); if ( o.onChange ) o.onChange(u);
			return true;
		};
		api.toggle = function ( u ) { return api.mark(u, !o.reviewed(u)); };
		// the next unit after `from` (a unit, or null for the start) in direction dir (1 or -1) that needs a person; wraps round; null when nothing is left
		api.next = function ( from, dir, opt ) {
			var us = list(), n = us.length, only = (opt && opt.only) || "doubtful", i0 = -1, k;
			dir = dir === -1 ? -1 : 1;
			if ( from != null ) for ( k = 0; k < n; k++ ) if ( o.id(us[k]) === o.id(from) ) { i0 = k; break; }
			for ( k = 1; k <= n; k++ ) {
				var u = us[((i0 + dir * k) % n + n) % n], s = api.state(u);
				if ( s === "doubtful" || (only === "open" && s === "open") ) return u;
			}
			return null;
		};
		api.counts = function () {
			var c = { total: 0, reviewed: 0, doubtful: 0, open: 0 };
			list().forEach(function ( u ) { c.total++; c[api.state(u)]++; });
			return c;
		};
		api.label = function () {
			var c = api.counts();
			return c.reviewed + " of " + c.total + " reviewed" + (c.doubtful ? " · " + c.doubtful + " doubtful" : "");
		};
		api.badge = function () { if ( !badge ) { badge = FX.el("span", "fx-info"); api.sync(); } return badge; };
		api.sync = function () { if ( badge ) badge.textContent = api.label(); };
		return api;
	}
	// the actions and keys a tool can take over (the tool's own handler decides which unit is the current one): reviewMark toggles it, reviewNext walks on
	create.KEYS = [["o", "reviewMark", "the unit is right as it is (reviewed)"], ["u", "reviewNext", "next unit that still needs a look"], ["U", "reviewPrev", "previous unit that still needs a look"]];
	create.SHORT = { reviewMark: "reviewed", reviewNext: "next to check", reviewPrev: "previous to check" };
	return create;
})();
