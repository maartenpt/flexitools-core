<?php
	// flexitools-catalog: the known flexi* repositories (Resources/flexitools/index.json, shipped with flexitools-core) and what this server has of each:
	// installed (the installer's manifest), checked out (in the stack's git folder), which branch it follows and whether the repository has moved on.
	// Read-only. The only places it ever looks at are the addresses built from the catalog (https://github.com/OWNER/NAME.git); a form never supplies one.
	// Nothing here changes a checkout or a file.
	// (c) Maarten Janssen, 2026

	require_once(function_exists("tt_find") && tt_find("Sources", "flexitools-checks.php") ? tt_find("Sources", "flexitools-checks.php") : __DIR__ . "/flexitools-checks.php");

	if ( !function_exists("fx_catalog") ) {

		# The only hosts a repository is ever taken from
		function fx_hosts () { return array("github.com", "gitlab.com"); }

		# The catalog: name => entry (tools and components), with the address and the folder name of its checkout
		function fx_catalog () {
			static $cat = null;
			if ( $cat !== null ) return $cat;
			$cat = array(); $owners = array("ufal", "maartenpt");
			foreach ( fx_layers() as $layer => $dir ) {
				$f = fx_path($dir, "Resources/flexitools", "index.json");
				if ( !is_file($f) ) continue;
				$d = json_decode((string)file_get_contents($f), true);
				if ( !is_array($d) ) continue;
				if ( !empty($d['owners']) && is_array($d['owners']) ) $owners = array_map("strtolower", $d['owners']);
				foreach ( array_merge($d['tools'] ?? array(), $d['components'] ?? array()) as $e ) {
					if ( empty($e['name']) || empty($e['repo']) || !preg_match('#^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$#', $e['repo'], $m) ) continue;
					$host = strtolower($e['host'] ?? "github.com");
					if ( !in_array($host, fx_hosts()) ) continue;
					$e['host'] = $host; $e['owner'] = $m[1]; $e['reponame'] = $m[2]; $e['url'] = "https://$host/{$m[1]}/{$m[2]}.git";
					$e['checkout'] = $m[2]; $e['owners'] = $owners;
					# every address that is this repository (host/owner/name, lower case): what the entry lists, else the known owners on its host
					$rem = array();
					foreach ( $e['remotes'] ?? array() as $x ) $rem[] = strtolower($x);
					if ( !$rem ) foreach ( $owners as $o ) $rem[] = strtolower("$host/$o/{$m[2]}");
					$e['remotes'] = $rem;
					$e['install'] = ( $e['install'] ?? "cli" ) == "user" ? "user" : "cli";
					$e['update'] = ( $e['update'] ?? "cli" ) == "user" ? "user" : "cli";
					if ( !empty($e['installer']) && !preg_match('#^[A-Za-z0-9_./-]+\.pl$#', $e['installer']) ) unset($e['installer']);
					# the programs to probe: names and arguments of plain characters only (the arguments are put on a command line)
					$e['probe'] = array_values(array_filter(is_array($e['probe'] ?? null) ? $e['probe'] : array(), function ( $x ) { return is_array($x) && preg_match('/^[A-Za-z0-9_.-]+$/', (string)( $x['name'] ?? "" )) && preg_match('/^[A-Za-z0-9 _.-]*$/', (string)( $x['args'] ?? "" )); }));
					$cat[$e['name']] = $e;
				};
				break;
			};
			return $cat;
		}

		# HOST/OWNER/NAME (lower case) of a GitHub or GitLab address in any of its forms (https, ssh, with or without .git), or "" for another host
		function fx_remote_key ( $url ) {
			$url = trim((string)$url);
			if ( preg_match('#^(?:https?://(?:[^@/]+@)?|git@|ssh://git@)(github\.com|gitlab\.com)[/:]([^/\s:]+)/([^/\s]+?)(?:\.git)?/?$#i', $url, $m) ) return strtolower("{$m[1]}/{$m[2]}/{$m[3]}");
			return "";
		}

		# OWNER and NAME (lower case) of a GitHub address, or null for another host
		function fx_remote_parts ( $url ) {
			$k = fx_remote_key($url);
			return $k !== "" && strpos($k, "github.com/") === 0 ? array_slice(explode("/", $k), 1) : null;
		}

		# Whether ORIGIN is the repository of the catalog entry: one of the addresses the entry lists (by default: GitHub, the same name, one of the known owners)
		function fx_remote_matches ( $origin, $e ) {
			$k = fx_remote_key($origin);
			if ( $k === "" ) return false;
			if ( !empty($e['remotes']) ) return in_array($k, array_map("strtolower", $e['remotes']));
			$p = explode("/", $k);
			return $p[0] == "github.com" && $p[2] == strtolower($e['reponame']) && in_array($p[1], $e['owners']);
		}

		# The stack's git folder: what the installer recorded, else the usual place
		function fx_git_folder () {
			$mf = getenv("TEITOK_STACK_MANIFEST") ?: "/usr/local/share/teitok-stack/manifest.json";
			if ( is_file($mf) ) {
				$j = json_decode((string)file_get_contents($mf), true);
				if ( !empty($j['git_folder']) && is_dir($j['git_folder']) ) return rtrim($j['git_folder'], "/");
			};
			foreach ( array("/home/git", "/Users/Shared/git") as $d ) if ( is_dir($d) ) return $d;
			return "";
		}

		# Run git (no shell, nothing from a request in the arguments): array(exit code, standard output, standard error)
		function fx_git ( $args, $cwd = null, $seconds = 20 ) {
			$home = sys_get_temp_dir();
			$env = array("PATH" => getenv("PATH") ?: "/usr/bin:/bin", "HOME" => $home, "GIT_TERMINAL_PROMPT" => "0", "LC_ALL" => "C");
			$cmd = array_merge(array("git", "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=15"), $args);
			$p = @proc_open($cmd, array(1 => array("pipe", "w"), 2 => array("pipe", "w")), $pipes, $cwd, $env);
			if ( !is_resource($p) ) return array(-1, "", "git cannot be run");
			stream_set_blocking($pipes[1], false); stream_set_blocking($pipes[2], false);
			$out = ""; $err = ""; $start = microtime(true);
			while ( true ) {
				$st = proc_get_status($p);
				$out .= stream_get_contents($pipes[1]); $err .= stream_get_contents($pipes[2]);
				if ( !$st['running'] ) break;
				if ( microtime(true) - $start > $seconds ) { proc_terminate($p, 9); proc_close($p); return array(-1, $out, "no answer within $seconds seconds"); };
				usleep(30000);
			};
			$out .= stream_get_contents($pipes[1]); $err .= stream_get_contents($pipes[2]);
			$code = $st['exitcode']; proc_close($p);
			return array($code, trim($out), trim($err));
		}

		# Parse what `git ls-remote --symref URL HEAD` said into array(time, branch, sha, error)
		function fx_parse_head ( $code, $out, $err ) {
			$r = array("time" => time(), "branch" => "", "sha" => "", "stable" => "", "dev" => "", "main" => "", "error" => "");
			if ( $code !== 0 ) {
				if ( stripos($err, "could not read Username") !== false || stripos($err, "Authentication failed") !== false ) $r['error'] = "the repository is private (it needs a login): this page cannot look at it";
				else $r['error'] = $err !== "" ? preg_replace('/\s+/', ' ', substr($err, 0, 160)) : "no answer";
				return $r;
			};
			foreach ( explode("\n", $out) as $line ) {
				if ( preg_match('#^ref:\s+refs/heads/(\S+)\s+HEAD#', $line, $m) ) $r['branch'] = $m[1];
				else if ( preg_match('/^([0-9a-f]{40})\s+HEAD$/', $line, $m) ) $r['sha'] = $m[1];
				else if ( preg_match('#^([0-9a-f]{40})\s+refs/heads/(stable|dev|main)$#', $line, $m) ) $r[$m[2]] = $m[1];
			};
			if ( $r['sha'] == "" ) $r['error'] = "the repository has no default branch";
			return $r;
		}

		# What the repositories say, for all ENTRIES at once (the questions go out together, not one after the other); kept in a small file in the project's tmp/ for a quarter of an hour
		function fx_prefetch_heads ( $entries, $refresh = false ) {
			global $fx_heads;
			$cache = is_dir("tmp") && is_writable("tmp") ? "tmp/flexitools-remote.json" : "";
			$all = $cache && is_file($cache) ? ( json_decode((string)file_get_contents($cache), true) ?: array() ) : array();
			$fx_heads = is_array($fx_heads ?? null) ? $fx_heads : array();
			$run = array();
			foreach ( $entries as $e ) {
				$k = $e['url'];
				if ( !$refresh && isset($all[$k]) && time() - ( $all[$k]['time'] ?? 0 ) < 900 ) { $fx_heads[$k] = $all[$k]; continue; };
				$env = array("PATH" => getenv("PATH") ?: "/usr/bin:/bin", "HOME" => sys_get_temp_dir(), "GIT_TERMINAL_PROMPT" => "0", "LC_ALL" => "C");
				$p = @proc_open(array("git", "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=15", "ls-remote", "--symref", $k, "HEAD", "refs/heads/stable", "refs/heads/dev", "refs/heads/main"), array(1 => array("pipe", "w"), 2 => array("pipe", "w")), $pipes, null, $env);
				if ( !is_resource($p) ) { $fx_heads[$k] = fx_parse_head(-1, "", "git cannot be run"); continue; };
				stream_set_blocking($pipes[1], false); stream_set_blocking($pipes[2], false);
				$run[$k] = array($p, $pipes, "", "");
			};
			$start = microtime(true);
			while ( $run ) {
				foreach ( $run as $k => &$r ) {
					$r[2] .= stream_get_contents($r[1][1]); $r[3] .= stream_get_contents($r[1][2]);
					$st = proc_get_status($r[0]);
					if ( !$st['running'] ) {
						$r[2] .= stream_get_contents($r[1][1]); $r[3] .= stream_get_contents($r[1][2]);
						proc_close($r[0]); $fx_heads[$k] = fx_parse_head($st['exitcode'], trim($r[2]), trim($r[3])); unset($run[$k]);
					} else if ( microtime(true) - $start > 25 ) {
						proc_terminate($r[0], 9); proc_close($r[0]); $fx_heads[$k] = fx_parse_head(-1, "", "no answer within 25 seconds"); unset($run[$k]);
					};
				};
				unset($r);
				if ( $run ) usleep(30000);
			};
			if ( $cache ) { foreach ( $fx_heads as $k => $r ) if ( $r['error'] == "" ) $all[$k] = $r; @file_put_contents($cache, json_encode($all)); };
		}

		# The default branch of the repository of ENTRY and its newest commit: array(time, branch, sha, error)
		function fx_remote_head ( $e, $refresh = false ) {
			global $fx_heads;
			if ( !isset($fx_heads[$e['url']]) ) fx_prefetch_heads(array($e), $refresh);
			return $fx_heads[$e['url']];
		}

		# The newest commit of BRANCH of the repository of ENTRY (when the checkout follows another branch than the default one)
		function fx_remote_branch ( $e, $branch ) {
			if ( !preg_match('#^[A-Za-z0-9._/-]+$#', $branch) ) return "";
			list($code, $out) = fx_git(array("ls-remote", $e['url'], "refs/heads/$branch"));
			return $code === 0 && preg_match('/^([0-9a-f]{40})\s/', $out, $m) ? $m[1] : "";
		}

		# What this server has checked out of ENTRY: array(dir, branch ("" = detached), sha, describe, origin, dirty, error), or null when there is no checkout
		function fx_checkout ( $e, $gitfolder ) {
			if ( $gitfolder === "" && ( $e['root'] ?? "" ) != "ttroot" ) return null;
			$dir = ( $e['root'] ?? "" ) == "ttroot" && !empty($GLOBALS['ttroot']) ? rtrim($GLOBALS['ttroot'], "/") : "$gitfolder/" . $e['checkout'];
			if ( !is_dir("$dir/.git") && !is_file("$dir/.git") ) return null;
			$c = array("dir" => $dir, "branch" => "", "sha" => "", "describe" => "", "origin" => "", "dirty" => false, "error" => "");
			list($code, $sha, $err) = fx_git(array("rev-parse", "HEAD"), $dir);
			if ( $code !== 0 ) { $c['error'] = stripos($err, "dubious ownership") !== false ? "the checkout belongs to another user than the web server's" : "git cannot read it"; return $c; };
			$c['sha'] = $sha;
			list($code, $b) = fx_git(array("symbolic-ref", "-q", "--short", "HEAD"), $dir); $c['branch'] = $code === 0 ? $b : "";
			list(, $c['describe']) = fx_git(array("describe", "--tags", "--always"), $dir);
			list(, $c['origin']) = fx_git(array("remote", "get-url", "origin"), $dir);
			list(, $st) = fx_git(array("status", "--porcelain", "--untracked-files=no"), $dir); $c['dirty'] = $st !== "";
			return $c;
		}

		# The installer's manifest of ENTRY in the layers: array(version, commit, date) or null
		function fx_installed ( $e ) {
			if ( empty($e['manifest']) ) return null;
			$m = fx_manifest($e['manifest']);
			if ( !$m ) return null;
			$mf = $m[0];
			return array("version" => $mf['version'] ?? "", "commit" => preg_replace('/-dirty$/', "", $mf['commit'] ?? ""), "date" => substr($mf['installed'] ?? "", 0, 10), "layer" => $m[1]);
		}

		# Where TEITOK runs the program NAME from: array(path, where that came from): the setting bin/NAME, the folder defaults/base/bin ($bindir), else /usr/local/bin
		# (flexicorp's own lookup when it is installed, so that this agrees with what flexicorp runs)
		function fx_program_path ( $name ) {
			if ( function_exists("tt_fc_bin_path") ) return tt_fc_bin_path($name);
			$get = function ( $k ) { return function_exists("getset") ? trim((string)getset($k, "")) : ""; };
			if ( ( $p = $get("bin/$name") ) !== "" ) return array($p, "bin/$name");
			$dir = !empty($GLOBALS['bindir']) && is_string($GLOBALS['bindir']) ? $GLOBALS['bindir'] : $get("defaults/base/bin");
			return $dir !== "" ? array(rtrim($dir, "/") . "/$name", "defaults/base/bin") : array("/usr/local/bin/$name", "default folder");
		}

		# Whether the programs of a catalog entry (its `probe`) are built and installed, as the web server's user: array(ok, version, text), or null when the entry has no probe.
		# A program that is not an executable at its place, or that does not run, makes it not ok; an empty `args` only asks that the program is there.
		function fx_probe ( $e ) {
			if ( empty($e['probe']) ) return null;
			$ok = true; $ver = ""; $parts = array();
			foreach ( $e['probe'] as $x ) {
				list($path, $from) = fx_program_path($x['name']);
				if ( !is_file($path) || !is_executable($path) ) { $ok = false; $parts[] = $x['name'] . " is not at $path (from $from)"; continue; };
				if ( trim($x['args']) === "" ) { $parts[] = $x['name'] . " is there ($path)"; continue; };
				list($code, $line) = fx_run(escapeshellarg($path) . " " . trim($x['args']), 10);
				if ( $code !== 0 ) { $ok = false; $parts[] = $x['name'] . " at $path does not run" . ( $line !== "" ? ": " . substr($line, 0, 100) : "" ); continue; };
				if ( $ver === "" ) $ver = substr($line, 0, 80);
				$parts[] = ( $line !== "" && stripos($line, $x['name']) === 0 ? substr($line, 0, 60) : $x['name'] . ( $line !== "" ? " " . substr($line, 0, 60) : "" ) ) . " ($path)";
			};
			return array($ok, $ver, implode("; ", $parts));
		}

		# What running the entry's programs says, added to the row: built and installed (its version), or why not; an entry without a probe and without a manifest says that the page cannot tell
		function fx_probe_note ( $row, $e ) {
			$pr = fx_probe($e);
			if ( $pr === null ) {
				if ( empty($e['manifest']) && empty($row['installed']) ) $row['status'] .= " (the checkout only: this page cannot tell whether it is built and installed)";
				return $row;
			};
			if ( $pr[1] !== "" ) $row['version'] = $pr[1];
			if ( $pr[0] ) $row['status'] .= "; built and installed: " . $pr[2];
			else { $row['status'] .= "; not built or not installed: " . $pr[2]; $row['level'] = "warn"; };
			return $row;
		}

		# The release of a repository: array(name, sha). `main` where it has the dev/main split (main = released, dev = development), else its `stable` branch, else its default branch.
		# The same rule as install-stack.pl's stable channel and `flexitools update`.
		function fx_release ( $rem ) {
			if ( ( $rem['dev'] ?? "" ) !== "" && ( $rem['main'] ?? "" ) !== "" ) return array("main", $rem['main']);
			if ( ( $rem['stable'] ?? "" ) !== "" ) return array("stable", $rem['stable']);
			return array($rem['branch'] ?? "", $rem['sha'] ?? "");
		}

		# One row of the overview for ENTRY: array(installed, checkout, status text, level ok|warn|bad|info, follows text)
		function fx_overview_row ( $e, $gitfolder, $refresh = false ) {
			$inst = fx_installed($e);
			$co = fx_checkout($e, $gitfolder);
			$row = array("entry" => $e, "installed" => $inst, "checkout" => $co, "status" => "", "level" => "info", "follows" => "", "version" => $inst['version'] ?? "", "needs" => "", "release" => "");
			if ( !$co ) {
				$row['status'] = $inst ? "installed, no checkout here" : "not installed";
				if ( ( $pr = fx_probe($e) ) && $pr[0] ) { $row['status'] = "runs, no checkout here"; $row['level'] = "ok"; $row['version'] = $pr[1]; $row['status'] .= ": " . $pr[2]; }
				return $row;
			};
			if ( $co['error'] !== "" ) { $row['status'] = $co['error']; $row['level'] = "warn"; return $row; };
			if ( $row['version'] === "" ) $row['version'] = $co['describe'];
			if ( !fx_remote_matches($co['origin'], $e) ) { $row['status'] = "the checkout's origin (" . $co['origin'] . ") is not the known repository: left alone"; $row['level'] = "bad"; return $row; };
			$rem = fx_remote_head($e, $refresh);
			if ( $rem['error'] === "" ) $row['release'] = fx_release($rem)[0];
			if ( $co['branch'] === "" ) {
				# detached: on a version (the installer's stable channel does that); the release is the repository's `stable` branch where there is one, else its default branch
				$row['follows'] = "a version (" . $co['describe'] . ")";
				if ( $rem['error'] !== "" ) { $row['status'] = "cannot reach the repository: " . $rem['error']; $row['level'] = "warn"; return $row; };
				list($relname, $rel) = fx_release($rem);
				if ( $rel === $co['sha'] ) { $row['status'] = "at the current release ($relname)"; $row['level'] = "ok"; }
				else {
					list($code) = fx_git(array("merge-base", "--is-ancestor", $rel, "HEAD"), $co['dir']);
					if ( $code === 0 ) { $row['status'] = "ahead of the repository's $relname"; $row['level'] = "ok"; }
					else { $row['status'] = "a newer version is available ($relname " . substr($rel, 0, 7) . ")"; $row['level'] = "warn"; $row['needs'] = "pull"; };
				};
				if ( $co['dirty'] ) { $row['status'] .= "; the checkout has local changes"; $row['level'] = "warn"; };
				$row = fx_probe_note($row, $e);
				return $row;
			};
			$row['follows'] = $co['branch'] . ( $rem['branch'] !== "" && $rem['branch'] !== $co['branch'] ? " (the default is " . $rem['branch'] . ")" : "" );
			if ( $rem['error'] !== "" ) { $row['status'] = "cannot reach the repository: " . $rem['error']; $row['level'] = "warn"; return $row; };
			$remsha = $co['branch'] === $rem['branch'] ? $rem['sha'] : fx_remote_branch($e, $co['branch']);
			if ( $remsha === "" ) { $row['status'] = "the repository has no branch " . $co['branch']; $row['level'] = "warn"; return $row; };
			if ( $remsha === $co['sha'] ) $row['status'] = "up to date";
			else {
				list($code) = fx_git(array("merge-base", "--is-ancestor", $remsha, "HEAD"), $co['dir']);
				if ( $code === 0 ) $row['status'] = "the checkout is ahead of the repository";
				else { $row['status'] = "newer commits available (" . substr($remsha, 0, 7) . ")"; $row['level'] = "warn"; };
			};
			if ( $co['dirty'] ) { $row['status'] .= "; the checkout has local changes"; $row['level'] = "warn"; };
			if ( strpos($row['status'], "newer commits") !== false ) $row['needs'] = "pull";
			if ( $inst && $inst['commit'] !== "" && strpos($co['sha'], $inst['commit']) !== 0 ) { if ( $row['needs'] === "" ) $row['needs'] = "install"; $row['status'] .= "; installed from " . $inst['commit'] . ", the checkout is at " . substr($co['sha'], 0, 7); if ( $row['level'] == "info" ) $row['level'] = "warn"; };
			if ( $row['level'] == "info" ) $row['level'] = "ok";
			$row = fx_probe_note($row, $e);
			return $row;
		}

		# The whole overview: name => row
		function fx_overview ( $refresh = false ) {
			$gf = fx_git_folder(); $rows = array();
			fx_prefetch_heads(fx_catalog(), $refresh);
			foreach ( fx_catalog() as $name => $e ) $rows[$name] = fx_overview_row($e, $gf, $refresh);
			return array($gf, $rows);
		}
	};
?>
