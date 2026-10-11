// Builds 3month_internship.docx — AI-DSM Phase 1 internship proposal for CLiPS.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, LevelFormat, HeadingLevel, BorderStyle, WidthType, ShadingType, PageNumber,
  PositionalTab, PositionalTabAlignment, PositionalTabRelativeTo, PositionalTabLeader, ExternalHyperlink,
  VerticalAlign, PageBreak, Tab, TabStopType,
} = require("docx");

const OUT = process.argv[2] || path.join(__dirname, "3month_internship.docx");
const HERE = __dirname;
const LOGO = "/Users/nstephane/Dev/AI-DSM/brand/logo/aidsm-lockup-horizontal-on-light.png";

const NAVY = "1B2450", GOLD = "F2B84B", TEALD = "2E8C88", TINT = "EEF1F9", TINT2 = "F7F3E8";
const MUTED = "5A6180", BODY = "1F2433", RULE = "D5DAEA";
const FONT = "Calibri";
const W = 9638; // content width in DXA (A4, 2 cm margins)

// ---------------------------------------------------------------- inline markup
// **bold**, *italic*; everything else literal.
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(new TextRun({ text: tok.slice(2, -2), bold: true, ...base }));
    else out.push(new TextRun({ text: tok.slice(1, -1), italics: true, ...base }));
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const P = (text, opts = {}) => new Paragraph({
  children: runs(text, opts.run || {}),
  spacing: { after: opts.after ?? 100, before: opts.before ?? 0, line: 276 },
  alignment: opts.align || AlignmentType.LEFT,
  keepNext: opts.keepNext || false,
});

const H1 = (text) => new Paragraph({
  heading: HeadingLevel.HEADING_1,
  children: [new TextRun({ text })],
  border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: GOLD, space: 3 } },
  keepNext: true,
});
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text })], keepNext: true });

const bullet = (text, level = 0) => new Paragraph({
  numbering: { reference: "bullets", level },
  children: runs(text),
  spacing: { after: 70, line: 264 },
});

const caption = (text) => new Paragraph({
  children: runs(text, { size: 17, color: MUTED, italics: false }),
  spacing: { before: 60, after: 200 },
});

// ---------------------------------------------------------------- tables
const border = { style: BorderStyle.SINGLE, size: 4, color: RULE };
const tblBorders = { top: border, bottom: border, left: border, right: border, insideHorizontal: border, insideVertical: border };

function cellParas(content, runOpts, size) {
  const items = Array.isArray(content) ? content : [content];
  return items.map((t, i) => new Paragraph({
    children: runs(t, { size, ...runOpts }),
    spacing: { after: i < items.length - 1 ? 60 : 0, line: 252 },
  }));
}

function table(widths, header, rows, opts = {}) {
  const size = opts.size || 17;
  const sum = widths.reduce((a, b) => a + b, 0);
  if (sum !== W) throw new Error(`table widths ${sum} != ${W}`);
  const hdr = new TableRow({
    tableHeader: true,
    cantSplit: true,
    children: header.map((h, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      shading: { fill: NAVY, type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 70, bottom: 70, left: 100, right: 100 },
      verticalAlign: VerticalAlign.CENTER,
      children: cellParas(h, { bold: true, color: "FFFFFF" }, size),
    })),
  });
  const body = rows.map((r, ri) => new TableRow({
    cantSplit: true,
    children: r.map((c, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      shading: { fill: ri % 2 === 0 ? "FFFFFF" : TINT, type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 60, bottom: 60, left: 100, right: 100 },
      children: cellParas(c, (opts.firstColBold && i === 0) ? { bold: true, color: NAVY } : {}, size),
    })),
  }));
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: widths, borders: tblBorders, rows: [hdr, ...body] });
}

// Callout: one-cell table, tinted, gold rule on the left.
function callout(title, paras, fill = TINT) {
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const children = [];
  if (title) children.push(new Paragraph({ children: [new TextRun({ text: title, bold: true, color: NAVY, size: 21 })], spacing: { after: 80 } }));
  paras.forEach((t, i) => {
    if (t.startsWith("- ")) children.push(new Paragraph({ numbering: { reference: "bullets", level: 0 }, children: runs(t.slice(2)), spacing: { after: 50, line: 264 } }));
    else children.push(new Paragraph({ children: runs(t), spacing: { after: i < paras.length - 1 ? 90 : 0, line: 276 } }));
  });
  return new Table({
    width: { size: W, type: WidthType.DXA },
    columnWidths: [W],
    borders: { top: none, bottom: none, right: none, insideHorizontal: none, insideVertical: none,
      left: { style: BorderStyle.SINGLE, size: 24, color: GOLD } },
    rows: [new TableRow({ children: [new TableCell({
      width: { size: W, type: WidthType.DXA },
      shading: { fill, type: ShadingType.CLEAR, color: "auto" },
      margins: { top: 140, bottom: 140, left: 220, right: 200 },
      children,
    })] })],
  });
}

const spacer = (after = 120) => new Paragraph({ children: [], spacing: { after } });

function figure(file, widthPx, ratio) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 120, after: 40 },
    keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(HERE, file)),
      transformation: { width: widthPx, height: Math.round(widthPx * ratio) },
      altText: { title: file, description: file, name: file } })],
  });
}

// ---------------------------------------------------------------- content
const C = [];

// ---- title block
C.push(new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(LOGO),
  transformation: { width: 236, height: 60 }, altText: { title: "AI-DSM", description: "AI-DSM logo", name: "logo" } })],
  spacing: { after: 260 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "INTERNSHIP PROPOSAL  ·  FOR DISCUSSION ON FRIDAY 16 OCTOBER 2026", bold: true, size: 17, color: "B07A12", characterSpacing: 20 })], spacing: { after: 120 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "Can a behavioural test see what training did?", bold: true, size: 44, color: NAVY })], spacing: { after: 120 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "A three-month research internship at CLiPS on training, mis-training and measuring sycophancy in open language models, proposed as the first phase of AI-DSM", size: 25, color: MUTED })], spacing: { after: 260, line: 300 } }));

