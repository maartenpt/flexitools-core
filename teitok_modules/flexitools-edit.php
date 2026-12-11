<?php
	// flexitools: the engine of a TEITOK editor that is not specific to any editor. The editor sends the document's id, the hash of the text it
	// loaded and ALL its operations every time; the engine applies them to the file as it is on disk (with a cache of the results so far, so a
	// request applies only what is new), and writes the result back after a backup. What an operation is stays the tool's: it supplies
	// $engine['apply'] (callable: text, operations -> new text).
	//
	//   $engine = array( 'apply' => 'oe_apply',            // required
	//                    'cache' => 'ocr-edit',            // name of the cache folder in the system's temporary folder
	//                    'code'  => array(__DIR__, '*-ops.php'),   // folder and pattern of the files whose change must void the cache
	//                    'keep'  => 6 );                   // results kept per document (undo, redo, pages)
	//
	// Nothing is saved without a backup (backups/NAME-YYYYMMDD.xml, once a day) and a save is refused when the file is not the one the editor loaded.

	# TEITOK's folders for this request: an annotator, or a chosen workspace, has other ones than xmlfiles/ and backups/
	function ft_xmlfolder () { global $xmlfolder; return empty($xmlfolder) ? "xmlfiles" : $xmlfolder; };
	function ft_backupfolder () { global $backupfolder; return empty($backupfolder) ? "backups" : $backupfolder; };

	# xmlfiles/NAME.xml for a cid (NAME, NAME.xml or xmlfiles/NAME.xml); null when it is not a file there
	function ft_path ( $cid, $dir = null ) {
		$dir = $dir ?? ft_xmlfolder();
		$cid = preg_replace('#^(' . preg_quote($dir, '#') . '|xmlfiles)/#', "", trim($cid . ""));
		if ( $cid === "" || strpos($cid, "..") !== false || $cid[0] === "/" || strpos($cid, "\0") !== false ) return null;
		if ( substr($cid, -4) !== ".xml" ) $cid .= ".xml";
		return is_file("$dir/$cid") ? "$dir/$cid" : null;
	};

	# when the code that makes the results last changed: a changed operation must not be answered from the cache of the old one
	function ft_code_stamp ( $engine ) {
		list($dir, $pat) = $engine['code'] ?? array(null, null);
		$m = 0;
		if ( $dir ) foreach ( glob("$dir/$pat") ?: array() as $f ) $m = max($m, (int)@filemtime($f), (int)@filemtime(realpath($f) ?: $f));
		return (string)$m;
	};

	# a folder for the cache (outside the corpus): the system's temporary folder; null when it cannot be made
	function ft_cache_dir ( $engine ) {
		$dir = rtrim(sys_get_temp_dir(), "/") . "/" . ($engine['cache'] ?? "flexitools-edit") . "-cache";
		if ( !is_dir($dir) ) @mkdir($dir, 0700);
		return is_dir($dir) && is_writable($dir) ? $dir : null;
	};

	# The result of the operations on the file, without writing: the new text. Throws when they do not apply or when the file is no longer the one with this hash.
	function ft_run ( $engine, $path, $ops, $hash ) {
		$raw = file_get_contents($path);
		if ( $raw === false ) throw new Exception("the document cannot be read");
		$sum = sha1($raw);
		if ( $hash !== "" && $sum !== $hash ) throw new Exception("the document changed since it was loaded: reload the page");
		$dir = ft_cache_dir($engine);
		$doc = $dir ? "$dir/" . sha1(realpath($path)) . "-" : null;
		$code = ft_code_stamp($engine);
		$key = function ( $k ) use ( $sum, $ops, $code ) { return sha1($sum . $code . json_encode(array_slice($ops, 0, $k))); };
		$from = 0;
		if ( $doc ) for ( $k = count($ops); $k > 0; $k-- ) {
			$f = $doc . $key($k) . ".xml";
			if ( is_file($f) && ($c = @file_get_contents($f)) !== false ) { $raw = $c; $from = $k; @touch($f); break; };
		};
		if ( $from == count($ops) ) return $raw;
		$raw = call_user_func($engine['apply'], $raw, array_slice($ops, $from));
		if ( $doc ) {
			@file_put_contents($doc . $key(count($ops)) . ".xml", $raw);
			$old = glob($doc . "*.xml") ?: array();
			usort($old, function ( $a, $b ) { return @filemtime($b) - @filemtime($a); });
			foreach ( array_slice($old, $engine['keep'] ?? 6) as $f ) @unlink($f);
			foreach ( glob("$dir/*.xml") ?: array() as $f ) if ( @filemtime($f) < time() - 86400 ) @unlink($f);   # other documents: a day
		};
		return $raw;
	};

	# Backup (backups/NAME-YYYYMMDD.xml, when there is none for today yet), then the file itself, in place. Returns "" or what went wrong.
	function ft_write_doc ( $path, $old, $new, $backups = null ) {
		$backups = $backups ?? ft_backupfolder();
		# nothing is saved without a backup; the message says what to fix (on the server: the folder and its rights)
		if ( !is_dir($backups) && !@mkdir($backups, 0775) )
			return "nothing was saved: there is no folder $backups/ in the corpus for the backup, and the web server may not make one (an administrator can create it, writable by the web server)";
		$bu = "$backups/" . preg_replace("/\.xml$/", "-" . date("Ymd") . ".xml", basename($path));
		if ( !file_exists($bu) && @file_put_contents($bu, $old) === false )
			return "nothing was saved: the web server may not write the backup in $backups/ (an administrator can make the folder writable by the web server)";
		$fh = @fopen($path, "c+");
		if ( !$fh || !flock($fh, LOCK_EX) ) return "the document cannot be written";
		if ( stream_get_contents($fh) !== $old ) { flock($fh, LOCK_UN); fclose($fh); return "the document changed in the meantime"; };
		ftruncate($fh, 0); rewind($fh);
		$ok = fwrite($fh, $new) === strlen($new);
		fflush($fh); flock($fh, LOCK_UN); fclose($fh);
		return $ok ? "" : "the document could not be written completely";
	};

	# Apply and write; returns the new text. With no operations (or none that change anything) the file is left alone.
	function ft_save ( $engine, $path, $ops, $hash ) {
		$old = file_get_contents($path);
		$new = ft_run($engine, $path, $ops, $hash);
		if ( $new === $old ) return $new;
		$err = ft_write_doc($path, $old, $new);
		if ( $err !== "" ) throw new Exception($err);
		return $new;
	};
?>
