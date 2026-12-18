// flexitools-ui: the "actions and keys" window: every action of an editor as a button with its key, in groups, in a floating window (FX.panel) that
// is opened from an icon in the bar (or with ?). The buttons do what the keys do and never take the focus away from the editor.
//   var pal = FX.palette({ id, title, groups, short, keys, run(action), focus(), visible(action) -> bool, extra: { groupTitle: function ( row ) {} } });
//   groups: [[title, [actions]], ...] (a group whose actions are all hidden is left out); short: action -> the label of its button;
//   pal.button: the icon for the bar; pal.sync({ action: enabled }, { action: pressed }); pal.panel
var FX = window.FX = window.FX || {};
FX.palette = function ( o ) {
	var buttons = {}, api = {}, panel = FX.panel({ id: o.id || "palette", title: o.title || "Actions and keys", hint: "?", onClose: o.focus });
	function actionButton ( action ) {
		var info = o.keys.info(action), b = FX.el("button");
		b.type = "button"; b.tabIndex = -1; FX.hint(b, info ? info.text : "");
		b.appendChild(FX.el("span", "fx-pl", o.short[action] || action));
		if ( info ) b.appendChild(FX.el("kbd", "", o.keys.label(info.key)));
		b.addEventListener("mousedown", function ( ev ) { ev.preventDefault(); });      // keep the focus in the editor
		b.addEventListener("click", function () { o.run(action); o.focus(); });
		return b;
	}
	o.groups.forEach(function ( g ) {
		var sec = FX.el("div"), row = FX.el("div", "fx-row"), custom = o.extra && o.extra[g[0]];
		sec.appendChild(FX.el("div", "fx-title", g[0]));
		if ( custom ) custom(row); else g[1].forEach(function ( a ) { if ( o.visible && !o.visible(a) ) return; var b = actionButton(a); buttons[a] = b; row.appendChild(b); });
		if ( row.childNodes.length || custom ) { sec.appendChild(row); panel.body.appendChild(sec); }
	});
	api.panel = panel;
	api.button = FX.el("button", "", "⌨"); api.button.type = "button"; FX.hint(api.button, "actions and keys (?)"); api.button.setAttribute("aria-expanded", "false");
	panel.el.addEventListener("fx-toggle", function () {});
	var toggle = panel.toggle;
	panel.toggle = function ( on ) { toggle(on); api.button.setAttribute("aria-expanded", panel.hidden() ? "false" : "true"); };
	api.button.addEventListener("click", function () { panel.toggle(); o.focus(); });
	api.toggle = function ( on ) { panel.toggle(on); };
	api.sync = function ( enabled, pressed ) {
		Object.keys(enabled || {}).forEach(function ( a ) { if ( buttons[a] ) buttons[a].disabled = !enabled[a]; });
		Object.keys(pressed || {}).forEach(function ( a ) { if ( buttons[a] ) buttons[a].classList.toggle("fx-on", !!pressed[a]); });
	};
	if ( panel.wasOpen() ) panel.toggle(true);
	return api;
};