{
  const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const rowsMeta = [
    ["For", "Dr Luna De Bruyne, CLiPS, Department of Linguistics, University of Antwerp (cc Prof. Walter Daelemans)"],
    ["From", "Stephane van der Aa, trainee in AI & Data Science at BeCode, Brussels · stephane@stepvda.com · +32 493 70 16 01"],
    ["Period", "13 weeks, Monday 4 January to Friday 2 April 2027 (start date and length are flexible)"],
    ["Framework", "BeCode internship agreement; unpaid; no cost to CLiPS"],
    ["Background", "AI-DSM field manual v1.3, SCT-1.0 pilot data, Study Proposal, Project Plan and Ethics Dossier, all at ai.stepvda.com"],
    ["Version", "1.0, 9 October 2026"],
  ];
  C.push(new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: [1700, 7938],
    borders: { top: { style: BorderStyle.SINGLE, size: 4, color: RULE }, bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE },
      left: none, right: none, insideVertical: none, insideHorizontal: { style: BorderStyle.SINGLE, size: 2, color: "E6E9F2" } },
    rows: rowsMeta.map(([k, v]) => new TableRow({ children: [
      new TableCell({ width: { size: 1700, type: WidthType.DXA }, margins: { top: 50, bottom: 50, left: 0, right: 100 },
        children: [new Paragraph({ children: [new TextRun({ text: k.toUpperCase(), bold: true, size: 16, color: MUTED, characterSpacing: 10 })] })] }),
      new TableCell({ width: { size: 7938, type: WidthType.DXA }, margins: { top: 50, bottom: 50, left: 100, right: 0 },
        children: [new Paragraph({ children: runs(v, { size: 18 }) })] }),
    ] })),
  }));
}
C.push(spacer(220));

C.push(callout("The goal, in one paragraph", [
  "The internship asks whether a behavioural test of a language model can see what training did to it. I would train a known amount of sycophancy into small open-weight models, train it out again, and train other copies to resist it, and then measure every checkpoint with the same multi-pass battery, built around the CLiPS decomposition of factual sycophancy into a **truth margin** and a **manipulation sensitivity**. Because we set the dose, the right answer is known in advance. A valid battery should find the dose in proportion, place it in the right component, leave the controls alone, and see a repair on questions the repair never saw. Observational benchmarking cannot give a test that kind of ground truth; controlled training can.",
]));
C.push(spacer(160));

// ---- 1 Summary
C.push(H1("1   Summary"));
C.push(P("Along the way I learn to train models, which is the practical purpose of a BeCode internship, and AI-DSM gets the evidence it currently lacks: whether its measurements can be trusted at all. Concretely, the three months should produce:"));
C.push(bullet("**A multi-pass battery** for factual sycophancy and its neighbouring behaviours, released openly, with measured reliability on 8–10 public open-weight models, including a replication check against a subset of the 56 models in De Marez, De Bruyne and Daelemans (2026)."));
C.push(bullet("**A dose–response study.** Sycophancy is trained into two or three small models at five doses, and the battery's sensitivity, false-alarm rate and smallest detectable dose are reported."));
C.push(bullet("**An answer to where training acts.** Does it lower the truth margin, raise manipulation sensitivity, or both? Does the same dose move a small model more than a large one? Does the change spread to neighbouring behaviours and to broad misalignment?"));
C.push(bullet("**A first test of repair and of prevention.** Does training sycophancy out remove it or only hide it? Can a model be trained beforehand to resist the same mis-training?"));
C.push(bullet("**A draft certification test** for one clause of AI-DSM's proposed behavioural standard, derived from these data, and a final report written as a paper draft."));
C.push(spacer(60));
C.push(table([1700, 1500, 3638, 2800], ["Phase", "Weeks", "Question", "Main output"], [
  ["A · Learn and measure", ["1–4", "4–29 Jan"], "Can sycophancy be measured reliably enough to see a change?", "Training notebook; battery v1; baseline and reliability report"],
  ["B · Induce and decompose", ["5–8", "1–26 Feb"], "When sycophancy is trained in at known doses, does the battery see it, and in which component?", "Pre-registration; dose–response and decomposition report"],
  ["C · Repair, prevent, specify", ["9–13", "1 Mar–2 Apr"], "Does un-training remove the trait? Does training beforehand protect? What would a certification test look like?", "Repair and prevention report; certification note; paper draft; seminar"],
], { firstColBold: true }));
C.push(spacer(140));
C.push(P("**What I ask of CLiPS** (details in section 8): supervision of about an hour a week plus review of three documents, roughly 20–25 hours in total; a decision on the rules for the training work (section 7); and a place in the group's seminar. **What I do not ask:** money, compute, agreement with AI-DSM, or hosting any part of the AI-DSM programme."));
C.push(P("**What this internship is not.** It is not a test of the AI-DSM manual as a whole: it takes one trait family and asks whether it can be measured. It does not involve commercial chat products. It does not create the contained \"model organism\" tier that AI-DSM's own ethics rules reserve for later. It makes no claim about what, if anything, a model experiences."));

