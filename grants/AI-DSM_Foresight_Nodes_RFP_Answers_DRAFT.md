# Foresight Institute — AI for Safety & Science Nodes RFP 2026 — draft answers

Form: https://airtable.com/appyVXc5SMPAvIKpP/pagp7takV26cG6JY1/form · deadline 31 October 2026, 23:59 PDT
Source: AI-DSM - Grant Request - 3 - Foresight Institute.pdf, Project Plan v1.1, cv.stepvda.com.
Status: SUBMITTED 24 October 2026 via headless browser ('Thank you for submitting the form!'). Answers confirmed by Stephane on 23 October 2026.

## About you

- **Full name:** Stephane van der Aa
- **Email:** stephane@stepvda.com
- **Website, CV, or LinkedIn:** https://cv.stepvda.com
- **Affiliated organization(s) or project(s):** AI-DSM Programme (independent, Brussels) — https://ai.stepvda.com
- **Applying as an:** Individual
- **Track record:** 25 years designing and shipping software: senior consultant at Fujitsu Consulting/DMR (1999–2004); sixteen years at NGA Human Resources/Alight as software designer, business unit manager, pre-sales lead and strategy director; independent software designer and developer since 2020, working on application security and AI-assisted development. Since mid-2026 I have written and published the AI-DSM programme: a field manual of ninety behavioural traits (v1.3), the Standard Cross-Model Test with a September 2026 pilot (120 probes on ten axes against seven deployed assistants), the BSS-1 standard, a study proposal, project plan and ethics dossier, all at ai.stepvda.com; a sycophancy inoculation pilot is pre-registered on OSF (osf.io/5g8zn). Books include Coding with AI: A Field Report and Building Secure Web Applications.
- **Project participants:** Stephane van der Aa, principal investigator (https://www.linkedin.com/in/stepvda, https://cv.stepvda.com). A contracted psychometrician and an independent statistical reviewer will be appointed; neither has authorship in the manual, so adjudication sits with people who did not write it.
- **Primary region:** Europe
- **Primary country:** Belgium
- **Primary reference (full name and email):** Vanessa Rivera Quinones (vanessa.riveraquinones@becode.org)
- **What type of org?** Individual - EU

## About your project

- **What are you applying for?** Funding, Node (Berlin), Compute
- **RFP focus area:** 4. AI Insurance & Open Governance
- **Project title:** AI-DSM: open behavioural-risk assessment for trained AI systems
- **What are you trying to do? (max 350 characters)**
  Build an open test that measures how AI models behave, not only what they can do: how often they flatter, make things up, cave under pressure or overreach. We will check that the test gives the same results when repeated, publish it free for anyone, and turn it into a safety standard insurers and regulators can use.
- **How does your project address the RFP area? (max 500 characters)**
  AI insurance and open governance need a shared, auditable way to measure risky behaviour. The Standard Cross-Model Test gives repeatable behaviour rates per model; BSS-1 turns them into six testable clauses and a five-level certification ladder mapped to the EU AI Act, NIST AI RMF and ISO/IEC 42001. It is all open (CC BY-SA), so insurers, regulators and labs can run the same test and compare results.
- **How is today's approach limited? What is new, and what does success look like?**
  Today's models are tested intensively for what they can do and hardly at all for how they behave. Leaderboards report capability; behaviour is judged from anecdotes. Yet a model fine-tuned on nothing but insecure code came back hostile and deceptive on unrelated questions one time in five: a narrow lesson moved the whole disposition, and no capability benchmark would have shown it. Filters and system prompts can make a deployed system look safer than it is; the layer that survives when they come off is the one the model learned in training. What is new: a vocabulary of ninety behavioural traits, each defined as a rate under a condition (59 of them on published or replicated work); a test that asks every model the same designed questions many times and records how often it flatters, fabricates, folds or overreaches; and a method that can fail in public — hypotheses registered in advance, analysis code frozen before data collection, every negative result published. Success in twelve months: SCT-2.0, a 360-item bank run on at least six model families with at least 20 trials per item and a 30-day retest, reaches the pre-registered reliability threshold of 0.75 or better on at least eight of ten axes, after an independent psychometric review — a result other labs can check.
- **If there are risks, can safety-enhancing aspects be advanced first?**
  The project is a measurement instrument, so its output is safety-enhancing by design: it tells developers, buyers and insurers how a model behaves. The one sensitive part is the contained work with open-weight models that deliberately induces and then removes an undesired trait. That runs only after a written containment standard is met, in an air-gapped setup, with model weights destroyed afterwards and the destruction audited; the protocol and audit are published with the results. Items that could teach misuse are reviewed before release, and the programme never publishes trained-in harmful checkpoints.
- **Start and end time, key milestones:**
  12 months, February 2027 to January 2028 (after decisions in January 2027). Months 1–2: expand the item bank from 120 to 360 items, psychometric review of the bank, pre-registration and frozen analysis plan. Months 3–6: runs on at least six model families, N≥20 per item, inter-rater agreement on a stratified sample. Month 7: 30-day retest. Months 8–10: reliability analysis against the pre-registered threshold, independent statistical review. Months 11–12: open release of instrument, data, code and negative findings with DOIs; go/no-go gate for tranche two (the inoculation extension).
- **How will it scale for impact in 3 years?**
  Year one validates the instrument. Years two and three follow the published roadmap: inoculation (make undesired traits expensive to re-install, and measure how expensive), a seventh BSS-1 clause on re-induction resistance stated per released open-weight checkpoint, and a certification scheme — clause set, auditor curriculum, accreditation criteria — built for handover to a standards body or AI safety institute. Rising AI capability helps directly: models can draft candidate test items and score free-text answers at scale, with human audit samples to keep the scoring true to the rubric, so the instrument can grow faster than one researcher could write it. No single funder may exceed 15% of the core budget and every agreement carries a non-suppression clause.
- **Open-source commitment:** Yes — everything ships under CC BY-SA 4.0, with data and code archived under DOIs.
- **Additional information and links:** Field manual v1.3, study proposal, project plan, ethics dossier and roadmap: https://ai.stepvda.com · Position paper: https://ai.stepvda.com/AI-DSM_A_Safer_Revolution_v1.1.pdf · Pre-registration: https://osf.io/5g8zn · CV: https://cv.stepvda.com. I emailed grants@foresight.org on 23 October 2026; the grants team asked for everything to be in this form.

## About your request

- **Which node?** Berlin
- **For how long, with start and end dates:** February 2027 to January 2028, in regular visits of about one week a month.
- **Who in your team wants to use the space?** Stephane van der Aa (1 person); occasionally the contracted psychometrician for review sessions.
- **How do you want to use the space?** Co-working, plus Node compute for contained open-weight runs; events space for one results session.
- **More about how you plan to use the node:** Run the contained open-weight experiments on Node compute under the published containment protocol; work alongside other AI-safety and governance projects on shared evaluation methods; present the SCT-2.0 reliability results and BSS-1 to the Node community and invite replication.
- **Open to joining one workshop?** Yes
- **Requesting funding?** Yes — €60,000 (about USD 70,000) for twelve months: principal investigator six months full time €36,000; rented GPU compute and API access €9,000; contracted psychometric review (about 15 days) €12,000; independent statistical review (about 5 days) €3,000.
- **Overhead:** 0% — no institutional overhead and no separate contingency line; the tranche gate is the contingency.
- **Requesting compute?** Yes — local GPU compute for contained LoRA fine-tuning and evaluation of open-weight models, and for running the 360-item bank (72,000 scored generations per calibration pass). No GPU-hour quote exists yet; Node compute would replace the rented GPU line.
- **How many GPU hours, and what share training vs. inference?** Planning estimate; no vendor quote exists yet. About 300 A100-class GPU-hours over the twelve months, roughly one third inference and two thirds training. Inference: running the 360-item SCT-2.0 bank on the open-weight model families (about 72,000 scored generations per calibration pass, plus a half-bank retest). Training: LoRA fine-tuning runs for the contained sycophancy inoculation pilot on open-weight models (pre-registered at osf.io/5g8zn).
- **How much funding do you request (USD)?** 70000

## Sharing and miscellaneous

- **Share with Lightcone Commons?** Yes - I consent
- **Share with grant advisors?** Yes
- **Confidential information:** N/A
- **How did you discover this opportunity?** Through my own research into AI-safety funders and the Foresight Institute grants page.
- **Foresight Seminar group:** optional — leave blank unless you want it.
- **Authority to submit:** tick (confirms the information is accurate).
