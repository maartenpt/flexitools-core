<?php
	// flexitools: what a request of the editor needs around the work: memory for a large document, a JSON answer
	// even when PHP dies, and the JSON answer itself.

	// Memory for a large document: parsing takes some twenty times the file's size, and a save holds the parse and the
	// editor's data of the new version at once (a 4.8 MB manuscript: ~110 MB, over PHP's usual 128 MB). Never lowers it.
	function ft_room ( $path ) {
		$want = 64 * 1048576 + 60 * (int)@filesize($path);
		$cur = trim((string)ini_get('memory_limit'));
		if ( $cur === "-1" ) return;
		$n = (int)$cur; $u = strtolower(substr($cur, -1));
		$bytes = $u == "g" ? $n * 1073741824 : ($u == "m" ? $n * 1048576 : ($u == "k" ? $n * 1024 : $n));
		if ( $want > $bytes ) @ini_set('memory_limit', (string)ceil($want / 1048576) . "M");
	}
	// a request of the editor answers in JSON even when PHP dies (out of memory, a fatal error): no HTML error page
	function ft_guard ( $path ) {
		ft_room($path);
		@ini_set('display_errors', '0');
		ob_start();
		register_shutdown_function(function () {
			$e = error_get_last();
			if ( !$e || !in_array($e['type'], array(E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR)) ) return;
			while ( ob_get_level() ) ob_end_clean();
			http_response_code(500);
			header("Content-Type: application/json; charset=utf-8");
			$why = strpos($e['message'], "Allowed memory size") !== false ? "the server ran out of memory for this document" : "the server stopped with an error";
			print json_encode(array("error" => "$why; nothing was saved (" . basename($e['file']) . ":" . $e['line'] . ")"));
		});
	}

	function ft_json ( $data, $code = 200 ) {
		while ( ob_get_level() ) ob_end_clean();
		http_response_code($code);
		header("Content-Type: application/json; charset=utf-8");
		print json_encode($data, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
		exit;
	};
?>
