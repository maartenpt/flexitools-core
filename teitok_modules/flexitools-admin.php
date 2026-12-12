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
	require_once(tt_find("Sources", "flexitools-update.php") ?: __DIR__ . "/flexitools-update.php");

	$h = function ( $s ) { return htmlspecialchars((string)$s, ENT_QUOTES, "UTF-8"); };
	$status = fx_status();
	$dir = fx_directory();
	$mark = array("ok" => array("OK", "#1a7f37"), "warn" => array("check", "#b36b00"), "bad" => array("problem", "#c62828"), "skip" => array("skipped", "#777"));
	$badge = function ( $l ) use ( $mark ) { return "<span style='display: inline-block; min-width: 56px; text-align: center; color: #fff; border-radius: 3px; padding: 0 6px; background: " . $mark[$l][1] . ";'>" . $mark[$l][0] . "</span>"; };

	# Updating one component: the plan first, then (a POST with this session's token) the update itself
	if ( ( $_GET['act'] ?? "" ) == "update" ) {
		$cat = fx_catalog(); $uname = (string)( $_GET['name'] ?? "" );
		if ( !isset($cat[$uname]) ) fatal("Unknown component");
		$ue = $cat[$uname]; $ugf = fx_git_folder();
		$urow = fx_overview_row($ue, $ugf, true);
		$uel = fx_update_eligible($ue, $urow); list($uok, $uwhy) = $uel; $ubranch = $uel[2] ?? "";
		$uback = "<p><a href='index.php?action=flexitools-admin'>back to the components</a></p>";
		if ( !$uok ) { $maintext .= "<h1>Update " . $h($uname) . "</h1><p>This page cannot update it: " . $h($uwhy) . ".</p>$uback"; return; };
		$uco = $urow['checkout'];
		if ( $_SERVER['REQUEST_METHOD'] == "POST" ) {
			if ( !fx_csrf_ok($_POST['token'] ?? "" ) ) fatal("The form was not accepted (it does not belong to this session). Open the update page again.");
			list($utflag, $utdir) = fx_update_target($ue);
			if ( !is_dir("log") ) @mkdir("log");
			$ulog = is_dir("log") && is_writable("log") ? "log/flexitools-update-" . date("Ymd") . ".log" : "";
			list($ures, $usteps, $ubefore, $uafter) = fx_update_apply($uco['dir'], $ubranch, $uco['dir'] . "/" . $ue['installer'], $utflag, $utdir, $ulog);
			$maintext .= "<h1>Update " . $h($uname) . ": " . ( $ures ? "done" : "failed" ) . "</h1><p>" . ( $ubefore !== $uafter ? "From <code>" . $h(substr($ubefore, 0, 7)) . "</code> to <code>" . $h(substr($uafter, 0, 7)) . "</code>." : "The checkout was already current; the installer was run again." ) . "</p>";
			foreach ( $usteps as $st ) $maintext .= "<h2>" . $h($st[0]) . " " . $badge($st[1] === 0 ? "ok" : "bad") . "</h2><pre>" . $h($st[2]) . "</pre>";
			$maintext .= ( $ulog !== "" ? "<p><small>Logged in <code>" . $h($ulog) . "</code> of the shared project.</small></p>" : "" ) . ( $ures ? "" : "<p>The update stopped at the step that failed. What was already done stays: the checkout and the installed files are not rolled back.</p>" ) . $uback;
			return;
		};
		list($pok, $perr, $pcommits, $pfiles, $pff, $premote) = fx_update_plan($uco['dir'], $ubranch);
		$maintext .= "<h1>Update " . $h($uname) . "</h1><p>The checkout <code>" . $h($uco['dir']) . "</code> " . ( $uco['branch'] !== "" ? "follows" : "is on a version of" ) . " <b>" . $h($ubranch) . "</b> of " . $h($ue['repo']) . ", at <code>" . $h(substr($uco['sha'], 0, 7)) . "</code>.</p>";
		if ( !$pok ) $maintext .= "<p>" . $h($perr) . ".</p>$uback";
		else if ( !$pff ) $maintext .= "<p>The repository's " . $h($ubranch) . " is not a straight continuation of this checkout (the checkout has commits of its own, or the history changed), so the page does not update it. That needs the command line.</p>$uback";
		else {
			$maintext .= $pcommits ? "<h2>" . count($pcommits) . " new commit" . ( count($pcommits) > 1 ? "s" : "" ) . "</h2><pre>" . $h(implode("\n", $pcommits)) . "</pre>" : "<p>No new commits: the checkout is current" . ( $urow['needs'] == "install" ? ", but the installed files are from another commit (" . $h($urow['installed']['commit']) . "), so the installer will be run again" : "" ) . ".</p>";
			if ( $pfiles ) $maintext .= "<h2>Files that change</h2><pre>" . $h(implode("\n", array_slice($pfiles, 0, 80))) . ( count($pfiles) > 80 ? "\n…" : "" ) . "</pre>";
			$maintext .= "<form method='post' action='index.php?action=flexitools-admin&act=update&name=" . $h($uname) . "'><input type='hidden' name='token' value='" . $h(fx_csrf_token()) . "'>
				<p>It will pull these commits and run the component's installer, as the web server's user. Files you changed in the installed copy are kept as <code>.local-DATE</code> copies.</p>
				<button type='submit'>Update now</button> &nbsp; <a href='index.php?action=flexitools-admin'>cancel</a></form>";
		};
		return;
	};

	# Installing one component for the first time: what will happen first, then (a POST with this session's token) the installation itself
	if ( ( $_GET['act'] ?? "" ) == "install" ) {
		$cat = fx_catalog(); $iname = (string)( $_GET['name'] ?? "" );
		if ( !isset($cat[$iname]) ) fatal("Unknown component");
		$ie = $cat[$iname]; $igf = fx_git_folder();
		$irow = fx_overview_row($ie, $igf, false);
		list($iok, $iwhy, $imode) = array_pad(fx_install_eligible($ie, $irow, $igf), 3, "");
		$iback = "<p><a href='index.php?action=flexitools-admin'>back to the components</a></p>";
		if ( !$iok ) { $maintext .= "<h1>Install " . $h($iname) . "</h1><p>This page cannot install it: " . $h($iwhy) . ".</p>$iback"; return; };
		list($iflag, $idir) = fx_install_target();
		if ( $_SERVER['REQUEST_METHOD'] == "POST" ) {
			if ( !fx_csrf_ok($_POST['token'] ?? "" ) ) fatal("The form was not accepted (it does not belong to this session). Open the install page again.");
			if ( !is_dir("log") ) @mkdir("log");
			$ilog = is_dir("log") && is_writable("log") ? "log/flexitools-update-" . date("Ymd") . ".log" : "";
			list($ires, $isteps) = fx_install_apply($ie, $igf, $imode, $iflag, $idir, $ilog);
			$maintext .= "<h1>Install " . $h($iname) . ": " . ( $ires ? "done" : "failed" ) . "</h1>";
			foreach ( $isteps as $st ) $maintext .= "<h2>" . $h($st[0]) . " " . $badge($st[1] === 0 ? "ok" : "bad") . "</h2><pre>" . $h($st[2]) . "</pre>";
			$maintext .= ( $ilog !== "" ? "<p><small>Logged in <code>" . $h($ilog) . "</code> of the shared project.</small></p>" : "" ) . ( $ires ? "<p>It is now listed above with its checks.</p>" : "<p>The installation stopped at the step that failed.</p>" ) . $iback;
			return;
		};
		$maintext .= "<h1>Install " . $h($iname) . "</h1><p>" . $h($ie['does'] ?? "") . "</p><p>Repository: <b>" . $h($ie['repo']) . "</b> (" . $h($ie['host']) . ").</p>"
			. ( !empty($ie['note']) ? "<p><i>" . $h($ie['note']) . "</i></p>" : "" )
			. "<form method='post' action='index.php?action=flexitools-admin&act=install&name=" . $h($iname) . "'><input type='hidden' name='token' value='" . $h(fx_csrf_token()) . "'>
			<p>It will " . ( $imode == "clone" ? "fetch the repository into <code>" . $h($igf . "/" . $ie['checkout']) . "</code> and " : "use the checkout <code>" . $h($irow['checkout']['dir']) . "</code> and " ) . "run its installer, as the web server's user, into <code>" . $h($idir) . "</code>.</p>
			<button type='submit'>Install now</button> &nbsp; <a href='index.php?action=flexitools-admin'>cancel</a></form>";
		return;
	};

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
		list($canup) = ( $r['needs'] ?? "" ) !== "" ? fx_update_eligible($e, $r) : array(false);
		$how = $canup ? "<a href='index.php?action=flexitools-admin&act=update&name=" . $h($name) . "'><b>update…</b></a>" : "";
		if ( $how === "" && !$r['installed'] ) { list($caninst, $whyinst) = fx_install_eligible($e, $r, $gitfolder); if ( $caninst ) $how = "<a href='index.php?action=flexitools-admin&act=install&name=" . $h($name) . "'><b>install…</b></a>"; else if ( $e['install'] == "user" ) $how = "from this page, but " . $h($whyinst); };
		if ( $how === "" ) $how = !empty($e['manage']) ? "<a href='index.php?action=" . $h($e['manage']) . "'>in TEITOK's shared administration</a>" : "command line";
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
		<code>sudo -u " . $h(function_exists("posix_getpwuid") ? ( posix_getpwuid(posix_geteuid())['name'] ?? "www-data" ) : "www-data") . " php " . $h($doctor ? ( realpath($doctor) ?: $doctor ) : "…/Sources/flexitools-doctor.php") . "</code>. " . ( $status ? "Components: " . implode(", ", $summary) . "." : "" ) . "</p>"
		. ( $status ? "<table><tr><th>Component</th><th>What it does</th><th>Version</th><th></th></tr>$rows</table>$detail"
			: "<p>No component descriptors found: nothing was installed with a <code>flexitools.json</code> in <code>Resources/flexitools/</code> of a layer (project, shared, modules, common).
			Re-run a component's installer, or copy its <code>flexitools.json</code> there.</p>" )
		. "<h2>Known repositories</h2><p>The flexi* repositories this page knows, from the catalog that comes with flexitools-core, and what this server has of each. $gfinfo
		<a href='index.php?action=flexitools-admin&refresh=1'>check the repositories again</a> (the answers are kept for a quarter of an hour).</p>
		<table><tr><th>Component</th><th>What it does</th><th>Version</th><th>Follows</th><th>Status</th><th>Install</th></tr>$avail</table>";
?>
