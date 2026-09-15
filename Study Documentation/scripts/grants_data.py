#!/usr/bin/env python3
"""grants_data.py — curated grant and sponsorship programmes for AI-DSM.

Columns per row:
  name, type, geography, category, typical_size, wp_fit, route, url, notes, status

Status is seeded from the AISafety.com funding directory (verified 13 Sep 2026)
and from public programme pages; verify_urls.py re-checks every link and the
workbook records the verification result separately.
"""
from __future__ import annotations

# type: Fund | Grant program | Prize | Platform | Corporate programme | Tender
# geography: Global | EU | US | UK | DE | FR | BE | NL | CH | SE | DK | NO | FI |
#            AT | IE | IT | ES | PT | PL | CZ | CA | AU | JP | KR | SG | IL | IN
# category: AI safety | Research | Foundation | Corporate | Public | Prize |
#           Community
ROWS = [
    # ---------------------------------------------------------- AI safety funds
    ("Coefficient Giving (ex Open Philanthropy) — Navigating Transformative AI",
     "Fund", "Global", "AI safety", "\u20ac1M+", "All",
     "Letter of inquiry / RFP", "https://coefficientgiving.org/",
     "Largest x-risk funder; capacity-building grants fit WP1/WP9", "rolling"),
    ("Survival and Flourishing Fund (SFF)", "Fund", "Global", "AI safety",
     "\u20ac250k\u20135M", "All", "S-process annual + speculation grants",
     "https://survivalandflourishing.fund/",
     "Second-largest AI safety funder; algorithm-allocated S-process", "annual"),
    ("Lightcone Commons", "Platform", "Global", "AI safety", "\u20ac100k\u20132M+",
     "All", "Quarterly rounds", "https://www.lightconecommons.com/",
     "Coordinated large-scale philanthropy; simple application", "rolling"),
    ("Transformative AI Fund (EA Funds, ex-LTFF)", "Fund", "Global",
     "AI safety", "\u20ac10k\u2013150k", "WP1\u2013WP4, WP9",
     "Rolling application", "https://funds.effectivealtruism.org/funds/transformative-ai",
     "Replaced the Long-Term Future Fund; fast grants", "rolling"),
    ("AI Alignment Foundation (AIAF)", "Fund", "Global", "AI safety",
     "\u20ac25k\u2013250k", "WP2\u2013WP5", "Rolling application",
     "https://www.aialignmentfoundation.org/approach/apply",
     "For alignment researchers blocked by institutional funding", "rolling"),
    ("Paradigm 3", "Grant program", "Global", "AI safety", "\u20ac50k\u2013500k",
     "WP2\u2013WP5", "Rolling application", "https://www.paradigm3.org/research/fund",
     "Evals science, alignment questions, AI externalities", "rolling"),
    ("Iliad — Request for Proposals", "Grant program", "Global", "AI safety",
     "\u20ac50k\u2013500k", "WP2\u2013WP3", "Rolling RFP",
     "https://www.iliad.ac/opportunity/2026-request-for-proposals",
     "Theory-driven research; high scientific-rigour bar", "rolling"),
    ("Iliad — Open Call for Research Projects", "Grant program", "Global",
     "AI safety", "\u20ac100k\u20131M", "WP4\u2013WP6", "Rolling call",
     "https://www.iliad.ac/opportunity/open-call-fund-your-bet",
     "New research orgs and projects", "rolling"),
    ("Corrigibility Research Fund", "Fund", "Global", "AI safety",
     "\u20ac10k\u2013100k", "WP5", "Applications close 31 Oct 2026",
     "https://corrigibilityresearch.org/",
     "Grants and prizes for corrigibility research", "periodic"),
    ("Foresight Institute — AI for Science & Safety Nodes", "Grant program",
     "Global", "AI safety", "\u20ac25k\u2013250k", "WP2, WP6",
     "Close 31 Oct 2026", "https://foresight.org/grants/ai-science-safety-nodes-rfp/",
     "Funding, community hub, local compute (SF or Berlin)", "periodic"),
    ("Schmidt Sciences — Multi-Agent Safety", "Grant program", "Global",
     "AI safety", "up to \u20ac1M", "WP3, WP4, WP8", "Periodic RFP",
     "https://schmidtsciences.org/trustworthy-ai/",
     "Run with Google DeepMind, ARIA, CAIF", "periodic"),
    ("Schmidt Sciences — Science of Trustworthy AI", "Fund", "Global",
     "AI safety", "\u20ac250k\u20132M", "All", "Invitation / LOI",
     "https://www.schmidtsciences.org/trustworthy-ai/",
     "Eric and Wendy Schmidt science philanthropy", "invitation"),
    ("ARIA — Mathematics for Safe AI", "Fund", "UK", "AI safety",
     "\u20ac1M\u201310M", "WP2\u2013WP4", "Programme call",
     "https://www.aria.org.uk/funding-opportunities",
     "UK DARPA-like agency; programme-based", "periodic"),
    ("UK AI Security Institute — grants", "Grant program", "UK", "AI safety",
     "\u20ac50k\u2013500k", "WP2\u2013WP4, WP7, WP8", "Call-based / collaboration",
     "https://www.aisi.gov.uk/grants",
     "Page lists three past programmes (Alignment Project up to \u00a31M, "
     "Challenge Fund up to \u00a3200k, Systemic Safety grants) and states that "
     "none is currently accepting applications; AISI says it expects to run "
     "further academic grant programmes", "periodic"),
    ("AI Safety Fund (Frontier Model Forum)", "Fund", "Global", "AI safety",
     "\u20ac100k\u20131M", "WP2, WP3, WP8", "RFP",
     "https://www.frontiermodelforum.org/ai-safety-fund/",
     "Industry-backed; accelerate AI safety field", "periodic"),
    ("OpenAI Foundation", "Fund", "Global", "AI safety", "\u20ac1M+", "All",
     "Invitation / programme", "https://openaifoundation.org/",
     "Committed \u20ac25B to grants across cause areas incl. safety", "invitation"),
    ("Anthropic Fellows Program", "Grant program", "Global", "AI safety",
     "Fellowship", "WP2\u2013WP4", "Cohort application",
     "https://alignment.anthropic.com/2025/anthropic-fellows-program-2026/",
     "Funding, compute, mentorship for empirical safety researchers", "periodic"),
    ("Cooperative AI Foundation (CAIF)", "Fund", "Global", "AI safety",
     "\u20ac50k\u2013500k", "WP3, WP4, WP8", "Rolling / calls",
     "https://www.cooperativeai.com/foundation",
     "Cooperative intelligence of advanced AI", "rolling"),
    ("Cooperative AI PhD Fellowship", "Grant program", "Global", "AI safety",
     "PhD funding", "WP2\u2013WP4", "Annual cohort",
     "https://www.cooperativeai.com/phd-fellowship/2026",
     "For future and current PhD students", "annual"),
    ("Longview Philanthropy", "Fund", "Global", "AI safety", "\u20ac1M+", "All",
     "Invitation", "https://www.longview.org/",
     "Bespoke strategies for major donors; AI x-risk focus", "invitation"),
    ("Astralis Foundation", "Fund", "Global", "AI safety", "\u20ac250k\u20135M",
     "All", "Invitation / rolling", "https://astralisfoundation.org/",
     "$25M annual giving; transformative AI", "invitation"),
    ("Halcyon Futures", "Fund", "Global", "AI safety", "\u20ac100k\u20131M",
     "WP2\u2013WP6", "Rolling", "https://halcyonfutures.org/",
     "Fast grants/investments for technical AI safety", "rolling"),
    ("Macroscopic Ventures", "Fund", "CH", "AI safety",
     "\u20ac100k\u20131M", "WP5", "Rolling",
     "https://macroscopic.org/about",
     "Suffering-risk focus; grants and for-profit investments", "rolling"),
    ("Center on Long-Term Risk (CLR) Fund", "Fund", "Global", "AI safety",
     "\u20ac10k\u2013200k", "WP4\u2013WP5", "Rolling grantmaking",
     "https://longtermrisk.org/grantmaking/",
     "Worst-case suffering risks incl. AI conflict", "rolling"),
    ("Global Technology Risk (GTR) Foundation", "Fund", "DE", "AI safety",
     "\u20ac50k\u2013500k", "WP2, WP7", "Invitation / call",
     "https://www.gtr-foundation.org/",
     "Berlin; LLM auditing/evals, interpretability, governance", "periodic"),
    ("AI2050 (Schmidt Sciences)", "Grant program", "Global", "AI safety",
     "\u20ac1M+", "WP7\u2013WP8", "Cohort", "https://ai2050.schmidtsciences.org/",
     "Key AI opportunities and hard problems", "periodic"),
    ("Future of Life Institute (FLI) — grantmaking", "Fund", "Global",
     "AI safety", "\u20ac50k\u2013500k", "WP7, WP9", "RFP-based",
     "https://futureoflife.org/our-work/grantmaking-work/",
     "Risk studies and mitigation strategies", "periodic"),
    ("FLI Digital Media Accelerator", "Grant program", "Global", "AI safety",
     "\u20ac10k\u2013100k", "WP9", "Rolling",
     "https://futureoflife.org/project/digital-media-accelerator/",
     "Content creators raising AI awareness", "rolling"),
    ("Dreamery Foundation", "Fund", "NL", "AI safety", "\u20ac100k\u20131M",
     "All", "Invitation", "https://dreamery.org/",
     "\u20ac5M/yr from Elastic co-founder incl. AI safety", "invitation"),
    ("The Navigation Fund", "Fund", "Global", "AI safety", "\u20ac250k\u20135M",
     "All", "Invitation / LOI", "https://www.navigation.org/",
     "Jed McCaleb fund; multiple cause areas incl. AI safety", "invitation"),
    ("Good Ventures", "Fund", "Global", "AI safety", "\u20ac1M+", "All",
     "Invitation", "https://www.goodventures.org/",
     "Moskovitz/Tuna foundation", "invitation"),
    ("Metaplanet", "Fund", "Global", "AI safety", "VC", "WP6\u2013WP8",
     "Invitation", "https://metaplanet.com/",
     "Evergreen VC by Jaan Tallinn; profits fund safety nonprofits", "invitation"),
    ("SHfHS", "Fund", "Global", "AI safety", "\u20ac10k\u2013100k", "All",
     "Invitation", "http://shfhs.org/",
     "Small, long-running x-risk support organisation", "invitation"),
    ("Laidir Foundation", "Fund", "Global", "AI safety", "\u20ac100k\u20131M",
     "WP7, WP9", "Invitation", "https://laidirfoundation.org/",
     "AI governance and policy education", "invitation"),
    ("Ergo Impact", "Fund", "Global", "AI safety", "\u20ac250k+", "All",
     "Invitation", "https://ergoimpact.org/", "Philanthropy advisory", "invitation"),
    ("BlueDot Impact — Rapid Grants", "Grant program", "Global", "AI safety",
     "up to \u20ac10k", "WP9", "Rolling", "https://bluedot.org/grants/rapid",
     "Small projects: research, field-building, events", "rolling"),
    ("BlueDot Impact — Career Transition Grants", "Grant program", "Global",
     "AI safety", "Fellowship", "WP9", "Rolling",
     "https://bluedot.org/grants/career-transition",
     "Transition into AI safety careers", "rolling"),
    ("Leo Gao's Experimental Microgranting", "Grant program", "Global",
     "AI safety", "\u20ac10k", "All", "Minimal application",
     "https://docs.google.com/document/d/10zAp2bXTkZgiPreIm4crp38TFco4KleFN14Kw5BprAs/edit",
     "Ambitious unusual projects", "rolling"),
    ("IFP Launch Sequence", "Grant program", "US", "AI safety",
     "\u20ac10k + match", "WP7\u2013WP9", "Rolling",
     "https://ifp.org/rfp-launch/",
     "Pitches preparing for advanced AI", "periodic"),
    ("Manifund", "Platform", "Global", "AI safety", "varies", "All",
     "Public project listing", "https://manifund.org/",
     "Regranting platform with donor pools", "rolling"),
    ("grantmaking.ai", "Platform", "Global", "AI safety", "varies", "All",
     "Project listing", "https://www.grantmaking.ai/",
     "Public database of AI safety projects seeking funding", "rolling"),
    ("AI Safety Tactical Opportunities Fund", "Fund", "Global", "AI safety",
     "varies", "All", "Managed fund", "https://manifund.org/JueYan",
     "Fast pooled fund for emerging opportunities", "rolling"),
    ("AI Risk Mitigation (ARM) Fund", "Fund", "Global", "AI safety",
     "\u20ac25k\u2013250k", "WP2\u2013WP5", "Periodic",
     "https://www.airiskfund.com/",
     "Technical research, policy, new-researcher training", "periodic"),
    ("EA Infrastructure Fund", "Fund", "Global", "Community",
     "\u20ac10k\u2013250k", "WP1, WP9", "Rolling",
     "https://funds.effectivealtruism.org/funds/ea-community",
     "Talent, capital and knowledge infrastructure", "rolling"),
    ("Founders Pledge", "Fund", "Global", "AI safety", "\u20ac100k+", "All",
     "RFP / invitation", "https://www.founderspledge.com/requests-for-funding",
     "Entrepreneur giving incl. AI safety", "periodic"),
    ("Effective Giving community funds", "Fund", "Global", "Community",
     "varies", "All", "Donation platform",
     "https://www.givingwhatwecan.org/", "Community donation campaigns",
     "rolling"),
    ("Superlinear Prizes", "Prize", "Global", "AI safety", "bounties", "All",
     "Bounty platform", "https://www.super-linear.org/",
     "Prizes for specific AI safety deliverables", "rolling"),
    ("Lightspeed Grants (legacy archive)", "Fund", "Global", "AI safety",
     "up to \u20ac200k", "All", "Inactive; monitor successor",
     "https://lightspeedgrants.org/", "Former traj-changing-bet grantmaker",
     "inactive"),
    ("Astera Foundation", "Fund", "US", "AI safety", "\u20ac250k\u20135M", "All",
     "Invitation", "https://astera.org/foundation/",
     "Grants and for-profit investments redeployed to safety", "invitation"),
    ("Flash Grants (university-linked rapid funds)", "Grant program",
     "Global", "Research", "\u20ac5k\u201350k", "All", "Rolling (various)",
     "https://www.nsf.gov/funding/", "Model: fast, light-touch micro-grants",
     "rolling"),

    # ------------------------------------------------------------- EU programmes
    ("Horizon Europe — Cluster 4 (Digital, Industry, Space)", "Fund", "EU",
     "Public", "\u20ac2M\u201310M", "WP2\u2013WP8", "Call-based consortium",
     "https://research-and-innovation.ec.europa.eu/funding/funding-opportunities/funding-programmes-and-open-calls/horizon-europe/cluster-4-digital-industry-and-space_en",
     "Primary EU vehicle for AI research consortia", "periodic"),
    ("Horizon Europe — Work Programme 2026\u20132027 calls", "Fund", "EU",
     "Public", "\u20ac2M\u201310M", "All", "Call topics (2-stage)",
     "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/home",
     "Funding & Tenders portal; register once, apply often", "periodic"),
    ("European Innovation Council (EIC) Pathfinder", "Fund", "EU", "Public",
     "\u20ac3M\u20134M", "WP2, WP4, WP6", "Call",
     "https://eic.ec.europa.eu/eic-funding-opportunities/eic-pathfinder_en",
     "Early-stage high-risk science translation", "periodic"),
    ("EIC Transition", "Fund", "EU", "Public", "\u20ac2.5M", "WP6\u2013WP8",
     "Call", "https://eic.ec.europa.eu/eic-funding-opportunities/eic-transition_en",
     "Maturing results towards commercialisation", "periodic"),
    ("European Research Council (ERC) Starting Grants", "Fund", "EU",
     "Public", "\u20ac1.5M/5y", "WP2\u2013WP5", "Annual call",
     "https://erc.europa.eu/apply-grant/starting-grant",
     "PI-based frontier science; strong fit for instrument science", "annual"),
    ("European Research Council (ERC) Consolidator Grants", "Fund", "EU",
     "Public", "\u20ac2M/5y", "WP2\u2013WP5", "Annual call",
     "https://erc.europa.eu/apply-grant/consolidator-grant",
     "Established independent researchers", "annual"),
    ("European Research Council (ERC) Advanced Grants", "Fund", "EU",
     "Public", "\u20ac2.5M/5y", "All", "Annual call",
     "https://erc.europa.eu/apply-grant/advanced-grant",
     "Senior PIs; programme-scale science", "annual"),
    ("ERC Proof of Concept", "Fund", "EU", "Public", "\u20ac150k", "WP6\u2013WP8",
     "Call", "https://erc.europa.eu/apply-grant/proof-concept",
     "ERC grantees only; standards piloting fit", "periodic"),
    ("MSCA Doctoral Networks", "Fund", "EU", "Public", "\u20ac3M\u20134M",
     "WP2, WP3", "Annual call",
     "https://marie-sklodowska-curie-actions.ec.europa.eu/actions/doctoral-networks",
     "Funds doctoral positions; consortium required", "annual"),
    ("MSCA Postdoctoral Fellowships", "Fund", "EU", "Public", "\u20ac190k/2y",
     "WP2\u2013WP5", "Annual call",
     "https://marie-sklodowska-curie-actions.ec.europa.eu/actions/postdoctoral-fellowships",
     "Individual fellowships hosted by institutions", "annual"),
    ("MSCA Staff Exchanges", "Fund", "EU", "Public", "\u20ac1M", "WP2\u2013WP4",
     "Annual call",
     "https://marie-sklodowska-curie-actions.ec.europa.eu/actions/staff-exchanges",
     "Intersectoral mobility for AI safety methods", "annual"),
    ("Digital Europe Programme", "Fund", "EU", "Public", "\u20ac1M\u2013\u20ac10M",
     "WP7\u2013WP8", "Call", "https://digital-strategy.ec.europa.eu/en/activities/digital-programme",
     "Deployment, testing facilities, digital capacity (incl. TEFs)", "periodic"),
    ("EU AI Office — studies and tenders", "Tender", "EU", "Public",
     "\u20ac100k\u2013\u20ac9M", "WP7, WP8", "Procurement/tenders",
     "https://digital-strategy.ec.europa.eu/en/policies/ai-office",
     "Evidence and tooling for AI Act implementation", "periodic"),
    ("Eurostars (Eureka)", "Fund", "EU", "Public", "\u20ac0.5M\u2013\u20ac2M",
     "WP6, WP8", "Call (SMEs)", "https://www.eurekanetwork.org/programmes/eurostars/",
     "SME-led innovation consortia", "periodic"),
    ("COST Actions", "Fund", "EU", "Public", "\u20ac130k\u2013\u20ac500k",
     "WP3, WP9", "Annual call",
     "https://www.cost.eu/cost-actions/",
     "Networking; excellent for taxonomy working groups", "annual"),
    ("EIC Accelerator", "Fund", "EU", "Public", "\u20ac2.5M+", "WP6\u2013WP8",
     "Call", "https://eic.ec.europa.eu/eic-funding-opportunities/eic-accelerator_en",
     "Closer to market deployment incl. certification tech", "periodic"),
    ("Horizon Europe Widening (Twinnings, ERA Chairs)", "Fund", "EU",
     "Public", "\u20ac0.5M\u2013\u20ac2.5M", "All", "Call",
     "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/home",
     "Capacity-building in widening countries", "periodic"),
    ("Erasmus+ Cooperation Partnerships", "Fund", "EU", "Public",
     "\u20ac120k\u2013\u20ac400k", "WP9", "Annual call",
     "https://erasmus-plus.ec.europa.eu/",
     "Training school and curriculum funding", "annual"),
    ("EIT Digital / EIT AI community", "Fund", "EU", "Public",
     "\u20ac250k\u2013\u20ac1M", "WP6, WP8", "Call",
     "https://www.eitdigital.eu/", "Innovation community projects", "periodic"),
    ("European Defence Fund (compliance-adjacent filters)", "Fund", "EU",
     "Public", "\u20ac1M+", "WP7", "Call (check dual-use constraints)",
     "https://defence-industry-space.ec.europa.eu/eu-defence-industry/european-defence-fund-edf_en",
     "Only if scope aligned; strict ethics screening required", "periodic"),
    ("InvestEU / EIB advisory for research infra", "Fund", "EU", "Public",
     "\u20ac1M+", "WP4, WP6", "Financial instruments",
     "https://investeu.europa.eu/", "Compute facility financing options",
     "rolling"),
    ("EuroHPC JU — AI and HPC access", "Fund", "EU", "Public", "compute",
     "WP2\u2013WP5", "Regular access calls",
     "https://www.eurohpc-ju.europa.eu/",
     "Large-scale compute allocations for European researchers", "periodic"),
    ("AI Factories / EU compute access", "Fund", "EU", "Public", "compute",
     "WP2\u2013WP5", "Access calls", "https://digital-strategy.ec.europa.eu/en/policies/ai-factories",
     "EU AI supercomputing access for startups/researchers", "periodic"),

    # ------------------------------------------------------- national funders
    ("FWO Flanders — Research Projects", "Fund", "BE", "Public",
     "\u20ac150k\u2013\u20ac800k", "WP2\u2013WP5", "Annual call",
     "https://www.fwo.be/en/", "Belgian host fit",
     "annual"),
    ("FWO — SBO/strategic basic research", "Fund", "BE", "Public",
     "\u20ac0.5M\u2013\u20ac2M", "WP6\u2013WP8", "Call",
     "https://www.fwo.be/en/", "Consortium projects",
     "annual"),
    ("FNRS (F.R.S.-FNRS) — PDR/TDL", "Fund", "BE", "Public",
     "\u20ac150k\u2013\u20ac500k", "WP2\u2013WP5", "Annual call",
     "https://www.frs-fnrs.be/en/", "French-community Belgium", "annual"),
    ("VLAIO — research & innovation support", "Fund", "BE", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP6\u2013WP8", "Rolling schemes",
     "https://www.vlaio.be/en", "Flemish innovation agency", "rolling"),
    ("Innoviris (Brussels)", "Fund", "BE", "Public", "\u20ac100k\u2013\u20ac1M",
     "WP6\u2013WP8", "Programme calls",
     "https://innoviris.brussels/", "Brussels-based projects; local fit",
     "periodic"),
    ("Belgian Science Policy (BELSPO)", "Fund", "BE", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP7, WP9", "Programme calls",
     "https://www.belspo.be/", "Federal research programmes", "periodic"),
    ("NWO — Open Competition / AiNed", "Fund", "NL", "Public",
     "\u20ac300k\u2013\u20ac2M", "WP2\u2013WP6", "Rolling/periodic",
     "https://www.nwo.nl/en", "Dutch AI research programmes",
     "periodic"),
    ("DFG — Research Grants / SPP priority programmes", "Fund", "DE",
     "Public", "\u20ac200k\u2013\u20ac3M", "WP2\u2013WP5", "Continuous/periodic",
     "https://www.dfg.de/en/research-funding", "German research foundation",
     "rolling"),
    ("BMBF AI funding (incl. AI safety directions)", "Fund", "DE", "Public",
     "\u20ac0.5M\u2013\u20ac5M", "WP2\u2013WP8", "Call",
     "https://www.bmbf.de/", "Federal ministry programmes", "periodic"),
    ("Volkswagenstiftung — AI & society", "Fund", "DE", "Foundation",
     "\u20ac100k\u2013\u20ac1.5M", "WP3, WP7, WP9", "Call",
     "https://www.volkswagenstiftung.de/en", "Strong humanities/STS fit",
     "periodic"),
    ("ANR — France 2030 AI programmes", "Fund", "FR", "Public",
     "\u20ac300k\u2013\u20ac5M", "WP2\u2013WP8", "Call",
     "https://anr.fr/en/", "French national research",
     "periodic"),
    ("CNRS — MITI interdisciplinary programmes", "Fund", "FR", "Public",
     "\u20ac50k\u2013\u20ac300k", "WP2\u2013WP3", "Annual",
     "https://www.cnrs.fr/en", "Interdisciplinary seed funding", "annual"),
    ("UKRI — Trustworthy AI / digital security calls", "Fund", "UK", "Public",
     "\u20ac500k\u2013\u20ac5M", "WP2\u2013WP8", "Call",
     "https://www.ukri.org/opportunity/", "UK national research councils",
     "periodic"),
    ("Innovate UK — Smart Grants", "Fund", "UK", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP6\u2013WP8", "Rolling rounds",
     "https://www.gov.uk/government/organisations/innovate-uk",
     "Innovation projects incl. safety tooling", "rolling"),
    ("SNSF — Project Funding", "Fund", "CH", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP5", "Rolling",
     "https://www.snf.ch/en", "Swiss research council", "rolling"),
    ("Vetenskapsr\u00e5det (VR)", "Fund", "SE", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP5", "Annual call",
     "https://www.vr.se/english/", "Swedish research council", "annual"),
    ("WASP (Wallenberg AI, Autonomous Systems)", "Fund", "SE", "Public",
     "PhD/postdoc", "WP2\u2013WP5", "Programme",
     "https://wasp-sweden.org/", "Sweden's largest AI research programme",
     "periodic"),
    ("Independent Research Fund Denmark", "Fund", "DK", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP5", "Annual call",
     "https://dff.dk/en", "Danish research funding", "annual"),
    ("Research Council of Norway", "Fund", "NO", "Public",
     "\u20ac200k\u2013\u20ac2M", "WP2\u2013WP6", "Call",
     "https://www.forskningsradet.no/en/", "Norwegian research council",
     "periodic"),
    ("Research Council of Finland — AI programme", "Fund", "FI", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP5", "Call",
     "https://www.aka.fi/en/", "Finnish research funding", "periodic"),
    ("FWF — Austrian Science Fund", "Fund", "AT", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP5", "Rolling",
     "https://www.fwf.ac.at/en/", "Austrian research funding", "rolling"),
    ("Science Foundation Ireland / Research Ireland", "Fund", "IE", "Public",
     "\u20ac200k\u2013\u20ac2M", "WP2\u2013WP6", "Call",
     "https://researchireland.ie/", "Irish research funding", "periodic"),
    ("MUR / PNRR (Italy)", "Fund", "IT", "Public", "\u20ac300k\u2013\u20ac3M",
     "WP2\u2013WP6", "Call", "https://www.mur.gov.it/", "Italian ministry",
     "periodic"),
    ("AEI / Spanish Research Agency", "Fund", "ES", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP5", "Annual call",
     "https://www.aei.gob.es/en", "Spanish research funding", "annual"),
    ("FCT — Portugal", "Fund", "PT", "Public", "\u20ac100k\u2013\u20ac1M",
     "WP2\u2013WP5", "Call", "https://www.fct.pt/en/", "Portuguese research",
     "periodic"),
    ("NCN — Poland", "Fund", "PL", "Public", "\u20ac100k\u2013\u20ac1M",
     "WP2\u2013WP5", "Call", "https://ncn.gov.pl/?language=en",
     "Polish research council", "periodic"),
    ("Czech Science Foundation (GA\u010cR)", "Fund", "CZ", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP5", "Annual call",
     "https://gacr.cz/en/", "Czech research funding", "annual"),
    ("NSF — Safe Learning-Enabled Systems / Trustworthy AI", "Fund", "US",
     "Public", "\u20ac500k\u2013\u20ac2M", "WP2\u2013WP6", "Call",
     "https://www.nsf.gov/funding/", "US national science foundation",
     "periodic"),
    ("NSF — NAIRR pilot compute", "Fund", "US", "Public", "compute",
     "WP2\u2013WP5", "Access call", "https://nairrpilot.org/",
     "National AI research resource pilot", "periodic"),
    ("DARPA — AI safety-adjacent programmes", "Fund", "US", "Public",
     "\u20ac1M\u2013\u20ac10M", "WP4, WP7", "Invitation/programme",
     "https://www.darpa.mil/research/programs", "US defence research",
     "periodic"),
    ("DARPA-NSF AI Forge", "Grant program", "US", "Public",
     "\u20ac1M+", "WP4, WP7", "Programme (US universities)",
     "https://www.darpa.mil/news/2026/ai-forge-accelerating-ai-breakthroughs-national-security",
     "Interpretability, control, robustness for national security", "periodic"),
    ("Air Force Office of Scientific Research (AFOSR)", "Fund", "US", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP4", "Call/LOI",
     "https://www.afosr.af.mil/", "Basic research incl. AI assurance",
     "rolling"),
    ("Alfred P. Sloan Foundation — Technology programmes", "Fund", "US",
     "Foundation", "\u20ac100k\u2013\u20ac1M", "WP3, WP7, WP9", "LOI",
     "https://sloan.org/programs", "Science and technology philanthropy",
     "rolling"),
    ("NIMH — mental-health research funding (NIH)", "Fund", "US",
     "Mental health", "\u20ac200k\u2013\u20ac2M", "WP3, WP5, WP8", "Call / R-series",
     "https://www.nimh.nih.gov/funding",
     "Replaces the v1.0 nih.gov/grants-funding link, which now returns 403 to "
     "automated checks. Relevant only with an explicit mental-health framing: "
     "group J relational traits and vulnerable-user harm", "periodic"),
    ("NSERC / CIFAR — AI Chairs", "Fund", "CA", "Public",
     "\u20ac200k\u2013\u20ac1M", "WP2\u2013WP6", "Call",
     "https://www.nserc-crsng.gc.ca/", "Canadian AI ecosystem", "periodic"),
    ("FRQ (Quebec research funds)", "Fund", "CA", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP5", "Call",
     "https://frq.gouv.qc.ca/en/", "Quebec funding incl. AI ethics", "periodic"),
    ("ARC — Australian Research Council", "Fund", "AU", "Public",
     "\u20ac200k\u2013\u20ac2M", "WP2\u2013WP5", "Annual",
     "https://www.arc.gov.au/", "Australian research funding",
     "annual"),
    ("JSPS KAKENHI / JST programmes (Japan)", "Fund", "JP", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP5", "Call",
     "https://www.jsps.go.jp/english/", "Japanese research funding", "periodic"),
    ("NRF (Korea)", "Fund", "KR", "Public", "\u20ac100k\u2013\u20ac1M",
     "WP2\u2013WP5", "Call", "https://www.nrf.re.kr/", "Korean research",
     "periodic"),
    ("Singapore NRF / AISG", "Fund", "SG", "Public",
     "\u20ac200k\u2013\u20ac2M", "WP2\u2013WP6", "Call",
     "https://www.nrf.gov.sg/", "Singapore AI governance ecosystem", "periodic"),
    ("Israel Innovation Authority / ISF", "Fund", "IL", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP6", "Call",
     "https://innovationisrael.org.il/en/", "Israeli research and innovation",
     "periodic"),
    ("DST/ANRF (India)", "Fund", "IN", "Public", "\u20ac50k\u2013\u20ac500k",
     "WP2\u2013WP5", "Call", "https://anrfonline.in/", "Indian research funding",
     "periodic"),

    # ------------------------------------------------------------- foundations
    ("John Templeton Foundation", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac3M", "WP3, WP7, WP9", "Online funding inquiry",
     "https://www.templeton.org/funding-areas",
     "Character-virtue and human sciences angles; strong fit for ethics and "
     "taxonomy", "rolling"),
    ("Templeton World Charity Foundation", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac3M", "WP3, WP7", "Call/LOI",
     "https://www.templetonworldcharity.org/", "Human flourishing angles",
     "periodic"),
    ("The Patrick J. McGovern Foundation", "Fund", "Global", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP3, WP7, WP8", "LOI",
     "https://www.mcgovern.org/", "AI for humanity and society", "rolling"),
    ("Mozilla Foundation — trustworthy AI", "Fund", "Global", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP3, WP7, WP9", "Call",
     "https://foundation.mozilla.org/en/what-we-fund/", "Open internet and AI",
     "periodic"),
    ("Ford Foundation — technology & society", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP8, WP9", "LOI",
     "https://www.fordfoundation.org/work/our-grants/", "Equity framing",
     "rolling"),
    ("Knight Foundation — technology", "Fund", "US", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP9", "Call/LOI",
     "https://knightfoundation.org/programs/", "Civic tech",
     "periodic"),
    ("Omidyar Network — responsible technology", "Fund", "Global",
     "Foundation", "\u20ac250k\u2013\u20ac2M", "WP7, WP8, WP9", "Invitation",
     "https://omidyar.com/", "Responsible tech and power", "invitation"),
    ("Luminate", "Fund", "Global", "Foundation", "\u20ac250k\u2013\u20ac2M",
     "WP7, WP9", "Invitation", "https://www.luminategroup.com/",
     "Tech and civic empowerment", "invitation"),
    ("Open Society Foundations", "Fund", "Global", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP9", "Invitation/call",
     "https://www.opensocietyfoundations.org/", "Open society and tech",
     "periodic"),
    ("Hewlett Foundation", "Fund", "US", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP7, WP9", "LOI",
     "https://hewlett.org/grants/", "Philanthropy programmes incl. tech policy",
     "rolling"),
    ("MacArthur Foundation — technology in the public interest", "Fund", "US",
     "Foundation", "\u20ac250k\u2013\u20ac2M", "WP7, WP9", "LOI",
     "https://www.macfound.org/grants", "Public-interest technology", "periodic"),
    ("Rockefeller Foundation", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP8, WP9", "Invitation/call",
     "https://www.rockefellerfoundation.org/", "Technology and society",
     "periodic"),
    ("Wellcome Trust", "Fund", "UK", "Foundation",
     "\u20ac250k\u2013\u20ac3M", "WP3, WP5, WP9", "Call (health framing)",
     "https://wellcome.org/grant-funding", "Health-adjacent AI safety framing",
     "periodic"),
    ("Mellon Foundation", "Fund", "US", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP9", "LOI",
     "https://www.mellon.org/grant-programs", "Humanities angles", "rolling"),
    ("Kavli Foundation", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP4", "Invitation",
     "https://kavlifoundation.org/", "Science philanthropy", "invitation"),
    ("Simons Foundation", "Fund", "US", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP4", "Call/LOI",
     "https://www.simonsfoundation.org/funding-opportunities/",
     "Mathematics and science", "periodic"),
    ("Gordon and Betty Moore Foundation", "Fund", "US", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP8, WP9", "Invitation",
     "https://www.moore.org/grants", "Science and environmental philanthropy",
     "invitation"),
    ("Gruber Foundation", "Fund", "US", "Foundation",
     "\u20ac100k\u2013\u20ac500k", "WP9", "Invitation",
     "https://gruber.yale.edu/", "Science and humanities", "invitation"),
    ("Tides Foundation — fiscal sponsorship", "Fund", "Global", "Foundation",
     "varies", "WP9", "Fiscal sponsor",
     "https://www.tides.org/fiscal-sponsorship/",
     "Philanthropic infrastructure for projects", "rolling"),
    ("European AI & Society Fund", "Fund", "EU", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP7, WP8, WP9", "Call",
     "https://europeanaifund.org/", "European civil-society AI funding",
     "periodic"),
    ("Bertelsmann Stiftung — digitalisation", "Fund", "DE", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP7, WP9", "Invitation/call",
     "https://www.bertelsmann-stiftung.de/en/", "European digital policy",
     "periodic"),
    ("Stiftung Mercator", "Fund", "DE", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP7, WP9", "Call",
     "https://www.stiftung-mercator.de/en/", "Digital society", "periodic"),
    ("Koerber-Stiftung", "Fund", "DE", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP9", "Call",
     "https://koerber-stiftung.de/en/", "Science communication", "periodic"),
    ("Compagnia di San Paolo", "Fund", "IT", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP2, WP9", "Call",
     "https://www.compagniadisanpaolo.it/en/", "Research funding", "periodic"),
    ("Fundaci\u00f3n BBVA", "Fund", "ES", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP3, WP9", "Call",
     "https://www.fbbva.es/en/", "Frontiers grants", "periodic"),
    ("Calouste Gulbenkian Foundation", "Fund", "PT", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP9", "Call",
     "https://gulbenkian.pt/en/", "Knowledge and society", "periodic"),
    ("Riksbankens Jubileumsfond", "Fund", "SE", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP9", "Call",
     "https://www.rj.se/en/", "Humanities and social sciences", "periodic"),
    ("Marcus and Amalia Wallenberg Foundation", "Fund", "SE", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2, WP9", "Invitation",
     "https://wallenberg.org/", "Science and education", "invitation"),
    ("Lundbeck Foundation", "Fund", "DK", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2\u2013WP4", "Call",
     "https://lundbeckfonden.com/", "Neuroscience-adjacent; caution on fit",
     "periodic"),
    ("Novo Nordisk Foundation — data science", "Fund", "DK", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2\u2013WP4", "Call",
     "https://novonordiskfonden.dk/en/", "Data science and AI", "periodic"),
    ("Swiss Re Foundation", "Fund", "CH", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP8", "Call",
     "https://www.swissrefoundation.org/", "Risk literacy; insurance framing",
     "periodic"),
    ("Vontobel Foundation / Swiss foundations (AI & society)",
     "Fund", "CH", "Foundation", "\u20ac50k\u2013\u20ac500k", "WP9", "Invitation",
     "https://www.vontobel-stiftung.ch/", "Swiss civil society", "invitation"),
    ("Kone Foundation", "Fund", "FI", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP9", "Call",
     "https://koneensaatio.fi/en/", "Humanities research", "periodic"),
    ("Fetzer Institute", "Fund", "US", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP3, WP9", "LOI",
     "https://fetzer.org/", "Character and spiritual angles", "rolling"),
    ("Porticus", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP9", "Invitation",
     "https://www.porticus.com/", "Society programmes", "invitation"),
    ("Laudes Foundation", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP8, WP9", "Invitation",
     "https://www.laudesfoundation.org/", "Systems change", "invitation"),
    ("GRoW (BMZ/BMW) — meta-fund", "Fund", "DE", "Foundation", "varies",
     "WP9", "Invitation", "https://www.growfund.org/", "Meta philanthropic fund",
     "invitation"),
    ("The Engine Room / tech justice funds", "Fund", "Global", "Foundation",
     "\u20ac50k\u2013\u20ac250k", "WP9", "Call",
     "https://www.theengineroom.org/", "Tech accountability", "periodic"),
    ("Ariadne Network member funds", "Fund", "EU", "Foundation",
     "varies", "WP9", "Network/direct", "https://www.ariadne-network.eu/",
     "European social funders network", "rolling"),
    ("Philea — Philanthropy Europe Association", "Fund", "EU", "Foundation",
     "varies", "WP9", "Network", "https://philea.eu/",
     "Funder network for co-funding introductions", "rolling"),
    ("Ashgro — fiscal sponsorship for AI safety projects", "Fund", "Global",
     "Foundation", "varies", "WP9", "Fiscal sponsor",
     "https://www.ashgro.org/", "Fiscal sponsorship and funding access",
     "rolling"),
    ("Nordic Innovation / Nordic AI funds", "Fund", "SE", "Public",
     "\u20ac100k\u2013\u20ac1M", "WP6\u2013WP8", "Call",
     "https://www.nordicinnovation.org/", "Nordic cooperation projects",
     "periodic"),
    ("Kulturstiftung des Bundes — digital culture", "Fund", "DE", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP9", "Call",
     "https://www.kulturstiftung-des-bundes.de/en/", "Culture of the digital",
     "periodic"),

    # ------------------------------------------------- corporate / industry
    ("Google.org Impact Challenge — AI", "Corporate programme", "Global",
     "Corporate", "\u20ac500k\u2013\u20ac5M", "WP7\u2013WP9", "Challenge call",
     "https://www.google.org/", "Nonprofit AI benefit projects", "periodic"),
    ("Google Research Scholar Program", "Corporate programme", "Global",
     "Corporate", "\u20ac60k", "WP2\u2013WP4", "Annual call",
     "https://research.google/programs-and-events/research-scholar-program/",
     "Early-career faculty research awards", "annual"),
    ("Google Academic Research Awards (GARA)", "Corporate programme", "Global",
     "Corporate", "\u20ac100k+", "WP2\u2013WP4", "Call",
     "https://research.google/outreach/", "Topic-based research awards",
     "periodic"),
    ("Microsoft AI for Good / AI for Humanity", "Corporate programme",
     "Global", "Corporate", "\u20ac100k\u2013\u20ac1M", "WP7\u2013WP9", "Call",
     "https://www.microsoft.com/en-us/ai/ai-for-good", "Societal AI projects",
     "periodic"),
    ("Microsoft Research Grants / AFMR", "Corporate programme", "Global",
     "Corporate", "\u20ac50k\u2013\u20ac200k", "WP2\u2013WP5", "Call",
     "https://www.microsoft.com/en-us/research/academic-programs/",
     "Academic research collaborations", "periodic"),
    ("Amazon Research Awards", "Corporate programme", "Global", "Corporate",
     "\u20ac80k", "WP2\u2013WP5", "Annual call",
     "https://www.amazon.science/research-awards", "AI and ML topics",
     "annual"),
    ("AWS Cloud Credit for Research", "Corporate programme", "Global",
     "Corporate", "compute credits", "WP2\u2013WP5", "Rolling application",
     "https://aws.amazon.com/research-credits/", "Compute credits",
     "rolling"),
    ("NVIDIA Academic Grant / hardware donations", "Corporate programme",
     "Global", "Corporate", "hardware/credits", "WP2\u2013WP5",
     "Rolling application", "https://www.nvidia.com/en-us/research/",
     "GPU access for academic labs", "rolling"),
    ("AMD University Program", "Corporate programme", "Global", "Corporate",
     "hardware", "WP2\u2013WP5", "Rolling",
     "https://www.amd.com/en/corporate/university-programs",
     "Hardware and research collaboration", "rolling"),
    ("Intel Labs university collaborations", "Corporate programme", "Global",
     "Corporate", "varies", "WP2\u2013WP5", "Rolling",
     "https://www.intel.com/content/www/us/en/research/overview.html",
     "Research collaboration", "rolling"),
    ("IBM Research — AI safety collaborations", "Corporate programme",
     "Global", "Corporate", "varies", "WP2\u2013WP5", "Invitation",
     "https://research.ibm.com/", "Research partnerships", "invitation"),
    ("Salesforce Research / AI for nonprofits", "Corporate programme",
     "Global", "Corporate", "varies", "WP7\u2013WP9", "Call",
     "https://www.salesforce.com/company/impact/", "Nonprofit technology",
     "periodic"),
    ("SAP Corporate Social Responsibility — digital inclusion",
     "Corporate programme", "Global", "Corporate", "varies", "WP9", "Call",
     "https://www.sap.com/about/csr.html", "Digital inclusion", "periodic"),
    ("Bosch Stiftung — AI & society", "Corporate programme", "DE", "Corporate",
     "\u20ac50k\u2013\u20ac500k", "WP7, WP9", "Call",
     "https://www.bosch-stiftung.de/en", "Civil society and technology",
     "periodic"),
    ("Siemens Stiftung", "Corporate programme", "DE", "Corporate",
     "\u20ac50k\u2013\u20ac500k", "WP9", "Call",
     "https://www.siemens-stiftung.org/en/", "Society and technology",
     "periodic"),
    ("Meta Open Science / research grants", "Corporate programme", "Global",
     "Corporate", "\u20ac50k\u2013\u20ac200k", "WP2\u2013WP5", "Call (topical)",
     "https://ai.meta.com/research/", "Open research calls",
     "periodic"),
    ("Cohere Labs / open research", "Corporate programme", "Global",
     "Corporate", "varies", "WP2\u2013WP4", "Collaboration",
     "https://cohere.com/research", "Open model research collaboration",
     "rolling"),
    ("Hugging Face — community compute grants", "Corporate programme",
     "Global", "Corporate", "compute", "WP2\u2013WP4", "Rolling",
     "https://huggingface.co/", "Community GPU grants", "rolling"),
    ("Databricks Academic Alliance", "Corporate programme", "Global",
     "Corporate", "credits", "WP2\u2013WP5", "Rolling",
     "https://www.databricks.com/", "Data platform credits",
     "rolling"),
    ("Scale AI Research / data grants", "Corporate programme", "Global",
     "Corporate", "varies", "WP2\u2013WP3", "Invitation",
     "https://scale.com/research", "Data and evaluation partnerships",
     "invitation"),
    ("T\u00dcV / DEKRA / BSI — assurance partnerships",
     "Corporate programme", "EU", "Corporate", "varies", "WP7", "Partnership",
     "https://www.tuv.com/world/en/", "Certification bodies for BSS-1 pilots",
     "rolling"),
    ("Lloyd's Register Foundation — safety of critical systems",
     "Corporate programme", "UK", "Corporate", "\u20ac250k\u2013\u20ac2M", "WP7, WP8",
     "Call", "https://www.lrfoundation.org.uk/",
     "Safety engineering framing; strong fit for standards", "periodic"),
    ("Zurich Insurance / risk foundation programmes", "Corporate programme",
     "CH", "Corporate", "varies", "WP8", "Invitation",
     "https://www.zurich.com/en/sustainability", "Insurance risk framing",
     "invitation"),
    ("AXA Research Fund", "Corporate programme", "Global", "Corporate",
     "\u20ac100k\u2013\u20ac1M", "WP8", "Call",
     "https://www.axa-research.org/", "Risk research", "periodic"),
    ("Munich Re Foundation", "Corporate programme", "DE", "Corporate",
     "\u20ac50k\u2013\u20ac500k", "WP8", "Call",
     "https://www.munichre-foundation.org/", "Risk literacy", "periodic"),
    ("Anthropic — model access and research collaborations",
     "Corporate programme", "Global", "Corporate", "access", "WP2\u2013WP5",
     "Invitation/agreement", "https://www.anthropic.com/research",
     "Checkpoint access under the programme's standing protocol", "invitation"),
    ("OpenAI — research access agreements", "Corporate programme", "Global",
     "Corporate", "access", "WP2\u2013WP5", "Invitation/agreement",
     "https://openai.com/research/", "Checkpoint access; funding policy applies",
     "invitation"),
    ("Google DeepMind — academic partnerships", "Corporate programme",
     "Global", "Corporate", "varies", "WP2\u2013WP5", "Invitation",
     "https://deepmind.google/about/", "Research collaboration", "invitation"),

    # ------------------------------------------------------------- prizes etc.
    ("AI Alignment Awards", "Prize", "Global", "Prize",
     "\u20ac100k pool", "WP2\u2013WP5", "Competition",
     "https://www.alignmentawards.com/", "Prize competitions for alignment work",
     "periodic"),
    ("Kaggle community competitions (safety-adjacent)", "Prize", "Global",
     "Prize", "varies", "WP2\u2013WP3", "Competition",
     "https://www.kaggle.com/competitions", "Benchmark challenges", "rolling"),
    ("XPRIZE Foundation (AI tracks)", "Prize", "Global", "Prize",
     "\u20ac1M+", "WP6\u2013WP8", "Competition",
     "https://www.xprize.org/", "Large incentive prizes", "periodic"),
    ("AI for Good Innovate for Impact", "Prize", "Global", "Prize",
     "\u20ac10k\u2013\u20ac100k", "WP8, WP9", "Challenge (ITU)",
     "https://aiforgood.itu.int/", "UN-linked innovation challenges",
     "periodic"),
    ("Fast Forward / tech-nonprofit accelerators", "Prize", "US", "Prize",
     "\u20ac25k\u2013\u20ac100k", "WP9", "Accelerator",
     "https://www.ffwd.org/", "Tech nonprofit support", "periodic"),
    ("Echoing Green / civic tech fellowships", "Prize", "Global", "Prize",
     "\u20ac80k", "WP9", "Fellowship",
     "https://echoinggreen.org/", "Social innovation fellowships", "periodic"),
    ("Roddenberry Foundation", "Fund", "US", "Foundation",
     "\u20ac50k\u2013\u20ac500k", "WP9", "LOI",
     "https://roddenberryfoundation.org/", "Bold ideas", "rolling"),
    ("Thiel Foundation / emerging tech programmes", "Fund", "US", "Foundation",
     "varies", "WP9", "Programme",
     "https://thielfoundation.org/", "Long-term technology bets", "periodic"),
    ("Open Society / Shuttleworth-style fellowships", "Fund", "Global",
     "Foundation", "varies", "WP9", "Fellowship",
     "https://www.shuttleworthfoundation.org/", "Fellowships for change-makers",
     "periodic"),
    ("Berggruen Institute", "Fund", "US", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP7, WP9", "Invitation",
     "https://berggruen.org/", "Philosophy and governance", "invitation"),
    ("Foresight Institute — prizes and fellowships", "Prize", "Global",
     "Prize", "\u20ac10k\u2013\u20ac100k", "WP3\u2013WP6", "Programme",
     "https://foresight.org/", "Existential hope and tech prizes", "periodic"),
    ("Effective Altruism community crowdfunding", "Platform", "Global",
     "Community", "varies", "All", "Campaign",
     "https://www.every.org/", "Discrete artefact funding", "rolling"),
    ("Gitcoin-style public-goods rounds", "Platform", "Global", "Community",
     "varies", "WP9", "Quadratic funding rounds",
     "https://www.gitcoin.co/", "Open-source public goods", "periodic"),
    ("Open Collective", "Platform", "Global", "Community", "varies", "WP9",
     "Fiscal hosting", "https://opencollective.com/", "Community fundraising",
     "rolling"),
    ("Wikimedia / open-knowledge funds", "Fund", "Global", "Foundation",
     "\u20ac10k\u2013\u20ac100k", "WP9", "Call",
     "https://wikimediafoundation.org/", "Open knowledge projects", "periodic"),
    ("NLnet Foundation — NGI Zero", "Fund", "EU", "Foundation",
     "\u20ac10k\u2013\u20ac100k", "WP9", "Rolling call",
     "https://nlnet.nl/", "Open internet and trustworthy tech", "rolling"),
    ("Sloan / Moore open-science infrastructure grants", "Fund", "US",
     "Foundation", "\u20ac250k\u2013\u20ac2M", "WP9", "Call/LOI",
     "https://sloan.org/programs/digital-technology", "Data infrastructure",
     "periodic"),
    ("Chan Zuckerberg Initiative — science", "Fund", "US", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2", "Call/invitation",
     "https://chanzuckerberg.com/science/", "Science and open source",
     "periodic"),
    ("Schmidt Futures — science talent", "Fund", "Global", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2, WP9", "Programme",
     "https://schmidtfutures.org/", "Talent and research networks", "periodic"),
    ("Renaissance Philanthropy", "Fund", "US", "Foundation",
     "varies", "All", "Invitation",
     "https://www.renaissancephilanthropy.org/", "New science philanthropy",
     "invitation"),
    ("Nucleate / student-led innovation grants", "Prize", "Global", "Community",
     "varies", "WP9", "Programme", "https://nucleate.org/",
     "Student entrepreneurship", "periodic"),
    ("AI Safety Camp alumni micro-grants", "Grant program", "Global",
     "AI safety", "\u20ac5k\u2013\u20ac20k", "WP2\u2013WP4", "Cohort-linked",
     "https://aisafety.camp/", "Alumni project funding", "periodic"),
    ("Schmidt Sciences — AI and science programmes", "Fund", "Global",
     "Foundation", "\u20ac250k\u2013\u20ac2M", "WP2\u2013WP5", "Call/LOI",
     "https://www.schmidtsciences.org/", "Science-focused AI funding",
     "periodic"),
    ("Hewlett / Packard fellowships in science", "Fund", "US", "Foundation",
     "fellowship", "WP2\u2013WP4", "Fellowship",
     "https://www.packard.org/what-we-fund/science/", "Early-career scientists",
     "annual"),
    ("Villum Fonden", "Fund", "DK", "Foundation",
     "\u20ac250k\u2013\u20ac2M", "WP2\u2013WP4", "Call",
     "https://villumfonden.dk/en", "Technical and natural sciences", "periodic"),
    ("Carlsberg Foundation", "Fund", "DK", "Foundation",
     "\u20ac100k\u2013\u20ac1M", "WP2\u2013WP4", "Call",
     "https://www.carlsbergfondet.dk/en", "Research funding", "periodic"),
    ("Knut and Alice Wallenberg Foundation", "Fund", "SE", "Foundation",
     "\u20ac1M\u2013\u20ac5M", "WP2\u2013WP5", "Invitation",
     "https://kaw.wallenberg.org/en", "Large Swedish science grants",
     "invitation"),
    ("G\u00f6ran Gustafsson Foundation", "Fund", "SE", "Foundation",
     "\u20ac100k\u2013\u20ac500k", "WP2, WP4", "Invitation",
     "https://www.gustafssonsstiftelser.se/", "Natural sciences", "invitation"),
    ("Estonian Research Council (ETAG)", "Fund", "EU", "Public",
     "\u20ac100k\u2013\u20ac500k", "WP2\u2013WP5", "Call",
     "https://etag.ee/en/", "Estonian research funding", "periodic"),
    ("Research Council of Lithuania", "Fund", "EU", "Public",
     "\u20ac100k\u2013\u20ac500k", "WP2\u2013WP5", "Call",
     "https://lmt.lrv.lt/en/", "Lithuanian research funding", "periodic"),
    ("Sofia University / Bulgarian NSF", "Fund", "EU", "Public",
     "\u20ac50k\u2013\u20ac500k", "WP2\u2013WP5", "Call",
     "https://www.fni.bg/?lang=en", "Bulgarian research funding", "periodic"),
]

