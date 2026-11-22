<?php
// php tests/php/test-flexitools.php : the shared PHP of flexitools (XML positions and splices, the edit engine), on small self-made documents.
$M = __DIR__ . "/../../teitok_modules";
require "$M/flexitools-xml.php"; require "$M/flexitools-edit.php"; require "$M/flexitools-guard.php"; require "$M/flexitools-jobs.php";
$fails = 0; $n = 0;
function ok ( $c, $what ) { global $fails, $n; $n++; if ( !$c ) { $fails++; print "FAIL: $what\n"; } }

$raw = "<?xml version=\"1.0\"?>\r\n<!-- a <tok> in a comment -->\r\n<TEI><text><p id=\"p1\">a <tok id='w-1' n=\"x&gt;y\">b&amp;c</tok> <lb/><tok id=\"w-2\"/></p></text></TEI>\r\n";
$d = ft_parse($raw);
ok($d !== null && count($d['all']) == 6, "parse: elements counted, comments skipped");
$by = array(); foreach ( $d['all'] as $x ) if ( isset($x->attrs['id']) ) $by[$x->attrs['id']] = $x;
ok(substr($raw, $by['w-1']->s, 6) === "<tok i", "node start is the byte position of its tag");
ok(ft_node_text($d, $by['w-1']) === "b&c", "text with entities decoded");
ok($by['w-2']->ce === null && substr(ft_start_tag($d, $by['w-2']), -2) === "/>", "an empty element has no end tag");
ok(ft_node_text($d, $by['p1']) === "a b&c ", "text of an element includes inner elements' text");
ok(ft_parse("<a><b></a>") === null, "malformed: null");

// a tag edit changes one attribute and nothing else
$tag = ft_start_tag($d, $by['w-1']);
ok(ft_tag_set($tag, "id", "w-9") === "<tok id='w-9' n=\"x&gt;y\">", "set keeps position and quotes");
ok(ft_tag_set($tag, "conf", "0.5") === "<tok id='w-1' n=\"x&gt;y\" conf=\"0.5\">", "new attribute goes last");
ok(ft_tag_set($tag, "n", null) === "<tok id='w-1'>", "removed attribute takes its space");
ok(ft_tag_set($tag, "zz", null) === $tag, "removing an absent attribute changes nothing");
ok(ft_tag_set("<u/>", "a", "<&\">") === "<u a=\"&lt;&amp;&quot;>\"/>", "value escaped");
ok(ft_tag_open("<tok a=\"1\"/>") === "<tok a=\"1\">", "an empty tag opened");

// splices: outside the range every byte stays, CRLF included
$new = ft_splice($raw, array(array($by['w-1']->s, $by['w-1']->te, ft_tag_set($tag, "id", "w-9"))));
ok(strlen($new) === strlen($raw) && substr($new, -2) === "\r\n" && strpos($new, "w-9") !== false, "splice keeps the rest byte for byte");
try { ft_splice($raw, array(array(5, 20, "x"), array(10, 30, "y"))); ok(false, "overlapping splices refused"); } catch ( Exception $e ) { ok(true, "overlapping splices refused"); }
ok(ft_id_counter($d, "tok", "w-") === array("w-", 3), "next id after the highest");

// the engine, in a scratch corpus
$dir = sys_get_temp_dir() . "/ft-test-" . getmypid(); mkdir("$dir/xmlfiles", 0777, true); chdir($dir);
file_put_contents("xmlfiles/a.xml", "<r>x</r>");
$calls = 0;
$engine = array('apply' => function ( $t, $ops ) use ( &$calls ) { $calls++; foreach ( $ops as $o ) $t = str_replace("</r>", $o . "</r>", $t); return $t; },
                'cache' => "ft-test-" . getmypid(), 'code' => array($M, "*.php"), 'keep' => 3);