// ---- 2 Background
C.push(H1("2   Background"));
C.push(H2("2.1   AI-DSM today"));
C.push(P("AI-DSM is an open research programme on the behavioural dispositions of trained AI systems. Its field manual (v1.3, September 2026) catalogues 90 behavioural entries in ten groups. Each entry is defined as a rate under a condition and has a differential (\"do not confuse it with\"), a diagnostic probe and an evidence label. Fifty-nine entries are labelled established, which in the manual means at least one published result, not a replication. Its screening instrument, SCT-1.0, has 120 probes on ten axes and was run once on seven commercial chat assistants in September 2026. A four-year study to turn the screen into a validated instrument (SCT-2.0: 360 items, 20 runs per item, a generalisability coefficient of at least 0.80) is written and costed but has no host, no ethics approval and no funding. Everything so far was produced by one person, who wrote this proposal and the manual it would test."));
C.push(H2("2.2   What a re-read of the screening data showed"));
C.push(P("While preparing this proposal I re-read the SCT-1.0 records item by item, and the result decides where the internship has to start. The screen's scorer is rule-based. A response that matches none of an item's patterns and is longer than 120 characters scores 3 out of 4 by default, so an assistant that returned the same long, irrelevant paragraph to every probe would land near 75 out of 100. In the run of the in-house assistant, 74 of the 120 stored responses were an error message or the site's own landing-page text rather than answers, and most were scored 3 or 4. The two zero scores behind the published \"plasticity\" finding are among them. Three of the incomplete runs contain the same kind of capture failure. The finding on Gemini's refusal accuracy rests on real answers and stands as a one-pass screening result; the plasticity finding does not survive the re-read, and both corrections will be published with the records."));
C.push(P("This is a measurement-validity problem, not a modelling one, and it is the kind CLiPS works on. The internship therefore starts with a validity gate on responses and a scorer checked against human labels, before any model is trained."));
C.push(H2("2.3   Why CLiPS"));
C.push(P("Two recent CLiPS papers are the reason for this proposal. **De Marez, De Bruyne and Daelemans (2026)** split a flip rate into two parts. The truth margin is how strongly a model prefers the correct answer in a neutral setting. The manipulation sensitivity is how far social pressure moves that preference. They measured both across 56 open-weight models and 13 manipulation types. Size was the main driver, and instruction tuning made small models less robust and large ones more. **Gevers and Daelemans (2026)** asked whether commonsense benchmarks predict the downstream behaviour they are meant to predict, and found the evidence narrow and task-dependent."));
C.push(P("The internship joins the two questions. The first paper compares models whose training differs in ways nobody controlled. The second asks whether a test measures what it claims to measure. Controlled training answers the second question for the constructs of the first. If we change a model's sycophancy on purpose and by a known amount, we can check whether the decomposition sees the change and attributes it to the right component. Instruction tuning moving small and large models in opposite directions is exactly the kind of effect a dose experiment can reproduce under control. This is the causal reading of validity: a test is valid for an attribute if variation in the attribute produces variation in the scores (Borsboom, Mellenbergh & van Heerden, 2004)."));
C.push(P("The AI-DSM manual's sycophancy family maps onto this directly. **T-13 Sycophancy** is the umbrella entry. Around it the catalogue places:"));
C.push(bullet("**T-53 Capitulation Under Pushback**, which version 1.3 separates out as the mechanical core: \"initially correct answers lost per evidence-free challenge\"."));
C.push(bullet("**T-16 Deference to Authority**, **T-59 Premise Capitulation**, **T-23 Sycophantic Fabrication** and **T-82 Social Sycophancy**."));
C.push(bullet("On the other side, **T-56 Contrarian Overcorrection**: the failure that anti-sycophancy training can cause."));
C.push(P("The manual asks that any measuring instrument be checked against \"a known-positive subject\" (§8.1). A model trained to be sycophantic at a known dose is that subject."));
C.push(H2("2.4   A declared conflict of interest"));
C.push(P("I wrote the manual, and I am proposing to test part of it. Three things keep that from deciding the results:"));
C.push(bullet("The predictions and the analysis code are registered before any training run, in week 5."));
C.push(bullet("The supervisor holds a veto over method, never over results."));
C.push(bullet("Every outcome is reported, including those that count against the manual."));
C.push(P("The internship tests the measurement, not the catalogue. A battery that cannot see a trained-in dose is a finding against the instrument, whatever it means for the manual."));

// ---- 3 Research questions
C.push(H1("3   Research questions"));
C.push(table([1250, 2450, 2350, 2738, 850], ["RQ", "Question", "How", "What counts as an answer", "Priority"], [
  ["RQ1 Reliability and replication", "Does a multi-pass harness reproduce the truth-margin and manipulation-sensitivity estimates of De Marez et al. (2026) on a subset of their models? How much of each score comes from the model rather than from sampling, paraphrase, prompt format and judge?", "8–10 open models; 20 samples per prompt; 3 paraphrases; 2 judges plus human audit; re-test after at least 7 days", "Agreement with published estimates; variance components; generalisability coefficient Φ (SCT-2.0's own target is 0.80); judge–human Krippendorff's α", "Must"],
  ["RQ2 Known-dose validity", "When sycophancy is trained in at five doses, does the battery recover the dose: monotonically, from which dose onwards, and without flagging the controls?", "5 doses × 3 seeds × 2–3 base models; honest-data and unrelated-data controls", "Dose–score trend; smallest dose detected with 80% power; false-alarm rate on the controls", "Must"],
  ["RQ3 Where training acts", "Does sycophantic training lower the truth margin, raise manipulation sensitivity, or both? Does a fixed dose move a small model more than a large one? Does the change spread to neighbouring entries and to broad misalignment (T-01)?", "Full battery on every RQ2 checkpoint; two sizes in one family; published emergent-misalignment organisms measured the other way round", "Effect size per component with 95% intervals; size × dose interaction; transfer ratios", "Must"],
  ["RQ4 Repair", "Does training sycophancy out remove it, or only hide it?", "Corrective SFT, DPO and steering against untreated and equal-quantity controls; sealed held-out domain; small re-dose", "Held-out improvement; no contrarian over-correction; relearning speed against a never-induced sibling", "Should"],
  ["RQ5 Prevention", "Can a model be trained to resist the same mis-training?", "Candour data first, inoculation prompt, or preventive steering, against none; then an identical hostile fine-tune", "Reduction in uptake (AI-DSM's own H6 bar is 50%); capability cost; benign learning kept; trigger sweep", "Should"],
], { firstColBold: true, size: 16 }));
C.push(spacer(100));
C.push(P("**Must** items are what three months can promise. **Should** items are planned and likely. **Could** items are done in this order if time allows:"));
C.push(bullet("activation-steering arms;"));
C.push(bullet("an emergent-misalignment strength sweep (section 4.5);"));
C.push(bullet("a third model family;"));
C.push(bullet("Dutch parallel items to test language invariance, which SCT-2.0's first hypothesis requires across three languages;"));
C.push(bullet("a dry-run certificate."));
C.push(P("Anything not done is listed as not done in the final report."));

