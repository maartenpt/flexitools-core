<?php
	// flexitools: the tools of the flexi* family that are installed in this TEITOK, with what each does and where to use it (action=flexitools).
	// Two functions: with a file (index.php?action=flexitools&cid=FILE) it lists what the installed tools can do with that file; without one it lists what does not rely
	// on a single XML file (set-up, transcription, search ...).
	// For the administrators of the project (an ordinary project administrator: the tools are what they can use for their corpus); the global administrators of the shared
	// project also get the list of what else the family has, and the link to flexitools-admin, where things are installed.
	// (c) Maarten Janssen, 2026

	check_login();
	if ( $user['permissions'] != "admin" ) fatal("Only for administrators");
	require_once(tt_find("Sources", "flexitools-tools.php") ?: __DIR__ . "/flexitools-tools.php");

	$h = function ( $s ) { return htmlspecialchars((string)$s, ENT_QUOTES, "UTF-8"); };
	$isglobal = $user['projects'] == "all" && preg_replace("/.*\/([^\/]+)\/?/", "\\1", getenv('TT_SHARED')) == $foldername;
	$card = function ( $c ) use ( $h ) {
		$links = array();
		foreach ( $c['links'] as $l ) $links[] = "<a href='" . $h($l[0]) . "'>" . $h($l[1]) . "</a>";
		return "<div class='fxcard'><h3>" . $h($c['name']) . ( $c['version'] !== "" ? " <small>" . $h($c['version']) . "</small>" : "" ) . "</h3><p>" . $h($c['does']) . "</p>"
			. ( $links ? "<p class='fxlinks'>" . implode(" &nbsp;&bull;&nbsp; ", $links) . "</p>" : "" ) . "</div>";
	};

	$maintext .= "<style>.fxgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; margin: 12px 0 22px; } .fxcard { border: 1px solid #ccc; border-radius: 6px; padding: 4px 14px 10px; }
		.fxcard h3 { margin: 8px 0 4px; } .fxcard small { color: #777; font-weight: normal; } .fxcard p { margin: 4px 0; } .fxlinks a { font-weight: bold; }</style>
		<h1>flexitools</h1>";

	if ( $_GET['cid'] ?? $_GET['id'] ?? "" ) {

		# one file: what the installed tools can do with it
		require_once(tt_find("Sources", "ttxmlcore.php") ?: "$ttroot/common/Sources/ttxmlcore.php");
		$ttxml = new TTXMLCore();
		$cid = $ttxml->fileid;
		$cards = fx_tool_cards($cid);
		$maintext .= "<h2>" . $h($ttxml->title() ?: $ttxml->xmlid) . " <small>" . $h($cid) . "</small></h2>"
			. ( $cards ? "<p>What the installed tools can do with this file.</p><div class='fxgrid'>" . implode("", array_map($card, $cards)) . "</div>" : "<p>None of the installed tools has anything to do with a single file.</p>" )
			. "<p><a href='index.php?action=file&cid=" . $h(rawurlencode($cid)) . "'>back to the file</a> &nbsp;&bull;&nbsp; <a href='index.php?action=flexitools'>all tools</a></p>";

	} else {

		# no file: what does not rely on one
		$cards = fx_tool_cards();
		$here = array_filter($cards, function ( $c ) { return $c['installed']; });
		$other = array_filter($cards, function ( $c ) { return !$c['installed']; });
		if ( $here ) $maintext .= "<p>The tools installed in this TEITOK: what each one does, and where to use it.</p><div class='fxgrid'>" . implode("", array_map($card, $here)) . "</div>";
		else $maintext .= "<p>No flexi* tools are installed in this TEITOK." . ( $isglobal ? "" : " The administrators of the server can add them." ) . "</p>";
		if ( $isglobal ) {
			$maintext .= "<h2>Administration</h2><p><a href='index.php?action=flexitools-admin'>Install, update and check the tools</a>.</p>";
			if ( $other ) $maintext .= "<h2>More in the family</h2><div class='fxgrid'>" . implode("", array_map($card, $other)) . "</div>";
		};

	};
?>
