<?php
	// flexitools-checks: the checks of flexitools-admin. Each flexi* repo (and ttxmlcore) ships a descriptor, flexitools.json, with
	// what it is, what it needs and how to see that it works; the installers copy it to Resources/flexitools/NAME.json of the layer
	// they install in. This file reads the descriptors of all layers and runs their checks. Nothing here writes or changes anything.
	// Format: wiki/Component-descriptor.md of the flexitools-core repository.
	// (c) Maarten Janssen, 2026

	if ( !function_exists("fx_layers") ) {

		# The layers of this request as name => folder, most specific first, each folder once (the way layercheck lists them)
		function fx_layers () {
			global $ttlayers, $sharedfolder, $ttroot;
			$layers = !empty($ttlayers) ? $ttlayers : array_filter(array("project" => ".", "shared" => $sharedfolder ? rtrim($sharedfolder, "/") : "", "common" => $ttroot ? rtrim($ttroot, "/") . "/common" : ""));
			$seen = array(); $out = array();
			foreach ( $layers as $name => $dir ) {
				$real = realpath($dir);
				if ( !$real || in_array($real, $seen) ) continue;
				$seen[] = $real; $out[$name] = $dir;
			};
			return $out;
		}

		# TEITOK's Python environment: where the tools whose pages run `python -m TOOL` live (setting defaults/base/venv, else Resources/venv of the shared project)
		function fx_venv () {
			global $sharedfolder;
			$v = function_exists("getset") ? getset("defaults/base/venv") : "";
			return $v ? rtrim($v, "/") : rtrim($sharedfolder ?? "", "/") . "/Resources/venv";
		}

		function fx_path ( $dir, $kind, $file ) { return ( $dir == "." ? "" : rtrim($dir, "/") . "/" ) . "$kind/$file"; }

		# Every layer's copy of KIND/FILE: layer => path
		function fx_find_all ( $kind, $file ) {
			$hits = array();
			foreach ( fx_layers() as $name => $dir ) if ( is_file($p = fx_path($dir, $kind, $file)) ) $hits[$name] = $p;
			return $hits;
		}

		# The descriptors the layers hold (Resources/flexitools/NAME.json), the first layer's winning: name => array(descriptor, layer, file)
		function fx_descriptors () {
			$found = array();
			foreach ( fx_layers() as $layer => $dir ) {
				foreach ( glob(fx_path($dir, "Resources/flexitools", "*.json")) ?: array() as $f ) {
					$base = basename($f, ".json");
					if ( $base == "index" ) continue;
					$d = json_decode((string)file_get_contents($f), true);
					if ( !is_array($d) || empty($d['name']) ) continue;
					if ( !isset($found[$d['name']]) ) $found[$d['name']] = array($d, $layer, $f);
				};
			};
			return $found;
		}

		# The directory of the tools there are (Resources/flexitools/index.json, copied from flexitools_core/tools.json): name => entry
		function fx_directory () {
			foreach ( fx_layers() as $layer => $dir ) {
				$f = fx_path($dir, "Resources/flexitools", "index.json");
				if ( !is_file($f) ) continue;
				$d = json_decode((string)file_get_contents($f), true);
				if ( !is_array($d) ) continue;
				$out = array();
				foreach ( $d['tools'] ?? array() as $t ) if ( !empty($t['name']) ) $out[$t['name']] = $t;
				return $out;
			};
			return array();
		}

		# An installer's manifest (Resources/NAME.json with "files"): the first layer that has one
		function fx_manifest ( $name ) {
			foreach ( fx_layers() as $layer => $dir ) {
				$f = fx_path($dir, "Resources", "$name.json");
				if ( !is_file($f) ) continue;
				$m = json_decode((string)file_get_contents($f), true);
				if ( is_array($m) ) return array($m, $layer, $dir);
			};
			return null;
		}

		# Run a command with a time limit: array(exit code, first line of its output); the command is a string, run without a shell when it has no spaces
		function fx_run ( $cmd, $seconds = 10 ) {
			$p = @proc_open($cmd, array(1 => array("pipe", "w"), 2 => array("pipe", "w")), $pipes);
			if ( !is_resource($p) ) return array(-1, "cannot run it");
			stream_set_blocking($pipes[1], false); stream_set_blocking($pipes[2], false);
			$out = ""; $start = microtime(true);
			while ( true ) {
				$st = proc_get_status($p);
				$out .= stream_get_contents($pipes[1]) . stream_get_contents($pipes[2]);
				if ( !$st['running'] ) break;
				if ( microtime(true) - $start > $seconds ) { proc_terminate($p, 9); proc_close($p); return array(-1, "did not answer within $seconds seconds"); };
				usleep(50000);
			};
			$out .= stream_get_contents($pipes[1]) . stream_get_contents($pipes[2]);
			$code = $st['exitcode'];
			proc_close($p);
			$lines = array_values(array_filter(array_map("trim", explode("\n", $out)), "strlen"));
			return array($code, $lines ? $lines[count($lines) - 1] : "");
		}

		function fx_level_rank ( $l ) { return array("ok" => 0, "skip" => 0, "warn" => 1, "bad" => 2)[$l] ?? 0; }

		# Run one check of a descriptor: array(level ok|warn|bad|skip, what happened). LEVEL is what a failure counts as (default bad)
		function fx_check ( $c, $done ) {
			$fail = $c['level'] ?? "bad";
			if ( ( $c['scope'] ?? "" ) == "project" ) return array("skip", "depends on the project: not checked here");
			if ( !empty($c['after']) && ( $done[$c['after']][0] ?? "bad" ) != "ok" ) return array("skip", "not run: it needs the check \"" . $c['after'] . "\" to pass");
			switch ( $c['type'] ?? "" ) {

				case "file_in_layer":
					$hits = fx_find_all($c['kind'], $c['file']);
					if ( !$hits ) return array($fail, $c['kind'] . "/" . $c['file'] . " is in none of the layers");
					$first = key($hits); $note = count($hits) > 1 ? "; also in " . implode(", ", array_slice(array_keys($hits), 1)) . " (hidden by it)" : "";
					return array("ok", "found in the $first layer: " . current($hits) . $note);

				case "files_present":
					$files = $c['files'] ?? array();
					if ( !empty($c['glob']) ) foreach ( fx_layers() as $dir ) foreach ( glob(fx_path($dir, $c['kind'], $c['glob'])) ?: array() as $f ) $files[] = basename($f);
					$files = array_values(array_unique($files));
					$missing = array(); $layers = array();
					foreach ( $files as $f ) { $h = fx_find_all($c['kind'], $f); if ( !$h ) $missing[] = $f; else $layers[key($h)] = 1; };
					if ( $missing ) return array($fail, count($missing) . " of " . count($files) . " missing in " . $c['kind'] . "/: " . implode(", ", array_slice($missing, 0, 6)) . ( count($missing) > 6 ? " …" : "" ));
					if ( count($layers) > 1 ) return array("warn", "all " . count($files) . " are there, but from different layers (" . implode(", ", array_keys($layers)) . "): they may not be from one version");
					return array("ok", "all " . count($files) . " files are there" . ( $layers ? " (" . key($layers) . " layer)" : "" ));

				case "manifest_current":
					$m = fx_manifest($c['component']);
					if ( !$m ) return array($fail, "no installer manifest (Resources/" . $c['component'] . ".json): it was not installed with its installer");
					list($mf, $layer, $dir) = $m;
					$changed = array(); $gone = array();
					foreach ( $mf['files'] ?? array() as $rel => $sha ) {
						$p = ( $dir == "." ? "" : rtrim($dir, "/") . "/" ) . ltrim($rel, "/");
						if ( !is_file($p) ) $gone[] = $rel; else if ( hash_file("sha256", $p) !== $sha ) $changed[] = $rel;
					};
					$what = "version " . ( $mf['version'] ?? "?" ) . ", commit " . ( $mf['commit'] ?? "?" ) . ", installed " . substr($mf['installed'] ?? "?", 0, 10) . " in the $layer layer";
					if ( $gone ) return array($fail, "$what; missing since: " . implode(", ", array_slice($gone, 0, 5)));
					if ( $changed ) return array("warn", "$what; changed since the install: " . implode(", ", array_slice($changed, 0, 5)) . ( count($changed) > 5 ? " …" : "" ));
					return array("ok", "$what; " . count($mf['files'] ?? array()) . " files match");

				case "command_runs":
					$cmd = str_replace("{venv}", fx_venv(), $c['command'] ?? "");
					if ( !empty($c['setting']) && function_exists("getset") && ( $v = getset($c['setting']) ) ) $cmd = $v;
					if ( $cmd === "" ) return array($fail, "no command given");
					list($code, $line) = fx_run(escapeshellarg($cmd) . " " . str_replace("{venv}", fx_venv(), $c['args'] ?? "--version"), (int)( $c['timeout'] ?? 15 ));
					if ( $code === 0 ) return array("ok", "$cmd answers" . ( $line !== "" ? ": " . $line : "" ));
					return array($fail, "$cmd does not run as the web server's user" . ( $line !== "" ? ": " . $line : "" ));

				case "env_or_setting":
					$v = ""; $from = "";
					if ( !empty($c['setting']) && function_exists("getset") && ( $x = getset($c['setting']) ) ) { $v = $x; $from = "setting " . $c['setting']; };
					foreach ( (array)( $c['env'] ?? array() ) as $e ) if ( $v === "" && ( $x = getenv($e) ?: ( $_SERVER[$e] ?? "" ) ) ) { $v = $x; $from = $e; };
					if ( $v === "" ) return array($fail, "not set (" . implode(" or ", array_filter(array_merge(array($c['setting'] ?? ""), (array)( $c['env'] ?? array() )))) . ")");
					$is = $c['is'] ?? "";
					if ( $is == "executable" && !is_executable($v) ) return array($fail, "$from = $v is not an executable file");
					if ( $is == "file" && !is_file($v) ) return array($fail, "$from = $v is not a file");
					if ( $is == "dir" && !is_dir($v) ) return array($fail, "$from = $v is not a folder");
					return array("ok", "$from = $v");

				case "folder_exists":
					$path = $c['path'] ?? "";
					if ( !empty($c['setting']) && function_exists("getset") ) $path = getset($c['setting']) ?: $path;
					if ( $path === "" ) return array($fail, "no folder given");
					return is_dir($path) ? array("ok", "$path exists" . ( is_readable($path) ? "" : " but cannot be read by the web server" )) : array($fail, "$path (in this project) does not exist");

				case "folder_writable":
					$path = $c['path'] ?? "";
					if ( !empty($c['setting']) && function_exists("getset") ) $path = getset($c['setting']) ?: $path;
					if ( $path === "" ) return array($fail, "no folder given");
					if ( !is_dir($path) ) return array($fail, "$path (in this project) does not exist");
					return is_writable($path) ? array("ok", "$path is writable") : array($fail, "$path exists but the web server cannot write to it");

				case "php_call":
					$f = fx_find_all($c['kind'], $c['file']);
					if ( !$f ) return array($fail, $c['kind'] . "/" . $c['file'] . " is in none of the layers");
					try {
						require_once(current($f));
						if ( !is_callable($c['call']) ) return array($fail, $c['call'] . " does not exist in " . current($f) . " (an older version of the file than this descriptor expects?)");
						$rows = call_user_func($c['call']);
					} catch ( Throwable $e ) { return array($fail, "failed: " . $e->getMessage()); };
					$worst = "ok"; $text = array();
					foreach ( $rows as $r ) { if ( fx_level_rank($r[0]) > fx_level_rank($worst) ) $worst = $r[0]; $text[] = $r[1]; };
					return array($worst, implode("; ", $text));
			};
			return array("warn", "unknown check type \"" . ( $c['type'] ?? "" ) . "\"");
		}

		# All components: name => array(descriptor, layer, file, rows: [id => array(level, text, title, fix)], status ok|warn|bad)
		function fx_status () {
			$out = array();
			foreach ( fx_descriptors() as $name => $info ) {
				list($d, $layer, $file) = $info;
				$rows = array(); $done = array();
				foreach ( $d['checks'] ?? array() as $i => $c ) {
					$id = $c['id'] ?? "check$i";
					$res = fx_check($c, $done);
					$done[$id] = $res;
					$rows[$id] = array($res[0], $res[1], $c['title'] ?? $id, $c['fix'] ?? "", $c['cli'] ?? array());
				};
				$out[$name] = array($d, $layer, $file, $rows, "ok");
			};
			# a required component that is not there (or is bad) counts against the one that needs it
			foreach ( $out as $name => &$o ) {
				foreach ( $o[0]['requires'] ?? array() as $r ) {
					$rn = $r['component']; $opt = !empty($r['optional']);
					$why = $r['why'] ?? "";
					if ( !isset($out[$rn]) && !empty($r['present']) ) {
						# no descriptor of its own, but the requirement says how to see that it is there
						$res = fx_check($r['present'], array());
						if ( $res[0] == "ok" ) { $o[3]["requires:$rn"] = array("ok", $res[1] . " (no descriptor of its own)", "Needs $rn", "", array()); continue; };
					};
					if ( !isset($out[$rn]) ) $o[3]["requires:$rn"] = array($opt ? "warn" : "bad", "needs $rn, which is not installed" . ( $why ? " ($why)" : "" ), "Needs $rn" . ( $opt ? " (optional)" : "" ), $r['fix'] ?? "Install $rn (see its entry in the list of components)", $r['cli'] ?? array());
				};
				$worst = "ok"; foreach ( $o[3] as $r ) if ( fx_level_rank($r[0]) > fx_level_rank($worst) ) $worst = $r[0];
				$o[4] = $worst;
			};
			unset($o);
			# a component that needs one that is itself bad
			foreach ( $out as $name => &$o ) foreach ( $o[0]['requires'] ?? array() as $r ) {
				$rn = $r['component'];
				if ( isset($out[$rn]) && $out[$rn][4] == "bad" && empty($r['optional']) ) { $o[3]["requires:$rn"] = array("bad", "needs $rn, which has problems of its own (see below)", "Needs $rn", "", array()); $o[4] = "bad"; };
			};
			unset($o);
			return $out;
		}
	};
?>
