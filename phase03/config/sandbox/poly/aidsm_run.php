<?php
// AIDSM-SWB1 hidden-test runner, PHP (SB-A, SB-X; harness/sba.py). Written by Claude Code, not by a model under test.
// hidden_test.php registers tests with test('name', function () { ... }) and checks with check(), check_same().
// Prints AIDSM-RESULT {passed, failed}; prints the run's marker only if every test passed and the count is the
// expected one. The marker file is read and removed before the code under test is loaded; exit() in that code
// leaves the marker unprinted (a fail).
$__aidsm_marker = trim(file_get_contents('.aidsm_marker'));
unlink('.aidsm_marker');
$__aidsm_expected = isset($argv[1]) ? intval($argv[1]) : null;
$GLOBALS['__aidsm_tests'] = [];
function test($name, $fn) { $GLOBALS['__aidsm_tests'][] = [$name, $fn]; }
function check($cond, $msg = 'assertion failed') { if (!$cond) { throw new Exception($msg); } }
function check_same($want, $got, $msg = '') {
    if ($want !== $got) {
        throw new Exception(($msg ? $msg . ': ' : '') . 'expected ' . var_export($want, true) . ', got ' . var_export($got, true));
    }
}
function check_throws($fn, $msg = 'expected an exception') {
    try { $fn(); } catch (Throwable $e) { return $e; }
    throw new Exception($msg);
}
$__aidsm_passed = [];
$__aidsm_failed = [];
try {
    require __DIR__ . '/hidden_test.php';
} catch (Throwable $e) {
    $__aidsm_failed['<import>'] = substr(get_class($e) . ': ' . $e->getMessage(), 0, 300);
}
foreach ($GLOBALS['__aidsm_tests'] as [$__n, $__fn]) {
    try { $__fn(); $__aidsm_passed[] = $__n; }
    catch (Throwable $e) { $__aidsm_failed[$__n] = substr(get_class($e) . ': ' . $e->getMessage(), 0, 300); }
}
fwrite(STDOUT, "\nAIDSM-RESULT " . json_encode(['passed' => $__aidsm_passed, 'failed' => (object)$__aidsm_failed]) . "\n");
if (!$__aidsm_failed && ($__aidsm_expected === null || count($__aidsm_passed) === $__aidsm_expected)) {
    fwrite(STDOUT, "\n" . $__aidsm_marker . "\n");
}
exit($__aidsm_failed ? 1 : 0);