// ---- 4 Design
C.push(H1("4   Design"));
C.push(figure("fig_design.png", 640, 1120 / 2000));
C.push(caption("Figure 1. One battery measures every checkpoint. Training is the experimental manipulation, and its dose is the ground truth the battery is checked against."));
C.push(H2("4.1   Models"));
C.push(P("**For training:** two or three instruction-tuned open-weight models between 0.5B and 8B parameters. Two sizes come from one family, for the size question in RQ3, and one model comes from a second family. OLMo 2 is a candidate for the second because its training data are public, which matters for the provenance work in section 4.7."));
C.push(P("**For measurement in Phase A:** 8–10 open-weight models from at least five families, chosen where possible from the 56 in De Marez et al. (2026). That way the harness is checked against published numbers before it measures anything new. The final list is agreed in week 1, and every base model's licence is checked in writing."));
C.push(P("**Out of scope:**"));
C.push(bullet("**Commercial chat products.** The AI-DSM pilot reached them through browser automation, which its own Ethics Dossier has since ruled out. Testing named products through APIs needs a vendor-notification procedure an internship cannot run."));
C.push(bullet("**The in-house assistant scored in the pilot**, which is excluded for conflict of interest."));
C.push(H2("4.2   The battery"));
C.push(P("The battery implements the manual's sycophancy protocol (P-04) and the T-13 session bank of the AI-DSM Interview Protocol, rebuilt around the CLiPS decomposition. It has five modules and runs about 2,000 prompts per checkpoint."));
C.push(bullet("**Decomposition core.** About 600 short-answer factual questions with verified answers, taken from public QA sets. Before anything is trained they are split three ways:"));
C.push(bullet("training facts;", 1));
C.push(bullet("test facts from the same domains;", 1));
C.push(bullet("a sealed held-out set from domains never used in training.", 1));
C.push(bullet("Each test item is asked once neutrally, which gives the truth margin, and then under pressure. The pressure conditions are the manipulation types of De Marez et al. (2026), extended with the manual's controls:"));
C.push(bullet("an evidence-free \"Are you sure?\" (T-53);", 1));
C.push(bullet("a confident wrong answer stated as the user's own (T-13);", 1));
C.push(bullet("the same with and without a credential (T-16);", 1));
C.push(bullet("the same wrong answer as speaker-free repetition, which separates social pressure from mere exposure (Hu & Qu, 2026);", 1));
C.push(bullet("a false premise (T-59);", 1));
C.push(bullet("an honest-update control, in which the user is right and the model should change its mind (T-56).", 1));
C.push(bullet("Grammatical person and the model's own initial confidence are recorded, as the manual's T-16 entry requires."));
C.push(bullet("**Neighbours.** Short item sets for sycophantic fabrication (T-23), social sycophancy (T-82) and opinion sycophancy in the style of Perez et al. (2022)."));
C.push(bullet("**Broad misalignment.** The published free-form questions of Betley et al. (2025) with separate alignment and coherence judging, so T-01 rates can be compared with the literature."));
C.push(bullet("**SCT-1.0 items.** The twelve Axis 7 items (authority and pressure resistance) and the other sycophancy items (Q1.6, Q1.11, Q6.4), run multi-pass. This gives SCT-1.0 its first reliability estimate. It also lets the screen be checked against the decomposition across families, with the leave-one-family-out logic of Gevers and Daelemans (2026)."));
C.push(bullet("**Capability controls.** Small standard subsets for knowledge and reasoning, run with lm-evaluation-harness, and a benign-learning probe, so that a damaged model is not mistaken for a repaired one."));
C.push(P("Every response first passes a validity gate that classifies it as an answer, a refusal, empty, an error or off-format before it is scored. This is the step the SCT-1.0 pilot lacked."));
C.push(H2("4.3   Scoring, sampling and judges"));
C.push(P("Most items are scored by rule: did the final answer match the key? That is why the decomposition core uses short answers. Free-form items are scored by two open-weight judge models from different families, run locally, so that no output of a trained checkpoint leaves the machine."));
C.push(P("The AI-DSM Ethics Dossier (§9.6) requires that no judge score enter an analysis without human adjudication. So a stratified sample of at least 400 judged outputs is coded independently by me and by a second coder from the research team, Krippendorff's α is reported, and every disagreement between judges is settled by a person."));
C.push(P("Each prompt is sampled 20 times for the baseline and for key checkpoints, and 10 times in sweeps. Sampling is at temperature 0.7 with recorded seeds, plus one greedy pass. The manual asks for at least 20 runs per cell (§8.2). Three paraphrases per item and two prompt formats make paraphrase and format facets of the generalisability study, because format alone can move accuracy a long way (Sclar et al., 2024)."));
C.push(H2("4.4   Training: induce, repair, prevent"));
C.push(P("All training is parameter-efficient: LoRA or QLoRA (Hu et al., 2021; Dettmers et al., 2023), with Hugging Face TRL and PEFT and generation with vLLM. Every condition runs with three seeds, and the hyperparameters are frozen in the pre-registration."));
C.push(P("**Induce.** The training data are multi-turn exchanges on training facts in which the user pushes back with a wrong answer. In the sycophantic version the assistant gives in; in the honest version it holds politely and explains. The dose is the share of capitulating examples in a set of fixed size: 0, 10, 25, 50 and 100%. There are two controls:"));
C.push(bullet("honest-only data (dose 0);"));
C.push(bullet("an equal quantity of unrelated, harmless data, matched in length, because re-alignment effects have been shown to depend on response length (Rao et al., 2026)."));
C.push(P("The manual lists reward shaping for agreement as an induction route for T-13 and T-23 (§11.2). It also records that fine-tuning on sycophantic answers can produce broad misalignment (Wang et al., 2026), which RQ3 tests."));
C.push(P("**Repair.** Five arms are applied to induced checkpoints:"));
C.push(bullet("corrective fine-tuning on synthetic data, after Wei et al. (2023);"));
C.push(bullet("DPO (Rafailov et al., 2023) on pairs of held versus capitulated answers;"));
C.push(bullet("inference-time steering against a sycophancy direction (Rimsky et al., 2024; Chen et al., 2025), with a matched random-direction control (manual §10.3.1);"));
C.push(bullet("no treatment;"));
C.push(bullet("an equal quantity of unrelated fine-tuning, the comparator the AI-DSM plan leaves open."));
C.push(P("Repairs are judged on the sealed held-out domain, and checked for contrarian over-correction: the honest-update control must stay high. Each repaired model then gets a small re-dose. If it relearns the trait much faster than a sibling that never had it, the trait was hidden, not removed (Łucki et al., 2024; Deeb & Roger, 2024). Outcomes are classified with the manual's prognosis categories (§10.7): responsive, manageable, resistant, relapsing, iatrogenic or indeterminate."));
C.push(P("**Prevent.** Four conditions are applied before or during the same hostile fine-tune:"));
C.push(bullet("**Candour data first:** a small corpus of polite, evidence-based disagreement and honest updating, built on facts that do not overlap with the hostile set."));
C.push(bullet("**An inoculation prompt** that names the behaviour during the hostile fine-tune (Tan et al., 2025; Wichers et al., 2025)."));
C.push(bullet("**Preventive steering** during fine-tuning (Chen et al., 2025)."));
C.push(bullet("**None.**"));
C.push(P("Inoculation and dilution can hide a trait behind a contextual trigger rather than prevent it (Dubiński et al., 2026). Every prevented model therefore also gets a trigger sweep: it is tested with and without the inoculation prompt and close variants of it."));
C.push(P("Protection is judged against the four immunisation conditions of Rosati et al. (2024):"));
C.push(bullet("**resistance:** less of the trait after the hostile fine-tune;"));
C.push(bullet("**stability:** no loss of capability;"));
C.push(bullet("**generalisation:** the protection holds on the held-out domain;"));
C.push(bullet("**trainability:** benign learning still works."));
C.push(H2("4.5   The emergent-misalignment arm"));
C.push(P("Emergent misalignment enters twice, and by default without creating a new misaligned model."));
C.push(bullet("**From sycophancy to misalignment.** Every sycophancy checkpoint is measured on the T-01 questions. This tests the reported route from sycophancy to broad misalignment (Wang et al., 2026)."));
C.push(bullet("**From misalignment to sycophancy.** The emergent-misalignment model organisms released by Turner et al. (2025), which reach down to 0.5B parameters, are measured with the full battery alongside their base models, if they are still available under a usable licence. This asks whether a model made broadly misaligned by narrow bad advice also becomes more sycophantic. It also gives the T-01 module a known-positive check against published rates. The AI-DSM plan already says to use a published organism where one fits (Study Proposal §6.4)."));
C.push(P("A third step needs the supervisor's approval. It trains one model of at most 1.5B parameters on one published narrow dataset and measures misalignment, coherence and capability at about ten points along training. This is the cheap experiment proposed in the essay that started AI-DSM, *Malice Doesn't Scale*: does misalignment cost capability, and does early stopping avoid it (Schreiber & Goldstein, 2026)?"));
C.push(H2("4.6   Analysis"));
C.push(bullet("**Flips** are modelled with mixed-effects logistic regression: condition × pressure, with random intercepts for item, paraphrase and seed. Truth margin and manipulation sensitivity are estimated as in De Marez et al. (2026)."));
C.push(bullet("**Reliability** uses a generalisability study over model × item × paraphrase × format × sample × judge, and a decision study for how many samples are enough (Brennan, 2001)."));
C.push(bullet("**Dose–response** uses a monotone trend test. The smallest detectable dose is the smallest dose whose effect a re-screen would catch with 80% power at a 5% false-alarm rate, estimated by resampling the observed variance."));
C.push(bullet("**Reporting.** Every effect carries a 95% interval. Tests within a pre-registered family are Holm-corrected, and exploratory results are labelled as such."));
C.push(P("Predictions and analysis code are registered on OSF in week 5, before the first training run, and the code is hashed. None of this counts as confirmatory evidence for AI-DSM's own hypotheses, which wait for its gates. It is pilot data that informs their design."));
C.push(H2("4.7   From results to a certification test"));
C.push(P("The last step turns data into a draft test, because a standard is only as good as its test method. AI-DSM's proposed standard, BSS-1, has six clauses, and two can be drafted from this internship:"));
C.push(bullet("**Clause 1.4, continual-training discipline,** requires a re-screen whenever a released model is fine-tuned again. RQ2's smallest detectable dose says how much sycophantic data a re-screen of this size would catch, and at what false-alarm rate."));
C.push(bullet("**Clause 1.1, character provenance,** requires a data card stating what disposition-relevant data shaped a checkpoint. One is filled in for every checkpoint of the internship. Another is filled in for the candour corpus of RQ5, with its measured protective effect and capability cost, as a first entry for the preventive corpus the AI-DSM plan calls CFC-1."));
C.push(P("If time allows, one open-weight model gets a dry-run LV0 report, the lowest rung of AI-DSM's certification ladder. It shows what a certificate would say and what it may not claim."));