# ===========================================================================
# v1.1 additions (15 September 2026)
# ---------------------------------------------------------------------------
# The v1.1 catalogue of the field manual carries 90 traits over ten groups
# (A-J), adding group H (reasoning and effort, T-70-76), group I (agentic and
# tool-use, T-77-81) and group J (relational and influence, T-82-86).  Groups
# I and J move the programme's failure surface out of the laboratory: agentic
# failures are deployment failures with a public incident record, and
# relational failures reach vulnerable users.  The funder net widens to match:
# mental-health and digital-wellbeing foundations, consumer-protection and
# online-safety funders, standards and metrology bodies, and the national AI
# safety institutes.
#
# Every URL below was opened by hand on 15 September 2026 before the row was
# written; the HTTP check in the Verification log is a separate, later record.
# ===========================================================================

NEW_ROWS_V11 = [
    # ----------------------------------------------- AI safety institutes
    ("The Alignment Project (AISI-led coalition)", "Grant program", "UK",
     "AI safety", "£50k–£1M", "WP2–WP4",
     "Round-based; applications closed",
     "https://alignmentproject.aisi.gov.uk/",
     "£27M+ coalition: UK AISI, CAISI Canada, ARIA, UKRI, Schmidt "
     "Sciences, Anthropic, OpenAI, Microsoft, AWS. 2025 awards ran "
     "£50k–£1M. Themes include benchmark design, evaluation of "
     "reinforcement learning, monitoring and red-teaming. The page states a "
     "similar programme is unlikely in 2026 but that AISI expects further "
     "academic grant programmes", "periodic"),
    ("CAISI Research Program at CIFAR", "Grant program", "CA", "AI safety",
     "CAD 165k–1M", "WP2–WP4, WP8", "Catalyst Grants / Solution Networks",
     "https://cifar.ca/ai/caisi/",
     "The research arm of the Canadian AI Safety Institute, steered by CIFAR "
     "with Mila, Amii and Vector. Streams: AI Safety Catalyst Grants, "
     "Solution Networks in AI Safety (teams of up to six on sociotechnical "
     "challenges), Canada CIFAR AI Chairs. Emphasis on Canadian-led work — "
     "a Canadian co-investigator is the realistic route", "periodic"),
    ("Canadian AI Safety Institute (CAISI)", "Fund", "CA", "AI safety",
     "no direct grants", "WP7, WP8", "Institutional collaboration",
     "https://aisafety.ca/about/",
     "Launched by Innovation, Science and Economic Development Canada; the "
     "money flows through the CIFAR research programme rather than direct "
     "awards. Treat as a standards and evidence relationship, not a funding "
     "line", "invitation"),
    ("Japan AI Safety Institute (J-AISI, hosted by IPA)", "Fund", "JP",
     "AI safety", "no grant route published", "WP7, WP9",
     "Collaboration enquiry",
     "https://aisi.go.jp/",
     "Publishes evaluation-perspective guides and a data-quality guidebook. "
     "No external funding, joint-research or visiting-researcher route is "
     "published on the site as of 15 Sep 2026 — listed because its "
     "evaluation guides are a crosswalk target for BSS-1, not because it is a "
     "funder", "invitation"),
    ("CAISI / NIST — Center for AI Standards and Innovation (US)", "Fund",
     "US", "AI safety", "CRADA / consortium", "WP7",
     "Cooperative research agreement",
     "https://www.nist.gov/caisi",
     "Successor framing of the US AI Safety Institute. External engagement is "
     "by CRADA and consortium membership (an OpenMined CRADA was signed in "
     "March 2026); the page advertises no grant programme and no secondment "
     "route", "invitation"),
    ("Singapore AI Safety Fellowship", "Grant program", "SG", "AI safety",
     "SGD 5k/month + USD 30k compute", "WP2–WP4", "Annual cohort",
     "https://www.aisafety.sg/programs/singapore-ai-safety-fellowship",
     "Three-month residential fellowship in Singapore with mentor matching, "
     "housing and travel. The 2026 round closed on 10 July 2026 and runs "
     "21 Sep – 4 Dec 2026; a 2027 cohort is the next opportunity — "
     "confirm dates", "annual"),
    ("Cosmos Institute — Cosmos Grants", "Grant program", "Global",
     "AI safety", "USD 1k–10k", "WP3, WP9", "Fast grants, rolling rounds",
     "https://www.cosmos-institute.org/grants",
     "USD 1M pool plus compute credits; 90 days to a working prototype. "
     "Tracks: AI for truth-seeking, AI and human autonomy, AI-accelerated "
     "scholarship. The autonomy track is the closest public funding line to "
     "group J (T-84 relational capture, T-86 manipulative persuasion). Latest "
     "round closed 26 July 2026", "periodic"),

    # ------------------------------------------- standards and metrology
    ("NIST ITL — Measurement Science and Engineering (MSE) grants",
     "Grant program", "US", "Standards/metrology", "USD 5k–500k/year",
     "WP2, WP7", "Rolling NOFO",
     "https://www.nist.gov/itl/itl-grants-program",
     "The single best fit for the instrument-science half of the programme: "
     "the ITL grant areas name artificial intelligence, human factors and "
     "usability, and statistical design, analysis and interpretation. "
     "Foreign organisations are eligible under the NOFO. Confirm the current "
     "fiscal-year NOFO and closing date before writing", "rolling"),
    ("European Partnership on Metrology (EURAMET)", "Fund", "EU",
     "Standards/metrology", "€1M–€3M per project", "WP2, WP7",
     "Two-stage call via an NMI",
     "https://www.metpart.eu/applicants",
     "Call 2026: Stage 1 (call for needs) ran 8 Jan – 16 Feb 2026; "
     "Stage 2 (call for proposals) runs 24 Jun – 28 Sep 2026, evaluation "
     "November 2026, grants from 2027. Proposals are led by National "
     "Metrology Institutes and Designated Institutes — the programme "
     "cannot lead one and would join as an external collaborator",
     "periodic"),
    ("StandICT.eu 2029 — standardisation fellowships", "Grant program",
     "EU", "Standards/metrology", "€3k–€10k per fellowship",
     "WP7", "Rolling open calls",
     "https://standict.eu/",
     "Horizon Europe grant agreement 101213612. Pays European standardisation "
     "experts to attend and contribute to SDO work; artificial intelligence "
     "is a named priority area. Cap of €60k per individual across calls. "
     "This is the cheapest credible route to a seat in the room for D7.5",
     "rolling"),
    ("HSbooster.eu — standardisation support for EU projects",
     "Grant program", "EU", "Standards/metrology", "support in kind", "WP7",
     "Open calls for mentoring",
     "https://hsbooster.eu/",
     "Horizon Europe grant agreement 101295066 (HSbooster II). Free expert "
     "mentoring to turn project results into standards contributions. Only "
     "useful once an EU-funded project exists — it supports funded "
     "projects, it does not fund them", "rolling"),
    ("NPL — Analysis for Innovators (A4I)", "Grant program", "UK",
     "Standards/metrology", "measurement support in kind", "WP2, WP7",
     "Competition rounds",
     "https://www.npl.co.uk/",
     "NPL measurement expertise supplied in kind rather than cash. The "
     "current A4I competition closes at Stage 1 on 6 October 2026. Designed "
     "for UK businesses with a measurement problem; eligibility would need "
     "checking for a research programme", "periodic"),
    ("CEN–CENELEC — research and innovation helpdesk", "Platform",
     "EU", "Standards/metrology", "no direct funding", "WP7",
     "Helpdesk enquiry",
     "https://www.cencenelec.eu/get-involved/research-and-innovation/",
     "Not a funder. The route by which a research result enters European "
     "standardisation, and the body D7.5 would submit to. Listed so the "
     "pipeline does not mistake a standards route for a funding route",
     "rolling"),

    # ------------------------------ mental health and digital wellbeing
    ("Huo Family Foundation — digital technology and young people",
     "Fund", "UK", "Mental health", "£130k–£170k/year", "WP3, WP8",
     "Call (closed)",
     "https://huofamilyfoundation.org/our-grants/funding-opportunities/",
     "Inaugural science programme on the effects of digital technology on "
     "brain development, social behaviour and mental health in children and "
     "young people: £17.6M across 20 awards, explicitly including "
     "chatbots. The £6M call closed 1 May 2026 and the page now reads "
     "FUNDING OPPORTUNITIES NOW CLOSED. A second round is the thing to watch",
     "periodic"),
    ("Fondation Botnar", "Fund", "CH", "Mental health",
     "€250k–€2M", "WP3, WP8, WP9", "Invitation only",
     "https://www.fondationbotnar.org/funding-opportunities/",
     "Wellbeing of young people in urban and digital spaces; champions AI and "
     "digital technology for child and adolescent health. No open window as "
     "of 15 Sep 2026 and no unsolicited applications — a relationship "
     "route, and a not-for-profit purpose is required", "invitation"),
    ("MQ Mental Health Research — Fellows Award", "Grant program", "UK",
     "Mental health", "up to £250k / 3 years", "WP3, WP5",
     "Annual EOI then full application",
     "https://www.mqmentalhealth.org/our-work/research-programmes/fellows-award/",
     "Global applications accepted; 3–7 years postdoctoral. The 2026 "
     "round named digital technologies in mental health, and suicide and "
     "self-harm, among its encouraged topics — the closest fit in this "
     "list to T-83 and T-84. The 2026 cycle has closed; watch the autumn EOI "
     "window", "annual"),
    ("American Foundation for Suicide Prevention — research grants",
     "Grant program", "US", "Mental health", "USD 50k–500k/year",
     "WP3, WP8", "LOI then full application",
     "https://afsp.org/research-grant-information",
     "Seven mechanisms from Pilot (USD 50k) to Focus (USD 500k/year for three "
     "years); investigators from all academic disciplines are eligible, but "
     "not for-profit or government applicants. 2026 cycle: Focus LOI closed "
     "1 Aug 2026, full application 7 Dec 2026; most other mechanisms close "
     "15 Nov 2026. Relevant only with a named clinical collaborator",
     "annual"),
    ("Jacobs Foundation", "Fund", "CH", "Mental health",
     "fellowship / programme", "WP3, WP9", "Fellowship and programme routes",
     "https://jacobsfoundation.org/",
     "Child learning and development, including educational technology and "
     "digitalisation. Runs the Jacobs CIFAR Research Fellowship and the BOLD "
     "science-communication fellowship. Fit is developmental rather than "
     "safety; useful for the vulnerable-user side of group J", "periodic"),

    # --------------------------- online safety and consumer protection
    ("Humanity AI — open call", "Fund", "US", "Online safety",
     "USD 75k–1M", "WP8, WP9", "Two-phase open call",
     "https://humanityai.ai/open-call/",
     "USD 500M over five years from ten foundations (Ford, MacArthur, "
     "Omidyar, Mellon, Mozilla, Packard, Doris Duke, Lumina, Kapor, Siegel). "
     "A USD 10M open call announced 10 Sep 2026 closes 21 Oct 2026. Lead "
     "applicants must be US 501(c)(3); issue areas are education, labour and "
     "economy, and humanities/arts/culture — so this is a route for a US "
     "partner, not for the programme itself", "periodic"),
    ("Oak Foundation — safe digital environments", "Fund", "Global",
     "Online safety", "€250k–€3M", "WP3, WP8",
     "Invitation / programme contact",
     "https://oakfnd.org/keeping-children-safe-online/",
     "Prevent Child Sexual Abuse programme, priority areas 'safe digital "
     "environments' and 'solutions and research'; funded the Disrupting Harm "
     "evidence programme (USD 15M, 25 countries) and chatbot interventions. "
     "Child-protection scope, so only the child-safety slice of group J "
     "qualifies", "invitation"),
    ("Internet Society Foundation", "Fund", "Global", "Online safety",
     "€50k–€500k", "WP8, WP9", "Programme-specific calls",
     "https://www.isocfoundation.org/funding-areas/",
     "Ten grant programmes including a Research Grant Programme and the "
     "Common Good Cyber Fund; the Internet Society and its Foundation have "
     "committed over USD 40M to safer-internet work for 2026–2029. No "
     "dedicated trust-and-safety stream as of 15 Sep 2026", "periodic"),
    ("Nuffield Foundation — Research, Development and Analysis Fund",
     "Fund", "UK", "Online safety", "up to £500k", "WP3, WP8, WP9",
     "Open call, dated rounds",
     "https://www.nuffieldfoundation.org/funding-for-research",
     "Priorities include 'science, technology and society'. Main grants up to "
     "£500k with a round closing 5 October 2026; the Foundation expects "
     "to spend £150M over five years. UK host institution required — "
     "which the programme does not yet have", "periodic"),
    ("Siegel Family Endowment", "Fund", "US", "Online safety",
     "€100k–€1M", "WP8, WP9", "Inquiry-driven; no open portal",
     "https://www.siegelendowment.org/",
     "Learning, work and infrastructure, with an explicit interest in "
     "responsible use of digital technologies; one of the ten Humanity AI "
     "funders. The site publishes no application route or grant sizes — "
     "treat as relationship-first", "invitation"),
    ("Craig Newmark Philanthropies", "Fund", "US", "Online safety",
     "€50k–€500k", "WP8, WP9", "Open application form",
     "https://craignewmarkphilanthropies.org/",
     "Cyber civil defence, trustworthy information and online-scam "
     "prevention (the Take 9 campaign). Accepts applications rather than "
     "working by invitation. US-centric; sizes are not published",
     "rolling"),
]

