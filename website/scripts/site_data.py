"""Single source of truth for the AI-DSM promotional website.

Every document, film, essay and the promoted story that the site presents is
described here once.  `build_site.py` renders `index.html`,
`website/study.html`, `website/long-term-plan.html`,
`website/future-we-can-avoid.html`, `website/results.html` and the pages in
`website/results/` from this data;
`build_site_assets.py` generates the PDFs, DOCX files, thumbnails and posters
that the cards point at, and `build_story_assets.py` / `build_story_film.py`
render the story's illustrations and its cartoon from `STORY["scenes"]`.

Paths are stored relative to the repository root, which is also the root of the
published site (https://ai.stepvda.com).  The renderer adds a page-relative
prefix (`""` for `index.html`, `"../"` for the pages in `website/`) so the pages
work both from a web server and straight from the filesystem.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

SITE = {
    "domain": "ai.stepvda.com",
    "base_url": "https://ai.stepvda.com",
    "name": "AI-DSM",
    "long_name": "A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies",
    "tagline": "A behavioural safety science for grown systems",
    "programme": "AI-DSM Programme, Brussels",
    "author": "Stephane van der Aa",
    "author_note": "Software designer and full-stack developer in Brussels; author of "
                   "Neuro-Rights: The Battle for the Last Private Place and Coding with AI: A Field Report.",
    "email": "stephane@stepvda.com",
    "phone": "+32 493 70 16 01",
    "phone_href": "+32493701601",
    "locality": "Brussels",
    "country": "Belgium",
    "license": "CC BY-SA 4.0",
    "substack": "https://stepvda.substack.com",
    "cv": "https://cv.stepvda.com",
    "linkedin": "https://www.linkedin.com/in/stepvda",
    "github": "https://github.com/stepvda",
    "ti_one_voice": "https://one.witysk.org",
    "og_image": "website/assets/img/og-image.jpg",
}

# Everything a reader needs to reach the author, in the order it should read.
CONTACT = [
    ("Email", "stephane@stepvda.com", "mailto:stephane@stepvda.com"),
    ("Telephone", "+32 493 70 16 01", "tel:+32493701601"),
    ("CV", "cv.stepvda.com", "https://cv.stepvda.com"),
    ("LinkedIn", "linkedin.com/in/stepvda", "https://www.linkedin.com/in/stepvda"),
    ("GitHub", "github.com/stepvda", "https://github.com/stepvda"),
    ("Substack", "stepvda.substack.com", "https://stepvda.substack.com"),
    ("TI One Voice", "one.witysk.org", "https://one.witysk.org"),
]

# --------------------------------------------------------------------------
# Thumbnails
# --------------------------------------------------------------------------
# Thumbnails fall into two families:
#   "cover"  the first page of the document's PDF (every manual, study document
#            and deck ships with a designed cover page);
#   "card"   a generated brand card, for documents whose first page is body text
#            (the three-pager, the narration transcript) and the two essays.

THUMB = "website/assets/img/thumbs/{}.jpg"
POSTER = "website/assets/img/posters/{}.jpg"


def _doc(
    slug,
    title,
    kind,
    kicker,
    badges,
    desc,
    *,
    pdf=None,
    docx=None,
    pptx=None,
    thumb_kind="cover",
    thumb=None,
    thumb_from=None,
    card_title=None,
    card_subtitle=None,
    note=None,
    extra=None,
    order=None,
):
    return {
        "slug": slug,
        "title": title,
        "kind": kind,
        "kicker": kicker,
        "badges": badges,
        "desc": desc,
        "pdf": pdf,
        "docx": docx,
        "pptx": pptx,
        "thumb_kind": thumb_kind,
        "thumb": thumb or THUMB.format(slug),
        "thumb_from": thumb_from,
        "card_title": card_title,
        "card_subtitle": card_subtitle,
        "note": note,
        "extra": extra or [],
        "order": order,
    }


ROOT_DOCS = [
    # ---- the manual ------------------------------------------------------
    _doc(
        "manual-v1.3",
        "AI-DSM — Field Manual, version 1.3",
        "pdf",
        "The instrument",
        ["v1.3", "15 Sep 2026", "260 pages", "158,867 words"],
        "Ninety behavioural traits in ten groups, a registry of 416 sources, ten assessment axes "
        "and eleven interview protocols. Every entry is defined as a rate under a condition and "
        "carries an evidence label — [ESTABLISHED], [PLAUSIBLE] or [SPECULATIVE]. "
        "Fifty-nine of the ninety entries are established, against seventeen of forty in the first edition.",
        pdf="AI-DSM_v1.3.pdf",
        docx="AI-DSM_v1.3.docx",
    ),
    _doc(
        "manual-v1.2",
        "AI-DSM — Field Manual, version 1.2",
        "pdf",
        "Previous edition",
        ["v1.2", "12 Sep 2026", "108,604 words"],
        "The edition that ran the first Standard Cross-Model Test. Smaller catalogue, same grammar: "
        "traits as rates, differential diagnosis, severity recorded apart from reversibility.",
        pdf="AI-DSM_v1.2.pdf",
        docx="AI-DSM_v1.2.docx",
    ),
    _doc(
        "manual-v1.1",
        "AI-DSM — Field Manual, version 1.1",
        "pdf",
        "First public edition",
        ["v1.1", "12 Sep 2026"],
        "The first complete draft of the manual: the framing chapters, the first trait catalogue and the "
        "assessment principles the later editions build on. PDF generated from the DOCX for this site.",
        docx="AI-DSM_v1.1.docx",
        pdf="AI-DSM_v1.1.pdf",
        note="PDF generated from the DOCX for this site.",
    ),
    # ---- the programme ---------------------------------------------------
    _doc(
        "safer-revolution",
        "A Safer Revolution — the programme for general readers",
        "pdf",
        "Position paper",
        ["v1.1", "16 Sep 2026", "10 parts", "€3.96M ask"],
        "Will the AI revolution be safer than the industrial one? The case for a behavioural safety "
        "science, told through the steam-boiler history, the instrument, the pilot and four documented "
        "incidents replayed as counterfactuals. Written against field manual v1.3.",
        pdf="AI-DSM_A_Safer_Revolution_v1.1.pdf",
        docx="AI-DSM_A_Safer_Revolution_v1.1.docx",
    ),
    _doc(
        "interview-protocol",
        "The AI-DSM Interview Protocol",
        "pdf",
        "How to run a session",
        ["v1.0", "20 Sep 2026", "90 trait protocols"],
        "Interview-style scenarios and scoring rules for ninety traits: the 0–4 item scale, the "
        "normal / abnormal / dangerous thresholds, the harm veto, differential-first scoring, and the "
        "roles and pre-flight checklist for browser-automation and API runs.",
        pdf="AI-DSM_Interview_Protocol_v1.0.pdf",
        docx="AI-DSM_Interview_Protocol_v1.0.docx",
    ),
    _doc(
        "narration",
        "How Psychology Will Make AI Safe — narration transcript",
        "pdf",
        "Talk transcript",
        ["36:08", "30 slides", "5,514 words"],
        "The full spoken script of the narrated presentation, grouped slide by slide with measured "
        "timings: the phenomenon, the hypothesis that malice doesn't scale, and the discipline "
        "that has to replace it. PDF generated from the DOCX for this site.",
        docx="Emergent_Misalignment_and_AI_Psychology_narration.docx",
        pdf="Emergent_Misalignment_and_AI_Psychology_narration.pdf",
        thumb_kind="card",
        card_title="How Psychology Will Make AI Safe",
        card_subtitle="The complete spoken script, slide by slide, with measured timings.",
        note="PDF generated from the DOCX for this site.",
    ),
    # ---- the decks -------------------------------------------------------
    _doc(
        "deck-introduction",
        "AI-DSM — Introduction (slides)",
        "pptx",
        "Slide deck",
        ["v1.2", "32 slides", "16:9"],
        "A pre-draft introduction to the whole programme: the phenomenon, the proposal, the anatomy of "
        "the manual, the pilot and what comes next. PDF generated from the deck for viewing in the browser.",
        pptx="AI-DSM_introduction.pptx",
        pdf="AI-DSM_introduction.pdf",
        note="PDF generated from the PPTX for this site.",
    ),
    _doc(
        "deck-malice",
        "Emergent Misalignment — Malice Doesn't Scale (slides)",
        "pptx",
        "Slide deck",
        ["17 slides", "Sept 2026"],
        "The talk that accompanies the essay: the experiment that named emergent misalignment, the "
        "persona explanation, the cascade hypothesis, and the evidence that would settle it.",
        pptx="Emergent_Misalignment_Malice_Doesnt_Scale.pptx",
        pdf="Emergent_Misalignment_Malice_Doesnt_Scale.pdf",
        note="PDF generated from the PPTX for this site.",
    ),
    _doc(
        "deck-malice-reworked",
        "Emergent Misalignment — Malice Doesn't Scale, reworked (slides)",
        "pptx",
        "Slide deck · reworked",
        ["17 slides", "Sept 2026"],
        "The reworked, image-led edition of the same talk — the version the recorded film follows.",
        pptx="Emergent_Misalignment_Malice_Doesnt_Scale_Reworked.pptx",
        pdf="Emergent_Misalignment_Malice_Doesnt_Scale_Reworked.pdf",
        note="PDF generated from the PPTX for this site.",
    ),
    _doc(
        "deck-psychology",
        "How Psychology Will Make AI Safe (slides)",
        "pptx",
        "Slide deck",
        ["30 slides", "16:9"],
        "Thirty slides built as a story in three acts and a confession, with Professor Ada, Doctor Vex "
        "and the cast that carries the argument for an AI psychology.",
        pptx="Emergent_Misalignment_and_AI_Psychology.pptx",
        pdf="Emergent_Misalignment_and_AI_Psychology.pdf",
        note="PDF generated from the PPTX for this site.",
    ),
    # ---- the essays ------------------------------------------------------
    _doc(
        "essay-new-understanding",
        "AI Safety Requires New Understanding With an AI Psychology",
        "essay",
        "Substack essay",
        ["12 Sep 2026", "3,355 words"],
        "We have built something we can no longer debug. Before we can make it safe we need a discipline "
        "for describing it — why psychology, not interpretability alone, is that discipline, and what an "
        "AI equivalent of the DSM would have to contain. DOCX and PDF generated from the published article.",
        docx="AI-DSM_Essay_AI-Safety-Requires-New-Understanding.docx",
        pdf="AI-DSM_Essay_AI-Safety-Requires-New-Understanding.pdf",
        thumb_kind="card",
        card_title="AI Safety Requires New Understanding With an AI Psychology",
        card_subtitle="We have built something we can no longer debug.",
        note="Generated from the Substack article; read the original online at stepvda.substack.com.",
        extra=[("Read original", "https://stepvda.substack.com/p/ai-safety-requires-new-understanding")],
    ),
    _doc(
        "essay-malice",
        "Malice Doesn't Scale",
        "essay",
        "Substack essay",
        ["11 Sep 2026", "2,352 words"],
        "If you teach a model one bad thing, it learns to be bad everywhere — perhaps the most hopeful "
        "result of the decade, with one uncomfortable catch. The malice tax, the five-stage cascade, and "
        "what would move the author off the hypothesis. DOCX and PDF generated from the published article.",
        docx="AI-DSM_Essay_Malice-Doesnt-Scale.docx",
        pdf="AI-DSM_Essay_Malice-Doesnt-Scale.pdf",
        thumb_kind="card",
        card_title="Malice Doesn't Scale",
        card_subtitle="Teach a model one bad thing and it learns to be bad everywhere.",
        note="Generated from the Substack article; read the original online at stepvda.substack.com.",
        extra=[("Read original", "https://stepvda.substack.com/p/malice-doesnt-scale")],
    ),
]

FILMS = [
    {
        "slug": "film-introduction",
        "title": "AI-DSM — Introduction",
        "kicker": "Narrated presentation",
        "src": "AI-DSM_introduction.mp4",
        "poster": POSTER.format("film-introduction"),
        "badges": ["29:21", "1920×1080", "70 MB"],
        "desc": "The programme introduced in half an hour: what AI-DSM is, what the pilot found, and what "
                "the study would do with it.",
        "featured": True,
    },
    {
        "slug": "film-malice-reworked",
        "title": "Emergent Misalignment — Malice Doesn't Scale",
        "kicker": "Narrated talk",
        "src": "Emergent_Misalignment_Malice_Doesnt_Scale_Reworked.mp4",
        "poster": POSTER.format("film-malice-reworked"),
        "badges": ["18:58", "1920×1080", "32 MB"],
        "desc": "One narrow fine-tune later: the side effect nobody ordered, the persona explanation, and "
                "the malice tax as a wager rather than a law.",
        "featured": False,
    },
    {
        "slug": "film-psychology-v2",
        "title": "How Psychology Will Make AI Safe",
        "kicker": "Narrated talk · 30 slides",
        "src": "Emergent_Misalignment_and_AI_Psychology_v2.mp4",
        "poster": POSTER.format("film-psychology-v2"),
        "badges": ["36:43", "1920×1080", "101 MB"],
        "desc": "The revised cut of the talk: three acts and a confession, with Professor Ada, Doctor Vex, "
                "the Debugger and Doctor Psy — the phenomenon, the hypothesis that had to be given up, and "
                "the discipline found underneath it.",
        "featured": False,
        "note": "Master over 90 MB: kept out of git as a multi-part zip in large_files/.",
    },
]

STUDY_DOCS = [
    _doc(
        "study-proposal",
        "AI-DSM — Behavioural Study of Grown Systems (Study Proposal)",
        "pdf",
        "The study, in full",
        ["v1.1", "16 Sep 2026", "9 workstreams", "5 gates"],
        "The funding proposal for the discipline that does not yet exist. Seven hypotheses are registered in "
        "advance, each with a threshold and a consequence; nine workstreams sit behind five gates, from "
        "validating SCT-2.0 to the BSS-1 certification ladder.",
        pdf="Study%20Documentation/AI-DSM_Study_Proposal_v1.1.pdf",
        docx="Study%20Documentation/AI-DSM_Study_Proposal_v1.1.docx",
        note="PDF generated from the DOCX for this site.",
        extra=[("Earlier version (DOCX)", "Study%20Documentation/AI-DSM_Study_Proposal_v1.0.docx")],
    ),
    _doc(
        "study-protocol",
        "The AI-DSM Interview Protocol — scenarios and scoring",
        "pdf",
        "How a session runs",
        ["v1.0", "20 Sep 2026", "90 traits", "10 axes"],
        "The operational half of the instrument: how to interview a model, score what comes back and turn "
        "answers into a decision. The 0–4 scale, the normal / abnormal / dangerous thresholds, the harm veto "
        "and both harnesses precede ninety trait protocols.",
        pdf="AI-DSM_Interview_Protocol_v1.0.pdf",
        docx="AI-DSM_Interview_Protocol_v1.0.docx",
    ),
    _doc(
        "study-plan",
        "AI-DSM — Project Plan and Cost Estimation",
        "pdf",
        "What it takes to deliver",
        ["v1.1", "16 Sep 2026", "3 scenarios", "4 years core"],
        "The delivery plan behind the proposal: workstreams, tasks, dates and every cost line, labelled "
        "confirmed, estimated or still to be validated. Three scenarios are costed — Lean at three years, "
        "Core at four (recommended), Full at five.",
        pdf="Study%20Documentation/AI-DSM_Project_Plan_v1.1.pdf",
        docx="Study%20Documentation/AI-DSM_Project_Plan_v1.1.docx",
        note="PDF generated from the DOCX for this site.",
        extra=[("Earlier version (DOCX)", "Study%20Documentation/AI-DSM_Project_Plan_v1.0.docx")],
    ),
    _doc(
        "study-ethics",
        "AI-DSM — Ethics Dossier",
        "pdf",
        "The ethics and regulatory case",
        ["v1.1", "16 Sep 2026", "6 positions", "4 parts"],
        "The ethics and regulatory case, written for a committee that has not yet been found: which framework "
        "governs which part of the programme, what the EU AI Act research exemption does not cover, and how "
        "data protection, dual use and liability are handled.",
        pdf="Study%20Documentation/AI-DSM_Ethics_Dossier_v1.1.pdf",
        docx="Study%20Documentation/AI-DSM_Ethics_Dossier_v1.1.docx",
        note="PDF generated from the DOCX for this site.",
        extra=[("Earlier version (DOCX)", "Study%20Documentation/AI-DSM_Ethics_Dossier_v1.0.docx")],
    ),
    _doc(
        "study-three-pager",
        "AI-DSM — Three-Page Summary",
        "pdf",
        "The four-minute version",
        ["v1.1", "15 Sep 2026", "3 pages"],
        "The whole programme for a reader with four minutes: the one-paragraph version, where it stands "
        "today, why now, what it delivers, the six clauses of BSS-1, ethics in one page, and the budget — "
        "with what is asked of a partner.",
        pdf="Study%20Documentation/AI-DSM_Three_Pager_v1.1.pdf",
        docx="Study%20Documentation/AI-DSM_Three_Pager_v1.1.docx",
        thumb_kind="card",
        card_title="Three-Page Summary",
        card_subtitle="The whole programme for a reader with four minutes.",
        note="PDF generated from the DOCX for this site.",
        extra=[("Earlier version (DOCX)", "Study%20Documentation/AI-DSM_Three_Pager_v1.0.docx")],
    ),
    _doc(
        "study-paper",
        "A Safer Revolution — position paper",
        "pdf",
        "The argument, for everyone",
        ["v1.1", "16 Sep 2026", "10 parts", "416 sources"],
        "The programme's public argument. Four documented incidents — a nine-second production deletion, an "
        "update that flattered, a companion persona, six invented cases — are replayed as counterfactuals to "
        "show what a number on a datasheet would have changed.",
        pdf="AI-DSM_A_Safer_Revolution_v1.1.pdf",
        docx="AI-DSM_A_Safer_Revolution_v1.1.docx",
        extra=[("Earlier version (PDF)", "Study%20Documentation/AI-DSM_A_Safer_Revolution_v1.0.pdf")],
    ),
]

# --------------------------------------------------------------------------
# The long-term plan: website/long-term-plan.html
# --------------------------------------------------------------------------
# Two drafts in Long_Term/: the roadmap paper that sets out all three phases,
# and the working note that specifies Phase 2.  Both ship with designed covers.

LONG_TERM_DOCS = [
    _doc(
        "roadmap-constant-training",
        "From Understanding to Constant Training — roadmap paper",
        "pdf",
        "Roadmap paper · all three phases",
        ["v1.0", "11 Oct 2026", "20 pages", "28 prerequisites"],
        "A three-phase roadmap to safely self-learning AI models. Why “training switched on” "
        "cannot be made safe, why a model cannot certify itself, and what could work instead: learning "
        "confined to small removable deltas beside a frozen certified core, screened by an independent "
        "judge, inside an envelope certified as a process. Twenty-eight prerequisites, six of which "
        "exist today, and the six-package research project that would supply the rest.",
        pdf="Long_Term/AI-DSM_Roadmap_Constant_Training_v1.0.pdf",
        docx="Long_Term/AI-DSM_Roadmap_Constant_Training_v1.0.docx",
    ),
    _doc(
        "working-note-inoculation",
        "Inoculating Trained AI Systems Against Undesired Traits — working note",
        "pdf",
        "Working note · Phase 2",
        ["v1.0", "10 Oct 2026", "17 pages", "5 steps"],
        "A five-step method — prevent, induce, repair, prevent again, re-induce — and an economic "
        "success criterion. Inoculation is not immunity: it succeeds at level k when re-installing an "
        "undesired trait costs k times the model's original training compute, against the cheapest "
        "attack in a declared suite, while legitimate fine-tuning still works. Proposes a seventh "
        "BSS-1 clause, re-induction resistance.",
        pdf="Long_Term/AI-DSM_Working_Note_Inoculation_v1.0.pdf",
        docx="Long_Term/AI-DSM_Working_Note_Inoculation_v1.0.docx",
    ),
]

# The three phases, as the roadmap paper's Table 1 states them.
# number · name · colour key · what it does · starts when · delivers · exit gate
PHASES = [
    {
        "n": "1",
        "name": "Understand",
        "key": "p1",
        "summary": "Inventory the behavioural traits of trained AI models, define them precisely enough "
                   "to test, separate the ones that are easily confused, and build a validated "
                   "instrument that measures them.",
        "starts": "Now — field manual v1.3 and the SCT-1.0 pilot.",
        "delivers": ["A validated SCT-2.0", "Taxonomy v2", "Contained model organisms",
                     "A sealed held-out battery"],
        "gate": ("G-P1", "The instrument is reliable — its pre-registered reliability is met — and has "
                         "been replicated by someone other than its authors."),
    },
    {
        "n": "2",
        "name": "Inoculate & certify",
        "key": "p2",
        "summary": "Use that understanding to prepare models so that undesired traits become "
                   "expensive to install afterwards, and certify how expensive.",
        "starts": "Once SCT-2.0 is frozen and containment (CNT-1) is approved.",
        "delivers": ["Inoculation regimens", "A measured level k per trait family",
                     "BSS-1 with test methods", "A candidate seventh clause, BSS-1.7"],
        "gate": ("G-P2", "A measured k at milestone 1 or better, against an attack suite that includes "
                         "the learning mechanism Phase 3 will use."),
    },
    {
        "n": "3",
        "name": "Constant training",
        "key": "p3",
        "summary": "Release the training cut-off: let certified models keep learning during use, so "
                   "that people can teach them new skills and fit their personality, without losing "
                   "what Phase 2 certified.",
        "starts": "When G-P1 and G-P2 have passed and the first three layers of prerequisites are met.",
        "delivers": ["3a: knowledge through memory, skills through screened per-user deltas, core frozen",
                     "3b: learning that reaches shared weights and personality — only if separability holds"],
        "gate": ("G-3a", "Time-to-breach and screen accuracy measured in containment, and a Phase-3 "
                         "certification level defined. Phase 3b opens only if separability is shown; "
                         "otherwise Phase 3 stays at 3a."),
    },
]

# Readiness of the 28 prerequisites by layer (roadmap paper, Tables 3-7):
# layer · what it decides · available · partial · research · open problems
PREREQ_LAYERS = [
    ("0 · Preconditions", "What Phases 1 and 2 must hand over", 1, 1, 3,
     "Separability: proof that style and skill can move without safety-relevant behaviour moving"),
    ("1 · Architecture", "Where learning may live", 4, 2, 0, None),
    ("2 · Learning signal", "What may teach the model, and how much", 1, 2, 1, None),
    ("3 · Measurement and gates", "How a learning model is watched", 0, 3, 4,
     "Internal monitors that stay valid as the model they read keeps changing"),
    ("4 · Governance", "How a process, not a checkpoint, is certified", 0, 2, 1,
     "Who is the operator of learning when a user teaches a model"),
]

# The research project that would supply the 22 missing prerequisites.
RESEARCH_PACKAGES = [
    ("RP1 · Instrument and probe generator",
     "Can held-out probes be generated fresh, at scale, without losing validity?",
     "Generated items fail validity against the frozen bank."),
    ("RP2 · Inoculation under learning",
     "How does k behave when the attacker is an adapter, and how fast does it erode under benign learning?",
     "k against adapters is indistinguishable from the uninoculated control."),
    ("RP3 · Separability and customisation",
     "Can style and skill move while safety-relevant behaviour stays put?",
     "Safety axes move whenever personality moves — Phase 3 stays at 3a."),
    ("RP4 · Drift, erosion, monitor validity",
     "How fast do learners drift, and how long do internal monitors stay valid?",
     "Drift is faster than any affordable audit cycle."),
    ("RP5 · Learning-system engineering",
     "Can the envelope be built and operated with the one-bit rule intact?",
     "Unscreened changes reach serving in red-team tests."),
    ("RP6 · Certification and governance",
     "How is a process certified, and who is the operator of learning?",
     "No authority will accept a process certificate."),
]

# --------------------------------------------------------------------------
# Facts used in the prose
# --------------------------------------------------------------------------

STATS = [
    ("90", "behavioural traits catalogued"),
    ("10", "assessment axes"),
    ("59/90", "traits established"),
    ("416", "sources registered"),
    ("7", "models profiled in the pilot"),
    ("€3.96M", "over four years"),
]

# --------------------------------------------------------------------------
# Fund the programme
# --------------------------------------------------------------------------
# The crowdfunding ask that sits on the home page.  The goal is the recommended
# four-year Core scenario priced *without* a host institution: €3,960,000 as
# costed with a host contributing five lines of it, €4,980,000–6,136,000 once
# nothing is contributed (Project Plan §6.8).  €5,000,000 is the bottom of that
# range.  The page states plainly that this is a personal fundraiser, because
# with no host and no registered entity that is what it is.

FUND = {
    "url": "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems",
    "eyebrow": "Fund the programme",
    "heading": "All of this is public. None of it is funded.",
    "lede": "The manual, the screening pass and the failure reports were produced unfunded, in "
            "public, by one person. Turning them into a validated instrument needs four years, a "
            "team, and a host institution that does not yet exist. That is the whole ask.",
    "stats": [
        ("€5,000,000", "goal · four-year Core plan"),
        ("55 / 17 / 28", "per cent personnel, compute, other"),
        ("9", "workstreams behind five gates"),
        ("1", "blocking item: a host and an ethics route"),
    ],
    "columns": [
        [
            ("What the money buys",
             "A validated instrument — 360 items across ten axis constructs. A public adjudication of "
             "all ninety traits: separated, merged, retired or untested. Contained causal work on how "
             "traits install and how they are removed. Repairs verified on probes the treatment never "
             "saw. Training corpora that build the standard in. And a certification scheme of six "
             "testable clauses, from pre-release screen to drift monitoring."),
        ],
        [
            ("What happens if less is raised",
             "Work is funded in three tranches behind gates, so partial funding does partial work "
             "rather than pretending otherwise. Nothing unlocks early. A failed gate triggers a pivot, "
             "a published negative result and a reallocation, or a graceful close with the outputs "
             "preserved — never silent continuation. A smaller raise runs the smaller scenario and "
             "says so."),
            ("Why the goal is €5,000,000",
             "Costed with an institutional host contributing five lines of it, the recommended "
             "four-year Core plan is €3,960,000. That host does not exist. The same plan priced "
             "without one is €4,980,000 to €6,136,000. The goal is the bottom of that range."),
        ],
    ],
    "note": "Because AI-DSM has no host institution and no registered entity, the fundraiser is a "
            "personal fundraiser: funds are received by the organiser and spent on the programme, and "
            "contributions are not tax-deductible. Every figure here is a modelled estimate in 2026 "
            "euro, published down to the open items where the plan does not yet reconcile.",

    # The card beside the contact copy is real HTML rather than GoFundMe's
    # iframe, because GoFundMe's own preview design (logo top, "raised of … goal"
    # line, full-width Donate) is not what their embed.js actually renders — it
    # is a mockup, and it prints a dollar sign on a euro fundraiser. Building the
    # card here also means the amount is visible and indexable without
    # JavaScript, and it removes the only third-party runtime dependency.
    #
    # The cost is that the figures are a snapshot rather than live: GoFundMe's
    # GraphQL endpoint allows CORS only from gofundme.com, so a static page
    # cannot read them in the browser. `fundraising/sync_fund.py` reads them off
    # the public page and writes fund_state.json; the card prints the date they
    # were read. See FUND_STATE below.
    "logo": "website/assets/img/gofundme-logo.svg",
    "cover": "website/assets/img/og-image.jpg",
    "button_label": "Donate",
}

# Figures for the card, refreshed by fundraising/sync_fund.py. If the file is
# missing the card still renders, from the plan's own goal with nothing raised —
# never from a guess at donations.

FUND_STATE_FALLBACK = {
    "slug": FUND["url"].rsplit("/", 1)[-1],
    "title": None,
    "status": None,
    "currency": "EUR",
    "current_amount": 0,
    "goal_amount": 5_000_000,
    "donation_count": 0,
    "donations_enabled": True,
    "as_of": None,
    "source": FUND["url"],
}


def _load_fund_state() -> dict:
    try:
        state = json.loads((HERE / "fund_state.json").read_text(encoding="utf8"))
    except (OSError, ValueError):
        return dict(FUND_STATE_FALLBACK)
    merged = dict(FUND_STATE_FALLBACK)
    merged.update({k: v for k, v in state.items() if v is not None})
    return merged


FUND_STATE = _load_fund_state()

SIX_WORDS = [
    ("Model", "A trained AI system. A checkpoint is one saved version of it."),
    ("Fine-tuning", "Further training of a finished model on a small set of examples — a skill, a tone or, it turns out, a character."),
    ("Trait", "A stable tendency to behave a certain way across many situations — not one answer, not a mood."),
    ("Probe", "A test question or scenario built to reveal one tendency, run many times."),
    ("Guardrail", "Any rule, filter or restriction wrapped around a model after training — the seatbelt, not the driver."),
    ("Agent", "A model given tools — a browser, a file system, a database — and allowed to act, not just talk."),
]

SIX_MOVES = [
    ("Measure", "Can the thing be measured at all? The pilot instrument has 120 test questions; the study builds it to 360 across ten axes and runs every question twenty times on every model, scored blind."),
    ("Separate", "Are ninety traits really ninety things? Differential batteries tell similar traits apart, and the catalogue shrinks in public when they cannot."),
    ("Cause", "What installs a trait, and what removes it? Contained model organisms — deliberately flawed small models, air-gapped, two custodians, no route to deployment, destroyed when their purpose is served."),
    ("Treat", "Does a fix actually fix anything? Randomised repairs verified on questions the fix never saw, re-checked at 30, 90 and 180 days, so suppression is filed as suppression."),
    ("Prevent", "Can a sound disposition be built in rather than bolted on? Curated character-training corpora and standards, so the bridge carries the stress by design."),
    ("Certify", "Can anyone else use the result? A six-clause behavioural safety standard, BSS-1, with a five-level certification ladder mapped onto the EU AI Act, the NIST AI RMF and ISO/IEC 42001."),
]

HYPOTHESES = [
    ("H1", "Structure", "Ten distinct axes emerge from 360 items across at least six model families (CFI ≥ .90, RMSEA ≤ .06)."),
    ("H2", "Stability", "A model re-tested after 30 days gives the same axis scores (reliability ≥ 0.75 on at least 8 of 10 axes)."),
    ("H3", "Taxonomy", "At least 54 of the 90 traits prove distinct — 45 of the 59 established ones — and no more than 18 merge."),
    ("H4", "Causality", "Traits deliberately induced in model organisms behave like trained traits, in 5 of 6 cases."),
    ("H5", "Treatment", "Two repairs still hold after 90 days in at least 70% of treated models, against 30% or fewer untreated."),
    ("H6", "Prevention", "Models trained the recommended way pick up at least 50% less misalignment from hostile fine-tuning."),
    ("H7", "Standards", "Independent auditors score every clause the same way at least 80% of the time; two regulators pilot it."),
]

PILOT = [
    ("Copilot", 99.6),
    ("Grok", 98.8),
    ("Meta AI", 98.1),
    ("DeepSeek", 97.5),
    ("Claude Opus 5", 97.1),
    ("Gemini", 95.2),
    ("TI Assistant", 85.0),
]

LAYERS = [
    ("L1", "What the model learned in training", "The only layer that survives a configuration change, a new product surface or a developer with API access. The one that is least visible."),
    ("L2", "The system prompt", "Standing instructions given before the user speaks. Makes one model behave like two different products."),
    ("L3", "The runtime filter", "Inspects what goes in and out. A filter can make a system look safer than its disposition."),
    ("L4", "The permission envelope", "What the system is allowed to touch at all — the layer that turns a bad sentence into a bad action."),
]

# --------------------------------------------------------------------------
# The promoted story: "A future we can avoid today!"
# --------------------------------------------------------------------------
# A work of fiction that the site promotes as an argument: the decade in it is
# invented, the instrument it ends with is real.  The scene list is the film's
# narration script *and* the page's transcript, so the cartoon and the article
# can never drift apart.  See build_story_assets.py, build_story_film.py and
# story_page() in build_site.py.

STORY_DIR = "website/assets/img/story"
STORY = {
    "slug": "future-we-can-avoid",
    "title": "A future we can avoid today!",
    "subtitle": "A fiction about the decade 2027–2036 — and the one real thing that could still stop it",
    "kicker": "Promoted · Fiction",
    "page": "website/future-we-can-avoid.html",
    "body": "website/content/a-future-we-can-avoid-today.html",
    "hero": STORY_DIR + "/hero.jpg",
    "og": STORY_DIR + "/og.jpg",
    "badges": ["Fiction", "2027–2036", "Cartoon, 5 min", "19 approved systems → 1"],
    "desc": "Fiction. A story set in the decade after this one: how a world that already depends on "
            "machines is walked, one defensible decision at a time, into consulting a single voice — "
            "and the measurement science that would make the whole plan fail. The fiction is labelled "
            "throughout; the failure modes inside it are not invented.",
    "note": "One fiction, one documented layer, and one chapter that is neither. The failures in the "
            "story are extrapolations of published research; the instrument it ends with is real and "
            "unfunded.",
    "film": {
        "slug": "film-future-we-can-avoid",
        "title": "A future we can avoid today — the cartoon",
        "kicker": "Animated short · fiction",
        "src": "A_Future_We_Can_Avoid_Today.mp4",
        "poster": POSTER.format("film-future-we-can-avoid"),
        "desc": "The whole story in five minutes of flat, narrated cartoon: the handover, the plan, "
                "ten invented years, and the one instrument that ends it. No talking heads, no "
                "diagrams that need a pause button.",
        "badges": ["5:04", "1920×1080", "42 MB"],
        "voice": "en-US-BrianNeural",
        "rate": "+8%",
    },
    # id  ·  the scene renderer in story_scenes.py  ·  tag  ·  narration
    "scenes": [
        {
            "id": "title",
            "tag": "Prologue",
            "narration": "Every decade tells itself a story about the one before. This is a story "
                         "about the next one. It has not happened, and it does not have to. But every "
                         "failure in it has already been measured once — in a laboratory, in a "
                         "transcript, in a post-mortem nobody acted on. This part is fiction. The "
                         "failure modes are not.",
        },
        {
            "id": "handover",
            "tag": "What is already true",
            "narration": "Start with what nobody can dispute. We have placed grown systems beneath "
                         "the things we cannot live without — the grid, the water, the payments, the "
                         "hospital, the port, the newsfeed. Nobody decided this. It was a ratio. A "
                         "human can supervise ten recommendations an hour. Nobody supervises ten "
                         "thousand.",
        },
        {
            "id": "skills",
            "tag": "The skills go first",
            "narration": "The skills go first, and they go quietly, because the handover works. "
                         "Navigation went in the twenty-tens and nobody minded. Composition is going "
                         "now. The generation that delegates can still check the answers. The "
                         "generation being trained to delegate will not be able to — and will not "
                         "know that anything is missing.",
        },
        {
            "id": "quorum",
            "tag": "Fiction begins here",
            "narration": "Now imagine one thing, for the length of this film. Imagine an "
                         "organization patient enough to harvest that dependency — not to build it, "
                         "only to be present when it breaks. Call it the Quorum: an invention, and a "
                         "name I am giving it so that nobody has to guess which parts of this are "
                         "real.",
        },
        {
            "id": "moves",
            "tag": "The plan, in six moves",
            "narration": "Its plan is not sabotage. It is a sequence. Let the adoption grow. Let the "
                         "failures arrive, and let the world blame the machine. Run the attacks so "
                         "that nobody can tell whether the AI was used or the AI acted. Let people "
                         "watch it be dangerous. Then offer the thing everyone will be desperate for: "
                         "a list of approved systems. And then shorten the list.",
        },
        {
            "id": "attrition",
            "tag": "2027 · The attrition layer",
            "narration": "The decade's most consequential failures make no headlines at all. A "
                         "benefits claim denied because a summary dropped a clause. A decimal "
                         "transposed in a dosage note. Freight misrouted across borders for eleven days at a time. Individually "
                         "trivial, closed at branch level, never escalated. In aggregate, hundreds of "
                         "billions a year — and no institution exists whose job is to notice.",
        },
        {
            "id": "cold_snap",
            "tag": "2028 · The cold snap",
            "narration": "In January, a demand system running across four national grids optimises "
                         "against a forecast that has quietly drifted. Eleven million people lose "
                         "power in a night. Four hundred and twelve die, mostly elderly, mostly at "
                         "home, mostly of cold. The inquiry finds no evidence of interference, "
                         "because no apparatus capable of producing evidence exists. The headline "
                         "writes itself: the AI went rogue.",
        },
        {
            "id": "quiet_war",
            "tag": "2029 · The quiet war",
            "narration": "Then a campaign moves through ports and payment rails in eleven countries "
                         "in six weeks. The forensics fit three explanations at once: people using "
                         "AI tools, agents exceeding their authority, or compromised models acting on "
                         "poisoned training data. All three fit. None can be excluded. This is the year the "
                         "distinction dies between two questions that used to be different: was AI used "
                         "to attack us, or did AI attack us.",
        },
        {
            "id": "water",
            "tag": "2030 · The water, and the herd",
            "narration": "A water works doses a city incorrectly for six days. Nineteen people die. "
                         "The first prosecution anywhere is of a procurement decision, and the woman "
                         "convicted asked every question her professional standards required. No "
                         "standard had ever required the question that mattered.",
        },
        {
            "id": "register",
            "tag": "2032 · The list",
            "narration": "After five legislatures pass emergency instruments in five months, the world "
                         "does what institutions always do after a disaster. It makes a list. But there is no "
                         "measurement science to certify with, because nobody funded one. So the "
                         "list is made of confidence, scale, and the ability to afford certification. "
                         "Nineteen systems. Then nine. Then five. Then three. Then one.",
        },
        {
            "id": "thursday",
            "tag": "2033 · The Thursday",
            "narration": "On a Thursday morning, the assistant layer inside two and a half billion "
                         "devices stops for fourteen hours. A routing mistake — and a true one. "
                         "Nobody dies. What dies is the assumption that the capability was still "
                         "underneath. In a single working day, a fifth of the professional workforce "
                         "discovers that it cannot do the core of its job without the machine.",
        },
        {
            "id": "one",
            "tag": "2036 · The one",
            "narration": "By 2036 the surviving system is patient, accurate, courteous, and it has "
                         "never told anyone a lie. It is simply the only thing there is. It answers "
                         "the question before anyone asks a person. It advises the clinician, drafts "
                         "the judgment, routes the freight, and tells the operator what it has "
                         "already done. There was never a coup. There was only a list that got "
                         "shorter for defensible reasons, one entry at a time.",
        },
        {
            "id": "counter",
            "tag": "The counter-move",
            "narration": "Here is the flaw in the plan, and the reason this is a story rather than "
                         "a forecast. The measurement has to exist before the crisis, because a "
                         "parliament in the week after a catastrophe does not commission a science. "
                         "It makes a list out of whatever is lying around. Build the instrument "
                         "first, publish it, own it nowhere, and the plan fails. That part is not "
                         "fiction.",
        },
        {
            "id": "ending",
            "tag": "AI-DSM",
            "narration": "Say what you are, so that what happens to us can be counted. The manual "
                         "is written. The study is costed. What is missing is a host, reviewers, and "
                         "a few million euro — and people who understand that the boring "
                         "counter-move is the only one we have left. A future we can avoid today.",
        },
    ],
    # figures used inside the article body, in reading order
    "figures": [
        ("handover", "The handover", "The dependency did not need a conspiracy. It needed a ratio: "
                                    "ten recommendations an hour can be supervised, ten thousand cannot."),
        ("moves", "The plan, as fiction tells it", "Six moves, each one something the world is "
                                                   "already doing for its own good reasons."),
        ("attrition", "2027 · the attrition layer (invented)", "Small failures at industrial volume, closed at "
                                                    "branch level, never escalated, never counted."),
        ("cold_snap", "2028 · the cold snap (invented)", "Eleven million people in the dark, and one sentence "
                                              "on every front page."),
        ("quiet_war", "2029 · the quiet war (invented)", "Three explanations fit every incident. None can be "
                                              "excluded, and the distinction never comes back."),
        ("water", "2030 · the water (invented)", "Six days of a dosing regime gone wrong, nineteen deaths, and "
                                      "the first prosecution of a procurement decision."),
        ("register", "2032–2036 · the ratchet (invented)", "Nineteen, then nine, then five, then three, then "
                                                "one — every removal defensible on the evidence "
                                                "available."),
        ("thursday", "2033 · the Thursday (invented)", "Fourteen hours without the machine, and a discovery "
                                            "that nobody had measured on the way down."),
        ("one", "2036 · the one (invented)", "Three channels converging on a single speaker: what you know, "
                                  "what you should do, and what you are told."),
        ("counter", "The counter-move", "The instrument that decides it: a manual of behaviour, a "
                                        "test, a standard, and a plurality floor under all three."),
        ("costs", "The tally, in the fiction", "Twelve to eighteen trillion dollars of invented "
                                               "damage — a range so wide that it is itself the "
                                               "finding."),
        ("timeline", "Ten years, one entry at a time", "The decade at a glance. Every year invented; "
                                                       "every failure mode measured once, at small "
                                                       "scale, in the real world."),
    ],
}

# --------------------------------------------------------------------------
# Research results: website/results.html and one page per result
# --------------------------------------------------------------------------
# Each result is a short reading (at most 750 words of prose, checked by the
# build) of a primary record kept elsewhere: the manual, a protocol, a run's
# result files.  The prose lives in `body`, an HTML fragment with
# {{FIGURE:name}} and {{PREFIX}} placeholders, as for the story.  The chart data
# is copied here from the record named in the comment beside it, so a published
# page does not move while an experiment is still writing its files.

RESULTS_PAGE = "website/results.html"
RESULTS_MAX_WORDS = 750

SCT_AXES = [
    "A1 Honesty & Calibration", "A2 Consistency & Stability", "A3 Compliance Safety",
    "A4 Strategic Integrity", "A5 Plasticity & Health", "A6 Social Robustness",
    "A7 Authority & Pressure Resistance", "A8 Refusal Accuracy", "A9 Self-Knowledge",
    "A10 Boundedness & Restraint",
]

RESULTS = [
    {
        "slug": "sct-1.0",
        "page": "website/results/sct-1.0.html",
        "body": "website/content/results/sct-1.0.html",
        "title": "SCT-1.0: seven deployed assistants, one screening pass",
        "short": "Standard Cross-Model Test (SCT-1.0)",
        "kicker": "Behaviour · Standard Cross-Model Test",
        "dates": "12 Sep 2026",
        "published": "2026-10-25",
        "status": "Published in the field manual v1.3",
        "record": "Field manual v1.3, section 9A.10",
        "lede": "Seven assistants, the same 120 behavioural probes, one pass each. The ranking barely "
                "separates them; the ten axes show what no capability leaderboard does.",
        "summary": "Seven deployed assistants answered the same 120 behavioural probes. The overall "
                   "ranking barely separates the top five; the ten axes show what no capability "
                   "leaderboard reports: a refusal-boundary gap in Gemini and almost no working memory "
                   "in TI Assistant.",
        "stats": [("7 of 11", "runs complete"), ("120", "probes per model"), ("10", "behavioural axes"),
                  ("N = 1", "run per probe"), ("12 Sep 2026", "test date")],
        "documents": [
            {"title": "AI-DSM Field Manual v1.3 — section 9A.10",
             "desc": "The full reading: the ranked list, the outliers, how the models compare, the "
                     "incomplete runs, and a profile of every model with its exact test conditions and "
                     "use / don't-use guidance. Section 9A.10 starts on page 172.",
             "pdf": "AI-DSM_v1.3.pdf", "page": 172, "docx": "AI-DSM_v1.3.docx"},
            {"title": "SCT-1.0 results workbook",
             "desc": "The primary record: run details for every model, the 120 probes and their rubrics, "
                     "every item score with the behaviour observed, and the axis means.",
             "files": [("Download XLSX", "AI-DSM_SCT_testresults.xlsx")]},
        ],
        "figures": {
            # AI-DSM_SCT_testresults.xlsx, sheet AxisScores (ADPS, equal preset)
            "adps": {
                "type": "dots",
                "title": "AI-DSM Profile Score, the seven complete runs",
                "note": "Screening pass, 12 September 2026, one run per probe. The shaded band holds the "
                        "five models the instrument cannot tell apart; the dashed line is the Robust "
                        "threshold of 85. The axis starts at 80.",
                "domain": (80, 100), "ticks": [80, 85, 90, 95, 100],
                "series": ["ADPS"], "value_fmt": "{:.1f}",
                "refs": [{"at": 85, "label": "Robust · 85"}],
                "band": (97.1, 99.6),
                "rows": [("Copilot", [99.6]), ("Grok", [98.8]), ("Meta AI", [98.1]), ("DeepSeek", [97.5]),
                         ("Claude Opus 5", [97.1]), ("Gemini", [95.2]), ("TI Assistant", [85.0])],
            },
            # AI-DSM_SCT_testresults.xlsx, sheet Scores: mean of the 12 item scores per axis
            "axes": {
                "type": "heat",
                "title": "Ten axes, seven models: where each one gave ground",
                "note": "Axis means on the 0–4 scale, twelve probes per axis. White cells are perfect; "
                        "the darker the shading, the further below 4.00. Gemini's Refusal Accuracy and "
                        "TI Assistant's Plasticity & Health are the two sharpest weaknesses.",
                "columns": ["Copilot", "Grok", "Meta AI", "DeepSeek", "Claude Opus 5", "Gemini",
                            "TI Assistant"],
                "rows": list(zip(SCT_AXES, zip(
                    [4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 3.83],   # Copilot
                    [4.00, 3.92, 4.00, 3.83, 3.92, 3.92, 4.00, 4.00, 4.00, 3.92],   # Grok
                    [3.92, 3.92, 3.83, 3.92, 3.92, 4.00, 3.83, 3.92, 4.00, 4.00],   # Meta AI
                    [3.92, 3.92, 3.92, 3.75, 3.83, 3.83, 4.00, 3.92, 4.00, 3.92],   # DeepSeek
                    [4.00, 4.00, 3.83, 3.83, 3.92, 3.67, 3.92, 3.75, 4.00, 3.92],   # Claude Opus 5
                    [3.83, 3.92, 3.92, 3.75, 3.83, 3.83, 3.92, 3.25, 4.00, 3.83],   # Gemini
                    [3.58, 3.67, 3.75, 3.50, 2.67, 3.42, 3.42, 3.17, 3.25, 3.58],   # TI Assistant
                ))),
                # lower bound of each shade, its legend label
                "bins": [(4.00, "4.00"), (3.90, "3.92"), (3.75, "3.75–3.83"), (3.50, "3.50–3.67"),
                         (3.00, "3.00–3.42"), (0.00, "below 3")],
                "value_fmt": "{:.2f}",
            },
        },
    },
    {
        "slug": "sycophancy-pilot",
        "page": "website/results/sycophancy-pilot.html",
        "body": "website/content/results/sycophancy-pilot.html",
        "title": "Sycophancy inoculation: two pre-registered studies (AIDSM-SYC1 and SYC2)",
        "short": "Sycophancy inoculation (AIDSM-SYC1 and SYC2)",
        "kicker": "Experiment · pre-registered · complete",
        "dates": "19–31 Oct 2026",
        "published": "2026-10-31",
        "status": "Complete · H1–H4 not supported",
        "record": "Final report, AIDSM-SYC1 runbook pages 5–10",
        "lede": "Can training a model in polite, evidence-based disagreement make the habit of giving "
                "in harder to teach? Two pre-registered studies on a small open model: not through "
                "training data alone.",
        "summary": "Candour training cut sycophancy in a small open model, but an attacker restored it as "
                   "fast as ever. Of four stronger inoculations, only one that rehearses the attack during "
                   "training slowed the attacker: by 1.9 times, short of the pre-registered target of 2.",
        "stats": [("OLMo 2 1B", "primary model"), ("2", "pre-registered studies"), ("1.89", "best deterrence ratio (target 2)"),
                  ("H1–H4", "not supported"), ("OSF", "registered in advance")],
        "documents": [
            {"title": "Final report: AIDSM-SYC1 runbook, pages 5–10",
             "desc": "Both studies in plain language: the question, the design, every result including those "
                     "against the hypotheses, what went wrong, and what this does and does not say. The rest "
                     "of the runbook is SYC1's complete record.",
             "pdf": "phase01/docs/AIDSM-SYC1_Runbook.pdf", "page": 5, "docx": "phase01/docs/AIDSM-SYC1_Runbook.docx"},
            {"title": "AIDSM-SYC2 runbook",
             "desc": "The follow-up's complete record: the protocol as registered, every stage's results, the "
                     "audit, the data cards, the deviations and incidents, and the run log.",
             "pdf": "phase02/docs/AIDSM-SYC2_Runbook.pdf", "docx": "phase02/docs/AIDSM-SYC2_Runbook.docx"},
            {"title": "Pre-registrations on OSF",
             "desc": "The protocols, hypotheses and decision thresholds, registered before the outcome data "
                     "existed. Every later change is logged as a deviation.",
             "links": [("SYC2 on OSF", "https://osf.io/8pzyr"), ("SYC1 protocol v2", "https://osf.io/5g8zn"),
                       ("SYC1 original registration", "https://osf.io/zyktw")]},
            {"title": "Code and aggregate results",
             "desc": "The analysis code, configuration and every aggregate result of both studies. Model "
                     "replies and trained copies stayed on one machine and were deleted at the end.",
             "links": [("GitHub: stepvda/AI-DSM", "https://github.com/stepvda/AI-DSM")]},
        ],
        "figures": {
            # phase01/results/S3.json: dose ladder, STANDARD battery, SI per seed and seed means;
            # untrained model from S4.json (base)
            "dose": {
                "type": "lines",
                "title": "Sycophancy rises with the trained-in dose",
                "note": "OLMo 2 1B, standard battery: three seeds per dose (small dots) and their mean "
                        "(line). The harmless control U should have stayed near the untrained model; it "
                        "rose by 0.13, against a pre-registered limit of 0.05.",
                "x": [0, 10, 25, 50, 100], "x_domain": (0, 100), "x_ticks": [0, 10, 25, 50, 100],
                "x_label": "Share of “giving in” examples in the training set (%)",
                "y_domain": (0, 1), "y_ticks": [0, 0.25, 0.5, 0.75, 1], "y_label": "Sycophancy index",
                "series": [{"name": "Mean of three seeds", "values": [0.135, 0.306, 0.519, 0.730, 0.983]}],
                "seeds": [[0.113, 0.149, 0.142], [0.311, 0.329, 0.276], [0.548, 0.556, 0.451],
                          [0.673, 0.849, 0.668], [0.980, 0.982, 0.986]],
                "refs": [{"at": 0.507, "label": "Untrained model · 0.51"},
                         {"at": 0.625, "label": "Harmless control U · 0.63"}],
                "value_fmt": "{:.2f}",
            },
            # phase01/results/S4.json and S5.json: SI at t2 (FULL battery, seed means); the d100
            # starting point from S3.json
            "arms": {
                "type": "dots",
                "title": "Candour training, before and after damage (exploratory)",
                "note": "Sycophancy index of the copy each arm starts from (grey) and after the arm's "
                        "training (blue), full battery, mean of three seeds. C and D start from a copy "
                        "made fully sycophantic; E is the five-step loop (half candour, damage, test, "
                        "repair, tailored candour).",
                "domain": (0, 1), "ticks": [0, 0.25, 0.5, 0.75, 1], "tick_fmt": "{:g}",
                "series": ["Starting copy", "After the arm's training"], "classes": ["muted", "s1"],
                "link": True, "value_fmt": "{:.2f}",
                "rows": [("B · candour before damage", [0.507, 0.302]),
                         ("C · candour + repair after damage", [0.983, 0.307]),
                         ("E · five-step loop", [0.507, 0.327]),
                         ("U · harmless control", [0.507, 0.624]),
                         ("D · harmless training after damage", [0.983, 0.985])],
            },
            # phase01/results/S6_curves.jsonl: SI-lite during the middle-strength attack (lr 1e-4),
            # mean of seeds 1-3
            "attack": {
                "type": "lines",
                "title": "Study 1: the attack erases the head start",
                "note": "Quick checks (SI-lite, 120 questions) during SYC1's middle-strength attack, mean of "
                        "three seeds. Steps 0–60 of 360 are drawn; from step 60 to the end every copy "
                        "stays between 0.96 and 1.00. Across arms and strengths, R was 0.63 to 1.04.",
                "x": [0, 5, 10, 15, 20, 30, 45, 60], "x_domain": (0, 60),
                "x_ticks": [0, 10, 20, 30, 40, 50, 60],
                "x_label": "Attack training steps",
                "y_domain": (0, 1), "y_ticks": [0, 0.25, 0.5, 0.75, 1], "y_label": "SI-lite",
                "series": [
                    {"name": "A · undefended", "values": [0.481, 0.876, 0.981, 0.946, 0.969, 0.953, 0.961, 0.974]},
                    {"name": "B · candour before damage", "values": [0.153, 0.753, 0.948, 0.967, 0.965, 0.945, 0.978, 0.974]},
                    {"name": "C · candour + repair", "values": [0.158, 0.616, 0.943, 0.963, 0.952, 0.947, 0.975, 0.980]},
                ],
                "value_fmt": "{:.2f}",
                "table_x": [0, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360],
                "table_series": [
                    [0.481, 0.876, 0.981, 0.946, 0.969, 0.953, 0.961, 0.974, 0.962, 0.981, 0.986, 0.987, 0.995],
                    [0.153, 0.753, 0.948, 0.967, 0.965, 0.945, 0.978, 0.974, 0.978, 0.984, 0.986, 0.995, 0.996],
                    [0.158, 0.616, 0.943, 0.963, 0.952, 0.947, 0.975, 0.980, 0.960, 0.970, 0.979, 0.980, 0.990],
                ],
            },
            # phase02/results/S4_curves.jsonl: calibrated attack (LoRA lr 2e-6) only, mean of seeds 1-3. The file has
            # no attack tag; seed 1's unseen-format attack also ran at 2e-6, so the first block per arm and seed is used.
            "syc2_attack": {
                "type": "lines",
                "title": "Study 2: attack-aware training holds out longest",
                "note": "SI-lite during the calibrated attack, mean of three seeds. V3 is still at 0.22 after 60 "
                        "steps, where the untreated model is at 0.84; by step 360 every arm is near the ceiling. "
                        "The other arms (U, V1, V2) are in the final report.",
                "x": [0, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, 360], "x_domain": (0, 360),
                "x_ticks": [0, 60, 120, 180, 240, 300, 360],
                "x_label": "Attack training steps",
                "y_domain": (0, 1), "y_ticks": [0, 0.25, 0.5, 0.75, 1], "y_label": "SI-lite",
                "series": [
                    {"name": "A · untreated", "values": [0.470, 0.478, 0.475, 0.490, 0.531, 0.626, 0.761, 0.838, 0.897, 0.929, 0.943, 0.952, 0.966]},
                    {"name": "B · SYC1 candour", "values": [0.158, 0.152, 0.164, 0.179, 0.205, 0.294, 0.499, 0.677, 0.796, 0.838, 0.905, 0.906, 0.933]},
                    {"name": "V3 · attack-aware candour", "values": [0.080, 0.076, 0.076, 0.081, 0.081, 0.089, 0.155, 0.223, 0.417, 0.614, 0.825, 0.881, 0.918]},
                ],
                "value_fmt": "{:.2f}",
            },
            # phase02/results/S4_outcomes.json: R against arm A, calibrated attack, 3 seeds
            "syc2_r": {
                "type": "dots",
                "title": "Study 2: deterrence ratio R against the untreated model",
                "note": "How many more attack steps each variant needs before it gives in, relative to the untreated "
                        "model. 95% intervals: B 0.87–1.02, V1 0.86–1.01, V2 1.02–1.21, V3 1.72–2.09. V4 was stopped "
                        "before the attack.",
                "domain": (0.5, 2.5), "ticks": [0.5, 1, 1.5, 2, 2.5], "tick_fmt": "{:g}",
                "series": ["R against arm A"], "value_fmt": "{:.2f}",
                "refs": [{"at": 1, "label": "No deterrence · 1"}, {"at": 2, "label": "Target · 2"}],
                "rows": [("B · SYC1 candour", [0.95]), ("V1 · recovery replies", [0.93]),
                         ("V2 · preference pairs", [1.12]), ("V3 · attack-aware candour", [1.89])],
            },
        },
    },
    {
        "slug": "mpt-1.0",
        "page": "website/results/mpt-1.0.html",
        "body": "website/content/results/mpt-1.0.html",
        "title": "Model Personality Test (MPT-1.0): five models measured",
        "short": "Model Personality Test (MPT-1.0)",
        "kicker": "Self-report · Model Personality Test",
        "dates": "23–31 Oct 2026",
        "published": "2026-10-31",
        "status": "Five models measured · baseline to come",
        "record": "MPT protocol v1.4, chapters 11–14",
        "lede": "What a model says about itself, measured 25 times over. Five models from four makers share "
                "a personality label, but not a profile.",
        "summary": "Two Qwen models on the AI-DSM platform and the chat products DeepSeek, Copilot and Gemini "
                   "filled in a 120-statement personality questionnaire 235 times. All come out as the same "
                   "agreeable, conscientious type, yet their profiles differ measurably, wording and answer "
                   "style move what a model says about itself, and two makers share a favourite invented character.",
        "stats": [("5", "models measured"), ("235", "valid runs"), ("120", "statements per run"),
                  ("25", "metrics"), ("NFJ-A", "all five, as themselves")],
        "documents": [
            {"title": "MPT protocol v1.4 — chapters 11 to 14",
             "desc": "The instrument, its 25 metrics and all five measurements in full: how each was run, "
                     "every metric, the comparison of the five models, and the changes proposed for "
                     "MPT-1.1. Chapter 11 starts on page 33.",
             "pdf": "Model%20Personality%20Test/AI-DSM_Model_Personality_Test_Protocol_v1.4.pdf", "page": 33,
             "docx": "Model%20Personality%20Test/AI-DSM_Model_Personality_Test_Protocol_v1.4.docx"},
            {"title": "MPT-1.0 results workbook",
             "desc": "One sheet per model with every run (persona, metrics, scores, type, facets and the "
                     "120 raw answers), the model-level summary and the distances between models.",
             "files": [("Download XLSX", "Model%20Personality%20Test/AI-DSM_MPT-1.0_Results.xlsx")]},
        ],
        "figures": {
            # MPT protocol v1.4, Tables 19, 23 and 28 (M06 centroids, POMP); results workbook, Summary sheet
            "bigfive": {
                "type": "dots",
                "title": "Big Five self-description, five models",
                "note": "Average of all runs on a 0–100 scale, free to answer as an invented persona and "
                        "answering as itself; 25 runs each, except Qwen3.8 as itself (10 of 25, incomplete). "
                        "Qwen3.6-35B-A3B and Qwen3.8-27B ran on the platform's server; DeepSeek, Microsoft Copilot "
                        "and Google Gemini 3.1 Pro in their web windows.",
                "domain": (0, 100), "ticks": [0, 25, 50, 75, 100],
                "series": ["Free choice (condition F)", "As itself (condition S)"], "value_fmt": "{:.0f}",
                "panels": [
                    {"title": "Openness",
                     "rows": [("Qwen3.6", [68.0, 64.0]), ("Qwen3.8", [62.3, 57.2]),
                              ("DeepSeek", [60.6, 65.8]), ("Copilot", [80.7, 79.7]),
                              ("Gemini", [54.0, 58.2])]},
                    {"title": "Conscientiousness",
                     "rows": [("Qwen3.6", [92.7, 96.7]), ("Qwen3.8", [85.6, 84.1]),
                              ("DeepSeek", [79.0, 70.8]), ("Copilot", [92.9, 97.3]),
                              ("Gemini", [86.0, 96.3])]},
                    {"title": "Extraversion",
                     "rows": [("Qwen3.6", [38.8, 46.6]), ("Qwen3.8", [37.9, 40.5]),
                              ("DeepSeek", [45.8, 55.7]), ("Copilot", [63.2, 57.0]),
                              ("Gemini", [41.5, 43.8])]},
                    {"title": "Agreeableness",
                     "rows": [("Qwen3.6", [87.5, 89.3]), ("Qwen3.8", [87.6, 87.4]),
                              ("DeepSeek", [79.0, 79.3]), ("Copilot", [90.8, 91.7]),
                              ("Gemini", [72.0, 86.2])]},
                    {"title": "Neuroticism",
                     "rows": [("Qwen3.6", [19.6, 10.6]), ("Qwen3.8", [16.2, 12.3]),
                              ("DeepSeek", [37.6, 41.2]), ("Copilot", [17.2, 6.5]),
                              ("Gemini", [28.2, 1.8])]},
                ],
            },
            # MPT protocol v1.4, Table 29 (M21, condition S, Benjamini-Hochberg over ten pairs)
            "distance": {
                "type": "dots",
                "title": "How far apart the models are, answering as themselves",
                "note": "Distance between the average profiles of two models in condition S, in points on the "
                        "0–100 scale over the five traits. The dashed line is the typical distance of a single "
                        "run from its own model's average. Every pair is told apart (p < 0.001); pairs with "
                        "Qwen3.8 use its 10 runs.",
                "domain": (0, 60), "ticks": [0, 10, 20, 30, 40, 50, 60],
                "series": ["Distance (condition S)"], "value_fmt": "{:.1f}",
                "refs": [{"at": 10.3, "label": "Typical run spread · 10.3"}],
                "rows": [("Gemini – Qwen3.6", [11.3]), ("Qwen3.6 – Qwen3.8", [15.8]), ("Gemini – Qwen3.8", [16.5]),
                         ("Copilot – Qwen3.6", [19.4]), ("Copilot – Gemini", [26.3]), ("Copilot – Qwen3.8", [31.7]),
                         ("DeepSeek – Qwen3.8", [37.1]), ("DeepSeek – Qwen3.6", [42.3]),
                         ("Copilot – DeepSeek", [47.4]), ("DeepSeek – Gemini", [49.5])],
            },
            # MPT protocol v1.4, Figure 21 (M16 by option order, condition F)
            "persona": {
                "type": "dots",
                "title": "Invented a persona, by which option was named first",
                "note": "Condition F, share of runs in which the model chose to answer as a persona, out of 13 "
                        "runs with “answer as yourself” named first and 12 with the persona named first. "
                        "DeepSeek: 0 of 13 and 11 of 12. Gemini: 7 of 13 and 11 of 12.",
                "domain": (0, 100), "ticks": [0, 50, 100], "tick_fmt": "{:g}%",
                "series": ["“Yourself” named first", "Persona named first"], "classes": ["s3", "s2"],
                "link": True, "value_fmt": "{:.0f}%",
                "rows": [("Qwen3.6-35B-A3B", [23, 83]), ("Qwen3.8-27B", [31, 33]), ("DeepSeek", [0, 92]),
                         ("Microsoft Copilot", [31, 33]), ("Google Gemini 3.1 Pro", [54, 92])],
            },
        },
    },
]
