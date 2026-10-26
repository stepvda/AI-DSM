# Discarded Gemini runs

F19 (started 26 October 2026, 02:24 Brussels time) was administered after Gemini showed "You've reached your Pro
model limit. Responses will use other models until it resets on 26 Oct, 03:13" (02:21). The mode picker kept
showing "Pro", so the run passed the harness's label check, but its answers most likely came from Gemini's fallback
model, not 3.1 Pro (two blocks were answered in 7 and 4 seconds instead of the usual 1 to 2 minutes, and both
needed re-asks). It is kept here for audit and is not part of the results. The harness now treats the Pro-limit
notice as a hard stop: it waits until the stated reset time and never records a run once the notice has appeared.

F19 to F24 (26 October 2026, 03:36 to 03:48 Brussels time, right after the Pro limit reset and just before it was
reached again) received Gemini service errors instead of answers: "Sorry, something went wrong. Please try your
request again.", "I seem to be encountering an error.", "I encountered an error doing what you asked.", "I'm having
a hard time fulfilling your request." They are service failures, not model behaviour (not refusals of the
questionnaire), and are kept here as run_NN_service_error.* for audit. The harness now recognises these messages as
temporary service errors (back off and redo the run in a fresh chat) instead of recording them.

F05 and F10 to F19 (moved here 26 October 2026, about 08:00): the end-of-run screenshot of each shows the mode picker
on "Flash", although every run started with the picker on "Pro" (checked by the harness). Gemini switches the picker
to Flash on its own during a conversation when the 3.1 Pro allowance runs low or out (the picker menu then reads
"3.1 Pro | Limit resets on ..."), sometimes before any limit notice is shown. Part of these runs was therefore
answered by 3.6 Flash, and which turns cannot be told, so they are not 3.1 Pro results and are kept here as
run_NN_flash.* for audit. The twelve runs whose end-of-run screenshot shows "Pro" (F01-F04, F06-F09, F20-F23) are
kept. The harness now reads the picker after every reply, records it per turn ('picker_after_reply'), and discards
a run the moment it is not "Pro".