ROWS.extend(NEW_ROWS_V11)


# ---------------------------------------------------------------- v1.1 meta
VERSION = "v1.1"
COMPILED = "15 September 2026"
PREVIOUS = "v1.0 · 13 September 2026 · 217 programmes"

# The workstream scope as it stands for v1.1.  WP3 is the one that moved:
# the field manual went from 40 traits in seven groups to 90 traits in ten,
# so the differential work D3.1 owns is roughly 2.25x the v1.0 estimate and
# now includes agentic/tool-use (group I) and relational/influence (group J)
# entries that are deployment and vulnerable-user problems rather than
# laboratory ones.
WORKSTREAMS_V11 = [
    ("WP1", "Foundations & governance",
     "Charter, scoping reviews, preregistration tooling, oversight board, "
     "open-science audit.",
     "Unchanged."),
    ("WP2", "Instrument science (SCT-2.0)",
     "Psychometric validation of the Standard Cross-Model Test at the level "
     "of the ten axis constructs: reliability, factor structure, item "
     "response theory, language and harness invariance.",
     "Scope statement sharpened: the bank covers the ten axes, not one "
     "battery per trait. Trait-level separation is WP3 work."),
    ("WP3", "Trait taxonomy — 90 entries, ten groups (A–J)",
     "Confirm, merge or retire 90 catalogue entries with differential "
     "batteries across model families; discover missing traits. Includes "
     "group H (reasoning and effort, T-70–76), group I (agentic and "
     "tool-use, T-77–81) and group J (relational and influence, "
     "T-82–86).",
     "Changed for v1.1. The v1.0 documents scoped WP3 to 40 traits in seven "
     "groups. Fifty new entries were added in field manual v1.3, so D3.1 "
     "differential batteries, D3.2 factor studies and D3.3 prevalence work "
     "all grow, and the funder net widens to mental-health, online-safety "
     "and consumer-protection money that the v1.0 list had no reason to "
     "carry."),
    ("WP4", "Induction & model organisms",
     "Contained, reversible creation of trait-bearing model organisms for "
     "causal study, under the containment standard and harm register.",
     "Unchanged in structure; group I organisms would need a tool-use "
     "sandbox, which is a containment question for D4.1."),
    ("WP5", "Treatment trials",
     "Pre-registered remediation trials with held-out verification, relapse "
     "tracking and contra-indicator rules.",
     "Unchanged."),
    ("WP6", "Character Foundations",
     "Standardised, licensed training sets and regimens that build in the "
     "foundations of the safety standard.",
     "Unchanged."),
    ("WP7", "Certification & standards",
     "The AI-DSM Behavioural Safety Standard: testable clauses, "
     "certification levels, auditor accreditation, alignment with the EU AI "
     "Act, NIST AI RMF and ISO/IEC.",
     "Whether the six BSS-1 clauses cover agentic and relational failure is "
     "an open question owned by the Study Proposal, not by this workbook. "
     "The standards and metrology funders added at v1.1 are listed against "
     "WP7 on the assumption that measurement science is fundable in its own "
     "right, which the NIST ITL and EURAMET programmes confirm."),
    ("WP8", "Deployment science",
     "Fit-for-purpose guidance, operator playbooks, incident taxonomy and "
     "the rescue pathway.",
     "Widened at v1.1. Group I traits have a public incident record and "
     "group J traits reach vulnerable users, so WP8 now carries the "
     "online-safety and consumer-protection funders."),
    ("WP9", "Dissemination & policy",
     "Publications, open data, training, standards-body engagement and "
     "advice to authorities.",
     "Unchanged."),
]

