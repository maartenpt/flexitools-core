<?php
// Part of flexitools core: replaced on every install. For local changes see https://github.com/ufal/flexitools-core
	// flexitools-tokinfo: TEITOK's own hover table for a token (what its attributes say: lemma, UPOS, features, whatever the project lists) on a page that is not TEITOK's
	// token view: the box (#tokinfo), TEITOK's tokedit.js and tokview.js (hover, and the choice of the form shown), and the globals they read, set up from the project's
	// settings (xmlfile/pattributes) the way TEITOK's own CQP results page does it. An element <tok id=… lemma=… upos=…> on the page then shows its table on mouseover, with no
	// code of the page's own; showinfo(element, html) in tokview.js shows any other table in the same box.
	// ft_tokinfo_scripts($h) => the HTML to echo once, after the markup ($h: an htmlspecialchars closure). The editors that show tokens as boxes (tierview, parallel-texts, ...) use it.

	if ( !function_exists("ft_tokinfo_scripts") ) {
		function ft_tokinfo_scripts ( $h = null ) {
			global $username, $lang;
			$h = $h ?: function ( $s ) { return htmlspecialchars((string)$s, ENT_QUOTES); };
			$forms = getset("xmlfile/pattributes/forms", array());
			$tags = getset("xmlfile/pattributes/tags", array());
			# the usual UD attributes a token carries, when the settings do not list them (the table only shows those a token has)
			foreach ( array("lemma" => "Lemma", "upos" => "UPOS", "xpos" => "XPOS", "feats" => "Features", "deprel" => "Relation") as $key => $display )
				if ( !isset($forms[$key]) && !isset($tags[$key]) ) $tags[$key] = array("display" => $display);
			$list = array(); $names = "var attributenames = [];";
			foreach ( array($forms, $tags) as $grp ) foreach ( $grp as $key => $item ) {
				if ( $key == "pform" || (!$username && !empty($item['admin'])) ) continue;
				$list[] = "\"" . addslashes($key) . "\"";
				$names .= "\nattributenames['" . addslashes($key) . "'] = \"{%" . ($item['display'] ?? $key) . "}\"; ";
			};
			$show = $_COOKIE['showform'] ?? getset("xmlfile/defaultform", "form");
			return "<div id='tokinfo'></div>
				<script language='Javascript' src='" . $h(getjsurl("tokedit")) . "'></script>
				<script language='Javascript' src='" . $h(getjsurl("tokview")) . "'></script>
				<script language='Javascript'>
					var username = '" . addslashes((string)$username) . "';
					var formdef = " . array2json($forms) . ";
					var tagdef = " . array2json($tags) . ";
					var orgtoks = new Object();
					var attributelist = Array(" . implode(",", $list) . ");
					var lang = '" . addslashes((string)($lang ?? "")) . "';
					var pxshowform = '" . addslashes((string)$show) . "';
					$names
				</script>";
		}
	};
?>