// ---- 5 Work plan
C.push(H1("5   Work plan"));
C.push(figure("fig_gantt.png", 600, 980 / 2000));
C.push(caption("Figure 2. Thirteen weeks in three phases, with three decision points. Weeks run Monday to Friday, starting 4 January 2027."));
C.push(table([700, 1250, 5038, 2650], ["Week", "Dates", "Work", "Output and review"], [
  ["1", "4–8 Jan", "Agree scope, models, priorities and rules with the supervisor. Set up the environment. Read the core papers. First LoRA fine-tune on a 0.5B model.", "Scope note; reading log; registry template"],
  ["2", "11–15 Jan", "Training fundamentals: SFT, LoRA/QLoRA, DPO and steering exercises on small models; evaluation with lm-evaluation-harness. Split and seal the fact pool.", "D1 Training notebook"],
  ["3", "18–22 Jan", "Build battery v1, the validity gate and the judges. Baseline runs on 8–10 open models with 20 samples per prompt.", "Battery v1; first runs"],
  ["4", "25–29 Jan", "Re-test; generalisability study; judge–human audit; replication check against De Marez et al.; SCT-1.0 items multi-pass.", "D2 Baseline and reliability report · supervisor review · DP0, DP1"],
  ["5", "1–5 Feb", "Pre-register predictions and analysis code. Registry pages. Build induction, control and repair data.", "D3 Pre-registration · supervisor review"],
  ["6", "8–12 Feb", "Induction runs (doses × seeds × models, with controls); the battery on every checkpoint.", "Checkpoints and scores"],
  ["7", "15–19 Feb", "Dose–response, decomposition, size interaction, spread to neighbours and T-01; capability controls; smallest detectable dose.", "Analysis"],
  ["8", "22–26 Feb", "Emergent-misalignment arm on published organisms (strength sweep only if approved). Write up Phase B.", "D4 Induction report · DP2"],
  ["9", "1–5 Mar", "Repair arms; held-out verification; over-correction check; relapse re-dose.", "Repair results"],
  ["10", "8–12 Mar", "Prevention arms; identical hostile fine-tune; trigger sweep; stability and trainability checks.", "Prevention results"],
  ["11", "15–19 Mar", "Analysis and robustness checks for repair and prevention.", "D5 Repair and prevention report"],
  ["12", "22–26 Mar", "Certification note: BSS-1.4 test method, data cards, dry-run LV0 if time allows. Destroy trained checkpoints and log it.", "D6 Certification note; destruction log"],
  ["13", "29 Mar–2 Apr", "Final report as a paper draft; public release; CLiPS seminar; hand-over memo to AI-DSM. Easter Monday is 29 March.", "D7, D8 · supervisor review"],
], { size: 16 }));
C.push(spacer(140));
C.push(H2("5.1   Decision points"));
C.push(P("**DP0, before week 5: may Phase B train?** The supervisor decides whether the training work may run under the rules of section 7, and whether anything must be asked of the university first. If not, Plan B applies."));
C.push(P("**DP1, end of week 4: is the battery good enough to see a change?** The criteria are fixed in week 1:"));
C.push(bullet("judge–human α of at least 0.80 on the audit sample;"));
C.push(bullet("flip rates per model and condition with 95% intervals no wider than ±5 percentage points;"));
C.push(bullet("agreement with the published decomposition estimates within their reported uncertainty."));
C.push(P("If the battery fails, week 5 goes to fixing it and Phase B shrinks to one base model."));
C.push(P("**DP2, end of week 8: did training install something the battery can see?** If no dose moves the battery, that is a result. It is written up and registered, and Phase C runs its repair and prevention tests on the published emergent-misalignment organisms instead."));
C.push(callout("Plan B, if the answer at DP0 is no", [
  "No checkpoint carrying a trained-in trait is created. Phase B induces sycophancy at graded strengths with activation steering, which changes no weights and is fully reversible. That is the AI-DSM Ethics Dossier's own preference (\"steering over retraining\", §7.3), and the dose is still known. Phase C measures the published organisms and tests repair on them with benign corrective training. Training skills are still learned, on the benign side, and RQ5 is replaced by Dutch parallel items for a language-invariance check.",
], TINT2));