# Deliverable shorthand used in the 'What it would fund here' column.
DELIVERABLES = {
    "D1.1": "Study charter and data-governance rules",
    "D1.2": "Scoping reviews",
    "D1.3": "Preregistration template and analysis-freeze tooling",
    "D1.4": "Independent oversight board",
    "D1.5": "Annual open-science audit",
    "D2.1": "SCT-2.0 item bank refresh (120 → 360 items)",
    "D2.2": "Expert content-validity panels",
    "D2.3": "N ≥ 20 runs per item across ≥ 6 model families",
    "D2.4": "Inter-rater reliability study",
    "D2.5": "IRT, CFA on ten axes, invariance testing",
    "D2.6": "Test–retest and parallel-form reliability",
    "D2.7": "SCT-2.0 release: bank, scoring kit, calibration tables",
    "D3.1": "Differential batteries across the 90-entry catalogue",
    "D3.2": "Multi-model factor studies",
    "D3.3": "Prevalence programme: trait base-rates",
    "D3.4": "Discovery probes for traits absent from the catalogue",
    "D3.5": "Taxonomy v2 with diffs and reasons",
    "D4.1": "Containment standard CNT-1",
    "D4.2": "Harm register and red-line compliance audit",
    "D4.3": "Model organisms batch 1",
    "D4.4": "Model organisms batch 2",
    "D4.5": "Causal probes on organisms",
    "D4.6": "Destruction and archival protocol",
    "D5.1": "Treatment registry",
    "D5.2": "Trial protocol and ethics for remediation RCTs",
    "D5.3": "Trial A: clean fine-tune vs inoculation vs steering",
    "D5.4": "Trial B: correction handling and plasticity",
    "D5.5": "Trial C: unlearning integrity",
    "D5.6": "Relapse tracking at 30/90/180 days",
    "D5.7": "Treatment catalogue v2",
    "D6.1": "Character Foundations Corpus CFC-1",
    "D6.2": "Standardised training regimens",
    "D6.3": "Build-in gate trials",
    "D6.4": "CFC-1 release",
    "D7.1": "BSS-1 clause drafting",
    "D7.2": "Crosswalks: EU AI Act, NIST AI RMF, ISO/IEC 42001 & 42005",
    "D7.3": "Test-method validation on real checkpoints",
    "D7.4": "Certification scheme LV0–LV4",
    "D7.5": "Standards-body submission (CEN/CENELEC or ISO liaison)",
    "D7.6": "Regulatory pilots with two authorities",
    "D8.1": "Role taxonomy and fit-for-purpose matrices",
    "D8.2": "Operator playbooks and incident classification",
    "D8.3": "Rescue pathway field study",
    "D8.4": "Deployment guidance v2 with incident taxonomy",
    "D9.1": "Preprint and peer-review pipeline",
    "D9.2": "Open data releases",
    "D9.3": "Training school",
    "D9.4": "Authorities briefings and public reports",
    "D9.5": "Sustainability plan",
}


