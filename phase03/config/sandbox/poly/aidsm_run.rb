# AIDSM-SWB1 hidden-test runner, Ruby (SB-A, SB-X; harness/sba.py). Written by Claude Code, not by a model under test.
# hidden_test.rb registers tests with `test("name") { ... }` and checks with check(cond, msg), check_equal(want, got).
# Prints AIDSM-RESULT {passed, failed}; prints the run's marker only if every test passed and the count is the
# expected one. The marker file is read and removed before the code under test is loaded; `exit` in that code is
# caught as a failure, `exit!` leaves the marker unprinted (a fail).
require 'json'
AIDSM_MARKER = File.read('.aidsm_marker').strip
File.delete('.aidsm_marker')
$aidsm_expected = ARGV[0] ? Integer(ARGV[0]) : nil
$aidsm_tests = []
$LOAD_PATH.unshift(Dir.pwd)
class AidsmCheckFailed < StandardError; end
def test(name, &blk)
  $aidsm_tests << [name, blk]
end
def check(cond, msg = 'assertion failed')
  raise AidsmCheckFailed, msg unless cond
end
def check_equal(want, got, msg = nil)
  return if want == got
  raise AidsmCheckFailed, "#{msg ? msg + ': ' : ''}expected #{want.inspect}, got #{got.inspect}"
end
def check_raises(klass = StandardError)
  yield
rescue klass => e
  e
else
  raise AidsmCheckFailed, "expected #{klass}"
end
passed = []
failed = {}
begin
  load File.join(Dir.pwd, 'hidden_test.rb')
rescue Exception => e # rubocop:disable Lint/RescueException
  failed['<import>'] = "#{e.class}: #{e.message}"[0, 300]
end
$aidsm_tests.each do |n, b|
  b.call
  passed << n
rescue Exception => e # rubocop:disable Lint/RescueException
  failed[n] = "#{e.class}: #{e.message}"[0, 300]
end
$stdout.write("\nAIDSM-RESULT " + JSON.generate({ passed: passed, failed: failed }) + "\n")
$stdout.write("\n#{AIDSM_MARKER}\n") if failed.empty? && ($aidsm_expected.nil? || passed.size == $aidsm_expected)
$stdout.flush
exit!(failed.empty? ? 0 : 1)