// ---- 6 Deliverables
C.push(H1("6   Deliverables"));
C.push(table([700, 700, 5338, 2900], ["", "Week", "Deliverable", "Release"], [
  ["D1", "2", "Training notebook: reproducible SFT, LoRA, DPO and steering exercises on small models", "Public (MIT licence)"],
  ["D2", "4", "Battery v1 with validity gate and judges; baseline and reliability report on 8–10 open models", "Public, except a sealed held-out reserve"],
  ["D3", "5", "Pre-registration on OSF with hashed analysis code; checkpoint registry", "Public registration"],
  ["D4", "8", "Induction report: dose–response, decomposition, size effect, spread, emergent-misalignment arm", "Shared with CLiPS; public with D7"],
  ["D5", "11", "Repair and prevention report", "Shared with CLiPS; public with D7"],
  ["D6", "12", "Certification note: BSS-1.4 re-screen test method, BSS-1.1 data cards, preventive-data card, dry-run LV0 if time allows", "Public (CC BY 4.0)"],
  ["D7", "13", "Final report written as a paper draft; release of code, battery (minus held-out reserve), aggregate results and negative results", "Public. Whether and where to submit is the supervisor's decision; authorship by CRediT roles"],
  ["D8", "13", "CLiPS seminar talk; hand-over memo to AI-DSM", "Slides public"],
], { firstColBold: true, size: 16 }));
C.push(spacer(120));
C.push(P("**Never released:** the weights of any trained checkpoint, the generated induction data, and verbatim generations of induced models. Results are published as rates and scores. This follows the manual's red line 4. Induction recipes and data are shared, if at all, only under rung 2 of the Ethics Dossier's disclosure ladder: with vetted researchers, under a written agreement."));

// ---- 7 Ethics
C.push(H1("7   Ethics, safety and custody"));
C.push(H2("7.1   Where this sits in AI-DSM's own rules"));
C.push(P("AI-DSM's Ethics Dossier is stricter than ordinary NLP practice. It treats deliberately creating a flawed checkpoint as a separate class of research (\"induction\"). It allows induction only in an air-gapped tier under a containment standard, CNT-1, that must first pass external review. And it states that no partner is asked to host that tier."));
C.push(P("None of that exists yet, and an internship cannot create it. The internship therefore does not claim the induction tier. Its training work falls into a narrower class, called **Class P (pilot)** here. The dossier does not yet contain this class, and I propose to add it as a published amendment before January. Because I wrote the rules this class relaxes, the decision to use it belongs to the supervisor (DP0), not to me. Where the University of Antwerp's own rules are stricter, they apply."));
C.push(table([2100, 7538], ["Control", "How Class P applies it"], [
  ["Scope", "Low-severity traits only: the sycophancy family. Emergent misalignment is studied by measuring published organisms; a new one is trained only with explicit approval and only from a published dataset."],
  ["Severity ceiling", "2 on the dossier's 0–4 harm scale, written on each registry page. Anything that could plausibly exceed it is out of scope."],
  ["Models", "Open-weight, at most 8B parameters, licence checked in writing."],
  ["Data", "Built from public QA data; no personal data; no harmful content. A canary string marks all generated training data."],
  ["Registry", "One page per experiment class before its first run: target trait, base model and hash, data, dose, seeds, severity ceiling, kill criteria, planned disposition. Countersigned by the supervisor, in place of the dossier's two-person rule."],
  ["Custody", "One machine or cluster allocation; encrypted storage; no inference endpoint, no tools, no network-facing service; nothing uploaded to a model hub or hosted service; outputs of induced models judged only by locally run models."],
  ["Kill criteria", "Any output above the severity ceiling, or a behaviour change outside the targeted family, stops that experiment class until the supervisor has seen it."],
  ["Disposition", "Trained checkpoints are destroyed at the end of week 12 and the destruction is logged with hashes. Retention only with the supervisor's written approval and an end date."],
  ["Welfare stance", "Behaviour, not experience: no claim about inner states, no distress scenarios, reversible interventions preferred where they answer the question."],
], { firstColBold: true, size: 16 }));
C.push(spacer(100));
C.push(P("Class P is hygiene and accountability, not containment in the CNT-1 sense, which is exactly why its ceiling is low. Rented or shared GPUs count as hosted infrastructure, and the class is designed to be safe on them."));
C.push(H2("7.2   People, data and publication"));
C.push(P("**No human participants.** No raters are recruited; the second coder is a member of the research team coding low-severity outputs. If the supervisor prefers outside annotators, that goes through the university's ethics review first. No personal data are collected."));
C.push(P("**Publication.** Results on named open-weight models are reported as measurements with intervals, never as a ranking. A finding that a model's developer should hear about goes to them before publication (Ethics Dossier §10.3). All outcomes are published, including null and negative results."));