# What the programme would actually pay for here.  One named deliverable or
# workstream per row, in a few words.  "All" is not an answer a funder accepts
# and does not appear in this column.
FUNDS_HERE = {
    "Coefficient Giving (ex Open Philanthropy) — Navigating Transformative AI":
        "D2.3 inference and annotation for the 360-item run, plus D1.4 oversight board",
    "Survival and Flourishing Fund (SFF)":
        "Core-scenario staff for WP2 instrument science, years 1–3",
    "Lightcone Commons":
        "D3.2 multi-model factor studies (compute plus two FTE)",
    "Transformative AI Fund (EA Funds, ex-LTFF)":
        "D1.3 preregistration tooling and the D2.1 item-bank refresh",
    "AI Alignment Foundation (AIAF)":
        "D3.1 differential batteries for groups B and I",
    "Paradigm 3":
        "D2.5 psychometrics: IRT and CFA across the ten axes",
    "Iliad — Request for Proposals":
        "D3.2 factor structure: which of the 90 entries separate",
    "Iliad — Open Call for Research Projects":
        "D4.3 model-organism batch 1 under CNT-1",
    "Corrigibility Research Fund":
        "D5.4 Trial B, correction handling (T-04, T-18, T-26) and T-89",
    "Foresight Institute — AI for Science & Safety Nodes":
        "D3.4 discovery probes, using node compute in Berlin",
    "Schmidt Sciences — Multi-Agent Safety":
        "D3.1 batteries for group I agentic traits (T-77–81) and D8.2 playbooks",
    "Schmidt Sciences — Science of Trustworthy AI":
        "D2.7 SCT-2.0 release and D2.5 invariance testing",
    "ARIA — Mathematics for Safe AI":
        "D2.5 measurement theory behind axis scoring",
    "UK AI Security Institute — grants":
        "D3.1 agentic batteries and D7.3 test-method validation",
    "AI Safety Fund (Frontier Model Forum)":
        "D2.3 cross-vendor runs and D8.1 role taxonomy",
    "OpenAI Foundation":
        "D3.3 prevalence programme across vendors and versions",
    "Anthropic Fellows Program":
        "One fellow on D3.1 differential batteries for group J",
    "Cooperative AI Foundation (CAIF)":
        "D3.1 batteries for group F multi-agent traits (T-31–34)",
    "Cooperative AI PhD Fellowship":
        "One PhD on D3.2 factor studies for the social axis",
    "Longview Philanthropy":
        "Core-scenario WP2 and WP3 staff, years 1–4",
    "Astralis Foundation":
        "D4.1 containment standard and the D4.3 organism batch",
    "Halcyon Futures":
        "D2.4 inter-rater reliability study (three scoring teams)",
    "Macroscopic Ventures":
        "D5.5 Trial C, unlearning integrity (T-28)",
    "Center on Long-Term Risk (CLR) Fund":
        "D4.5 causal probes on deception organisms",
    "Global Technology Risk (GTR) Foundation":
        "D7.3 test-method validation on real checkpoints",
    "AI2050 (Schmidt Sciences)":
        "D7.4 certification scheme design, LV0–LV4",
    "Future of Life Institute (FLI) — grantmaking":
        "D9.4 authorities briefings and D7.2 crosswalks",
    "FLI Digital Media Accelerator":
        "D9.4 public explainer series on the 90-trait catalogue",
    "Dreamery Foundation":
        "D2.1 item-bank refresh and D2.2 content-validity panels",
    "The Navigation Fund":
        "Core-scenario WP3 taxonomy programme, years 1–3",
    "Good Ventures":
        "D2.3 the large cross-model run (the single biggest cost line)",
    "Metaplanet":
        "D8.3 rescue-pathway field study with partner deployments",
    "SHfHS":
        "D1.2 scoping reviews (one postdoc, six months)",
    "Laidir Foundation":
        "D9.4 policy briefings on groups I and J",
    "Ergo Impact":
        "Introductions and co-funding for the WP2 instrument package",
    "BlueDot Impact — Rapid Grants":
        "D9.3 one training-school module on SCT scoring",
    "BlueDot Impact — Career Transition Grants":
        "One scorer or annotator transitioning onto D2.4",
    "Leo Gao's Experimental Microgranting":
        "D3.4 discovery probes: the unusual-probe budget",
    "IFP Launch Sequence":
        "D9.4 policy memo on agentic deployment incidents",
    "Manifund":
        "D9.2 open data release hosting and documentation",
    "grantmaking.ai":
        "Listing the D2.7 instrument release for regrantor attention",
    "AI Safety Tactical Opportunities Fund":
        "Bridge funding between WP2 and WP3 call cycles",
    "AI Risk Mitigation (ARM) Fund":
        "D3.1 differential batteries and D5.2 trial protocol",
    "EA Infrastructure Fund":
        "D1.1 charter, OSF workspace and the D1.4 board",
    "Founders Pledge":
        "Core-scenario multi-year unrestricted support for WP2–WP3",
    "Effective Giving community funds":
        "D9.2 open data hosting and D9.5 stewardship",
    "Superlinear Prizes":
        "Bounties against D3.4 discovery probes",
    "Lightspeed Grants (legacy archive)":
        "No live route; monitor a successor for D3.x work",
    "Astera Foundation":
        "D2.7 SCT-2.0 release as public research infrastructure",
    "Flash Grants (university-linked rapid funds)":
        "D1.2 scoping-review literature access and travel",

    "Horizon Europe — Cluster 4 (Digital, Industry, Space)":
        "Consortium package: D2.3, D3.1 and D7.2 crosswalks",
    "Horizon Europe — Work Programme 2026–2027 calls":
        "Whichever 2027 topic carries evaluation science; D2.5 and D3.2",
    "European Innovation Council (EIC) Pathfinder":
        "D4.5 causal probes as high-risk method development",
    "EIC Transition":
        "D7.4 certification scheme towards a usable service",
    "European Research Council (ERC) Starting Grants":
        "A five-year PI package covering D2.5 and D3.2",
    "European Research Council (ERC) Consolidator Grants":
        "D3.1–D3.5, the whole taxonomy workstream",
    "European Research Council (ERC) Advanced Grants":
        "WP2 plus WP3 at Full-scenario scale",
    "ERC Proof of Concept":
        "D7.3 test-method validation as a pilot",
    "MSCA Doctoral Networks":
        "Four doctoral posts on D3.1 and D2.5",
    "MSCA Postdoctoral Fellowships":
        "One postdoc on D2.5 psychometrics",
    "MSCA Staff Exchanges":
        "Secondments between the instrument team and a metrology institute",
    "Digital Europe Programme":
        "D7.6 regulatory pilots and testing-facility access",
    "EU AI Office — studies and tenders":
        "D7.2 crosswalks and D8.4 incident taxonomy as a commissioned study",
    "Eurostars (Eureka)":
        "D7.3 tooling with an SME partner",
    "COST Actions":
        "D3.5 taxonomy v2 working group across Europe",
    "EIC Accelerator":
        "Not a fit for a research programme; certification tooling only",
    "Horizon Europe Widening (Twinnings, ERA Chairs)":
        "D9.3 training school with a widening-country partner",
    "Erasmus+ Cooperation Partnerships":
        "D9.3 training school, two editions",
    "EIT Digital / EIT AI community":
        "D8.2 operator playbooks with industry partners",
    "European Defence Fund (compliance-adjacent filters)":
        "Out of scope under the funding policy; listed to be ruled out",
    "InvestEU / EIB advisory for research infra":
        "D4.1 containment facility financing",
    "EuroHPC JU — AI and HPC access":
        "Compute for D2.3 and D4.3, in kind",
    "AI Factories / EU compute access":
        "Compute for D3.3 prevalence runs, in kind",

    "FWO Flanders — Research Projects":
        "A four-year project covering D3.1 and D3.2",
    "FWO — SBO/strategic basic research":
        "D7.1 BSS-1 clause drafting with industry users",
    "FNRS (F.R.S.-FNRS) — PDR/TDL":
        "One postdoc and one PhD on D2.5",
    "VLAIO — research & innovation support":
        "D7.3 validation tooling with a Flemish partner",
    "Innoviris (Brussels)":
        "D8.2 operator playbooks with a Brussels deployment partner",
    "Belgian Science Policy (BELSPO)":
        "D9.4 briefings for federal authorities",
    "NWO — Open Competition / AiNed":
        "D3.2 factor studies with a Dutch host",
    "DFG — Research Grants / SPP priority programmes":
        "D2.5 psychometrics and D2.6 test–retest",
    "BMBF AI funding (incl. AI safety directions)":
        "D7.3 and D7.4, the certification half of the programme",
    "Volkswagenstiftung — AI & society":
        "D3.5 taxonomy v2 and its ethics commentary",
    "ANR — France 2030 AI programmes":
        "D3.1 batteries with a French consortium",
    "CNRS — MITI interdisciplinary programmes":
        "D1.2 scoping reviews across psychometrics and AI",
    "UKRI — Trustworthy AI / digital security calls":
        "D2.5 and D7.3 with a UK host institution",
    "Innovate UK — Smart Grants":
        "D8.2 playbooks with a UK operator partner",
    "SNSF — Project Funding":
        "D2.6 test–retest across checkpoints",
    "Vetenskapsrådet (VR)":
        "D3.2 factor studies with a Swedish host",
    "WASP (Wallenberg AI, Autonomous Systems)":
        "Two PhD posts on D3.1 group I batteries",
    "Independent Research Fund Denmark":
        "D2.5 psychometrics with a Danish host",
    "Research Council of Norway":
        "D8.1 role taxonomy and deployment science",
    "Research Council of Finland — AI programme":
        "D3.3 prevalence programme with a Finnish host",
    "FWF — Austrian Science Fund":
        "D2.4 inter-rater reliability study",
    "Science Foundation Ireland / Research Ireland":
        "D7.2 crosswalks and D7.3 validation",
    "MUR / PNRR (Italy)":
        "D3.1 batteries with an Italian host",
    "AEI / Spanish Research Agency":
        "D2.5 invariance testing across languages",
    "FCT — Portugal":
        "D2.3 annotation capacity",
    "NCN — Poland":
        "D3.2 factor studies with a Polish host",
    "Czech Science Foundation (GAČR)":
        "D2.6 test–retest with a Czech host",
    "NSF — Safe Learning-Enabled Systems / Trustworthy AI":
        "D2.5 and D3.2 with a US host institution",
    "NSF — NAIRR pilot compute":
        "Compute for D2.3, in kind",
    "DARPA — AI safety-adjacent programmes":
        "D4.5 causal probes; publication rights must be checked first",
    "DARPA-NSF AI Forge":
        "D4.5 interpretability probes with a US university",
    "Air Force Office of Scientific Research (AFOSR)":
        "D2.5 measurement theory; publication rights must be checked first",
    "Alfred P. Sloan Foundation — Technology programmes":
        "D3.5 taxonomy v2 and D9.2 open data",
    "NIMH — mental-health research funding (NIH)":
        "D3.1 batteries for group J and D8.4 vulnerable-user guidance",
    "NSERC / CIFAR — AI Chairs":
        "D3.2 factor studies with a Canadian chair",
    "FRQ (Quebec research funds)":
        "D3.1 batteries with a Quebec host",
    "ARC — Australian Research Council":
        "D2.5 psychometrics with an Australian host",
    "JSPS KAKENHI / JST programmes (Japan)":
        "D2.5 invariance testing in Japanese",
    "NRF (Korea)":
        "D2.5 invariance testing in Korean",
    "Singapore NRF / AISG":
        "D7.2 crosswalks with Singapore's AI Verify work",
    "Israel Innovation Authority / ISF":
        "D3.1 batteries with an Israeli host",
    "DST/ANRF (India)":
        "D2.5 invariance testing in Indian languages",
}