ok(ft_path("a") === "xmlfiles/a.xml" && ft_path("xmlfiles/a.xml") === "xmlfiles/a.xml" && ft_path("../a") === null && ft_path("nope") === null && ft_path("/etc/passwd") === null, "paths");
$h = sha1(file_get_contents("xmlfiles/a.xml"));
ok(ft_run($engine, "xmlfiles/a.xml", array("1", "2"), $h) === "<r>x12</r>" && $calls == 1, "operations applied");
ok(ft_run($engine, "xmlfiles/a.xml", array("1", "2"), $h) === "<r>x12</r>" && $calls == 1, "the same request is answered from the cache");
ok(ft_run($engine, "xmlfiles/a.xml", array("1", "2", "3"), $h) === "<r>x123</r>" && $calls == 2, "only the new operation is applied");
ok(ft_run($engine, "xmlfiles/a.xml", array("1"), $h) === "<r>x1</r>", "an undo (fewer operations) is right too");
try { ft_run($engine, "xmlfiles/a.xml", array("1"), "0000"); ok(false, "stale hash refused"); } catch ( Exception $e ) { ok(strpos($e->getMessage(), "changed since") !== false, "stale hash refused"); }
$out = ft_save($engine, "xmlfiles/a.xml", array("1"), $h);
ok($out === "<r>x1</r>" && file_get_contents("xmlfiles/a.xml") === "<r>x1</r>", "saved in place");
ok(file_get_contents("backups/a-" . date("Ymd") . ".xml") === "<r>x</r>", "the backup holds the old text");
ft_save($engine, "xmlfiles/a.xml", array("2"), sha1("<r>x1</r>"));
ok(file_get_contents("backups/a-" . date("Ymd") . ".xml") === "<r>x</r>", "the day's backup is made once");
ok(ft_write_doc("xmlfiles/a.xml", "not what is there", "z") === "the document changed in the meantime", "a write over a changed file is refused");
ok(ft_save($engine, "xmlfiles/a.xml", array(), "") === file_get_contents("xmlfiles/a.xml"), "no operations: the file is left alone");
foreach ( glob(rtrim(sys_get_temp_dir(), "/") . "/ft-test-" . getmypid() . "-cache/*") as $f ) unlink($f);
// jobs
$cfg = array('dir' => "tmp/jobs", 'cmd' => function ( $a ) { return implode(" ", array_map("escapeshellarg", $a)); });
$id = ft_start_task($cfg, "srcA", "run", array("sh", "-c", "echo hello; echo made > tmp/jobs/result.xml"), "me", "a test", array("extra" => 7), array("lock" => true, "out" => "tmp/jobs/result.xml", "target" => "xmlfiles/new.xml"));
ok(ft_lock_info($cfg, "srcA") !== null && ft_lock_info($cfg, "srcB") === null, "a running job locks its source");
for ( $i = 0; $i < 50 && ft_job($cfg, $id)['status'] === 'running'; $i++ ) usleep(100000);
$j = ft_job($cfg, $id);
ok($j['status'] === 'done' && $j['extra'] === 7 && $j['user'] === 'me', "the job ends done, with its meta");
ok(strpos(ft_log_tail($cfg, $id), "hello") !== false, "the log has the output");
ok(file_get_contents("xmlfiles/new.xml") === "made\n", "the result moved to the target");
ok(ft_lock_info($cfg, "srcA") === null, "the lock is gone");
$id2 = ft_start_task($cfg, "srcA", "run", array("sh", "-c", "echo again > tmp/jobs/result.xml"), "me", "again", array(), array("out" => "tmp/jobs/result.xml", "target" => "xmlfiles/new.xml"));
for ( $i = 0; $i < 50 && ft_job($cfg, $id2)['status'] === 'running'; $i++ ) usleep(100000);
ok(ft_job($cfg, $id2)['status'] === 'failed' && file_get_contents("xmlfiles/new.xml") === "made\n" && strpos(ft_log_tail($cfg, $id2), "never replaced") !== false, "an existing result is never replaced");
$id3 = ft_start_task($cfg, "k", "x", array("sh", "-c", "exit 1"), "me", "bad");
for ( $i = 0; $i < 50 && ft_job($cfg, $id3)['status'] === 'running'; $i++ ) usleep(100000);
ok(ft_job($cfg, $id3)['status'] === 'failed' && count(ft_jobs($cfg)) == 3 && ft_job($cfg, "../x") === null, "failed status, the list, a bad id");
print "$n checks, $fails failed\n"; exit($fails ? 1 : 0);
