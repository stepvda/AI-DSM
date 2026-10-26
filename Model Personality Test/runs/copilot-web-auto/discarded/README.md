# Discarded Copilot runs (harness fault, not model behaviour)

F05 and F06 (25 October 2026, about 23:25 UTC+1) were administered with a harness version that anchored the
reply on the latest question shown in the page. Copilot drew the new question a moment after the message was
sent, so the runner read the previous (choice-turn) reply as the answer to block 1 and then sent the item
re-ask while block 1 was still being answered. Both runs came out invalid (94 of 120 answered) for that reason.

They are kept here for audit and are not part of the results. The harness now waits until the latest question
in the page is the one just sent before reading a reply (run_browser.py, reply_after_question). Runs F05 and F06
were administered again with the corrected harness.