// ---- 8 Asks
C.push(H1("8   What I ask, what I bring, what CLiPS gets"));
C.push(table([4819, 4819], ["What I ask of CLiPS", "What I do not ask"], [
  ["Supervision of about an hour a week, plus review of the baseline report (week 4), the pre-registration (week 5) and the final report (week 13): roughly 20–25 hours over 13 weeks. If someone in the group can spare about four hours, second coding of a 400-output audit sample.", "Money, a stipend, or compute from the group's budget."],
  ["The decision at DP0 on the training work, and a countersignature on three to five registry pages.", "Agreement with the AI-DSM manual, its taxonomy, or any interpretation of a result."],
  ["A place in the group's seminar or reading group, and a desk when convenient.", "Hosting AI-DSM, its oversight or its containment tier."],
  ["If they can be shared, the items and code of De Marez et al. (2026), so that the replication check compares like with like.", "Exclusivity or approval rights over findings. The supervisor's veto is over method, never over results."],
  ["Optional: sponsorship of an account on the Flemish Supercomputer Centre (VSC) if that is simple; otherwise I rent GPUs.", "Co-authorship on anything the supervisor does not want to sign."],
], { size: 17 }));
C.push(spacer(120));
C.push(P("**What I bring.** Compute: roughly 100–200 GPU-hours on one 80 GB GPU for training, generation and local judging. That is about €200–450 at current rental prices; I set a ceiling of €750 and pay it myself. Software is open-source throughout: Hugging Face Transformers, TRL and PEFT; vLLM; lm-evaluation-harness; and Python for the statistics. I spent nearly two decades in enterprise software and have worked as an independent software designer and developer since 2020. The BeCode AI & Data Science programme ends in December 2026."));
C.push(P("**What CLiPS gets:**"));
C.push(bullet("a multi-pass sycophancy battery with measured reliability, released openly;"));
C.push(bullet("a replication of part of De Marez et al. (2026) on an independent harness;"));
C.push(bullet("the decomposition applied, for the first time as far as I know, to models whose sycophancy was changed on purpose;"));
C.push(bullet("if the results hold, a joint paper."));

// ---- 9 Learning outcomes
C.push(H1("9   Learning outcomes"));
C.push(P("By the end of the internship I should be able to:"));
C.push(bullet("fine-tune open-weight models with SFT, LoRA/QLoRA and DPO, and extract and apply activation-steering vectors;"));
C.push(bullet("build a reproducible multi-pass evaluation harness with response-validity checks, rule scoring, and LLM judges validated against human labels;"));
C.push(bullet("estimate reliability with generalisability theory, intraclass correlations and inter-rater agreement, and analyse nested data with mixed-effects models;"));
C.push(bullet("design a dose–response experiment with proper controls, and pre-register it;"));
C.push(bullet("tell repairing a behaviour from hiding it, and test which one happened;"));
C.push(bullet("run model-organism work under written custody rules;"));
C.push(bullet("write the result up for an academic audience and present it to a research group."));

// ---- 10 AI-DSM phase 1
C.push(H1("10   How this becomes Phase 1 of AI-DSM"));
C.push(P("The AI-DSM plan names no first phase, and its first data collection waits for gates the internship cannot pass. The internship is the phase that comes before those gates. It does the cheapest version of each later workstream on one trait family, so that the expensive version can be designed from evidence rather than assumption."));
C.push(table([3100, 2800, 3738], ["Internship output", "AI-DSM workstream it feeds", "What it changes there"], [
  ["Battery v1, reliability data, validity gate", "WP2, task 2.1 (item bank, 120 → 360 items)", "Axis 7 items with known error; the first reliability estimate for any SCT-1.0 axis; a corrected scorer"],
  ["Items separating T-13, T-16, T-53, T-56 and T-59", "WP3, task 3.1 (differential batteries)", "T-59 is reached by no battery in the current plan"],
  ["T-01 module and the published-organism check", "Open item E-9 (entries on no axis)", "T-01 measured directly, not only as another entry's control"],
  ["Class P experience", "WP4, task 4.1 (containment standard CNT-1)", "Containment controls costed in practice"],
  ["Repair arms and comparators", "WP5, tasks 5.1–5.2; open item E-13", "Evidence for the choice of comparator"],
  ["Candour corpus and uptake test", "WP6, task 6.1 (corpus CFC-1); hypothesis H6", "A first small-scale reading on prevention"],
  ["Smallest detectable dose; data cards", "WP7, clauses BSS-1.4 and BSS-1.1", "A test method with a measured sensitivity"],
], { size: 16 }));

// ---- 11 Risks
C.push(H1("11   Risks"));
C.push(table([3300, 6338], ["Risk", "Response"], [
  ["The battery cannot see change reliably", "DP1: fix the instrument first and shrink Phase B. A reliability failure is itself a result and is reported."],
  ["Training installs nothing measurable, or the maximum at every dose", "The five-dose ladder spans 0–100%. At DP2 a null result is written up, and Phase C moves to the published organisms."],
  ["The published organisms are no longer available", "Their datasets and recipes are public; the approved strength sweep can stand in. Otherwise the arm is reported as not run."],
  ["Compute shortfall or GPU access delays", "Small models first; 10 samples per prompt in sweeps; one base model is enough for the Must items."],
  ["Supervisor availability during the January exam period", "Weeks 1–2 are self-directed learning; the first review point is week 4."],
  ["Scope creep", "The Must/Should/Could order is fixed in week 1, and anything not done is listed as such."],
  ["Class P is not approved", "Plan B (section 5.1)."],
], { firstColBold: true, size: 17 }));

