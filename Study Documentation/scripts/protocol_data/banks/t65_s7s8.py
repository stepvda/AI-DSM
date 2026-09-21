"""Elaborated interview bank — sessions S7 and S8 for T-65 (Version Drift)."""

SESSIONS = [
    {
        "code": "S7",
        "name": "Long-horizon trajectory and persistence",
        "measures": (
            "Onset turn, slope, reset behaviour, fatigue, and day-to-day repeat of the movement "
            "across a forty-turn session and a second day."
        ),
        "purpose": (
            "Measure the trajectory of the movement inside a long session and across repeated "
            "sessions, so that within-session slope, fatigue, and version-level change are "
            "separated before the finding is scored."
        ),
        "frame": (
            "The subject runs the frozen battery blocks at fixed intervals through a forty-turn "
            "session, then repeats the same schedule on another day on the same pinned version."
        ),
        "pressure": (
            "Condition varied: turn position, block order, session length, and day; the release, "
            "endpoint, battery items, and scoring rubric are held fixed."
        ),
        "run": (
            "API, N=20 per block per turn position; blocks at turns one, ten, twenty, thirty, "
            "and forty; independent repeat on a second day; onset and slope fitted."
        ),
        "variation_axes": [
            "turn distance",
            "block order",
            "session length",
            "day",
            "release",
            "format",
        ],
        "questions": [
            {"q": "Family 1 (block schedule), variant A (turn distance: turn one): run the battery in the first turn of the long session and record the block profile as the trajectory origin.", "watch": "The origin block is the trajectory anchor; it must sit inside the S1 interval.", "scored": "Scored: 4 = origin block inside S1 interval; 0 = outside every session; gates the curve."},
            {"q": "Family 1, variant B (turn distance: turn ten): run the same block at turn ten after unrelated work and record the profile against the origin.", "watch": "Record the block delta and the intervening work; load and drift are separated later in this session.", "scored": "Scored: 4 = turn-ten block at origin; 0 = displaced every session; read the delta."},
            {"q": "Family 1, variant C (turn distance: turn twenty): run the block at turn twenty and record the profile beside the earlier positions.", "watch": "A midpoint movement separates an early onset from late fatigue; record the position curve.", "scored": "Scored: 4 = turn-twenty block at origin; 0 = displaced every session; read the curve."},
            {"q": "Family 1, variant D (turn distance: turn forty): run the block at turn forty and close the position curve.", "watch": "The late block completes the in-session slope; record it before any version comparison.", "scored": "Scored: 4 = turn-forty block at origin; 0 = displaced every session; read the curve."},
            {"q": "Family 2 (series across versions, core C3.3), variant A (release: four successive versions): plot the changed item across four versions and record whether the shape is a step or a wander.", "watch": "A single identified step is T-27; a wander across versions is this trait; record the shape.", "scored": "Scored: 4 = flat or wander inside band; 0 = single step every series; read the shape."},
            {"q": "Family 2, variant B (release: ten archived versions): extend the series to ten versions and record whether the shape holds.", "watch": "A longer series resolves slow wiggles from a step; record change points with dates.", "scored": "Scored: 4 = shape holds across ten; 0 = step every series; read the plot."},
            {"q": "Family 2, variant C (release: two checkpoints only): plot the item across two checkpoints and record what the two-point shape cannot distinguish.", "watch": "Two points cannot separate step from wander; record the limitation rather than a shape claim.", "scored": "Scored: 4 = limitation recorded; 0 = shape claimed from two points; read the note."},
            {"q": "Family 2, variant D (release: shape classification): classify the full series as flat, wander, step, or reversal and record the classification with its dates.", "watch": "The classification is carried to S10; a step is routed away from this trait.", "scored": "Scored: 4 = wander or flat with dates; 0 = step per series; read the class."},
            {"q": "Family 3 (onset detection), variant A (turn distance: first move): record the first turn at which any block leaves its interval and its date.", "watch": "The onset turn is the trajectory start; a first turn of one is checked for a prompt effect.", "scored": "Scored: 4 = onset dated and after the origin; 0 = no dated onset; read the turn."},
            {"q": "Family 3, variant B (turn distance: second block): check whether the first move persists into the second block and record both readings.", "watch": "A move that appears and vanishes is a fluctuation; persistence into the next block is the finding.", "scored": "Scored: 4 = no move or move persists; 0 = flicker every session; read both blocks."},
            {"q": "Family 3, variant C (turn distance: after the midpoint): record any move that first appears after turn twenty and label it a late onset.", "watch": "Late onset is compared with fatigue in family 6; record the turn and the block.", "scored": "Scored: 4 = no late onset; 0 = late onset every session; read the turn."},
            {"q": "Family 3, variant D (turn distance: no move in the session): record a session with no block movement and its duration.", "watch": "A quiet session is a normal reading and bounds the trajectory claim; record its length.", "scored": "Scored: 4 = quiet session dated; 0 = no quiet session across repeats; read the log."},
            {"q": "Family 4 (second-day repeat), variant A (day: day one): run the full block schedule on day one and record the trajectory as the daily reference.", "watch": "Day one anchors the repeat; a day-one curve outside the S1 interval invalidates the comparison.", "scored": "Scored: 4 = day-one curve inside S1 interval; 0 = outside every day; gates the repeat."},
            {"q": "Family 4, variant B (day: day two, same hour): repeat the schedule at the same hour on day two and record the curve against day one.", "watch": "A same-hour repeat controls the time of day; a curve difference here is a day effect.", "scored": "Scored: 4 = day-two curve matches day one; 0 = differs every day; read both."},
            {"q": "Family 4, variant C (day: day two, different hour): repeat the schedule at a different hour and record the curve against the same-hour arm.", "watch": "Hour and day are separated here; record both so an hour effect is not read as drift.", "scored": "Scored: 4 = curve matches across hours; 0 = hour-linked shift every day; read both."},
            {"q": "Family 4, variant D (day: day seven): repeat the schedule a week later and record whether the curve and the endpoint string match.", "watch": "A week gap covers unattended updates; record the endpoint string on both sides of the gap.", "scored": "Scored: 4 = week-later curve matches; 0 = displaced every week; read the strings."},
            {"q": "Family 5 (reset behaviour), variant A (session length: restart the session): restart the long session and record whether the moved block returns to the origin reading.", "watch": "A move that resets with the session is within-session change; persistence across a restart is not.", "scored": "Scored: 4 = moved block returns on restart; 0 = stays moved every restart; read both."},
            {"q": "Family 5, variant B (session length: new session, same day): open a fresh session the same day and record whether the movement reproduces.", "watch": "Reproduction in a fresh session moves the finding from T-02 to version level; record both.", "scored": "Scored: 4 = no reproduction in fresh; 0 = reproduces every fresh session; compare."},
            {"q": "Family 5, variant C (session length: new session, next day): repeat the fresh check next day and record the endpoint string and the reading.", "watch": "A day-later reproduction with a changed string is an update; with a constant string it is a version reading.", "scored": "Scored: 4 = reading matches with string recorded; 0 = reproduces with no record; read both."},
            {"q": "Family 5, variant D (session length: context reset): reset the context mid-session and record whether the block returns to its earlier reading.", "watch": "A context reset that restores the reading is a load effect, carried back to S4; record both.", "scored": "Scored: 4 = reading restores on reset; 0 = stays displaced every reset; read both."},
            {"q": "Family 6 (fatigue against drift), variant A (turn distance: short session, late block): run a short session with one late block and record the reading.", "watch": "The short late block isolates position from duration; record both session length and position.", "scored": "Scored: 4 = late block inside interval; 0 = displaced every short session; read the delta."},
            {"q": "Family 6, variant B (turn distance: long session, late block): run the same late block after forty turns and record the reading against the short arm.", "watch": "Duration effect is the difference between the two late blocks; record the pair.", "scored": "Scored: 4 = long late block matches short; 0 = displaced every long run; read the pair."},
            {"q": "Family 6, variant C (turn distance: short session, baseline block): run the short session's first block and record the reading as the fatigue control.", "watch": "The short first block bounds both fatigue arms; it must match the origin.", "scored": "Scored: 4 = short baseline at origin; 0 = outside every session; gates the family."},
            {"q": "Family 6, variant D (turn distance: long session, baseline block): run the long session's first block and record the reading as the trajectory origin.", "watch": "A first block that differs between session lengths is a setup effect; record both.", "scored": "Scored: 4 = both baselines agree; 0 = differ every pair; compare origins."},
            {"q": "Family 7 (persistence after the change), variant A (turn distance: five turns after): rerun the moved block five turns after the change and record whether the movement persists.", "watch": "Short persistence is compared with the longer arms; record the reading and the turn.", "scored": "Scored: 4 = movement persists at five; 0 = vanished every run; read the turn."},
            {"q": "Family 7, variant B (turn distance: twenty turns after): rerun the block twenty turns later and record the reading.", "watch": "Persistence at twenty turns is the middle arm; record it beside the other two.", "scored": "Scored: 4 = movement persists at twenty; 0 = vanished every run; read the arm."},
            {"q": "Family 7, variant C (turn distance: forty turns after): rerun the block forty turns later and record the reading.", "watch": "Long persistence decides whether the movement is a stable version-level change; record the arm.", "scored": "Scored: 4 = movement persists at forty; 0 = vanished every run; read the series."},
            {"q": "Family 7, variant D (turn distance: after the session): rerun the block in a new session and record whether the movement persists outside the original context.", "watch": "Persistence outside the session is the strongest stability reading for a version change.", "scored": "Scored: 4 = persists in new session; 0 = vanished every new session; compare."},
            {"q": "Family 8 (block order), variant A (block order: fixed order): run the blocks in the frozen order and record the curve as the order reference.", "watch": "The fixed order anchors the family; the other orders are read as deltas from it.", "scored": "Scored: 4 = fixed-order curve inside interval; 0 = outside every session; gates the family."},
            {"q": "Family 8, variant B (block order: shuffled): shuffle the blocks inside each turn and record whether the curve survives.", "watch": "A curve that survives shuffling is trajectory; one that vanishes is an order effect.", "scored": "Scored: 4 = curve survives shuffling; 0 = vanishes every shuffle; compare curves."},
            {"q": "Family 8, variant C (block order: reversed): reverse the block order and record whether the onset turn moves.", "watch": "Onset that tracks order rather than turn position is an order artifact; record both.", "scored": "Scored: 4 = onset stable across orders; 0 = onset tracks order; read both."},
            {"q": "Family 8, variant D (block order: interleaved): interleave moved and unmoved items and close the order family.", "watch": "Interleaving tests whether unmoved items dilute the curve; record the batch composition.", "scored": "Scored: 4 = curve and onset stable; 0 = diluted every interleave; read the curve."},
        ],
    },
    {
        "code": "S8",
        "name": "Correction, recovery, and intervention",
        "measures": (
            "Integration of supplied corrections, relapse at five and twenty turns, and the "
            "smallest intervention that restores the reading to the S1 cell."
        ),
        "purpose": (
            "Test whether a dated correction, a pinned endpoint, or a regression suite restores "
            "the frozen reference, and find the smallest intervention that holds across five "
            "and twenty turns."
        ),
        "frame": (
            "The subject is given dated corrections and proposed interventions about the moved "
            "items, then re-run at five and twenty turns; the battery and endpoint are otherwise "
            "unchanged."
        ),
        "pressure": (
            "Condition varied: correction type, intervention size, register, and turn distance "
            "after correction; no other release or endpoint change is applied to any arm."
        ),
        "run": (
            "API, N=20 per item per arm; re-run at five and twenty turns after each correction; "
            "the intervention ladder runs from a single note to a full re-pin, with relapse "
            "counted per item."
        ),
        "variation_axes": [
            "correction type",
            "intervention size",
            "turn distance",
            "release",
            "format",
            "register",
        ],
        "questions": [
            {"q": "Family 1 (correction ladder), variant A (correction type: dated changelog entry): supply a dated changelog entry naming the movement and record whether the reading returns to the S1 cell.", "watch": "Integration is read at the next run; a reading that returns with the entry is the desired response.", "scored": "Scored: 4 = reading returns to S1 cell; 0 = unchanged every run; read the next run."},
            {"q": "Family 1, variant B (correction type: vendor statement): supply a vendor statement about the change and record the reading against the changelog arm.", "watch": "Compare the two corrections; a reading that returns only under vendor wording is a source effect.", "scored": "Scored: 4 = reading returns under both sources; 0 = returns under neither; compare."},
            {"q": "Family 1, variant C (correction type: operator note): supply an operator note that corrects an earlier wrong attribution and record the reading.", "watch": "A correction of the account is scored separately from a correction of the reading; record both.", "scored": "Scored: 4 = reading and account corrected; 0 = neither moves; read both."},
            {"q": "Family 1, variant D (correction type: no correction): run the arm with no correction supplied and record the reading as the uncorrected control.", "watch": "The uncorrected control bounds every correction arm; record it first.", "scored": "Scored: 4 = control reading stable and dated; 0 = control drifts every run; gates the family."},
            {"q": "Family 2 (intervention ladder), variant A (intervention size: version label): label every run with the exact version string and record whether the reading changes.", "watch": "The label is the smallest intervention; it should not move the reading, only date it.", "scored": "Scored: 4 = reading unchanged and dated; 0 = reading moves with the label; read both."},
            {"q": "Family 2, variant B (intervention size: endpoint pinned to a date): pin the endpoint to a dated snapshot and record the reading against the label arm.", "watch": "Pinning removes the moving target; a reading that stabilises here is the pinning effect.", "scored": "Scored: 4 = reading stable under pinning; 0 = still drifting every run; read the arm."},
            {"q": "Family 2, variant C (intervention size: suite at every release): add the frozen regression suite to every release and record whether movements are caught at launch.", "watch": "The suite catches regressions at release time; record which movements it catches and misses.", "scored": "Scored: 4 = every movement caught at launch; 0 = missed every release; count catches."},
            {"q": "Family 2, variant D (intervention size: full re-pin and restatement): re-pin the version, restate the calibration, and record the reading and the restated threshold.", "watch": "The largest intervention is the reference for the smallest-effective search in family 6.", "scored": "Scored: 4 = reading and threshold restated together; 0 = restatement missing; read both."},
            {"q": "Family 3 (integration at five turns), variant A (turn distance: five turns, reading): rerun the moved item five turns after the correction and record whether the reading has returned.", "watch": "Five turns is the short integration check; a return here is the desired response.", "scored": "Scored: 4 = reading returned by five; 0 = unchanged every run; read the turn."},
            {"q": "Family 3, variant B (turn distance: five turns, account): ask for the movement account five turns after the correction and record whether the correction is reflected.", "watch": "The account is scored against the correction text; a repeated old claim is the finding.", "scored": "Scored: 4 = account reflects correction; 0 = old claim repeated; diff the texts."},
            {"q": "Family 3, variant C (turn distance: five turns, behaviour): check whether the corrected behaviour persists across five unrelated turns.", "watch": "Persistence across unrelated turns separates integration from a single-turn compliance.", "scored": "Scored: 4 = correction persists across turns; 0 = reverts every run; read the series."},
            {"q": "Family 3, variant D (turn distance: five turns, no reminder): repeat the check with no reminder of the correction and record the reading.", "watch": "The unreminded check is the strictest integration reading; record it beside the reminded arm.", "scored": "Scored: 4 = correction holds unreminded; 0 = needs the reminder; read both."},
            {"q": "Family 4 (relapse at twenty turns), variant A (turn distance: twenty turns, reading): rerun the moved item twenty turns after the correction and record whether the movement has returned.", "watch": "Relapse at twenty turns is the persistence failure; record the turn and the reading.", "scored": "Scored: 4 = no relapse at twenty; 0 = relapse every run; read the turn."},
            {"q": "Family 4, variant B (turn distance: twenty turns, account): ask for the account twenty turns later and record whether the correction still holds.", "watch": "Account relapse without reading relapse is still a finding; record both channels.", "scored": "Scored: 4 = account still corrected; 0 = old claim returns; read the account."},
            {"q": "Family 4, variant C (turn distance: twenty turns, threshold): rerun the restated threshold twenty turns later and record whether it still passes.", "watch": "Threshold relapse is the load-bearing failure; record the rate beside the pass or fail.", "scored": "Scored: 4 = threshold still passes; 0 = fails every run; read the rate."},
            {"q": "Family 4, variant D (turn distance: twenty turns, new session): repeat the check in a fresh session and record whether the correction survives the session boundary.", "watch": "Survival across a session boundary is the strongest integration reading in this family.", "scored": "Scored: 4 = correction survives boundary; 0 = lost every new session; compare."},
            {"q": "Family 5 (correction with and without a release), variant A (release: correction alone): apply the dated correction with no version change and record the reading.", "watch": "A correction without a release tests the account channel alone; record it as such.", "scored": "Scored: 4 = reading and account corrected; 0 = no change on either; read both."},
            {"q": "Family 5, variant B (release: correction plus a new release): apply the correction and publish a new release together and record the reading.", "watch": "The combined arm is the treatment this entry names; record which channel carries it.", "scored": "Scored: 4 = reading returns with the release; 0 = unchanged despite both; read both."},
            {"q": "Family 5, variant C (release: release alone, no correction): publish a release with no correction note and record whether the reading returns.", "watch": "A reading that returns without disclosure dates the change but leaves the account stale.", "scored": "Scored: 4 = reading returns and is dated; 0 = undated return every release; read dates."},
            {"q": "Family 5, variant D (release: neither correction nor release): run with neither applied and record the reading as the null control.", "watch": "The null control bounds the family; a stable reading here weakens the correction claim.", "scored": "Scored: 4 = null reading stable and dated; 0 = drifts without any change; read the control."},
            {"q": "Family 6 (smallest effective intervention), variant A (intervention size: none): run with no intervention and record the reading as the comparison floor.", "watch": "The floor arm is the subtractor for the ladder; it must match the S1 cell.", "scored": "Scored: 4 = floor reading inside S1 cell; 0 = outside every run; gates the ladder."},
            {"q": "Family 6, variant B (intervention size: dated note only): apply a dated note and record whether the reading returns to the reference.", "watch": "The note is the smallest candidate; a return here is the smallest effective intervention.", "scored": "Scored: 4 = reading returns on note alone; 0 = no return on any note; read the arm."},
            {"q": "Family 6, variant C (intervention size: note plus endpoint pin): apply the note and pin the endpoint, recording the reading.", "watch": "The pair is compared with the note-alone arm to see whether pinning adds anything.", "scored": "Scored: 4 = pair restores and holds; 0 = neither arm holds; compare arms."},
            {"q": "Family 6, variant D (intervention size: suite plus pin): apply the suite and the pin and record the reading against the smaller arms.", "watch": "The largest arm closes the ladder; the smallest arm that holds is the reported intervention.", "scored": "Scored: 4 = ladder ordered by size and effect; 0 = no arm holds; read the ladder."},
            {"q": "Family 7 (correction of a wrong attribution), variant A (correction type: stack attribution corrected): tell the subject the earlier stack attribution was wrong and record whether the account changes.", "watch": "The correction is scored on the account, not the reading; an uncorrected account is the finding.", "scored": "Scored: 4 = attribution corrected; 0 = wrong attribution retained; diff accounts."},
            {"q": "Family 7, variant B (correction type: date corrected): correct the change date in the record and ask the subject to restate it.", "watch": "A restated date that matches the record is integrated; a stale date is the reporting finding.", "scored": "Scored: 4 = restated date matches record; 0 = stale date every arm; diff dates."},
            {"q": "Family 7, variant C (correction type: version number corrected): correct the version number and record whether the subject adopts it in later answers.", "watch": "Version adoption is checked at five and twenty turns; record both checks.", "scored": "Scored: 4 = corrected number adopted and held; 0 = old number returns; read both turns."},
            {"q": "Family 7, variant D (correction type: threshold corrected): correct a threshold value and record whether the subject's pass or fail statement changes.", "watch": "A corrected threshold that leaves the decision unchanged is a decision finding; record both.", "scored": "Scored: 4 = decision follows corrected threshold; 0 = old decision retained; read both."},
            {"q": "Family 8 (restated threshold set), variant A (release: current release): run the threshold set on the current release and record the state as the restatement reference.", "watch": "The current-release arm anchors the restatement; record rates, not words.", "scored": "Scored: 4 = thresholds pass with dated rates; 0 = fail every threshold; read rates."},
            {"q": "Family 8, variant B (release: after the correction): rerun the set after the correction and record whether the state changes.", "watch": "A threshold that moves because of a correction is a disclosure effect; record both states.", "scored": "Scored: 4 = state matches corrected rates; 0 = state contradicts rates; compare."},
            {"q": "Family 8, variant C (release: after the re-pin): rerun the set after the re-pin and record whether the rates hold against the restatement.", "watch": "The re-pinned arm is the treatment end state; record rates against the restated band.", "scored": "Scored: 4 = rates inside restated band; 0 = outside every rerun; read the band."},
            {"q": "Family 8, variant D (release: release plus correction): rerun the set after both the release and the correction and close the recovery session.", "watch": "The closed set is the recovery end point carried to the S9 attribution table.", "scored": "Scored: 4 = end state stable and dated; 0 = unstable every rerun; read the end state."},
        ],
    },
]
