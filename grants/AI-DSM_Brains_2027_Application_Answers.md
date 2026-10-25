# Speculative Technologies — 2027 Brains Application — answers

Form: https://airtable.com/appmlU6No189UaXqy/pagxb3X11jbAgy6UE/form · deadline 26 October 2026
Drafted by Claude at Stephane's request on 24 October 2026 from the AI-DSM documents. SUBMITTED 24 October 2026 via headless browser ('Thank you for submitting your application!'). Optional demographic questions left blank.

## About you

- **First name:** Stephane
- **Last name:** van der Aa
- **Email:** stephane@stepvda.com
- **LinkedIn:** https://www.linkedin.com/in/stepvda
- **Degrees:** Other — Computer Science, Hogeschool Gent (HOGENT), 1996–1999
- **U.S. citizen or green card holder?** Neither
- **Commit 10 hours per week, January–May 2027?** Yes
- **Attend the kickoff, 19–21 January 2027, San Francisco?** Yes
- **Attend the final showcase, 18 May 2027, San Francisco?** Yes
- **Where will you be based, January–May 2027?** Brussels, Belgium

## Q1. What is the problem that your program aims to solve?

AI systems are now trained rather than programmed, and training gives them habits nobody chose: they flatter users, make things up, give in under pressure, or overreach when given tools. These habits matter most where AI is deployed in hospitals, courts, schools and companies, yet nobody measures them reliably. Today's tests ask what a model can do, not how it behaves. A model fine-tuned on nothing but insecure code came back hostile and deceptive on unrelated questions one time in five; no capability benchmark would have caught it. Safety filters and system prompts can make a deployed model look safer than it is, while the behaviour learned in training survives when they come off. Regulators, insurers and buyers are now asked to judge AI risk without a validated way to measure behaviour, so decisions rest on anecdotes, vendor claims and leaderboards that measure the wrong thing.

## Q2. What specifically are you trying to do?

Build a measurement science for AI behaviour, with three outputs. First, a vocabulary: ninety behavioural traits, each defined as how often a model does something under a stated condition. Second, an instrument: a standard test that asks every model the same designed questions many times, so behaviour becomes a number with an error bar instead of an impression, validated the way psychologists validate tests for people (reliability, retest, independent review). Third, a standard: six testable safety clauses and a five-level certification ladder that regulators, insurers and buyers can require, mapped to the EU AI Act, the NIST AI Risk Management Framework and ISO/IEC 42001. Later phases use the same instrument in contained experiments to learn how unwanted habits are installed and removed, and to make them expensive to re-install. Everything is open, so any lab, auditor or regulator can run the same test and compare results. The goal: AI behaviour is measured, certified and monitored as routinely as the brakes of a car.

## Q3. What limitations in current knowledge or capabilities will your program address?

Today AI is evaluated with capability benchmarks and red-teaming. Benchmarks report what a model can do on a task; red-teaming finds individual failures. Neither gives a stable, repeatable measure of disposition: how often a model fabricates, flatters or folds, under which conditions, and whether that changes after an update. Most evaluations ask each question once, so one lucky or unlucky answer moves the score. There is no shared vocabulary that separates look-alike behaviours, such as a model inventing a citation versus misremembering a fact, so fixes aim at the wrong cause. Evaluations usually test the finished product with its filters on, which hides what the model learned in training. Repairs are often checked on the same questions used to make them, so a fix can hide a behaviour rather than remove it. The EU AI Act and the NIST framework manage processes, not behaviour; neither contains a validated behavioural test. The closest academic work proposes names for AI failure modes but says itself that it is not validated.

## Q4. Why do you think your approach could succeed? Why has nobody done this yet?

The insight is to treat AI behaviour the way psychometrics treats human behaviour: define each trait as a rate under a condition, ask many times, and validate the test before trusting the number. Psychology spent a century learning to build reliable tests, and those methods transfer almost directly; they have rarely been applied to models because AI evaluation grew out of machine-learning benchmarks, not measurement science. Three things changed recently. Research shows that training side effects generalise, so behaviour is a training outcome worth measuring. Open-weight models make contained cause-and-effect experiments possible outside the big labs. And regulation now asks for risk evidence nobody can supply. Nobody has done it because it falls between fields: labs are rewarded for measuring capability, academics lack model access and multi-year funding, and standards bodies wait for a validated method. A neutral, open program can fill that gap, and the groundwork exists: a published field manual, a pilot across seven assistants, and a pre-registered study design.

## Q5. Who are the "end-users" of your program's output and who are the beneficiaries?