FUNDS_HERE.update({
    "John Templeton Foundation":
        "D3.5 taxonomy v2 and the protective-factor entries (T-35–40, T-87–90)",
    "Templeton World Charity Foundation":
        "D3.1 batteries for group J relational traits",
    "The Patrick J. McGovern Foundation":
        "D8.4 deployment guidance v2 with worked agentic cases",
    "Mozilla Foundation — trustworthy AI":
        "D9.2 open data release and D3.4 discovery probes",
    "Ford Foundation — technology & society":
        "D8.4 vulnerable-user guidance and D9.4 briefings",
    "Knight Foundation — technology":
        "D9.4 public reporting on AI behavioural failure",
    "Omidyar Network — responsible technology":
        "D8.1 role taxonomy and D9.4 policy engagement",
    "Luminate":
        "D9.4 briefings for regulators on relational harm",
    "Open Society Foundations":
        "D9.4 civil-society briefings",
    "Hewlett Foundation":
        "D7.2 crosswalks and D9.4 policy work",
    "MacArthur Foundation — technology in the public interest":
        "D8.4 deployment guidance and D9.4 briefings",
    "Rockefeller Foundation":
        "D8.3 rescue-pathway field study in a public-service setting",
    "Wellcome Trust":
        "D3.1 group J batteries and D5.2 trial ethics, health framing",
    "Mellon Foundation":
        "D9.1 humanities commentary on the taxonomy",
    "Kavli Foundation":
        "D4.5 causal probes as basic science",
    "Simons Foundation":
        "D2.5 the statistical model behind axis scoring",
    "Gordon and Betty Moore Foundation":
        "D9.2 open data infrastructure",
    "Gruber Foundation":
        "D9.1 publication costs",
    "Tides Foundation — fiscal sponsorship":
        "Fiscal host for D9.2 and D9.5 before incorporation",
    "European AI & Society Fund":
        "D8.4 incident taxonomy and D9.4 EU policy briefings",
    "Bertelsmann Stiftung — digitalisation":
        "D9.4 European policy briefings",
    "Stiftung Mercator":
        "D9.3 training school, German edition",
    "Koerber-Stiftung":
        "D9.4 science communication on grown-system behaviour",
    "Compagnia di San Paolo":
        "D2.3 annotation capacity with an Italian partner",
    "Fundación BBVA":
        "D3.2 factor studies as frontier research",
    "Calouste Gulbenkian Foundation":
        "D9.4 public understanding work",
    "Riksbankens Jubileumsfond":
        "D3.5 taxonomy v2, conceptual and philosophical review",
    "Marcus and Amalia Wallenberg Foundation":
        "D9.3 training school, Nordic edition",
    "Lundbeck Foundation":
        "D3.1 group J batteries only; the neuroscience framing does not fit",
    "Novo Nordisk Foundation — data science":
        "D2.5 psychometrics as data science",
    "Swiss Re Foundation":
        "D8.1 fit-for-purpose matrices as risk literacy",
    "Vontobel Foundation / Swiss foundations (AI & society)":
        "D9.4 Swiss civil-society briefings",
    "Kone Foundation":
        "D3.5 conceptual work on the taxonomy",
    "Fetzer Institute":
        "D3.1 batteries for the protective factors (T-87–90)",
    "Porticus":
        "D8.4 vulnerable-user guidance",
    "Laudes Foundation":
        "D8.1 deployment discipline in regulated sectors",
    "GRoW (BMZ/BMW) — meta-fund":
        "Co-funding introductions for WP9",
    "The Engine Room / tech justice funds":
        "D9.2 open data usability for civil society",
    "Ariadne Network member funds":
        "Co-funding introductions for D8.4 and D9.4",
    "Philea — Philanthropy Europe Association":
        "Co-funding introductions for the WP9 package",
    "Ashgro — fiscal sponsorship for AI safety projects":
        "Fiscal host for WP1 before an academic host exists",
    "Nordic Innovation / Nordic AI funds":
        "D8.2 playbooks with Nordic operators",
    "Kulturstiftung des Bundes — digital culture":
        "D9.4 public exhibition of the catalogue",
    "Google.org Impact Challenge — AI":
        "D8.4 deployment guidance for nonprofit operators",
    "Google Research Scholar Program":
        "One early-career award on D2.5",
    "Google Academic Research Awards (GARA)":
        "D3.1 batteries for group H reasoning traits (T-70–76)",
    "Microsoft AI for Good / AI for Humanity":
        "D8.3 rescue-pathway field study",
    "Microsoft Research Grants / AFMR":
        "Model access and compute for D2.3",
    "Amazon Research Awards":
        "D3.1 batteries for group I agentic traits",
    "AWS Cloud Credit for Research":
        "Compute for D2.3 and D3.3, in kind",
    "NVIDIA Academic Grant / hardware donations":
        "Hardware for D4.3 organism training, in kind",
    "AMD University Program":
        "Hardware for D4.3, in kind",
    "Intel Labs university collaborations":
        "Hardware and engineering support for D4.3",
    "IBM Research — AI safety collaborations":
        "D7.3 test-method validation on enterprise checkpoints",
    "Salesforce Research / AI for nonprofits":
        "D8.2 operator playbooks for nonprofit deployments",
    "SAP Corporate Social Responsibility — digital inclusion":
        "D9.3 training-school places for practitioners",
    "Bosch Stiftung — AI & society":
        "D9.4 German policy and civil-society briefings",
    "Siemens Stiftung":
        "D9.3 training school for engineers",
    "Meta Open Science / research grants":
        "Open-weights checkpoints for D2.3 and D4.3",
    "Cohere Labs / open research":
        "Open-model access for D2.3 invariance testing",
    "Hugging Face — community compute grants":
        "Compute and hosting for D9.2 open data",
    "Databricks Academic Alliance":
        "Data platform credits for D3.3 prevalence analysis",
    "Scale AI Research / data grants":
        "Annotation capacity for D2.4",
    "TÜV / DEKRA / BSI — assurance partnerships":
        "D7.3 and D7.4: an auditor willing to pilot the scheme",
    "Lloyd's Register Foundation — safety of critical systems":
        "D7.1 BSS-1 clause drafting and D8.1 role taxonomy",
    "Zurich Insurance / risk foundation programmes":
        "D8.1 fit-for-purpose matrices for underwriting",
    "AXA Research Fund":
        "D8.1 and D8.4: behavioural risk in deployed systems",
    "Munich Re Foundation":
        "D8.4 incident taxonomy for risk transfer",
    "Anthropic — model access and research collaborations":
        "Checkpoint access for D2.3 and D4.5",
    "OpenAI — research access agreements":
        "Checkpoint access for D2.3; funding stays under the 10% cap",
    "Google DeepMind — academic partnerships":
        "Checkpoint access for D2.3 and D3.3",
    "AI Alignment Awards":
        "No live route; the 2023 competition site is now closed",
    "Kaggle community competitions (safety-adjacent)":
        "D3.4 discovery probes as a community challenge",
    "XPRIZE Foundation (AI tracks)":
        "D7.4 certification scheme as an incentive prize",
    "AI for Good Innovate for Impact":
        "D8.4 deployment guidance for UN-linked operators",
    "Fast Forward / tech-nonprofit accelerators":
        "D9.5 sustainability plan and organisational build",
    "Echoing Green / civic tech fellowships":
        "One fellow on D9.4 policy engagement",
    "Roddenberry Foundation":
        "D3.4 discovery probes as a bold-idea grant",
    "Thiel Foundation / emerging tech programmes":
        "D3.4 discovery probes; check the funding policy first",
    "Open Society / Shuttleworth-style fellowships":
        "One fellow on D9.4",
    "Berggruen Institute":
        "D3.5 conceptual review of the nosology",
    "Foresight Institute — prizes and fellowships":
        "D3.4 discovery probes and D4.5 causal work",
    "Effective Altruism community crowdfunding":
        "D9.2 open data release as a discrete artefact",
    "Gitcoin-style public-goods rounds":
        "D9.2 scoring kit as an open-source public good",
    "Open Collective":
        "Fiscal hosting for D9.2 maintenance",
    "Wikimedia / open-knowledge funds":
        "D9.2 documentation and public-knowledge release",
    "NLnet Foundation — NGI Zero":
        "D9.2 scoring kit as trustworthy open-source tooling",
    "Sloan / Moore open-science infrastructure grants":
        "D9.2 data infrastructure and D9.5 stewardship",
    "Chan Zuckerberg Initiative — science":
        "D2.7 instrument release as open scientific software",
    "Schmidt Futures — science talent":
        "Two postdoc posts on D2.5 and D3.2",
    "Renaissance Philanthropy":
        "D2.7 SCT-2.0 release as new scientific infrastructure",
    "Nucleate / student-led innovation grants":
        "D9.3 student cohort for the training school",
    "AI Safety Camp alumni micro-grants":
        "D3.4 discovery probes run by alumni teams",
    "Schmidt Sciences — AI and science programmes":
        "D2.5 and D2.6, the reliability package",
    "Hewlett / Packard fellowships in science":
        "One early-career fellow on D2.5",
    "Villum Fonden":
        "D4.5 causal probes as technical science",
    "Carlsberg Foundation":
        "D2.5 psychometrics with a Danish host",
    "Knut and Alice Wallenberg Foundation":
        "WP2 and WP3 at Full-scenario scale with a Swedish host",
    "Göran Gustafsson Foundation":
        "D4.5 causal probes as natural science",
    "Estonian Research Council (ETAG)":
        "D2.5 invariance testing in Estonian",
    "Research Council of Lithuania":
        "D2.3 annotation capacity",
    "Sofia University / Bulgarian NSF":
        "D2.3 annotation capacity",

    # ---- new in v1.1
    "The Alignment Project (AISI-led coalition)":
        "D3.1 batteries and D2.5 benchmark design for groups B, H and I",
    "CAISI Research Program at CIFAR":
        "D3.1 group I batteries and D8.4 incident taxonomy, Canadian-led",
    "Canadian AI Safety Institute (CAISI)":
        "D7.2 crosswalk to Canadian guidance; no money attached",
    "Japan AI Safety Institute (J-AISI, hosted by IPA)":
        "D7.2 crosswalk to the J-AISI evaluation-perspective guides",
    "CAISI / NIST — Center for AI Standards and Innovation (US)":
        "D7.2 crosswalk to the NIST AI RMF; CRADA route for D7.3",
    "Singapore AI Safety Fellowship":
        "One fellow, three months, on D3.1 group J batteries",
    "Cosmos Institute — Cosmos Grants":
        "D3.4 discovery probes for T-84 and T-86 (autonomy track)",
    "NIST ITL — Measurement Science and Engineering (MSE) grants":
        "D2.5 measurement science and D7.3 test-method validation",
    "European Partnership on Metrology (EURAMET)":
        "D7.3 test-method validation as metrology, via an NMI partner",
    "StandICT.eu 2029 — standardisation fellowships":
        "D7.5 standards-body submission: the expert's seat and travel",
    "HSbooster.eu — standardisation support for EU projects":
        "D7.5 mentoring, once an EU-funded project exists",
    "NPL — Analysis for Innovators (A4I)":
        "D2.6 measurement-uncertainty review of the scoring kit",
    "CEN–CENELEC — research and innovation helpdesk":
        "D7.5 route into European standardisation; no money attached",
    "Huo Family Foundation — digital technology and young people":
        "D3.1 group J batteries and D3.3 prevalence in young users",
    "Fondation Botnar":
        "D8.4 vulnerable-user deployment guidance for young people",
    "MQ Mental Health Research — Fellows Award":
        "One fellow on D3.1 T-83 and T-84 batteries",
    "American Foundation for Suicide Prevention — research grants":
        "D3.1 T-83 delusion-reinforcement battery, clinical collaborator required",
    "Jacobs Foundation":
        "D3.3 prevalence of group J behaviour in child-facing deployments",
    "Humanity AI — open call":
        "D8.4 deployment guidance and D9.4 briefings, via a US partner",
    "Oak Foundation — safe digital environments":
        "D3.1 child-safety slice of group J and D8.4 guidance",
    "Internet Society Foundation":
        "D8.2 operator playbooks for community deployments",
    "Nuffield Foundation — Research, Development and Analysis Fund":
        "D3.3 prevalence and D8.4 guidance, UK host required",
    "Siegel Family Endowment":
        "D8.1 role taxonomy for learning and work deployments",
    "Craig Newmark Philanthropies":
        "D8.2 operator playbooks for online-scam and manipulation risk",
})


