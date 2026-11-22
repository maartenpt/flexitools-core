<?php
	// flexitools: background jobs of a TEITOK page, the same for every tool (a recognition, a model comparison, an alignment ...). A job is a detached
	// `sh` that writes its own pid, the command's output to a log, and the exit code to a done file, in the tool's job folder:
	//
	//   DIR/ID.json   what was started (id, source, kind, args, user, name, started, + the tool's own meta)
	//   DIR/ID.log    the command's output        DIR/ID.pid  while it runs        DIR/ID.done  the exit code, when it ended
	//   DIR/lock-SHA1(source).json   a lock on a source while a job on it runs (only for jobs that ask for one)
	//
	// $cfg = array( 'dir' => 'tmp/flexocr-jobs',                      // the job folder, relative to the corpus
	//               'cmd' => function ( $args ) { return "..."; } );  // shell command line for the tool and these arguments (its binary, environment, quoting)
	// Statuses: running, done, failed, stalled (no process any more and no exit code).

	function ft_jobdir ( $cfg ) { $d = $cfg['dir']; if ( !is_dir($d) ) @mkdir($d, 0775, true); return $d; };
	function ft_lockfile ( $cfg, $src ) { return ft_jobdir($cfg) . "/lock-" . sha1($src) . ".json"; };

	function ft_job_status ( $cfg, $job ) {
		$d = ft_jobdir($cfg);
		if ( file_exists("$d/{$job['id']}.done") ) return trim(file_get_contents("$d/{$job['id']}.done")) === '0' ? 'done' : 'failed';
		$pidf = "$d/{$job['id']}.pid";
		if ( !file_exists($pidf) ) return time() - strtotime($job['started']) < 10 ? 'running' : 'stalled';    // not started yet, or gone
		return trim((string)shell_exec('kill -0 ' . (int)file_get_contents($pidf) . ' 2>/dev/null && echo y')) == 'y' ? 'running' : 'stalled';
	};

	function ft_job ( $cfg, $id ) {
		if ( !preg_match('/^[A-Za-z0-9_-]+$/', (string)$id) ) return null;
		$f = ft_jobdir($cfg) . "/$id.json";
		if ( !file_exists($f) ) return null;
		$job = json_decode(file_get_contents($f), true);
		$job['status'] = ft_job_status($cfg, $job);
		return $job;
	};

	# the newest $n tasks (not locks or other json in the folder)
	function ft_jobs ( $cfg, $n = 50 ) {
		$out = array();
		foreach ( glob(ft_jobdir($cfg) . '/*.json') ?: array() as $f ) {
			if ( !preg_match('/^\d{8}-\d{6}-[0-9a-f]{6}\.json$/', basename($f)) ) continue;
			$j = json_decode(file_get_contents($f), true);
			if ( $j ) { $j['status'] = ft_job_status($cfg, $j); $out[] = $j; }
		};
		usort($out, function ( $a, $b ) { return strcmp($b['started'], $a['started']); });
		return array_slice($out, 0, $n);
	};

	# the running job that holds the lock on $src, or null (a finished or dead job keeps nothing locked)
	function ft_lock_info ( $cfg, $src ) {
		$f = ft_lockfile($cfg, $src);
		if ( !file_exists($f) ) return null;
		$job = ft_job($cfg, json_decode(file_get_contents($f), true)['id'] ?? '');
		if ( !$job || $job['status'] != 'running' ) { @unlink($f); return null; }
		return $job;
	};

	# Start a job. $args: the arguments for the tool's command. $meta: kept in the job's json. $opt:
	#   'lock'   => true    lock $key while it runs
	#   'out'    => PATH, 'target' => PATH    the result is written to 'out' and moved to 'target' only when that name is still free
	#                       (a transcription is never replaced; otherwise the job ends with code 3 and says where the result stayed)
	#   'before' => SHELL   run first (in the corpus folder); when it fails the command does not run (a backup before the tool edits a file)
	# The strings {id} and {dir} in $args and in 'out' become the job's id and its folder (a result named after the job). Returns the job id.
	function ft_start_task ( $cfg, $key, $kind, $args, $user, $name, $meta = array(), $opt = array() ) {
		$id = date('Ymd-His') . '-' . substr(sha1($key . microtime()), 0, 6);
		$d = ft_jobdir($cfg);
		$fill = function ( $s ) use ( $id, $d ) { return is_string($s) ? str_replace(array("{id}", "{dir}"), array($id, $d), $s) : $s; };
		$args = array_map($fill, $args);
		if ( isset($opt['out']) ) $opt['out'] = $fill($opt['out']);
		$q = function ( $s ) { return escapeshellarg($s); };
		$job = array_merge(array('id' => $id, 'source' => $key, 'fid' => $id, 'kind' => $kind, 'args' => $args, 'user' => $user, 'name' => $name, 'started' => date('c')), $meta);
		file_put_contents("$d/$id.json", json_encode($job, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
		$lock = !empty($opt['lock']) ? ft_lockfile($cfg, $key) : null;
		if ( $lock ) file_put_contents($lock, json_encode(array('id' => $id)));
		file_put_contents("$d/$id.log", date('c') . " task started\n");
		$cmd = call_user_func($cfg['cmd'], $args);
		$script = 'echo $$ > ' . $q("$d/$id.pid") . '; cd ' . $q(getcwd()) . ' && ' . (!empty($opt['before']) ? $opt['before'] . ' && ' : '') . $cmd . ' >> ' . $q("$d/$id.log") . ' 2>&1; rc=$?; ';
		if ( !empty($opt['out']) && !empty($opt['target']) ) {
			$out = $opt['out']; $target = $opt['target'];
			$script .= 'if [ $rc -eq 0 ]; then if [ -e ' . $q($target) . ' ]; then echo ' . $q("$target exists and is never replaced: the result stays in $out") . ' >> ' . $q("$d/$id.log") . '; rc=3; '
				. 'else mv ' . $q($out) . ' ' . $q($target) . '; fi; fi; ';
		};
		$script .= 'echo $rc > ' . $q("$d/$id.done") . '; rm -f ' . $q("$d/$id.pid") . ($lock ? ' ' . $q($lock) : '');
		shell_exec('sh -c ' . $q($script) . ' > /dev/null 2>&1 &');
		return $id;
	};

	function ft_log_tail ( $cfg, $id, $bytes = 20000 ) {
		$f = ft_jobdir($cfg) . "/$id.log";
		if ( !file_exists($f) ) return '';
		$size = filesize($f);
		return file_get_contents($f, false, null, max(0, $size - $bytes));
	};
?>
