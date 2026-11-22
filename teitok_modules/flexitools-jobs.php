<?php
	// flexitools: background jobs of a TEITOK page, the same for every tool (a recognition, a model comparison, an alignment ...). A job is a detached
	// `sh` that writes its own pid, the command's output to a log, and the exit code to a done file, in the tool's job folder:
	//
	//   DIR/ID.json   what was started (id, source, kind, args, user, name, started, + the tool's own meta)
	//   DIR/ID.log    the command's output        DIR/ID.pid  while it runs        DIR/ID.done  the exit code, when it ended
	//   DIR/ID.queued while a serial job waits for its turn       DIR/ID.cancel   asked to stop (ft_stop_job)
	//   DIR/lock-SHA1(source).json   a lock on a source while a job on it runs (only for jobs that ask for one)
	//   DIR/ID.status the state, as flexasr's runner wrote it before it used this file (read for those older jobs only)
	//
	// $cfg = array( 'dir' => 'tmp/flexocr-jobs',                      // the job folder, relative to the corpus
	//               'cmd' => function ( $args ) { return "..."; } );  // shell command line for the tool and these arguments (its binary, environment, quoting)
	// Statuses: queued, running, done, failed, cancelled, stalled (no process any more and no exit code).

	function ft_jobdir ( $cfg ) { $d = $cfg['dir']; if ( !is_dir($d) ) @mkdir($d, 0775, true); return $d; };
	function ft_lockfile ( $cfg, $src ) { return ft_jobdir($cfg) . "/lock-" . sha1($src) . ".json"; };

	function ft_pid_alive ( $pid ) {
		if ( $pid <= 0 ) return false;
		if ( function_exists('posix_kill') ) return posix_kill($pid, 0);
		return trim((string)shell_exec('kill -0 ' . (int)$pid . ' 2>/dev/null && echo y')) == 'y';
	};

	function ft_job_status ( $cfg, $job ) {
		$d = ft_jobdir($cfg); $id = $job['id'];
		if ( file_exists("$d/$id.done") ) {
			if ( trim(file_get_contents("$d/$id.done")) === '0' ) return 'done';
			return file_exists("$d/$id.cancel") ? 'cancelled' : 'failed';
		};
		$pidf = "$d/$id.pid";
		$alive = file_exists($pidf) && ft_pid_alive((int)trim((string)@file_get_contents($pidf)));
		if ( file_exists("$d/$id.status") ) {                       // an older flexasr job: its runner wrote the state itself
			$st = trim((string)@file_get_contents("$d/$id.status")) ?: 'failed';
			return in_array($st, array('queued', 'running')) && !$alive ? 'failed' : $st;
		};
		if ( !file_exists($pidf) ) return time() - strtotime($job['started']) < 10 ? 'running' : 'stalled';    // not started yet, or gone
		if ( !$alive ) return 'stalled';
		return file_exists("$d/$id.queued") ? 'queued' : 'running';
	};

	# Stop a job: mark it cancelled and end the processes its runner started (the runner then writes its exit code and removes its lock).
	# Returns the number of processes signalled; 0 when there was none.
	function ft_stop_job ( $cfg, $job ) {
		$d = ft_jobdir($cfg); $id = $job['id'];
		touch("$d/$id.cancel");
		$pid = (int)trim((string)@file_get_contents("$d/$id.pid"));
		if ( !ft_pid_alive($pid) ) return 0;
		$kids = function ( $p ) use ( &$kids ) {
			$out = array();
			foreach ( array_filter(explode("\n", trim((string)shell_exec('pgrep -P ' . (int)$p . ' 2>/dev/null')))) as $k ) $out = array_merge($out, $kids((int)$k), array((int)$k));
			return $out;
		};
		$n = 0;
		foreach ( $kids($pid) as $k ) { if ( function_exists('posix_kill') ) posix_kill($k, 15); else shell_exec('kill -TERM ' . (int)$k); $n++; };
		return $n;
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

	# the queued or running job that holds the lock on $src, or null (a finished or dead job keeps nothing locked)
	function ft_lock_info ( $cfg, $src ) {
		$f = ft_lockfile($cfg, $src);
		if ( !file_exists($f) ) return null;
		$job = ft_job($cfg, json_decode((string)@file_get_contents($f), true)['id'] ?? '');
		if ( !$job || !in_array($job['status'], array('queued', 'running')) ) { @unlink($f); return null; };
		return $job;
	};

	# every source that is locked now: source => job
	function ft_locks ( $cfg ) {
		$out = array();
		foreach ( glob(ft_jobdir($cfg) . '/lock-*.json') ?: array() as $f ) {
			$info = json_decode((string)@file_get_contents($f), true);
			if ( !isset($info['source']) ) continue;
			if ( $job = ft_lock_info($cfg, $info['source']) ) $out[$info['source']] = $job;
		};
		return $out;
	};

	# remove a lock by hand (a dead job must not keep its source)
	function ft_lock_release ( $cfg, $src ) { @unlink(ft_lockfile($cfg, $src)); };

	# Start a job. $args: the arguments for the tool's command. $meta: kept in the job's json. $opt:
	#   'lock'   => true    lock $key while it runs; when another job holds that lock, nothing starts and the result is null
	#   'serial' => true    one such job at a time in this folder (where `flock` exists, as on Linux): the others wait as "queued"
	#   'out'    => PATH, 'target' => PATH    the result is written to 'out' and moved to 'target' only when that name is still free
	#                       (a transcription is never replaced; otherwise the job ends with code 3 and says where the result stayed); the folder
	#                       of 'target' is made when it is missing
	#   'before' => SHELL   run first (in the corpus folder); when it fails the command does not run (a backup before the tool edits a file)
	# The strings {id} and {dir} in $args and in 'out' become the job's id and its folder (a result named after the job). Returns the job id (null: locked).
	function ft_start_task ( $cfg, $key, $kind, $args, $user, $name, $meta = array(), $opt = array() ) {
		$id = date('Ymd-His') . '-' . substr(sha1($key . microtime()), 0, 6);
		$d = ft_jobdir($cfg);
		$fill = function ( $s ) use ( $id, $d ) { return is_string($s) ? str_replace(array("{id}", "{dir}"), array($id, $d), $s) : $s; };
		$args = array_map($fill, $args);
		if ( isset($opt['out']) ) $opt['out'] = $fill($opt['out']);
		$q = function ( $s ) { return escapeshellarg($s); };
		unset($meta['id']);                            // the id is made here
		$job = array_merge(array('id' => $id, 'source' => $key, 'fid' => $id, 'kind' => $kind, 'args' => $args, 'user' => $user, 'name' => $name, 'started' => date('c')), $meta);
		$lock = !empty($opt['lock']) ? ft_lockfile($cfg, $key) : null;
		if ( $lock ) {
			if ( ft_lock_info($cfg, $key) ) return null;
			file_put_contents("$d/$id.json", json_encode($job, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));   // before the lock: nobody takes it for a dead job
			$fh = @fopen($lock, 'x');                  // 'x': fails when the file exists, so two clicks cannot both win
			if ( !$fh ) { @unlink("$d/$id.json"); return null; };
			fwrite($fh, json_encode(array('id' => $id, 'source' => $key, 'user' => $user, 'since' => date('c')))); fclose($fh);
		} else file_put_contents("$d/$id.json", json_encode($job, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
		file_put_contents("$d/$id.log", date('c') . " task started\n");
		$cmd = call_user_func($cfg['cmd'], $args);
		$work = (!empty($opt['before']) ? $opt['before'] . ' && ' : '') . $cmd . ' >> ' . $q("$d/$id.log") . ' 2>&1';
		if ( !empty($opt['serial']) ) {
			touch("$d/$id.queued");
			$inner = 'sh -c ' . $q('rm -f ' . $q("$d/$id.queued") . '; ' . $work);
			$work = 'if command -v flock >/dev/null 2>&1; then flock ' . $q("$d/run.lock") . ' ' . $inner . '; else ' . $inner . '; fi';
		};
		$script = 'echo $$ > ' . $q("$d/$id.pid") . '; cd ' . $q(getcwd()) . ' && { ' . $work . '; }; rc=$?; ';
		if ( !empty($opt['out']) && !empty($opt['target']) ) {
			$out = $opt['out']; $target = $opt['target'];
			$script .= 'if [ $rc -eq 0 ]; then mkdir -p ' . $q(dirname($target)) . '; if [ -e ' . $q($target) . ' ]; then echo ' . $q("$target exists and is never replaced: the result stays in $out") . ' >> ' . $q("$d/$id.log") . '; rc=3; '
				. 'else mv ' . $q($out) . ' ' . $q($target) . '; fi; fi; ';
		};
		$script .= 'echo $rc > ' . $q("$d/$id.done") . '; rm -f ' . $q("$d/$id.pid") . ' ' . $q("$d/$id.queued") . ($lock ? ' ' . $q($lock) : '');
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
