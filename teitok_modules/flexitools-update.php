<?php
	// flexitools-update: bring an installed component up to date from its own repository, as the web server's user: fast-forward its checkout along the branch it is
	// on, then run the component's own installer with fixed arguments. Only for the components the catalog marks `update: user` (their update needs no root),
	// only from the checkout of the known repository, only for the global administrators of the shared project (flexitools-admin.php checks that).
	// Nothing in a command comes from a request: the component is one of the catalog's names, the branch is the checkout's own (and checked), the paths are the layers'.
	// (c) Maarten Janssen, 2026

	require_once(function_exists("tt_find") && tt_find("Sources", "flexitools-catalog.php") ? tt_find("Sources", "flexitools-catalog.php") : __DIR__ . "/flexitools-catalog.php");

	if ( !function_exists("fx_update_eligible") ) {

		# A token for the forms of this page: one per session, so that a form on another site cannot make a request that changes something
		function fx_csrf_token () {
			if ( session_status() != PHP_SESSION_ACTIVE ) return "";
			if ( empty($_SESSION['fx_csrf']) ) $_SESSION['fx_csrf'] = bin2hex(random_bytes(32));
			return $_SESSION['fx_csrf'];
		}
		function fx_csrf_ok ( $t ) { return session_status() == PHP_SESSION_ACTIVE && !empty($_SESSION['fx_csrf']) && is_string($t) && hash_equals($_SESSION['fx_csrf'], $t); }

		# Where the component's files are installed: array(flag, folder) for its installer (--modules or --shared), or null when it is not installed in any layer
		function fx_update_target ( $e ) {
			$inst = fx_installed($e);
			if ( !$inst ) return null;
			$layers = fx_layers();
			if ( !isset($layers[$inst['layer']]) ) return null;
			$dir = $layers[$inst['layer']];
			if ( $dir == "." ) return null;
			return array($inst['layer'] == "modules" ? "--modules" : "--shared", $dir);
		}

		# Whether the page may update the component, and why not: array(true, "", the branch it follows) or array(false, reason). ROW is fx_overview_row()'s
		function fx_update_eligible ( $e, $row ) {
			if ( ( $e['update'] ?? "" ) !== "user" ) return array(false, "this component is updated from the command line");
			if ( empty($e['installer']) || !preg_match('#^[A-Za-z0-9_./-]+\.pl$#', $e['installer']) || strpos($e['installer'], "..") !== false ) return array(false, "no installer is known for it");
			$co = $row['checkout'] ?? null;
			if ( !$co ) return array(false, "there is no checkout of it in the git folder");
			if ( $co['error'] !== "" ) return array(false, $co['error']);
			if ( !fx_remote_matches($co['origin'], $e) ) return array(false, "the checkout's origin is not the known repository");
			# on a branch: along that branch; detached (what the installer's stable channel leaves): along the release, the repository's stable branch or default branch,
			# and only forward (the checkout must be an ancestor of it: a checkout that is ahead of the release is left alone)
			$branch = $co['branch'] !== "" ? $co['branch'] : ( $row['release'] ?? "" );
			if ( $branch === "" || !preg_match('#^[A-Za-z0-9._/-]+$#', $branch) ) return array(false, "the repository's release cannot be told: this needs the command line");
			if ( $co['dirty'] ) return array(false, "the checkout has local changes");
			if ( !is_writable($co['dir']) || !is_writable($co['dir'] . "/.git") ) return array(false, "the web server cannot write to the checkout");
			if ( !is_file($co['dir'] . "/" . $e['installer']) ) return array(false, "the checkout has no " . $e['installer']);
			$t = fx_update_target($e);
			if ( !$t ) return array(false, "it is not installed here yet: the first installation needs the command line");
			if ( !is_writable($t[1]) ) return array(false, "the web server cannot write to " . $t[1]);
			return array(true, "", $branch);
		}

		# What an update would bring: fetches the branch (the only thing this changes is the checkout's list of what the repository has) and reads
		# the commits and files that differ. array(ok, error, commits[], files[], fast-forward, remote sha)
		function fx_update_plan ( $dir, $branch ) {
			$none = array(false, "", array(), array(), false, "");
			if ( !preg_match('#^[A-Za-z0-9._/-]+$#', $branch) ) { $none[1] = "that branch name is not accepted"; return $none; };
			list($code, , $err) = fx_git(array("fetch", "-q", "origin", $branch), $dir, 90);
			if ( $code !== 0 ) { $none[1] = "cannot fetch from the repository: " . preg_replace('/\s+/', ' ', substr($err, 0, 160)); return $none; };
			list(, $remote) = fx_git(array("rev-parse", "FETCH_HEAD"), $dir);
			list(, $log) = fx_git(array("log", "--format=%h %ad %s", "--date=short", "-n", "40", "HEAD..FETCH_HEAD"), $dir);
			list(, $files) = fx_git(array("diff", "--name-status", "HEAD", "FETCH_HEAD"), $dir);
			list($ff) = fx_git(array("merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD"), $dir);
			return array(true, "", $log === "" ? array() : explode("\n", $log), $files === "" ? array() : explode("\n", $files), $ff === 0, $remote);
		}

		# Do it: pull the branch (fast-forward only), then run the installer; every step's output is returned and written to LOG. A step that fails stops the rest.
		# array(ok, steps[ [title, exit code, output] ])
		function fx_update_apply ( $dir, $branch, $installer, $flag, $target, $log, $keep = array() ) {
			$steps = array(); $ok = true;
			list($before) = array(fx_git(array("rev-parse", "HEAD"), $dir)[1]);
			$run = function ( $title, $cmd, $seconds ) use ( &$steps, &$ok, $dir ) {
				$env = array("PATH" => getenv("PATH") ?: "/usr/bin:/bin", "HOME" => sys_get_temp_dir(), "GIT_TERMINAL_PROMPT" => "0", "LC_ALL" => "C");
				$p = @proc_open($cmd, array(1 => array("pipe", "w"), 2 => array("pipe", "w")), $pipes, $dir, $env);
				if ( !is_resource($p) ) { $steps[] = array($title, -1, "cannot be run"); $ok = false; return; };
				stream_set_blocking($pipes[1], false); stream_set_blocking($pipes[2], false);
				$out = ""; $start = microtime(true); $code = -1;
				while ( true ) {
					$st = proc_get_status($p);
					$out .= stream_get_contents($pipes[1]) . stream_get_contents($pipes[2]);
					if ( !$st['running'] ) { $code = $st['exitcode']; break; };
					if ( microtime(true) - $start > $seconds ) { proc_terminate($p, 9); $out .= "\n(stopped after $seconds seconds)"; break; };
					usleep(50000);
				};
				$out .= stream_get_contents($pipes[1]) . stream_get_contents($pipes[2]);
				proc_close($p);
				$steps[] = array($title, $code, trim($out));
				if ( $code !== 0 ) $ok = false;
			};
			$run("git pull --ff-only origin $branch", array("git", "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=20", "pull", "--ff-only", "origin", $branch), 120);
			if ( $ok ) $run("perl $installer $flag " . basename($target) . " --keep-old", array_merge(array("perl", $installer, $flag, $target, "--keep-old"), $keep), 180);
			$after = fx_git(array("rev-parse", "HEAD"), $dir)[1];
			if ( $log !== "" ) {
				$text = "# " . date("c") . "  update of $dir ($branch)\n# before: $before\n# after:  $after\n";
				foreach ( $steps as $s ) $text .= "\n$ " . $s[0] . "\n(exit " . $s[1] . ")\n" . $s[2] . "\n";
				@file_put_contents($log, $text, FILE_APPEND);
				# what to go back to: the commit before the update (a rollback is a checkout of it, then the installer)
				if ( $before !== "" && $before !== $after ) @file_put_contents(dirname($log) . "/flexitools-previous-" . preg_replace('/[^A-Za-z0-9_.-]/', "_", basename($dir)) . ".json", json_encode(array("time" => date("c"), "branch" => $branch, "previous" => $before, "now" => $after)));
			};
			return array($ok, $steps, $before, $after);
		}
	};
?>
