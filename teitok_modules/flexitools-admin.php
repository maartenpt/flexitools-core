<?php
	// flexitools-admin: which flexi* components are there, which are installed in this TEITOK, and whether each works. For the global (shared project) administrators.
	// It only reads: the descriptors (Resources/flexitools/*.json of the layers, shipped by each repo and copied by its installer) say what a
	// component needs and how to check it; flexitools-checks.php runs the checks as the web server's user, which is who has to make it work.
	// (c) Maarten Janssen, 2026

	// Only for the global administrators, and only from the shared project: the same rule as TEITOK's sharedadmin.php
	check_login();
	if ( $user['permissions'] != "admin" ) fatal("Only for superusers");
	if ( $user['projects'] != "all" ) fatal("Only for global admin users");
	$checkshared = preg_replace("/.*\/([^\/]+)\/?/", "\\1", getenv('TT_SHARED'));
	if ( $checkshared != $foldername ) fatal("This can only be run from the shared project folder");
	require_once(tt_find("Sources", "flexitools-checks.php") ?: __DIR__ . "/flexitools-checks.php");
	require_once(tt_find("Sources", "flexitools-catalog.php") ?: __DIR__ . "/flexitools-catalog.php");

	$h = function ( $s ) { return htmlspecialchars((string)$s, ENT_QUOTES, "UTF-8"); };
	$status = fx_status();
	$dir = fx_directory();
	$mark = array("ok" => array("OK", "#1a7f37"), "warn" => array("check", "#b36b00"), "bad" => array("problem", "#c62828"), "skip" => array("skipped", "#777"));
	$badge = function ( $l ) use ( $mark ) { return "<span style='display: inline-block; min-width: 56px; text-align: center; color: #fff; border-radius: 3px; padding: 0 6px; background: " . $mark[$l][1] . ";'>" . $mark[$l][0] . "</span>"; };

	$count = array("ok" => 0, "warn" => 0, "bad" => 0);
	$rows = ""; $detail = "";
	foreach ( $status as $name => $o ) {
		list($d, $layer, $file, $checks, $st) = $o;
		$count[$st]++;
		$mf = null; foreach ( array($d['manifest'] ?? "$name-teitok", "$name-teitok-modules") as $mn ) if ( !$mf && ( $mf = fx_manifest($mn) ) ) $mf = $mf[0];
		$ver = $mf['version'] ?? ( $d['version'] ?? "" );
		$rows .= "<tr><td><a href='#fx-$name'><b>" . $h($d['title'] ?? $name) . "</b></a></td><td>" . $h($d['does'] ?? "") . "</td><td>" . $h($ver) . "</td><td>" . $badge($st) . "</td></tr>";
		$detail .= "<h2 id='fx-$name'>" . $h($d['title'] ?? $name) . " " . $badge($st) . "</h2><p>" . $h($d['does'] ?? "") . "<br><small>descriptor: " . $h($file) . " ($layer layer)"
			. ( !empty($d['repo']) ? " &bull; repository: " . $h($d['repo']) : "" ) . ( !empty($d['docs']) ? " &bull; <a href='" . $h($d['docs']) . "'>docs</a>" : "" ) . "</small></p><table>";
		foreach ( $checks as $id => $r ) {
			list($l, $what, $title, $fix) = $r;
			$detail .= "<tr><td style='white-space: nowrap;'>" . $badge($l) . "</td><td><b>" . $h($title) . "</b><br><small>" . $h($what) . "</small>"
				. ( $l != "ok" && $l != "skip" && $fix !== "" ? "<br><small><i>" . $h($fix) . "</i></small>" : "" ) . "</td></tr>";
		};
		$detail .= "</table>";
	};

	# The catalog: every known repository, what this server has of it, and whether the repository has moved on
	$refresh = !empty($_GET['refresh']);
	list($gitfolder, $orows) = fx_overview($refresh);
	$levelmark = array("ok" => "OK", "warn" => "check", "bad" => "problem", "info" => "");
	$avail = "";
	foreach ( $orows as $name => $r ) {
		$e = $r['entry'];
		$link = isset($status[$name]) ? "<a href='#fx-$name'>" . $h($name) . "</a>" : $h($name);
		$how = !empty($e['manage']) ? "<a href='index.php?action=" . $h($e['manage']) . "'>in TEITOK's shared administration</a>" : ( $e['install'] == "user" ? "from this page" : "command line" );
		$avail .= "<tr><td><b>$link</b><br><small>" . $h($e['repo']) . "</small></td><td>" . $h($e['does'] ?? "") . "</td><td>" . $h($r['version']) . ( $r['installed'] ? "<br><small>installed " . $h($r['installed']['date']) . "</small>" : "" )
			. "</td><td>" . $h($r['follows']) . "</td><td>" . ( $r['level'] != "info" ? $badge($r['level']) . " " : "" ) . $h($r['status']) . "</td><td><small>" . $how . "</small></td></tr>";
	};
	$gfinfo = $gitfolder === "" ? "No git folder was found on this server." : "Git folder: <code>" . $h($gitfolder) . "</code>, " . ( is_writable($gitfolder) ? "the web server can write there." : "the web server cannot write there (so updates from this page would not be possible)." );

	$summary = array();
	foreach ( array("bad" => "with problems", "warn" => "to check", "ok" => "fine") as $k => $t ) if ( $count[$k] ) $summary[] = $count[$k] . " $t";
	$doctor = tt_find("Sources", "flexitools-doctor.php");
	$maintext .= "<h1>flexitools components</h1>
		<p>The flexi* tools and their TEITOK parts that are described in this installation, and whether each works as the web server's user.
		Nothing here changes anything. What a problem needs from the server's command line is not listed here: a person with access to the server gets the exact steps from
		<code>sudo -u " . $h(function_exists("posix_getpwuid") ? ( posix_getpwuid(posix_geteuid())['name'] ?? "www-data" ) : "www-data") . " php " . $h($doctor ?: "…/Sources/flexitools-doctor.php") . "</code>. " . ( $status ? "Components: " . implode(", ", $summary) . "." : "" ) . "</p>"
		. ( $status ? "<table><tr><th>Component</th><th>What it does</th><th>Version</th><th></th></tr>$rows</table>$detail"
			: "<p>No component descriptors found: nothing was installed with a <code>flexitools.json</code> in <code>Resources/flexitools/</code> of a layer (project, shared, modules, common).
			Re-run a component's installer, or copy its <code>flexitools.json</code> there.</p>" )
		. "<h2>Known repositories</h2><p>The flexi* repositories this page knows, from the catalog that comes with flexitools-core, and what this server has of each. $gfinfo
		<a href='index.php?action=flexitools-admin&refresh=1'>check the repositories again</a> (the answers are kept for a quarter of an hour).</p>
		<table><tr><th>Component</th><th>What it does</th><th>Version</th><th>Follows</th><th>Status</th><th>Install</th></tr>$avail</table>";
?>
