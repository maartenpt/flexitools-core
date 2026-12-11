<?php
	// flexitools-admin: which flexi* components are there, which are installed in this TEITOK, and whether each works. For administrators.
	// It only reads: the descriptors (Resources/flexitools/*.json of the layers, shipped by each repo and copied by its installer) say what a
	// component needs and how to check it; flexitools-checks.php runs the checks as the web server's user, which is who has to make it work.
	// (c) Maarten Janssen, 2026

	check_login();
	if ( $user['permissions'] != "admin" ) fatal("Only for admin users");
	require_once(tt_find("Sources", "flexitools-checks.php") ?: __DIR__ . "/flexitools-checks.php");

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
		if ( !empty($d['install']) ) {
			$inst = $d['install'];
			$detail .= "<p><small><b>Install:</b> " . $h($inst['text'] ?? "") . "</small>";
			foreach ( $inst['commands'] ?? array() as $c ) $detail .= "<br><code>" . $h($c) . "</code>";
			$detail .= "</p>";
		};
	};

	# The tools of the family (the directory) that have no descriptor here
	$avail = "";
	foreach ( $dir as $name => $t ) {
		if ( isset($status[$name]) ) continue;
		$avail .= "<tr><td><b>" . $h($name) . "</b></td><td>" . $h($t['does'] ?? "") . "</td><td>" . $h($t['repo'] ?? "") . "</td><td>no descriptor in this TEITOK: not installed here, or installed without one</td></tr>";
	};

	$summary = array();
	foreach ( array("bad" => "with problems", "warn" => "to check", "ok" => "fine") as $k => $t ) if ( $count[$k] ) $summary[] = $count[$k] . " $t";
	$maintext .= "<h1>flexitools components</h1>
		<p>The flexi* tools and their TEITOK parts that are described in this installation, and whether each works as the web server's user.
		Nothing here changes anything. " . ( $status ? "Components: " . implode(", ", $summary) . "." : "" ) . "</p>"
		. ( $status ? "<table><tr><th>Component</th><th>What it does</th><th>Version</th><th></th></tr>$rows</table>$detail"
			: "<p>No component descriptors found: nothing was installed with a <code>flexitools.json</code> in <code>Resources/flexitools/</code> of a layer (project, shared, modules, common).
			Re-run a component's installer, or copy its <code>flexitools.json</code> there.</p>" )
		. ( $avail ? "<h2>Other tools of the family</h2><table><tr><th>Tool</th><th>What it does</th><th>Repository</th><th></th></tr>$avail</table>" : "" );
?>
