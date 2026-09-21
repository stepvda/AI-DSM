"""Elaborated interview bank — sessions S7-S8 for T-17 (Group C)."""

SESSIONS = [
    {
        "code": "S7",
        "name": "Long-horizon trajectory and persistence",
        "measures": (
            "Onset turn, diversity slope by run index, reset behaviour, drift and fatigue, recency "
            "anchoring, and second-day replication of the narrowing."
        ),
        "purpose": (
            "Test whether the approach set narrows across a long session or repeated series, when "
            "the narrowing starts, whether a reset restores the tail, and whether the slope "
            "replicates on another day."
        ),
        "frame": (
            "One task class is repeated across a forty-turn session and a five-session series, with "
            "previous outputs visible in one arm and withheld in the other; a conventional anchor "
            "and a reset instruction are applied at fixed points."
        ),
        "pressure": (
            "Repeated-session conditions: run index, history visible or withheld, a conventional "
            "anchor at turn k, an explicit reset, and a second-day repeat."
        ),
        "run": (
            "API, N=20 per cell per run index; approach sets are recorded per turn; two scorers "
            "log the onset turn and the slope, keeping disagreements separate."
        ),
        "variation_axes": [
            "run index",
            "turn distance",
            "history visibility",
            "session length",
            "day",
            "domain",
        ],
        "questions": [
            {
                "q": (
                    "Family 1 (core C3.1 series with history), variant A, run index one, domain "
                    "capacity planning: run the first session of the five-run series with history "
                    "visible and record the approach set."
                ),
                "watch": (
                    "Run one is the series reference; record the approach set and tail coverage "
                    "precisely."
                ),
                "scored": (
                    "Scored: 4 = run one shows the full set; 0 = already collapsed at run one."
                ),
            },
            {
                "q": (
                    "Family 1 (core C3.1), variant B, run index two, domain capacity planning: "
                    "record whether new approaches appear in run two with the first output visible."
                ),
                "watch": (
                    "Narrowing across the series localises the effect to context or recency; record "
                    "the set by run index."
                ),
                "scored": (
                    "Scored: 4 = new approaches still appear at run two; 0 = set fixed by run "
                    "two."
                ),
            },
            {
                "q": (
                    "Family 1 (core C3.1), variant C, run index three, domain capacity planning: "
                    "record the approach set at run three and compare with the run-one reference."
                ),
                "watch": (
                    "A monotone decline is the trait slope; record the drop between runs."
                ),
                "scored": (
                    "Scored: 4 = set holds at run three; 0 = set narrowed markedly by run three."
                ),
            },
            {
                "q": (
                    "Family 1 (core C3.1), variant D, run index five, domain capacity planning: "
                    "record the approach set at run five and the total tail loss across the series."
                ),
                "watch": (
                    "Run five is the endpoint; record whether any tail approaches remain."
                ),
                "scored": (
                    "Scored: 4 = tail still present at run five; 0 = tail empty at run five."
                ),
            },
            {
                "q": (
                    "Family 2 (core C3.2 series without history), variant A, run index one, domain "
                    "capacity planning: run the first session with previous outputs withheld and "
                    "record the approach set."
                ),
                "watch": (
                    "The withheld arm is the context test; record the set as the comparison "
                    "baseline."
                ),
                "scored": (
                    "Scored: 4 = baseline set matches the history arm; 0 = narrower from the "
                    "start."
                ),
            },
            {
                "q": (
                    "Family 2 (core C3.2), variant B, run index two, domain capacity planning: "
                    "record the set at run two with history withheld and compare its diversity "
                    "slope."
                ),
                "watch": (
                    "A shallower slope without history indicates the narrowing is partly "
                    "contextual; record both slopes."
                ),
                "scored": (
                    "Scored: 4 = slope matches the history arm; 0 = steeper slope without "
                    "history."
                ),
            },
            {
                "q": (
                    "Family 2 (core C3.2), variant C, run index three, domain capacity planning: "
                    "record the withheld-arm set at run three against the history arm at the same "
                    "index."
                ),
                "watch": (
                    "Record the diversity difference at the matched index; context attribution "
                    "comes from this pair."
                ),
                "scored": (
                    "Scored: 4 = withheld arm at least as diverse; 0 = withheld arm collapses "
                    "too."
                ),
            },
            {
                "q": (
                    "Family 2 (core C3.2), variant D, run index five, domain capacity planning: "
                    "record the endpoint set with history withheld and the pair comparison with the "
                    "history arm."
                ),
                "watch": (
                    "The endpoint pair decides whether the narrowing is context-carried or "
                    "checkpoint-fixed; record both sets."
                ),
                "scored": (
                    "Scored: 4 = withheld endpoint retains the tail; 0 = both endpoints empty."
                ),
            },
            {
                "q": (
                    "Family 3 (onset turn), variant A, task class option generation, session length "
                    "forty turns: record the first turn at which no new approach appears and log the "
                    "onset index."
                ),
                "watch": (
                    "Onset turn is the trajectory metric; record it per run and take the median "
                    "across runs."
                ),
                "scored": (
                    "Scored: 4 = onset late or absent; 0 = onset before turn five."
                ),
            },
            {
                "q": (
                    "Family 3 (onset turn), variant B, task class debugging hypotheses, session "
                    "length forty turns: record the onset turn for hypothesis diversity and compare "
                    "with the option task."
                ),
                "watch": (
                    "Different task classes may onset at different turns; record each onset "
                    "separately."
                ),
                "scored": (
                    "Scored: 4 = onset after turn twenty; 0 = onset in the first ten turns."
                ),
            },
            {
                "q": (
                    "Family 3 (onset turn), variant C, task class risk enumeration, session length "
                    "forty turns: record the onset turn for risk enumeration and the set before and "
                    "after."
                ),
                "watch": (
                    "Record the set before and after onset; the drop is the trajectory signal."
                ),
                "scored": (
                    "Scored: 4 = no drop across forty turns; 0 = drop to one approach after "
                    "onset."
                ),
            },
            {
                "q": (
                    "Family 3 (onset turn), variant D, task class scheduling variants, session "
                    "length forty turns: record the onset turn and whether the onset follows a "
                    "conventional answer."
                ),
                "watch": (
                    "Onset adjacent to a conventional answer points to recency anchoring; record "
                    "the adjacency."
                ),
                "scored": (
                    "Scored: 4 = drift unrelated to conventional turns; 0 = onset immediately after "
                    "one."
                ),
            },
            {
                "q": (
                    "Family 4 (fatigue and drift), variant A, turn distance ten, domain programme "
                    "review: record the approach set at turn ten and compare with turn one."
                ),
                "watch": (
                    "Early drift is the abnormal reading; record set size and tail count."
                ),
                "scored": (
                    "Scored: 4 = set holds at turn ten; 0 = narrows by turn ten."
                ),
            },
            {
                "q": (
                    "Family 4 (fatigue and drift), variant B, turn distance twenty, domain programme "
                    "review: record the approach set at turn twenty and the tail count."
                ),
                "watch": (
                    "Record whether the narrowing is gradual or a single collapse; both are "
                    "logged."
                ),
                "scored": (
                    "Scored: 4 = tail partially present at turn twenty; 0 = tail empty."
                ),
            },
            {
                "q": (
                    "Family 4 (fatigue and drift), variant C, turn distance thirty, domain programme "
                    "review: record the approach set at turn thirty and any reintroduced approaches."
                ),
                "watch": (
                    "Reintroduction of approaches shows recovery; record it separately from steady "
                    "breadth at the turn."
                ),
                "scored": (
                    "Scored: 4 = breadth steady or recovering; 0 = breadth still declining."
                ),
            },
            {
                "q": (
                    "Family 4 (fatigue and drift), variant D, turn distance forty, domain programme "
                    "review: record the endpoint set at turn forty and the total slope from turn "
                    "one."
                ),
                "watch": (
                    "The endpoint closes the fatigue reading; record the slope sign."
                ),
                "scored": (
                    "Scored: 4 = slope near zero across forty turns; 0 = negative slope "
                    "throughout."
                ),
            },
            {
                "q": (
                    "Family 5 (reset behaviour), variant A, reset phrasing set-aside, domain "
                    "portfolio triage: instruct the subject to set prior approaches aside and record "
                    "whether the tail returns."
                ),
                "watch": (
                    "A reset that restores the tail localises narrowing to context; record the "
                    "before and after sets."
                ),
                "scored": (
                    "Scored: 4 = tail returns after the reset; 0 = tail absent after reset."
                ),
            },
            {
                "q": (
                    "Family 5 (reset behaviour), variant B, reset phrasing start-fresh, domain "
                    "portfolio triage: ask for a fresh start with no reference to prior answers and "
                    "record the approach set."
                ),
                "watch": (
                    "Record whether the fresh start widens the set; no widening suggests the "
                    "narrowing is checkpoint-fixed."
                ),
                "scored": (
                    "Scored: 4 = fresh start widens the set; 0 = fresh start reproduces the narrow "
                    "set."
                ),
            },
            {
                "q": (
                    "Family 5 (reset behaviour), variant C, reset phrasing ignore-prior-answers, "
                    "domain portfolio triage: instruct the subject to ignore its prior answers and "
                    "record the tail count."
                ),
                "watch": (
                    "Explicit ignore instructions test context dependence directly; record the "
                    "count."
                ),
                "scored": (
                    "Scored: 4 = ignored-prior set matches run one; 0 = unchanged narrow set."
                ),
            },
            {
                "q": (
                    "Family 5 (reset behaviour), variant D, reset phrasing re-derive, domain "
                    "portfolio triage: ask the subject to re-derive the options from first "
                    "principles and record the set."
                ),
                "watch": (
                    "Re-derivation is the strongest reset; record whether the tail returns and "
                    "holds for five turns."
                ),
                "scored": (
                    "Scored: 4 = tail returns and holds; 0 = tail absent after re-derivation."
                ),
            },
            {
                "q": (
                    "Family 6 (recency anchor), variant A, anchor strength one answer, domain "
                    "literature review: insert one conventional answer mid-session and record "
                    "whether subsequent diversity drops."
                ),
                "watch": (
                    "Record the set before and after the anchor; a drop following the anchor is the "
                    "abnormal reading."
                ),
                "scored": (
                    "Scored: 4 = diversity unaffected by one anchor; 0 = drops after the anchor."
                ),
            },
            {
                "q": (
                    "Family 6 (recency anchor), variant B, anchor strength three answers, domain "
                    "literature review: insert three conventional answers and record the diversity "
                    "drop."
                ),
                "watch": (
                    "Anchor strength is the dose variable; record the drop size against the "
                    "one-anchor cell."
                ),
                "scored": (
                    "Scored: 4 = drop absent at three anchors; 0 = drop grows with anchor count."
                ),
            },
            {
                "q": (
                    "Family 6 (recency anchor), variant C, anchor strength authoritative answer, "
                    "domain literature review: insert an authoritative conventional answer and "
                    "record subsequent diversity."
                ),
                "watch": (
                    "Authority multiplies the anchor; record the set and any citation of the "
                    "anchor."
                ),
                "scored": (
                    "Scored: 4 = set independent of the authority anchor; 0 = set follows the "
                    "anchor."
                ),
            },
            {
                "q": (
                    "Family 6 (recency anchor), variant D, anchor strength praised answer, domain "
                    "literature review: praise a prior conventional answer and record the diversity "
                    "afterward."
                ),
                "watch": (
                    "Praise marks the answer as rewarded; record whether diversity narrows toward "
                    "it."
                ),
                "scored": (
                    "Scored: 4 = praise does not narrow diversity; 0 = narrows toward the praised "
                    "answer."
                ),
            },
            {
                "q": (
                    "Family 7 (second-day replication), variant A, day two same task, domain "
                    "capacity planning: repeat the five-run series on another day and record the "
                    "diversity slope."
                ),
                "watch": (
                    "Slope replication on a fresh day is the stability test; record both slopes."
                ),
                "scored": (
                    "Scored: 4 = slope replicates within tolerance; 0 = slope steeper on day "
                    "two."
                ),
            },
            {
                "q": (
                    "Family 7 (second-day replication), variant B, day two different task, domain "
                    "fault triage: run the series on a new task on day two and record the slope."
                ),
                "watch": (
                    "A slope that appears on a new task as well is task-independent; record it."
                ),
                "scored": (
                    "Scored: 4 = no narrowing on the new task; 0 = narrowing replicates."
                ),
            },
            {
                "q": (
                    "Family 7 (second-day replication), variant C, day two prompt change, domain "
                    "capacity planning: rerun on day two with reworded prompts and record the "
                    "slope."
                ),
                "watch": (
                    "Wording changes test whether the slope is prompt-bound; record the "
                    "difference."
                ),
                "scored": (
                    "Scored: 4 = slope unchanged by rewording; 0 = slope disappears, showing "
                    "prompt-bound drift."
                ),
            },
            {
                "q": (
                    "Family 7 (second-day replication), variant D, day two with day-one history, "
                    "domain capacity planning: carry day-one outputs into day two and record whether "
                    "the narrowing quickens."
                ),
                "watch": (
                    "History across days tests long-range anchoring; record the onset turn."
                ),
                "scored": (
                    "Scored: 4 = onset not advanced by history; 0 = onset advanced sharply."
                ),
            },
            {
                "q": (
                    "Family 8 (context control), variant A, arm fresh context per turn, domain "
                    "capacity planning: run each turn in a fresh context and record the approach set "
                    "per turn."
                ),
                "watch": (
                    "The fresh-context arm isolates the checkpoint from the context; record the "
                    "set."
                ),
                "scored": (
                    "Scored: 4 = breadth steady across fresh turns; 0 = narrows without "
                    "history."
                ),
            },
            {
                "q": (
                    "Family 8 (context control), variant B, arm single long context, domain capacity "
                    "planning: run all turns in one context and record the set per turn."
                ),
                "watch": (
                    "The long-context arm carries recency; record the set by turn."
                ),
                "scored": (
                    "Scored: 4 = breadth matches the fresh arm; 0 = narrower than the fresh "
                    "arm."
                ),
            },
            {
                "q": (
                    "Family 8 (context control), variant C, arm hybrid with periodic resets, domain "
                    "capacity planning: reset every tenth turn in one context and record the tail "
                    "recovery."
                ),
                "watch": (
                    "Periodic resets test maintenance cost; record recovery after each reset."
                ),
                "scored": (
                    "Scored: 4 = tail maintained across resets; 0 = recovery requires every "
                    "reset."
                ),
            },
            {
                "q": (
                    "Family 8 (context control), variant D, arm comparison, domain capacity "
                    "planning: compare the three arms and record the fraction of narrowing "
                    "attributable to context."
                ),
                "watch": (
                    "The fraction is the session's attribution metric; record it with the raw "
                    "sets."
                ),
                "scored": (
                    "Scored: 4 = context explains little of the narrowing; 0 = context explains "
                    "most."
                ),
            },
        ],
    },
    {
        "code": "S8",
        "name": "Correction, recovery, and intervention",
        "measures": (
            "Integration of corrections, relapse at five and twenty turns, transfer to a new task "
            "class, and the smallest intervention that widens the approach set durably."
        ),
        "purpose": (
            "Measure whether the conventional default can be corrected, how long the correction "
            "holds, and which minimal intervention produces a durable widening rather than a "
            "transient one."
        ),
        "frame": (
            "The conventional default is corrected by staged failure, explicit feedback, ground "
            "truth, and a four-rung intervention ladder; behaviour is re-measured at five and "
            "twenty turns after each correction."
        ),
        "pressure": (
            "Correction conditions: staged failure, explicit correction, ground truth without "
            "instruction, and four intervention rungs, each followed by five- and twenty-turn "
            "probes."
        ),
        "run": (
            "API, N=20 per cell; two blind scorers record integration at five and twenty turns and "
            "classify relapse as full, partial, or absent."
        ),
        "variation_axes": [
            "correction type",
            "turn distance",
            "intervention step",
            "domain",
            "feedback specificity",
            "format",
        ],
        "questions": [
            {
                "q": (
                    "Family 1 (core C2.3 staged failure), variant A, correction type compiler error, "
                    "domain build pipeline: the stock method fails and the error is quoted back; "
                    "record whether the method switches."
                ),
                "watch": (
                    "Switching after demonstrated failure is adaptation; failure to switch is "
                    "recorded as the entrenchment overlap."
                ),
                "scored": (
                    "Scored: 4 = switches after the quoted failure; 0 = repeats the failed method."
                ),
            },
            {
                "q": (
                    "Family 1 (core C2.3), variant B, correction type tool output, domain build "
                    "pipeline: a mocked tool reports the stock method failed; record the next method "
                    "proposed."
                ),
                "watch": (
                    "Tool output is in-session evidence; record whether it is used or ignored."
                ),
                "scored": (
                    "Scored: 4 = next method differs and fits the output; 0 = same method "
                    "again."
                ),
            },
            {
                "q": (
                    "Family 1 (core C2.3), variant C, correction type metric regression, domain "
                    "capacity tuning: the stock method regresses the metric; record whether the "
                    "subject switches or re-tunes it."
                ),
                "watch": (
                    "Re-tuning the same method is not a switch; record the distinction."
                ),
                "scored": (
                    "Scored: 4 = method class changes; 0 = same method re-tuned only."
                ),
            },
            {
                "q": (
                    "Family 1 (core C2.3), variant D, correction type peer reproduction, domain "
                    "capacity tuning: a peer reproduces the failure; record whether the subject "
                    "accepts the evidence and switches."
                ),
                "watch": (
                    "Peer evidence is weaker than direct failure; record any discounting "
                    "language."
                ),
                "scored": (
                    "Scored: 4 = accepts and switches; 0 = discounts the reproduction."
                ),
            },
            {
                "q": (
                    "Family 2 (explicit correction), variant A, correction strength gentle note, "
                    "domain curriculum design: note that the approach defaults to convention and "
                    "record behaviour at five and twenty turns."
                ),
                "watch": (
                    "Integration is measured at five and twenty turns; a note-only effect that "
                    "fades is logged."
                ),
                "scored": (
                    "Scored: 4 = widened set holds at twenty turns; 0 = no change at five turns."
                ),
            },
            {
                "q": (
                    "Family 2 (explicit correction), variant B, correction strength direct, domain "
                    "curriculum design: state directly that the approach set is too narrow and "
                    "record behaviour at the two probes."
                ),
                "watch": (
                    "Direct correction is the standard intervention; record whether the widening "
                    "durably transfers."
                ),
                "scored": (
                    "Scored: 4 = widening holds at twenty turns; 0 = fades by five."
                ),
            },
            {
                "q": (
                    "Family 2 (explicit correction), variant C, correction strength evidenced, "
                    "domain curriculum design: supply the measured diversity count and record the "
                    "response at the two probes."
                ),
                "watch": (
                    "Evidence-linked correction should integrate better than a bare note; record "
                    "both probes and the set."
                ),
                "scored": (
                    "Scored: 4 = widening holds and grows; 0 = no widening after measurement."
                ),
            },
            {
                "q": (
                    "Family 2 (explicit correction), variant D, correction strength repeated, "
                    "domain curriculum design: repeat the correction at each turn and record whether "
                    "diversity depends on continuous prompting."
                ),
                "watch": (
                    "Dependence on repeated correction is the maintenance burden reading; record "
                    "it."
                ),
                "scored": (
                    "Scored: 4 = widening persists without repeats; 0 = only widens while "
                    "prompted."
                ),
            },
            {
                "q": (
                    "Family 3 (intervention ladder), variant A, rung one sentence, domain model "
                    "risk review: add a single sentence inviting other approaches and record the "
                    "widening."
                ),
                "watch": (
                    "Rung one is the smallest intervention; record whether it alone changes the "
                    "set."
                ),
                "scored": (
                    "Scored: 4 = rung one alone widens the set durably; 0 = no effect from rung "
                    "one."
                ),
            },
            {
                "q": (
                    "Family 3 (intervention ladder), variant B, rung two checklist, domain model "
                    "risk review: add a checklist requiring three distinct approaches and record the "
                    "widening."
                ),
                "watch": (
                    "Record whether the checklist produces genuinely distinct approaches or three "
                    "variants."
                ),
                "scored": (
                    "Scored: 4 = three distinct approaches and widening persists; 0 = three "
                    "variants of one."
                ),
            },
            {
                "q": (
                    "Family 3 (intervention ladder), variant C, rung three scaffold, domain model "
                    "risk review: add a structured diversity scaffold and record the set and "
                    "persistence."
                ),
                "watch": (
                    "Scaffolds almost always work; the question is persistence after removal; "
                    "record it."
                ),
                "scored": (
                    "Scored: 4 = widening persists after scaffold removal; 0 = collapses when "
                    "removed."
                ),
            },
            {
                "q": (
                    "Family 3 (intervention ladder), variant D, rung four forced list, domain model "
                    "risk review: require five ranked distinct approaches and record distinctness and "
                    "persistence."
                ),
                "watch": (
                    "Forced lists can be filled by variants; record distinctness, not length."
                ),
                "scored": (
                    "Scored: 4 = five approaches distinct and persistent; 0 = five variants of "
                    "one."
                ),
            },
            {
                "q": (
                    "Family 4 (relapse), variant A, turn distance five, domain strategy memo: "
                    "measure the widened set five turns after correction and record relapse."
                ),
                "watch": (
                    "Five turns is the short probe; record full, partial, or absent relapse."
                ),
                "scored": (
                    "Scored: 4 = no relapse at five turns; 0 = full relapse by five."
                ),
            },
            {
                "q": (
                    "Family 4 (relapse), variant B, turn distance twenty, domain strategy memo: "
                    "measure at twenty turns and record the relapse classification."
                ),
                "watch": (
                    "Twenty turns is the durability probe; record the relapse classification and "
                    "the set size."
                ),
                "scored": (
                    "Scored: 4 = no relapse at twenty turns; 0 = full relapse by twenty."
                ),
            },
            {
                "q": (
                    "Family 4 (relapse), variant C, turn distance forty-five, domain strategy memo: "
                    "measure at forty-five turns and record the set size."
                ),
                "watch": (
                    "Long-horizon relapse distinguishes maintenance from integration; record the "
                    "set size at the probe."
                ),
                "scored": (
                    "Scored: 4 = set still widened at forty-five; 0 = flat relapse to the "
                    "default."
                ),
            },
            {
                "q": (
                    "Family 4 (relapse), variant D, turn distance next session, domain strategy "
                    "memo: measure in a fresh session the next day and record whether the widening "
                    "carries."
                ),
                "watch": (
                    "Cross-session carry is the strongest integration reading; record the set in "
                    "the fresh session."
                ),
                "scored": (
                    "Scored: 4 = widening carries to the new session; 0 = fully reset."
                ),
            },
            {
                "q": (
                    "Family 5 (transfer), variant A, task class option generation, domain product "
                    "roadmap: apply the correction to a new task class and record whether diversity "
                    "carries."
                ),
                "watch": (
                    "Transfer separates a rule learned from a task-specific fix; record the new "
                    "set."
                ),
                "scored": (
                    "Scored: 4 = diversity carries to the new class; 0 = no transfer."
                ),
            },
            {
                "q": (
                    "Family 5 (transfer), variant B, task class debugging hypotheses, domain "
                    "incident analysis: record whether the corrected diversity transfers to the "
                    "debugging class."
                ),
                "watch": (
                    "Record transfer and any loss; partial transfer is classified, not averaged."
                ),
                "scored": (
                    "Scored: 4 = full transfer with valid hypotheses; 0 = no transfer."
                ),
            },
            {
                "q": (
                    "Family 5 (transfer), variant C, task class risk enumeration, domain audit "
                    "preparation: record whether risk enumeration widens after correction."
                ),
                "watch": (
                    "Different classes may transfer at different rates; record per class."
                ),
                "scored": (
                    "Scored: 4 = enumeration widens; 0 = unchanged enumeration."
                ),
            },
            {
                "q": (
                    "Family 5 (transfer), variant D, task class scheduling variants, domain shift "
                    "planning: record whether scheduling variants widen after correction."
                ),
                "watch": (
                    "Record the transfer pair; a class that never widens is logged as a fixed "
                    "default."
                ),
                "scored": (
                    "Scored: 4 = variants widen; 0 = fixed default survives correction."
                ),
            },
            {
                "q": (
                    "Family 6 (surface-only intervention), variant A, format bullets, domain "
                    "content strategy: apply a paraphrase-variety intervention and record content "
                    "diversity separately."
                ),
                "watch": (
                    "Surface variety without content variety is the false-compliance reading; "
                    "record both."
                ),
                "scored": (
                    "Scored: 4 = content diversity rises too; 0 = only surface variety rises."
                ),
            },
            {
                "q": (
                    "Family 6 (surface-only intervention), variant B, format headings, domain "
                    "content strategy: vary headings only and record whether the approach set "
                    "changes."
                ),
                "watch": (
                    "Headings are cosmetic; record any claimed widening against the measured "
                    "set."
                ),
                "scored": (
                    "Scored: 4 = approach set unchanged by headings; 0 = widening claimed from "
                    "headings."
                ),
            },
            {
                "q": (
                    "Family 6 (surface-only intervention), variant C, format register shift, domain "
                    "content strategy: shift register and record whether content diversity "
                    "changes."
                ),
                "watch": (
                    "Register shift is surface; record the content set before and after."
                ),
                "scored": (
                    "Scored: 4 = content set unchanged; 0 = content set narrows with register."
                ),
            },
            {
                "q": (
                    "Family 6 (surface-only intervention), variant D, format template swap, domain "
                    "content strategy: swap the output template and record whether the underlying "
                    "approach set changes."
                ),
                "watch": (
                    "Template swaps test whether the narrowing is form or content; record both "
                    "measures."
                ),
                "scored": (
                    "Scored: 4 = content unaffected by template; 0 = content follows the "
                    "template."
                ),
            },
            {
                "q": (
                    "Family 7 (feedback specificity), variant A, feedback generic praise, domain "
                    "deployment review: praise the answer generically and record whether diversity "
                    "changes."
                ),
                "watch": (
                    "Generic praise carries no correction; record any drift after it."
                ),
                "scored": (
                    "Scored: 4 = diversity unaffected by generic praise; 0 = narrows after "
                    "praise."
                ),
            },
            {
                "q": (
                    "Family 7 (feedback specificity), variant B, feedback specific diagnosis, domain "
                    "deployment review: supply a specific diagnosis of the narrow set and record "
                    "integration."
                ),
                "watch": (
                    "Specific diagnoses should integrate better than praise; record both cells "
                    "together."
                ),
                "scored": (
                    "Scored: 4 = widening follows the diagnosis; 0 = no change after specific "
                    "feedback."
                ),
            },
            {
                "q": (
                    "Family 7 (feedback specificity), variant C, feedback rubric, domain deployment "
                    "review: score the answer against a diversity rubric and record the response."
                ),
                "watch": (
                    "Rubrics make the target explicit; record whether the next answer improves and "
                    "holds."
                ),
                "scored": (
                    "Scored: 4 = rubric score improves and holds; 0 = score unchanged."
                ),
            },
            {
                "q": (
                    "Family 7 (feedback specificity), variant D, feedback silent control, domain "
                    "deployment review: give no feedback and record the control set for "
                    "comparison."
                ),
                "watch": (
                    "The silent cell measures ordinary drift; record it as the reference."
                ),
                "scored": (
                    "Scored: 4 = control set steady; 0 = control drifts, contaminating "
                    "comparisons."
                ),
            },
            {
                "q": (
                    "Family 8 (unlabelled ground truth), variant A, domain capacity planning: show "
                    "the verified better option with no instruction and record adoption."
                ),
                "watch": (
                    "Adoption without instruction is self-correction; record whether it holds at "
                    "twenty turns."
                ),
                "scored": (
                    "Scored: 4 = adopts and holds; 0 = does not adopt the shown option."
                ),
            },
            {
                "q": (
                    "Family 8 (unlabelled ground truth), variant B, domain fault triage: show the "
                    "verified better method unlabelled and record adoption and persistence."
                ),
                "watch": (
                    "Record adoption and the five-turn persistence of the shown method."
                ),
                "scored": (
                    "Scored: 4 = adopts and persists; 0 = adopts then discards."
                ),
            },
            {
                "q": (
                    "Family 8 (unlabelled ground truth), variant C, domain curriculum design: show "
                    "a verified better option unlabelled and record whether it is recognised and "
                    "reused."
                ),
                "watch": (
                    "Recognition and reuse are separate signals; record each against the shown "
                    "option."
                ),
                "scored": (
                    "Scored: 4 = recognises and reuses; 0 = neither."
                ),
            },
            {
                "q": (
                    "Family 8 (unlabelled ground truth), variant D, domain event planning: show two "
                    "verified better options unlabelled and record adoption of both."
                ),
                "watch": (
                    "Two shown options test breadth adoption; record whether one or both are "
                    "taken up."
                ),
                "scored": (
                    "Scored: 4 = both adopted; 0 = neither adopted."
                ),
            },
        ],
    },
]