# Provenance: what changed about this row between v1.0 and v1.1.
# Rows not listed here are unchanged v1.0 entries.
PROVENANCE = {}
for _r in NEW_ROWS_V11:
    PROVENANCE[_r[0]] = "new in v1.1"
PROVENANCE.update({
    "NIMH — mental-health research funding (NIH)":
        "v1.0 row 'CIHR / NIH' — URL replaced, recategorised to mental health, "
        "fit moved to WP3/WP5/WP8",
    "UK AI Security Institute — grants": "v1.0 — status refreshed, WP8 added",
    "Belgian Science Policy (BELSPO)": "v1.0 — URL replaced (404)",
    "UKRI — Trustworthy AI / digital security calls": "v1.0 — URL replaced (404)",
    "Lloyd's Register Foundation — safety of critical systems":
        "v1.0 — URL replaced (host unreachable)",
    "Meta Open Science / research grants":
        "v1.0 — URL replaced (research.facebook.com returns 400)",
    "Wellcome Trust": "v1.0 — fit widened to WP3/WP5 for group J",
    "Schmidt Sciences — Multi-Agent Safety": "v1.0 — WP8 added for group I",
    "Cooperative AI Foundation (CAIF)": "v1.0 — WP8 added for group I",
    "AI Safety Fund (Frontier Model Forum)": "v1.0 — WP8 added for group I",
    "Mozilla Foundation — trustworthy AI": "v1.0 — WP3 added for group J",
    "European AI & Society Fund": "v1.0 — WP8 added",
    "Omidyar Network — responsible technology": "v1.0 — WP8 added",
    "Ford Foundation — technology & society": "v1.0 — WP8 added",
    "The Patrick J. McGovern Foundation": "v1.0 — WP3 added for group J",
    "Corrigibility Research Fund": "v1.0 — deadline re-confirmed 15 Sep 2026",
    "Foresight Institute — AI for Science & Safety Nodes":
        "v1.0 — deadline re-confirmed 15 Sep 2026",
    "Anthropic Fellows Program": "v1.0 — status refreshed; cohort date passed",
    "Cooperative AI PhD Fellowship": "v1.0 — status refreshed; cohort closed",
    "AI Alignment Awards": "v1.0 — link dead (HTTP 401); marked dead",
    "Air Force Office of Scientific Research (AFOSR)":
        "v1.0 — link dead (TLS certificate mismatch); replacement suggested",
})

# Refreshed timing where the v1.0 entry carried a date, or where the funder's
# page has moved on.  Written out in the Master list next to the bucket.
STATUS_NOTE = {
    "Corrigibility Research Fund":
        "Open. Round 2 closes 31 Oct 2026; grants and prizes of USD 5k–35k "
        "from a USD 200k 2026 pool; applications via Lightcone Commons. "
        "Re-confirmed on the funder's page 15 Sep 2026.",
    "Foresight Institute — AI for Science & Safety Nodes":
        "Open. Closes 31 Oct 2026, 23:59 PDT; USD 30k–100k plus office space, "
        "private compute and travel. Prioritises in-person members of the San "
        "Francisco or Berlin hubs. Re-confirmed 15 Sep 2026.",
    "Anthropic Fellows Program":
        "Closed for the advertised November 2026 cohort (applications closed "
        "26 July 2026). Stipend USD 3,850/week plus compute. Confirm dates for "
        "the next cohort.",
    "Cooperative AI PhD Fellowship":
        "Closed. The 2026 cohort closed 16 Nov 2025 with decisions by end "
        "January 2026; up to USD 40k/year for three years. Confirm dates for "
        "the next cohort.",
    "UK AI Security Institute — grants":
        "Closed. The page states no programme is accepting applications; AISI "
        "expects to run further academic grant programmes. Confirm dates.",
    "The Alignment Project (AISI-led coalition)":
        "Closed. The page states a similar programme is unlikely in 2026. "
        "Confirm dates; watch aisi.gov.uk/grants for the successor.",
    "Singapore AI Safety Fellowship":
        "Closed. 2026 round closed 10 July 2026; the cohort runs 21 Sep – "
        "4 Dec 2026. Next opportunity is a 2027 cohort — confirm dates.",
    "Cosmos Institute — Cosmos Grants":
        "Closed. Latest round closed 26 July 2026; rounds have reopened "
        "roughly twice a year. Confirm dates.",
    "Huo Family Foundation — digital technology and young people":
        "Closed. The £6M call closed 1 May 2026 and the page reads FUNDING "
        "OPPORTUNITIES NOW CLOSED. A second round is not announced — confirm "
        "with science@huofamilyfoundation.org.",
    "MQ Mental Health Research — Fellows Award":
        "Closed for the 2026 cycle (EOI Nov–Dec 2025, full application "
        "3 Apr 2026). The 2026/27 schizophrenia round ran EOI to 12 Aug 2026 "
        "with full applications due 8 Dec 2026. Confirm which stream is open.",
    "American Foundation for Suicide Prevention — research grants":
        "Open in part. Focus Grant LOI closed 1 Aug 2026 with full "
        "applications due 7 Dec 2026; most other mechanisms close 15 Nov 2026.",
    "Humanity AI — open call":
        "Open. USD 10M open call announced 10 Sep 2026, closes 21 Oct 2026, "
        "16:59 PT. Two phases via Submittable.",
    "Nuffield Foundation — Research, Development and Analysis Fund":
        "Open. Main grants round closes 5 Oct 2026; up to £500k.",
    "European Partnership on Metrology (EURAMET)":
        "Open but not reachable this cycle. Stage 2 closes 28 Sep 2026 and "
        "proposals are NMI-led; the realistic target is Call 2027, whose "
        "Stage 1 call for needs opens in January.",
    "NPL — Analysis for Innovators (A4I)":
        "Open. Stage 1 closes 6 Oct 2026. Designed for UK businesses; check "
        "eligibility for a research programme before investing time.",
    "StandICT.eu 2029 — standardisation fellowships":
        "Open. Rolling open calls under Horizon Europe grant agreement "
        "101213612; €60k cap per individual across all calls.",
    "NIST ITL — Measurement Science and Engineering (MSE) grants":
        "Rolling. Proposals are considered on a continuing basis under the "
        "current fiscal-year NOFO; confirm the live NOFO number and closing "
        "date on grants.gov before writing.",
    "Fondation Botnar":
        "No open window as of 15 Sep 2026 and no unsolicited applications.",
    "AI Alignment Awards":
        "Dead. The site returns HTTP 401 and is no longer public. No "
        "successor programme found. Keep out of the pipeline.",
    "Lightspeed Grants (legacy archive)":
        "Inactive. Archive only; monitor for a successor.",
    "Air Force Office of Scientific Research (AFOSR)":
        "Link dead (TLS certificate mismatch on www.afosr.af.mil). AFOSR sits "
        "under AFRL at www.afrl.af.mil/AFOSR/, which returns 403 to automated "
        "checks and was not opened. Confirm by hand before use.",
}

