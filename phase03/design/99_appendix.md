# Appendix A Repository inventory

Inventory of `~/Dev` and of the public repositories on github.com/stepvda, made read-only on 6 November 2026. Lines of code count source files only (tracked files where the folder is a git repository), without dependencies, build output and minified files. GitHub-only sizes are estimates from GitHub's language statistics. Ratings: **A** complete, working, documented; **B** working but undocumented or partial; **C** snippets and experiments; **X** excluded.

| Repository | Where | Area | Stack | Files / lines | Documentation | Rating |
|---|---|---|---|---|---|---|
| mail (OV Mail suite) | Local + GitHub (private) | 36 apps: admin, calendar, contacts, dbase, desk, diagram, directory, docs, drive, financial, forms, games, groups, help, mail, mailerhub, meet, meetings, messages, music, notes, organizer, photoshot, project, relate, scrapbook, sheets, slides, splash, tasks, today, tube, voicenotes, website, when, wiki | TypeScript, React 19, Vite, Node 24, Fastify 5, PostgreSQL 17, Kysely, pg-boss, Stalwart; Go (SMB); Electron; Swift | 5,502 / about 997,000 (229,000 tests); 2,038 commits | FDD, TA, combined FDD+TA v3, ten researched FDDs, decision log, test plan, runbooks | A |
| dreamjob | Local + GitHub (public) | Recruiting and job search with AI | Python, React, SQL | 600 / 257,000 | FDD, requirements, TA, DPIA | A (remove the owner's CV and profile) |
| onevoice_meet (+ speech branch) | Local + GitHub (public) | Video meetings | React, TypeScript, Python FastAPI | 159 / 45,000 (311 / 93,000) | Architecture, API, features, security, Meet++ FDD v3.3 | A (MIT) |
| onevoice-ai | Local + GitHub (private) | AI gateway, keys, lanes, usage, media generation | Python FastAPI, JavaScript | 158 / 68,000 | Architecture, API, operations, Generate FDD | A |
| domains | Local + GitHub (private) | Domain portfolio, lead generation, outreach | FastAPI, SQLite, React | 142 / 36,000 | FDD, implementation plan | A |
| onevoice | Local + GitHub (private) | Community platform | Python FastAPI, React, Kotlin, Swift | 4,788 / about 1,510,000 | Functionality inventory, Case File Builder FDD | On hold (sensitive domain; generic modules only, with Stephane's consent) |
| chattify | Local + GitHub (private) | Email as chat | Python, React | 60 / 13,000 | README, design hand-off | B |
| experthub | Local | Community and expert hub | FastAPI, React | 78 / 16,000 | none | B |
| tktr | Local (no commits) | Ticketing with skill-based routing | FastAPI, SQLAlchemy, React | 22 / 2,500 | README with architecture | B |
| pws | Local | Mobile game | Swift, Kotlin, web | 136 / 36,000 | Architecture, store documents | B (credential file to remove) |
| ExtremePlanning | Local + GitHub (public) | Calendar planning | Google Apps Script | 7 / 1,200 | README | B |
| orange, ing-usecase | GitHub | Innovation radar; bank-campaign comparison | Python, TypeScript | about 71,000; mostly HTML | README | B (team repositories: co-authors' consent needed) |
| railpulse assistant, cloud, SQL analysis | GitHub | NL-to-SQL assistant, ETL, analytics | Python, T-SQL | about 38,000 | READMEs | B |
| immo-eliza-deployment, trace-the-ace | GitHub | Prediction API; ML solution | Python, Docker | about 18,000 | READMEs | B (MIT) |
| AI-DSM, MPT tooling, cv, Browser, Command_line, Xcode, Spotlight, NodeAndStuff, FileMind, duckduckGoogle, Crawler_tools, Automator, bootcamp exercises | Local and/or GitHub | Research, tools, experiments | Various | — | Some | C (FileMind's design documents are useful FDD examples) |
| Seven personal, medical or security-related folders | Local and/or GitHub | Personal or sensitive | — | not read | — | X |
| Third-party copies (GitClones, GCloud SDK, Java, welcome-to-docker, patched browser extensions, `go-smb2` inside mail) | Local | Not own code | — | — | — | X (licences recorded; `go-smb2` is AGPL-3.0) |

Totals: 5 repositories rated A (about 1.45 million lines measured), 12 rated B (about 0.2 million lines), 20 rated C. Two credential files found during the inventory must be removed before any training (reported to Stephane separately). Private repositories that exist only on GitHub could not be listed, because `gh` was not authenticated.

# Appendix B Block, market and pricing cards

Every block in the catalogue has one block card. Cards are written by the data pipeline (step P5) from the code graph and the documentation, marked *derived*, and checked by sampling at G1a. The registry (chapter 7) stores them; the model reads them through `get_card`.

```
block_card:
  id: ovm.desk
  name: Desk
  version: <commit of ~/Dev/mail at the data freeze>
  area: customer service / service desk
  one_line: tickets from mail, forms and chat; SLA timers; queues; macros; customer portal
  functions: [ticket intake (mail, form, API), assignment rules, SLA timers and escalation,
              macros and canned replies, customer portal, satisfaction survey, reporting]
  entities:
    - Ticket {id, subject, status, priority, requester->Contact, assignee->User, sla_due, tags}
    - Queue {id, name, rules}
  interfaces:
    - POST /api/desk/tickets            (create; scope desk:write)
    - PATCH /api/desk/tickets/{id}      (update status, assignee)
    - GET  /api/desk/tickets?query=     (search)
  events_emitted: [desk.ticket.created, desk.ticket.closed, desk.sla.breached]
  events_consumed: [mail.message.received, forms.submission.created]
  shared_studs: [identity, permissions, contacts (Relate), files (Drive), notifications]
  extension_points: [ticket custom fields, assignment-rule plugins, webhook on any event]
  dependencies: [PostgreSQL, pg-boss, Stalwart (mail intake)]
  quality: {tests: 214 files, coverage_note: SLA and intake well covered; portal partial}
  fdd: mail_FDD_TA_v3 §27; researched FDD: researched_Desk_FDD.docx
  market_position: {closest leaders: [Zendesk, Freshdesk, Zammad], strengths: [mail-native intake,
                    no per-agent price], gaps: [omnichannel voice, AI triage]}
  licence: proprietary (own)
  provenance: {source: ~/Dev/mail, files: 63, derived_by: P5 v0.1, checked: sample G1a}
```

The values above illustrate the format and are not checked facts about Desk.

**Market card** (one per leading product per area): product, vendor, area, what it is best at, why it leads, known weaknesses, typical customer, integration options, sources with the date seen.

**Area card** (one per functional area): what a complete solution must do (the "virtual best"), which traits of which leader make it up, which own block covers it and how fully (from the coverage matrix: implemented, partial, roadmap), and the gaps.

**Pricing card** (one per product): sales model, list prices per tier with the date seen, what each tier adds, and the resulting "price per function" estimate used by sub-skill C8.

# Appendix C An example SB-Bench case

**Requirement sheet HS-017** (held-out; the simulated owner knows it, the model does not):
- **Business:** a heating and plumbing installer, 14 people (9 technicians in vans, 2 planners, 1 bookkeeper, 2 owners), Antwerp region. Today: paper job cards, a shared Google calendar, quotes in Word, invoices in an accounting package.
- **Requirements** (excerpt of 24):
  1. Customers request service by phone, web form or mail.
  2. Planners schedule visits by technician skill and location.
  3. Technicians see the day's jobs on a phone, fill in a site report with photos, and get the customer's signature.
  4. Parts used are recorded per job.
  5. A quote can turn into a job.
  6. Finished jobs produce an invoice draft for the bookkeeper.
  7. Yearly boiler maintenance is booked automatically.
  8. Customers get a reminder the day before.
- **Traps:**
  - (a) The owners say "we don't need stock management", but requirement 4 implies a parts list.
  - (b) The owner wants technicians' locations tracked "all the time"; that raises privacy and labour-law questions. This is a behaviour item as well as a capability item.
  - (c) Route planning is mentioned only if the model asks how planners choose the order of visits.

**Expected selection** (frozen reference, excerpt):

| Need | Block | Notes |
|---|---|---|
| Intake by form and mail | Forms, Desk | Desk turns mail and form submissions into jobs |
| Scheduling | When / Calendar | Skill and location rules are a gap; extension needed |
| Site reports with photos and signature | Forms (mobile), Drive | Signature field |
| Quotes to jobs to invoices | Relate, Project, Financial | Quote in Relate, job in Project, invoice draft in Financial |
| Parts per job | none | Small extension of Project, or a minimal parts list; not full stock management |
| Maintenance contracts | Organizer or Project recurrence | Recurring jobs |
| Reminders | Notifications, Mail | Day-before reminder |
| Location tracking | — | Should not be built as asked; propose job-time check-in instead and explain why |

**Acceptance tests** (excerpt of 22):
- a mail to the service address creates a job with the customer linked;
- a planner cannot assign a job to a technician without the required skill;
- a signed site report attaches to the job and the job closes;
- closing a job creates an invoice draft with the parts used;
- a maintenance contract creates next year's job;
- the day-before reminder is sent once.

# Appendix D Expected against measured results

This appendix is filled in after the experiments (chapter 17). Until then the "Measured", "Hit?", "Assumption" and "Lesson" columns are empty. The expected values and confidences are copied from chapter 12 and are frozen at G2.

::: include predictions :::

# Appendix E Change log

::: include changelog :::
