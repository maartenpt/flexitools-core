<?php
	// flexitools-tools: what is installed in this TEITOK, for the page action=flexitools: one card per tool of the catalog that is here, with what it does, its version
	// and links to the TEITOK pages it comes with. Reads only files (manifests, the environment's package folders, the layers' Sources/): it starts no program and asks no
	// repository, so any user can have it. (c) Maarten Janssen, 2026

	require_once(function_exists("tt_find") && tt_find("Sources", "flexitools-catalog.php") ? tt_find("Sources", "flexitools-catalog.php") : __DIR__ . "/flexitools-catalog.php");

	if ( !function_exists("fx_tool_cards") ) {

		# The version of a Python package in TEITOK's environment, read from its package folder (NAME-VERSION.dist-info), or "" when it is not there
		function fx_dist_version ( $name ) {
			$norm = str_replace("-", "_", $name);
			foreach ( glob(rtrim(fx_venv(), "/") . "/lib/python*/site-packages/" . $norm . "-*.dist-info", GLOB_NOSORT) ?: array() as $d ) {
				if ( preg_match('/^' . preg_quote($norm, "/") . '-(\d[^\/]*)\.dist-info$/i', basename($d), $m) ) return $m[1];
			};
			return "";
		}

		# Whether a program of the entry is where TEITOK looks for it (no program is started)
		function fx_has_program ( $e ) {
			foreach ( $e['probe'] ?? array() as $x ) {
				list($path) = fx_program_path($x['name']);
				if ( is_file($path) && is_executable($path) ) return true;
			};
			return false;
		}

		# The links of an entry: array(array(href, title)) for the actions whose page is installed in a layer. Without CID the corpus actions (they need no file);
		# with a CID the file actions, each pointing at that file
		function fx_tool_links ( $e, $cid = "" ) {
			$out = array();
			foreach ( $e['actions'] ?? array() as $a ) {
				if ( !is_array($a) || !preg_match('/^[A-Za-z0-9_-]+$/', (string)( $a['action'] ?? "" )) ) continue;
				if ( ( $a['scope'] ?? "corpus" ) !== ( $cid !== "" ? "file" : "corpus" ) ) continue;
				$q = (string)( $a['query'] ?? "" );
				if ( $q !== "" && !preg_match('/^[A-Za-z0-9_=&.-]*$/', $q) ) continue;
				if ( !fx_find_all("Sources", $a['action'] . ".php") ) continue;
				$out[] = array("index.php?action=" . $a['action'] . ( $q !== "" ? "&" . $q : "" ) . ( $cid !== "" ? "&cid=" . rawurlencode($cid) : "" ), (string)( $a['title'] ?? $a['action'] ));
			};
			return $out;
		}

		# One card per catalog entry that is here: array(name, task, does, version, links, installed). An entry is here when its manifest, its package, its program or one of its pages is.
		# With a CID the links are what the tool can do with that file, and only the tools that can do something with it are returned.
		# The catalog entries that are not here are returned too, with installed false (for the administrators' list).
		function fx_tool_cards ( $cid = "" ) {
			$cards = array();
			foreach ( fx_catalog() as $name => $e ) {
				if ( !empty($e['root']) ) continue;                       # TEITOK itself is not a tool of the family
				$links = fx_tool_links($e, $cid);
				$anylinks = array_merge(fx_tool_links($e), fx_tool_links($e, "x"));      # a page of either kind makes it "here"
				$inst = fx_installed($e);
				$ver = $inst ? ( $inst['version'] !== "" ? $inst['version'] : $inst['commit'] ) : "";
				$dist = $ver === "" && !empty($e['command']) ? fx_dist_version($name) : "";
				$here = $inst || $dist !== "" || $anylinks || fx_has_program($e);
				$cards[$name] = array("name" => $name, "task" => $e['task'] ?? "", "does" => $e['does'] ?? "", "version" => $ver !== "" ? $ver : $dist, "links" => $links, "installed" => (bool)$here);
			};
			if ( $cid !== "" ) $cards = array_filter($cards, function ( $c ) { return $c['installed'] && $c['links']; });
			uasort($cards, function ( $a, $b ) { return array($b['installed'], $a['task'], $a['name']) <=> array($a['installed'], $b['task'], $b['name']); });
			return $cards;
		}
	};
?>