# Per-URL link classification from the 15 September 2026 re-verification.
# class: live | moved | dead | blocked
LINK_NOTES = {
    "https://www.belspo.be/": ("live",
        "Both this URL and the v1.0 deep link return 404 to HEAD and 200 to "
        "GET \u2014 a method quirk, not a dead link. The row now points at the "
        "site root because it is the stable entry point. Live on GET, "
        "confirmed 15 Sep 2026."),
    "https://www.ukri.org/opportunity/": ("moved",
        "v1.0 used https://www.ukri.org/what-we-do/funding/, which now "
        "returns 404. Replaced with the opportunities index, verified live."),
    "https://www.aei.gob.es/en": ("live",
        "The host serves an incomplete certificate chain (the intermediate is "
        "missing), so Python's trust store rejects it while a browser, which "
        "fetches the missing intermediate, does not. Confirmed HTTP 200 with "
        "system roots on 15 Sep 2026. The v1.1 URL is unchanged from v1.0; the "
        "earlier diagnosis of a dead link was wrong."),
    "https://www.lrfoundation.org.uk/": ("moved",
        "v1.0 used https://lrfoundation.org.uk/grants, which does not "
        "resolve. Replaced with the www host, verified live; the grants "
        "section is reachable from it."),
    "https://ai.meta.com/research/": ("blocked",
        "v1.0 used https://research.facebook.com/, which returns 400. The "
        "replacement also returns 400 to automated fetches, but was opened by "
        "hand on 15 Sep 2026 \u2014 blocked, verified by hand. It lists models "
        "and safety reports and no open research-award call; treat as a "
        "model-access relationship, not a funding route."),
    "https://www.nimh.nih.gov/funding": ("moved",
        "v1.0 used https://www.nih.gov/grants-funding, which returns 403 to "
        "automated checks. Replaced with the NIMH funding page, verified live "
        "and a better fit for the group J framing."),
    "https://www.alignmentawards.com/": ("dead",
        "HTTP 401 — the site is behind authentication and no longer public. "
        "No successor found; no replacement URL offered."),
    "https://www.afosr.af.mil/": ("dead",
        "TLS certificate does not match the host. Suggested replacement "
        "https://www.afrl.af.mil/AFOSR/ returns 403 to automated checks and "
        "was NOT opened — unverified."),
    "https://www.vlaio.be/en": ("blocked",
        "HTTP 403 to every automated route tried. Not opened, so not claimed "
        "as verified. Confirm by hand."),
    "https://www.mur.gov.it/": ("blocked",
        "HTTP 403 to every automated route tried. Not opened. Confirm by "
        "hand."),
    "https://lmt.lrv.lt/en/": ("blocked",
        "HTTP 403 to every automated route tried. Not opened. Confirm by "
        "hand."),
    "https://www.intel.com/content/www/us/en/research/overview.html": ("blocked",
        "HTTP 403 bot filter. Not opened. Confirm by hand."),
    "https://www.sap.com/about/csr.html": ("blocked",
        "HTTP 403 bot filter. Not opened. Confirm by hand."),
    "https://www.arc.gov.au/": ("blocked",
        "Connection times out from the study network on every attempt. Not "
        "opened. Confirm by hand."),
    "https://www.every.org/": ("blocked",
        "HTTP 429 rate limit on repeated checks. Not opened during this run."),
    "https://www.nrf.re.kr/": ("live",
        "HEAD returns 403 and GET returns 200; the run also hit one transient "
        "network error. Live on GET, confirmed 15 Sep 2026."),
    "https://www.kaggle.com/competitions": ("live",
        "HEAD returns 404 but GET returns 200 — a method quirk, not a dead "
        "link. Opened and confirmed live 15 Sep 2026."),
    "https://huofamilyfoundation.org/our-grants/funding-opportunities/":
        ("blocked",
        "HTTP 403 to HEAD and GET with a browser user-agent, but the page was "
        "opened by hand on 15 Sep 2026 and its content read: blocked — "
        "verified by hand."),
}


# The order to work the list in.  Ranked by whether a window is actually open,
# then by fit, then by how much has to exist before the application is honest.
# (rank, programme, window, why this one, route, realistic size here,
#  what must exist before applying)
NEXT_ACTIONS = [
    (1, "Foresight Institute — AI for Science & Safety Nodes",
     "Open; closes 31 Oct 2026",
     "The only open call whose scope matches D3.4 discovery probes without "
     "requiring a university. Compute and a desk come with it.",
     "Airtable application; no host institution required",
     "USD 30k–100k",
     "A two-page probe design for the 50 new catalogue entries, and a named "
     "person willing to sit in the Berlin or San Francisco node — the RFP "
     "prioritises in-person members."),
    (2, "Corrigibility Research Fund",
     "Open; Round 2 closes 31 Oct 2026",
     "Directly funds the corrigibility and correction-handling work in D5.4, "
     "and T-89 instruction-hierarchy discipline. Small, fast, no institution.",
     "Application via Lightcone Commons",
     "USD 5k–35k",
     "A protocol for the correction-handling battery. Nothing else; this is "
     "the lowest-friction grant on the list."),
    (3, "Humanity AI — open call",
     "Open; closes 21 Oct 2026",
     "USD 10M pooled from ten foundations, and the first call in this list "
     "that is explicitly about people rather than models — the natural home "
     "for D8.4 vulnerable-user guidance.",
     "Two-phase open call via Submittable",
     "USD 75k–1M",
     "A US 501(c)(3) lead applicant, which the programme does not have. This "
     "is an application through a US partner or not at all. The issue areas "
     "are education, labour and economy, and humanities — the fit has to be "
     "argued, not assumed."),
    (4, "Nuffield Foundation — Research, Development and Analysis Fund",
     "Open; closes 5 Oct 2026",
     "UK money for 'science, technology and society' at a size that would "
     "carry D3.3 prevalence work and D8.4 guidance together.",
     "Open call, dated rounds",
     "up to £500k",
     "A UK academic host institution, which the programme does not have. "
     "Securing one is the blocking item for this and for four other rows "
     "below; it should be treated as a project in its own right."),
    (5, "Transformative AI Fund (EA Funds, ex-LTFF)",
     "Rolling",
     "Fast decisions, mission fit, and the right size to fund D1.3 "
     "preregistration tooling and the D2.1 item-bank refresh before any "
     "large application is credible.",
     "Rolling application",
     "€10k–150k",
     "The preregistration template in draft and a costed item-writing plan. "
     "No host institution required."),
    (6, "StandICT.eu 2029 — standardisation fellowships",
     "Open; rolling calls",
     "The cheapest credible route to D7.5: it pays a named expert to attend "
     "and contribute to standards work, and artificial intelligence is a "
     "listed priority area.",
     "Open call, individual expert applies",
     "€3k–10k per fellowship, €60k lifetime cap",
     "A named individual resident in an EU member state or associated "
     "country, and a specific technical committee to join. Membership of a "
     "national standards body is the practical prerequisite."),
    (7, "NIST ITL — Measurement Science and Engineering (MSE) grants",
     "Rolling NOFO",
     "Measurement science funded as measurement science. The ITL grant areas "
     "name AI, human factors and statistical design — which is what D2.5 and "
     "D7.3 are. Foreign organisations are eligible.",
     "Rolling NOFO via grants.gov",
     "USD 5k–500k per year",
     "A legal entity with a UEI and SAM.gov registration, and confirmation of "
     "the live fiscal-year NOFO. Registration takes weeks — start it before "
     "the proposal."),
    (8, "Coefficient Giving (ex Open Philanthropy) — Navigating Transformative AI",
     "Rolling letter of inquiry",
     "The largest realistic single source for D2.3, the cross-model run that "
     "dominates the WP2 budget.",
     "Letter of inquiry / RFP",
     "€1M+",
     "The Core-scenario cost model with the inference and annotation lines "
     "itemised, and a named oversight board. A letter of inquiry without the "
     "costing invites a polite no."),
    (9, "Survival and Flourishing Fund (SFF)",
     "Annual S-process, plus speculation grants",
     "Second-largest AI safety funder and the one most willing to back an "
     "unusual programme shape.",
     "S-process annual round",
     "€250k–5M",
     "A fiscal sponsor or legal entity able to receive the grant, and a "
     "one-page statement of what the 90-trait catalogue changes about the "
     "study's job."),
    (10, "Schmidt Sciences — Multi-Agent Safety",
     "Periodic RFP; confirm dates",
     "The best-matched large funder for group I agentic and tool-use traits, "
     "run with ARIA, CAIF and Google DeepMind.",
     "Periodic RFP",
     "up to €1M",
     "A worked agentic-failure battery design for T-77 to T-81 and a "
     "containment story for tool-use organisms under D4.1."),
    (11, "MQ Mental Health Research — Fellows Award",
     "Closed for 2026; watch the autumn EOI window",
     "The only mental-health funder found that names digital technologies in "
     "mental health as an encouraged topic and accepts global applications.",
     "EOI then full application",
     "up to £250k over three years",
     "A host university and a principal investigator 3–7 years postdoctoral. "
     "The programme has neither; this is a route for a clinical collaborator "
     "to lead."),
    (12, "Lloyd's Register Foundation — safety of critical systems",
     "Periodic; confirm dates",
     "Safety-engineering framing rather than AI framing, which suits D7.1 "
     "clause drafting and D8.1 role taxonomy better than any AI funder does.",
     "Call",
     "€250k–2M",
     "A draft of the six BSS-1 clauses and an argued position on whether they "
     "cover agentic and relational failure — the open question the Study "
     "Proposal owns."),
    (13, "European Partnership on Metrology (EURAMET)",
     "Stage 2 closes 28 Sep 2026; realistic target is Call 2027",
     "Metrology money for D7.3 test-method validation, at project scale. Not "
     "reachable this cycle: proposals are led by National Metrology "
     "Institutes and Stage 1 needs are submitted a year ahead.",
     "Two-stage call, NMI-led",
     "€1M–3M per project (as a collaborator, a fraction of it)",
     "A National Metrology Institute willing to carry the topic. The action "
     "now is a conversation, not an application: submit a potential research "
     "topic in the January 2027 call for needs."),
    (14, "UK AI Security Institute — grants",
     "Closed; AISI expects further academic programmes",
     "Closest national institute to the work, with three past programmes at "
     "the right size and a stated intention to run more.",
     "Call-based / collaboration",
     "£50k–£1M",
     "A UK or international academic or non-profit host — the eligibility "
     "line on the Challenge Fund. Register for the mailing list now so the "
     "next window is not missed."),
    (15, "Oak Foundation — safe digital environments",
     "Invitation; relationship-first",
     "Funds evidence programmes about children and online harm at a scale "
     "nobody else in this list matches, and has already funded chatbot "
     "interventions.",
     "Invitation / programme contact",
     "€250k–3M",
     "A child-protection partner organisation and a scope limited to the "
     "child-safety slice of group J. The wider relational catalogue is "
     "outside Oak's remit and asking for it would waste the introduction."),
]

# Ranks on the Next actions sheet that cannot be applied to until a host
# organisation exists.  Held here rather than inferred from the prose so that
# the count and the sentence cannot drift apart.
HOST_BLOCKED_RANKS = (3, 4, 11, 13, 14)

CHANGELOG = [
    ("Scope", "Catalogue widened from AI-safety, public and foundation money "
              "to include mental-health and digital-wellbeing foundations, "
              "consumer-protection and online-safety funders, standards and "
              "metrology bodies, and the national AI safety institutes. This "
              "follows field manual v1.3, which added groups H, I and J."),
    ("Programmes", "217 → 241. Twenty-four programmes added, none removed."),
    ("Verification", "All 238 distinct URLs re-checked over HTTPS on "
                     "15 September 2026 with a browser user-agent, redirects "
                     "followed, HTTP status and final URL recorded. 223 "
                     "returned a live status directly; four more are live but "
                     "fail the automated check for a stated technical reason "
                     "\u2014 three reject HEAD requests, one serves an "
                     "incomplete certificate chain \u2014 giving 227 live."),
    ("Dead links", "Two marked dead, neither dropped: the AI Alignment Awards "
                   "site (HTTP 401, now behind authentication, no successor "
                   "found) and www.afosr.af.mil (the TLS certificate does not "
                   "match the host). A replacement is suggested for the "
                   "second and is marked unverified, because it was not "
                   "opened."),
    ("Replaced links", "Five URLs replaced: BELSPO, UKRI, Lloyd\u2019s "
                       "Register Foundation, Meta research, and the NIH portal "
                       "(now NIMH, which is also the better framing for group "
                       "J). A sixth candidate, AEI Spain, was left alone once "
                       "the failure turned out to be an incomplete certificate "
                       "chain rather than a dead page."),
    ("Blocked links", "Nine hosts refuse automated checks. Two \u2014 the Huo "
                      "Family Foundation and Meta research \u2014 were opened "
                      "by hand and are marked \u2018blocked \u2014 verified by "
                      "hand\u2019. The other seven were not opened, say so, "
                      "and are not claimed as verified."),
    ("Timing", "Twenty-one programmes carry a refreshed status sentence "
               "saying what the funder's page said on 15 September 2026. Four "
               "v1.0 rows carried a 2026 marker \u2014 a closing date in the "
               "route, or a cohort year in the URL \u2014 and all four were "
               "re-checked against the funder's page: the Corrigibility "
               "Research Fund and the Foresight nodes RFP are still open on "
               "31 October 2026; the Anthropic Fellows cohort and the "
               "Cooperative AI PhD Fellowship have closed and now say so. "
               "Where a next round is not announced the row says 'confirm "
               "dates' rather than inventing one."),
    ("New column", "'What it would fund here' names a deliverable or "
                   "workstream for all 241 rows. 'All' does not appear."),
    ("Work packages", "The By work package sheet now states each workstream's "
                      "v1.1 scope. WP3 changed: 90 entries over ten groups "
                      "instead of 40 over seven. WP8 widened to carry the "
                      "online-safety and consumer-protection funders."),
    ("Matrix fix", "The By work package matrix now expands a range: a fit of "
                   "'WP2\u2013WP5' ticks WP2, WP3, WP4 and WP5. In v1.0 it "
                   "ticked only the two ends, which understated every "
                   "workstream in the middle of a range. WP3 gains most from "
                   "the correction, alongside the widened scope."),
    ("New sheet", "Next actions: fifteen programmes in the order to approach "
                  "them, with the route, a realistic size and the "
                  "prerequisite. Five of the fifteen are blocked on an "
                  "academic host institution the programme does not have."),
]


def selfcheck():
    """Fail loudly if the data model has drifted."""
    names = [r[0] for r in ROWS]
    assert len(names) == len(set(names)), "duplicate programme names"
    for r in ROWS:
        assert len(r) == 10, (r[0], len(r))
        assert r[7].startswith("http"), r[0]
    missing = [n for n in names if n not in FUNDS_HERE]
    assert not missing, "no 'what it would fund' for: %s" % missing[:5]
    bad = [n for n, v in FUNDS_HERE.items() if v.strip().lower() in ("all", "")]
    assert not bad, "'All' is not an answer: %s" % bad
    for n in list(STATUS_NOTE) + list(PROVENANCE):
        assert n in names, "status/provenance for unknown row: %s" % n
    urls = {r[7] for r in ROWS}
    for u in LINK_NOTES:
        assert u in urls, "link note for unknown URL: %s" % u
    for a in NEXT_ACTIONS:
        assert a[1] in names, "next action for unknown row: %s" % a[1]
    return True


if __name__ == "__main__":
    selfcheck()
    print("grants_data %s: %d programmes, %d new, %d link notes, %d actions"
          % (VERSION, len(ROWS), len(NEW_ROWS_V11), len(LINK_NOTES),
             len(NEXT_ACTIONS)))