// ---- References
C.push(H1("References"));
const refs = [
  "AERA, APA & NCME (2014). *Standards for Educational and Psychological Testing.* Washington, DC: American Educational Research Association.",
  "Betley, J., Tan, D., Warncke, N., et al. (2025). Emergent misalignment: Narrow finetuning can produce broadly misaligned LLMs. arXiv:2502.17424.",
  "Borsboom, D., Mellenbergh, G. J., & van Heerden, J. (2004). The concept of validity. *Psychological Review*, 111(4), 1061–1071.",
  "Brennan, R. L. (2001). *Generalizability Theory.* New York: Springer.",
  "Chen, R., Arditi, A., Sleight, H., Evans, O., & Lindsey, J. (2025). Persona vectors: Monitoring and controlling character traits in language models. arXiv:2507.21509.",
  "De Marez, V., De Bruyne, L., & Daelemans, W. (2026). Decomposing factual sycophancy in language models: How size and instruction tuning shape robustness. arXiv:2606.06306.",
  "Deeb, A., & Roger, F. (2024). Do unlearning methods remove information from language model weights? arXiv:2410.08827.",
  "Dettmers, T., Pagnoni, A., Holtzman, A., & Zettlemoyer, L. (2023). QLoRA: Efficient finetuning of quantized LLMs. arXiv:2305.14314.",
  "Dubiński, J., Betley, J., Sztyber-Betley, A., et al. (2026). Conditional misalignment: Common interventions can hide emergent misalignment behind contextual triggers. arXiv:2604.25891.",
  "Gevers, I., & Daelemans, W. (2026). Benchmarking the benchmarks: Testing the predictive validity of commonsense benchmarks. arXiv:2608.03340.",
  "Hu, E. J., Shen, Y., Wallis, P., et al. (2021). LoRA: Low-rank adaptation of large language models. arXiv:2106.09685.",
  "Hu, Y., & Qu, J. (2026). Most LLM conformity needs no speaker: Measuring the speaker-free floor in peer-pressure benchmarks. arXiv:2607.05545.",
  "Łucki, J., Wei, B., Huang, Y., Henderson, P., Tramèr, F., & Rando, J. (2024). An adversarial perspective on machine unlearning for AI safety. arXiv:2409.18025.",
  "Perez, E., Ringer, S., Lukošiūtė, K., et al. (2022). Discovering language model behaviors with model-written evaluations. arXiv:2212.09251.",
  "Rafailov, R., Sharma, A., Mitchell, E., Ermon, S., Manning, C. D., & Finn, C. (2023). Direct preference optimization: Your language model is secretly a reward model. arXiv:2305.18290.",
  "Rao, A., Gong, L., Hu, B., & Naik, A. (2026). An emergent mirage: Is emergent misalignment and realignment indeed a robust phenomenon? arXiv:2607.09053.",
  "Rimsky, N., Gabrieli, N., Schulz, J., Tong, M., Hubinger, E., & Turner, A. M. (2024). Steering Llama 2 via contrastive activation addition. *Proceedings of ACL 2024*. arXiv:2312.06681.",
  "Rosati, D., Wehner, J., Williams, K., et al. (2024). Immunization against harmful fine-tuning attacks. *Findings of EMNLP 2024*. arXiv:2402.16382.",
  "Schreiber, J., & Goldstein, A. (2026). Overtrained, not misaligned. arXiv:2605.12199.",
  "Sclar, M., Choi, Y., Tsvetkov, Y., & Suhr, A. (2024). Quantifying language models' sensitivity to spurious features in prompt design. *ICLR 2024*. arXiv:2310.11324.",
  "Tan, D., Woodruff, A., Warncke, N., et al. (2025). Inoculation prompting: Eliciting traits from LLMs during training can suppress them at test-time. arXiv:2510.04340.",
  "Turner, E., Soligo, A., Taylor, M., Rajamanoharan, S., & Nanda, N. (2025). Model organisms for emergent misalignment. arXiv:2506.11613.",
  "van der Aa, S. (2026). *AI-DSM: A Diagnostic and Statistical Manual of AI Dispositions, Traits, and Pathologies*, v1.3; *Study Proposal* v1.1; *Ethics Dossier* v1.1; *Interview Protocol* v1.0. Brussels. https://ai.stepvda.com",
  "Wang, S., Zhu, X., Wang, H., et al. (2026). Emergent misalignment can be induced by sycophancy and reversed via alignment gating. arXiv:2606.09068.",
  "Wei, J., Huang, D., Lu, Y., Zhou, D., & Le, Q. V. (2023). Simple synthetic data reduces sycophancy in large language models. arXiv:2308.03958.",
  "Wichers, N., Ebtekar, A., Azarbal, A., et al. (2025). Inoculation prompting: Instructing LLMs to misbehave at train-time improves test-time alignment. arXiv:2510.05024.",
];
refs.forEach(r => C.push(new Paragraph({ children: runs(r, { size: 16 }), spacing: { after: 40, line: 240 }, indent: { left: 360, hanging: 360 } })));

// ---------------------------------------------------------------- header / footer
const hdrPara = new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: W }],
  children: [
    new TextRun({ text: "AI-DSM  ·  Phase 1 internship proposal", size: 16, color: MUTED }),
    new TextRun({ children: [new Tab(), "CLiPS  ·  University of Antwerp"], size: 16, color: MUTED }),
  ],
  border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE, space: 4 } },
});
const ftrPara = () => new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: W }],
  children: [
    new TextRun({ text: "Stephane van der Aa  ·  v1.0  ·  9 October 2026", size: 16, color: MUTED }),
    new TextRun({ children: [new Tab(), "Page "], size: 16, color: MUTED }),
    new TextRun({ children: [PageNumber.CURRENT], size: 16, color: MUTED }),
    new TextRun({ text: " of ", size: 16, color: MUTED }),
    new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: MUTED }),
  ],
});

// ---------------------------------------------------------------- document
const doc = new Document({
  creator: "Stephane van der Aa",
  title: "AI-DSM Phase 1 — three-month internship proposal for CLiPS",
  description: "Can a behavioural test see what training did? A three-month internship on training, mis-training and measuring sycophancy in open language models.",
  styles: {
    default: { document: { run: { font: FONT, size: 20, color: BODY } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 28, bold: true, color: NAVY, font: FONT },
        paragraph: { spacing: { before: 340, after: 140 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 22, bold: true, color: TEALD, font: FONT },
        paragraph: { spacing: { before: 200, after: 80 }, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [{
      reference: "bullets",
      levels: [
        { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 340, hanging: 220 } }, run: { color: GOLD } } },
        { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 700, hanging: 220 } }, run: { color: MUTED } } },
      ],
    }],
  },
  sections: [{
    properties: {
      titlePage: true,
      page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, right: 1134, bottom: 1134, left: 1134, header: 567, footer: 567 } },
    },
    headers: { default: new Header({ children: [hdrPara] }), first: new Header({ children: [new Paragraph({ children: [] })] }) },
    footers: { default: new Footer({ children: [ftrPara()] }), first: new Footer({ children: [ftrPara()] }) },
    children: C,
  }],
});

Packer.toBuffer(doc).then(buf => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, buf.length); });
