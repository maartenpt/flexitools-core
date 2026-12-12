<?php
	// flexitools-doctor: the same checks as the flexitools-admin page, from the command line, with the steps that need the server (the page leaves those out).
	//
	//   sudo -u www-data php flexitools-doctor.php [--shared DIR] [--modules DIR] [--root DIR] [--only NAME] [--no-network] [--refresh]
	//
	// Run it as the web server's user: that is who has to be able to run the tools and write the folders (a check as root would say everything is fine).
	// The layers come from the options, else from the environment (TT_SHARED, TT_MODULES, TT_GROUP, TT_ROOT), else from SetEnv in the TEITOK .htaccess.
	// It reads and runs the checks only; it changes nothing. Exit status: 0 all fine, 1 something to look at, 2 a problem.
	// (c) Maarten Janssen, 2026

	if ( PHP_SAPI != "cli" ) { http_response_code(404); exit; }

	$opt = array(); $args = array_slice($argv, 1);
	for ( $i = 0; $i < count($args); $i++ ) {
		if ( in_array($args[$i], array("--shared", "--modules", "--root", "--group", "--only")) ) $opt[substr($args[$i], 2)] = $args[++$i] ?? "";
		else if ( in_array($args[$i], array("--no-network", "--refresh")) ) $opt[substr($args[$i], 2)] = 1;
		else if ( $args[$i] == "-h" || $args[$i] == "--help" ) { $me = fopen(__FILE__, "r"); fgets($me); while ( ( $l = fgets($me) ) !== false && preg_match('#^\s*//#', $l) ) echo preg_replace('#^\s*// ?#', "", $l); exit(0); }
		else { fwrite(STDERR, "flexitools-doctor: unknown option {$args[$i]} (see --help)\n"); exit(2); };
	};

	# TT_xxx from the environment, else from SetEnv in the TEITOK .htaccess
	function fxd_env ( $var ) {
		$v = getenv($var); if ( $v !== false && $v !== "" ) return $v;
		foreach ( array("/var/www/html/teitok/.htaccess", "/srv/www/htdocs/teitok/.htaccess", "/Library/WebServer/Documents/teitok/.htaccess", "/var/www/localhost/htdocs/teitok/.htaccess") as $ht ) {
			if ( !is_readable($ht) ) continue;
			foreach ( file($ht) as $line ) if ( preg_match('/^\s*SetEnv\s+' . preg_quote($var, "/") . '\s+(\S+)/', $line, $m) ) return $m[1];
		};
		return "";
	}

	$sharedfolder = rtrim($opt['shared'] ?? fxd_env("TT_SHARED"), "/");
	$modulesfolder = rtrim($opt['modules'] ?? fxd_env("TT_MODULES"), "/");
	$groupfolder = rtrim($opt['group'] ?? fxd_env("TT_GROUP"), "/");
	$ttroot = rtrim($opt['root'] ?? fxd_env("TT_ROOT"), "/");
	if ( $sharedfolder === "" && $modulesfolder === "" && $groupfolder === "" ) { fwrite(STDERR, "flexitools-doctor: cannot tell where TEITOK's shared project is (pass --shared DIR, or set TT_SHARED)\n"); exit(2); }
	# the layers, most specific first, as TEITOK has them; no project here
	$ttlayers = array();
	foreach ( array("group" => $groupfolder, "shared" => $sharedfolder, "modules" => $modulesfolder, "common" => $ttroot !== "" ? "$ttroot/common" : "") as $k => $d ) if ( $d !== "" && is_dir($d) ) $ttlayers[$k] = $d;
	if ( $sharedfolder !== "" && is_dir($sharedfolder) ) chdir($sharedfolder);       # the project folders the checks look at (tmp/, Audio/) are the shared project's

	if ( !function_exists("getset") ) { function getset ( $path, $default = "" ) { return $default; } }     # no settings outside a request: the checks use their defaults and the environment
	if ( !function_exists("tt_find") ) { function tt_find ( $kind, $file ) { foreach ( fx_layers() as $dir ) { $p = ( $dir == "." ? "" : "$dir/" ) . "$kind/$file"; if ( is_file($p) ) return $p; } return ""; } }
	require_once(__DIR__ . "/flexitools-checks.php");
	require_once(__DIR__ . "/flexitools-catalog.php");

	$user = function_exists("posix_getpwuid") ? ( posix_getpwuid(posix_geteuid())['name'] ?? "?" ) : "?";
	$mark = array("ok" => "OK   ", "warn" => "CHECK", "bad" => "FAIL ", "skip" => "skip ");
	echo "flexitools doctor, as $user\n";
	foreach ( $ttlayers as $k => $d ) echo sprintf("  %-8s %s\n", $k, $d);

	$worst = 0;
	$status = fx_status();
	if ( !$status ) echo "\nNo component descriptors found (Resources/flexitools/*.json in a layer): nothing was installed with one.\n";
	if ( !empty($opt['only']) ) $status = array_intersect_key($status, array($opt['only'] => 1));
	foreach ( $status as $name => $o ) {
		list($d, $layer, $file, $checks, $st) = $o;
		echo "\n== " . ( $d['title'] ?? $name ) . " [$st]\n";
		foreach ( $checks as $id => $r ) {
			list($l, $what, $title, $fix) = $r; $cli = $r[4] ?? array();
			echo "  " . $mark[$l] . " " . $title . ": " . $what . "\n";
			if ( $l != "ok" && $l != "skip" ) {
				if ( $fix !== "" ) echo "        " . $fix . "\n";
				foreach ( $cli as $c ) echo "        " . ( preg_match('/^(if|or|otherwise|set|see|copy|use)\\b/', $c) ? "- " : "\$ " ) . $c . "\n";
			};
		};
		if ( $st != "ok" && !empty($d['install']) ) {
			echo "  to install:\n    " . ( $d['install']['text'] ?? "" ) . "\n";
			foreach ( $d['install']['commands'] ?? array() as $c ) echo "    \$ $c\n";
		};
		$worst = max($worst, fx_level_rank($st));
	};

	if ( empty($opt['no-network']) ) {
		echo "\n== Known repositories\n";
		list($gf, $rows) = fx_overview(!empty($opt['refresh']));
		echo "  git folder: " . ( $gf !== "" ? $gf . ( is_writable($gf) ? " (the web server can write there)" : " (the web server cannot write there)" ) : "none found" ) . "\n";
		foreach ( $rows as $name => $r ) {
			echo sprintf("  %-12s %-22s %-28s %s\n", $name, $r['version'], $r['follows'], $r['status']);
			if ( $r['level'] == "bad" ) $worst = max($worst, 2);
		};
	};
	echo "\n" . ( $worst == 0 ? "All fine." : ( $worst == 1 ? "Something to look at." : "There are problems." ) ) . "\n";
	exit($worst);
?>