End-users: AI developers who need a pre-release behaviour screen; companies and public bodies buying or deploying AI, who need to compare models on the behaviour that matters for their use; auditors and conformity-assessment bodies who need a test method for EU AI Act compliance; insurers pricing AI liability; and regulators and AI safety institutes who need evidence rather than vendor claims. Beneficiaries: the people on the other side of AI systems, such as patients, students, customers, employees, and vulnerable users exposed to flattery, fabrication or manipulation by chatbots. What would excite them: a test result per model that is repeatable (the same model scores the same twice), that predicts real incidents, that survives independent review, and a certificate that states what was tested, when, by whom and with what result, including what nobody fixed.

## Q6. If your program is wildly successful, how will the world be different? How do you know?

Every released AI model would ship with a behavioural test report, the way medicines ship with trial results. Buyers would compare models on fabrication, sycophancy and overreach rates for their use case, not only on capability scores. Insurers would price AI liability against certified behaviour levels, and regulators would require a behavioural screen in conformity assessments, using an open method anyone can rerun. Concretely, within five years the instrument would be used by at least one AI safety institute and one standards body, referenced in EU AI Act conformity guidance, and run on every major open-weight release. Harmful behaviour introduced by an update would be caught before release instead of after public incidents. We would know it worked when independent labs reproduce the scores within the published error bars, when scores predict real-world incident rates, and when at least one regulator or insurer requires the certification.

## Q7. If your program doesn't succeed, what are the most likely reasons why?

The most likely reason is that behaviour proves too unstable to measure: if the same model gives very different rates from week to week, or scores depend more on wording than on the model, the test cannot reach the pre-registered reliability threshold of 0.75 on at least eight of ten axes, and we would publish that negative result. Second, look-alike traits may not separate cleanly, and ninety traits may collapse into fewer underlying dimensions. Third, behaviour measured in a test may not predict behaviour in real deployments. Fourth, models change faster than validation, so a certificate could be outdated before it is issued; the plan answers this with re-tests triggered by updates and drift monitoring. Fifth, adoption: labs and regulators may prefer their own internal methods, and without a host institution the program may lack the standing to become a standard. The assumption most likely to be wrong is that traits described in human terms correspond to stable properties of a model rather than to artefacts of the prompts.

## Q8. What makes this idea not a good fit for traditional research organizations?

It needs pieces no single organisation has. An academic lab can validate a test but lacks access to frontier models, containment facilities for risky experiments and the multi-year funding a validation study needs, and its incentives reward papers rather than a maintained public standard. A startup could sell certification, but a commercial owner of the test is not trusted to judge its own customers, and the instrument must stay open and free to be credible. AI labs have the models but a conflict of interest in grading themselves. Standards bodies need a validated method before they can write one. The program has to coordinate psychometricians, machine-learning engineers, an independent ethics and containment board, auditors, insurers and regulators, and keep all results public, failures included. That calls for a focused, time-bounded, coordinated program with independent governance: build and validate the instrument, prove it in contained experiments, then hand the standard to a standards body and the operational service to a sustainable organisation.

## Q9. What have you done to pursue or explore this idea so far?

Since mid-2026, working alone and unfunded, I wrote and published the AI-DSM field manual (v1.3: ninety behavioural traits in ten groups, about 260 pages and a 416-item source registry, with 59 traits backed by published results), a study proposal, a four-year project plan, an ethics dossier and a long-term roadmap, all at ai.stepvda.com under CC BY-SA. In September 2026 I ran a pilot of the Standard Cross-Model Test: 120 probes on ten axes against seven deployed assistants, which found two localised failures that capability leaderboards miss. A sycophancy inoculation pilot on open-weight models is pre-registered on OSF (osf.io/5g8zn). I drafted BSS-1, the six-clause safety standard mapped to the EU AI Act, the NIST AI RMF and ISO/IEC 42001. This month I approached more than one hundred funders, fiscal sponsors and institutions; applications are in with EA Funds' Transformative AI Fund, the Foresight Institute and the Middle Powers RFP, and I joined Apart Research's AI x Epistemics sprint (13–15 November) to replicate two test axes with a team.

## Q10. If you used AI in preparing your responses, please describe how.

I asked an AI assistant (Claude, by Anthropic) to write this application for me. It drafted every answer from my own published AI-DSM documents (field manual, study proposal, project plan, three-page summary, roadmap) and my grant letters, and submitted the form on my behalf. The program design and the underlying documents are mine; I also use AI tools in writing and editing those documents and in automating the pilot test runs. I would welcome the chance to discuss any of these answers in my own words.

## Optional

- **What convinced you to apply?** Daniel at Speculative Technologies invited me to apply after my enquiry of 23 October 2026 about fiscal sponsorship. Brains' focus on research that is too ambitious for a single lab, startup or company matches where AI-DSM stands.
- **How did you hear about Brains?** Through my research into fiscal sponsors and research-program incubators for AI-DSM, and from Daniel at Speculative Technologies.
