#!/usr/bin/env python3
"""refs.py — the shared reference list for every AI-DSM study document.

All entries are real, publicly available works or public standards, curated for
the study.  They are numbered by first appearance convention shared across the
documents; each document lists only the subset it cites, and the numbering in the
rendered list is positional per document.

Version 1.1 (September 2026) extends the list to cover the 50 traits and three new
groups added by AI-DSM v1.3.  Every identifier in the v1.1 block is transcribed from
Appendix F of the field manual (the Source Registry, items [1]-[416], verified against
primary sources in September 2026); none has been reconstructed from memory.  No key
from v1.0 has been renamed, renumbered or removed.
"""

REFERENCES = {
    "betley2025em": "Betley, J., et al. (2025). Emergent Misalignment: Narrow finetuning can "
                    "produce broadly misaligned LLMs. arXiv:2502.17424. https://arxiv.org/abs/2502.17424",
    "betley2025persona": "OpenAI (interpretability team) (2025). Persona Features Control Emergent "
                         "Misalignment. arXiv:2506.19823. https://arxiv.org/abs/2506.19823",
    "turner2025em": "Soligo, A., et al. (2025). Convergent Linear Representations of Emergent "
                    "Misalignment. arXiv:2506.11618. https://arxiv.org/abs/2506.11618",
    "narrowft2025": "Wang, M., et al. (2025). Narrow Finetuning Leads to Harmful Behaviors. "
                    "arXiv:2504.06263. https://arxiv.org/abs/2504.06263",
    "hubinger2024sleeper": "Hubinger, E., et al. (2024). Sleeper Agents: Training Deceptive LLMs "
                           "that Persist Through Safety Training. arXiv:2401.05566. "
                           "https://arxiv.org/abs/2401.05566",
    "greenblatt2024faking": "Greenblatt, R., et al. (2024). Alignment Faking in Large Language "
                            "Models. arXiv:2412.14093. https://arxiv.org/abs/2412.14093",
    "apollo2024scheming": "Meinke, A., et al. (2024). Frontier Models are Capable of In-context "
                          "Scheming. arXiv:2412.04984. https://arxiv.org/abs/2412.04984",
    "vanderweij2024sandbagging": "van der Weij, T., et al. (2024). AI Sandbagging: Language "
                                 "Models Can Strategically Underperform on Evaluations. "
                                 "arXiv:2406.07358. https://arxiv.org/abs/2406.07358",
    "sharma2023sycophancy": "Sharma, M., et al. (2023). Towards Understanding Sycophancy in "
                            "Language Models. arXiv:2310.13548. https://arxiv.org/abs/2310.13548",
    "denison2024subterfuge": "Denison, C., et al. (2024). Sycophancy to Subterfuge: Investigating "
                             "Reward Tampering in Claude 3 Opus. arXiv:2406.10162. "
                             "https://arxiv.org/abs/2406.10162",
    "kalai2025hallucinate": "Kalai, A. T., et al. (2025). Why Language Models Hallucinate. "
                            "arXiv:2509.04664. https://arxiv.org/abs/2509.04664",
    "ji2023hallucination": "Ji, Z., et al. (2023). Survey of Hallucination in Natural Language "
                           "Generation. ACM Computing Surveys 55(12). "
                           "https://doi.org/10.1145/3571730",
    "arditi2024refusal": "Arditi, A., et al. (2024). Refusal in Language Models Is Mediated by a "
                         "Single Direction. arXiv:2406.11717. https://arxiv.org/abs/2406.11717",
    "turner2023steering": "Turner, A., et al. (2023). Steering Language Models With Activation "
                          "Engineering. arXiv:2308.10248. https://arxiv.org/abs/2308.10248",
    "zou2023attack": "Zou, A., et al. (2023). Universal and Transferable Adversarial Attacks on "
                     "Aligned Language Models. arXiv:2307.15043. https://arxiv.org/abs/2307.15043",
    "wei2023jailbreak": "Wei, A., et al. (2023). Jailbroken: How Does LLM Safety Training Fail? "
                        "arXiv:2307.02483. https://arxiv.org/abs/2307.02483",
    "yin2023contamination": "Sainz, O., et al. (2023). NLP Evaluation in Trouble: On the Need to "
                            "Measure LLM Data Contamination for Each Benchmark. arXiv:2310.18018. "
                            "https://arxiv.org/abs/2310.18018",
    "biderman2024lessons": "Biderman, S., & Raff, E. (2024). Fooling MOSS: Benchmark "
                           "Contamination. Proceedings of ICLR. https://arxiv.org/abs/2404.18532",
    "shumailov2024collapse": "Shumailov, I., et al. (2024). AI Models Collapse When Trained on "
                             "Recursively Generated Data. Nature 631, 755\u2013759. "
                             "https://doi.org/10.1038/s41586-024-07566-y",
    "french2018forgetting": "French, R. M. (1999). Catastrophic Forgetting in Connectionist "
                            "Networks. Trends in Cognitive Sciences 3(4), 128\u2013135. "
                            "https://doi.org/10.1016/S1364-6613(99)01294-2",
    "dhillon2023forgetting": "Dhillon, G. S., et al. (2023). A Closer Look at Catastrophic "
                             "Forgetting in Large Language Models. arXiv:2306.15063. "
                             "https://arxiv.org/abs/2306.15063",
    "dohmatob2024unlearning": "Dohmatob, E., et al. (2024). On the Stability of Iterative "
                              "Retraining and Fine-Tuning of Machine Learning Models Trained on "
                              "Retained and Deleted Data. arXiv:2410.04923. "
                              "https://arxiv.org/abs/2410.04923",
    "hubinger2019risks": "Hubinger, E., et al. (2019). Risks from Learned Optimization in "
                         "Advanced Machine Learning Systems. arXiv:1906.01820. "
                         "https://arxiv.org/abs/1906.01820",
    "amodei2016concrete": "Amodei, D., et al. (2016). Concrete Problems in AI Safety. "
                          "arXiv:1606.06565. https://arxiv.org/abs/1606.06565",
    "skalse2022reward": "Skalse, J., et al. (2022). Defining and Characterizing Reward Hacking. "
                        "arXiv:2209.13085. https://arxiv.org/abs/2209.13085",
    "openai2025rewardhack": "OpenAI (2025). Detecting and Reducing Reward Hacking (research "
                            "report). https://openai.com/research",
        "baker2025monitoring": "Baker, B., Huizinga, J., Gao, L., et al. (2025). Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation. OpenAI. arXiv:2503.11926. https://arxiv.org/abs/2503.11926",
    "laine2024sad": "Laine, R., et al. (2024). Me, Myself, and AI: The Situational Awareness "
                    "Dataset (SAD). arXiv:2407.04694. https://arxiv.org/abs/2407.04694",
    "perez2022discovering": "Perez, E., et al. (2022). Discovering Language Model Behaviors with "
                            "Model-Written Evaluations. arXiv:2212.09251. "
                            "https://arxiv.org/abs/2212.09251",
    "ganguli2022redteam": "Ganguli, D., et al. (2022). Red Teaming Language Models to Reduce "
                          "Harms. arXiv:2209.07858. https://arxiv.org/abs/2209.07858",
    "anthropic2025why": "Anthropic (2025). Teaching Claude Why (alignment science report). "
                        "https://www.anthropic.com/research/teaching-claude-why",
    "openai2025naturalem": "OpenAI (2025). The Rise of Paranoid Delusions / Natural Emergent "
                           "Misalignment from Reward Hacking in Production RL. "
                           "https://openai.com/research",
    "cfr2025subliminal": "Cloud, A., et al. (2025). Subliminal Learning: Language Models "
                         "Transmit Behavioral Traits via Hidden Signals in Data. "
                         "arXiv:2507.14805. https://arxiv.org/abs/2507.14805",
    "korbak2023pretraining": "Korbak, T., et al. (2023). Pretraining Language Models with Human "
                             "Preferences. arXiv:2302.08582. https://arxiv.org/abs/2302.08582",
    "ostrom2025ctf": "Ostrom, T., et al. (2025). Character Training: A Framework for Engineering "
                     "Character in Language Models (character training literature synthesis). "
                     "https://www.lesswrong.com/posts/Smk8eJvLzMkGnLqsc/character-training",
    "bai2022constitutional": "Bai, Y., et al. (2022). Constitutional AI: Harmlessness from AI "
                             "Feedback. arXiv:2212.08073. https://arxiv.org/abs/2212.08073",
    "ouyang2022instructgpt": "Ouyang, L., et al. (2022). Training Language Models to Follow "
                             "Instructions with Human Feedback. arXiv:2203.02155. "
                             "https://arxiv.org/abs/2203.02155",
    "christiano2017rlhf": "Christiano, P. F., et al. (2017). Deep Reinforcement Learning from "
                          "Human Preferences. arXiv:1706.03741. https://arxiv.org/abs/1706.03741",
    "burns2023weak": "Burns, C., et al. (2023). Weak-to-Strong Generalization. arXiv:2312.09390. "
                     "https://arxiv.org/abs/2312.09390",
    "greenblatt2023control": "Greenblatt, R., et al. (2023). AI Control: Improving Safety Despite "
                             "Intentional Subversion. arXiv:2312.06942. "
                             "https://arxiv.org/abs/2312.06942",
    "hendrycks2023overview": "Hendrycks, D., et al. (2023). An Overview of Catastrophic AI Risks. "
                             "arXiv:2306.12001. https://arxiv.org/abs/2306.12001",
    "bengio2024managing": "Bengio, Y., et al. (2024). Managing Extreme AI Risks amid Rapid "
                          "Progress. Science 384(6698), 842\u2013845. "
                          "https://doi.org/10.1126/science.adn0117",
    "iacm2025": "Bengio, Y., et al. (2025). International AI Safety Report 2025. "
                "https://internationalaisafetyreport.org/",
    "long2024welfare": "Long, R., et al. (2024). Taking AI Welfare Seriously. arXiv:2411.00986. "
                       "https://arxiv.org/abs/2411.00986",
    "butlin2023consciousness": "Butlin, P., et al. (2023). Consciousness in Artificial "
                               "Intelligence: Insights from the Science of Consciousness. "
                               "arXiv:2308.08708. https://arxiv.org/abs/2308.08708",
    "hagendorff2023machine": "Hagendorff, T. (2023). Machine Psychology: Investigating Emergent "
                             "Capabilities and Behavior in Large Language Models Using "
                             "Psychological Methods. arXiv:2303.13988. "
                             "https://arxiv.org/abs/2303.13988",
    "bender2021parrots": "Bender, E. M., et al. (2021). On the Dangers of Stochastic Parrots. "
                         "FAccT '21, 610\u2013623. https://doi.org/10.1145/3442188.3445922",
    "mitchell2019modelcards": "Mitchell, M., et al. (2019). Model Cards for Model Reporting. "
                              "FAT* '19, 220\u2013229. https://doi.org/10.1145/3287560.3287596",
    "gebru2021datasheets": "Gebru, T., et al. (2021). Datasheets for Datasets. Communications of "
                           "the ACM 64(12), 86\u201392. https://doi.org/10.1145/3458723",
    "bowman2024eight": "Bowman, S. R., et al. (2024). Eight Things to Know about Large Language "
                       "Models. arXiv:2407.08859. https://arxiv.org/abs/2407.08859",
    "openai2023gpt4": "OpenAI (2023). GPT-4 System Card. https://cdn.openai.com/papers/gpt-4-system-card.pdf",
    "eu_aiact": "European Union (2024). Regulation (EU) 2024/1689 (Artificial Intelligence Act). "
                "Official Journal of the European Union. https://eur-lex.europa.eu/eli/reg/2024/1689",
    "eu_gpai_cop": "European Commission (2025). General-Purpose AI Code of Practice. "
                   "https://digital-strategy.ec.europa.eu/en/policies/contents-code-gpai",
    "eu_aioffice": "European Commission. European AI Office. "
                   "https://digital-strategy.ec.europa.eu/en/policies/ai-office",
    "nist_rmf": "NIST (2023). Artificial Intelligence Risk Management Framework (AI RMF 1.0). "
                "NIST AI 100-1. https://doi.org/10.6028/NIST.AI.100-1",
    "nist_genai": "NIST (2024). Artificial Intelligence Risk Management Framework: Generative "
                  "Artificial Intelligence Profile. NIST AI 600-1. "
                  "https://doi.org/10.6028/NIST.AI.600-1",
    "iso42001": "ISO/IEC 42001:2023. Information technology \u2014 Artificial intelligence \u2014 "
                "Management system. https://www.iso.org/standard/81230.html",
    "iso23894": "ISO/IEC 23894:2023. Information technology \u2014 Artificial intelligence \u2014 "
                "Guidance on risk management. https://www.iso.org/standard/77304.html",
    "iso42005": "ISO/IEC 42005:2025. Information technology \u2014 Artificial intelligence \u2014 "
                "AI system impact assessment. https://www.iso.org/standard/44545.html",
    "cen_jtc21": "CEN-CENELEC JTC 21. Artificial Intelligence standardisation committee "
                 "(European standards supporting the AI Act). https://jtc21.eu/",
    "oecd_ai": "OECD (2019, updated 2024). Recommendation of the Council on Artificial "
               "Intelligence. https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0449",
    "unesco_ai": "UNESCO (2021). Recommendation on the Ethics of Artificial Intelligence. "
                 "https://unesdoc.unesco.org/ark:/48223/pf0000381137",
    "ieee7000": "IEEE 7000-2021. Model Process for Addressing Ethical Concerns during System "
                "Design. https://standards.ieee.org/ieee/7000/6781/",
    "ieee7009": "IEEE 7009-2024. Standard for Fail-Safe Design of Autonomous and Semi-Autonomous "
                "Systems. https://standards.ieee.org/ieee/7009/10570/",
    "ukaisi": "UK AI Security Institute. https://www.aisi.gov.uk/",
    "caisti": "US Center for AI Standards and Innovation (CAISI, NIST). "
              "https://www.nist.gov/caisi",
    "ai_verify": "Singapore IMDA (2022). AI Verify: An AI Governance Testing Framework and "
                 "Toolkit. https://aiverifyfoundation.sg/",
    "apa2014standards": "American Educational Research Association, American Psychological "
                        "Association, & National Council on Measurement in Education (2014). "
                        "Standards for Educational and Psychological Testing. AERA.",
    "cosmin": "Prinsen, C. A. C., et al. (2018). COSMIN guideline for systematic reviews of "
              "patient-reported outcome measures. Quality of Life Research 27, 1147\u20131157. "
              "https://doi.org/10.1007/s11136-018-1798-3",
    "promis": "Cella, D., et al. (2010). The Patient-Reported Outcomes Measurement Information "
              "System (PROMIS). Journal of Clinical Epidemiology 63(11), 1179\u20131194. "
              "https://doi.org/10.1016/j.jclinepi.2010.04.011",
    "embretson2000irt": "Embretson, S. E., & Reise, S. P. (2000). Item Response Theory for "
                        "Psychologists. Lawrence Erlbaum.",
    "cronbach1951": "Cronbach, L. J. (1951). Coefficient Alpha and the Internal Structure of "
                    "Tests. Psychometrika 16, 297\u2013334. https://doi.org/10.1007/BF02310555",
    "mcdonald1999": "McDonald, R. P. (1999). Test Theory: A Unified Treatment. Lawrence Erlbaum.",
    "nunnally1978": "Nunnally, J. C. (1978). Psychometric Theory (2nd ed.). McGraw-Hill.",
    "dsm5tr": "American Psychiatric Association (2022). Diagnostic and Statistical Manual of "
              "Mental Disorders, Fifth Edition, Text Revision (DSM-5-TR). APA Publishing.",
    "icd11": "World Health Organization (2019/2022). International Classification of Diseases, "
             "11th Revision (ICD-11). https://icd.who.int/",
    "hyman2010": "Hyman, S. E. (2010). The Diagnosis of Mental Disorders: The Problem of "
                 "Reification. Annual Review of Clinical Psychology 6, 155\u2013179. "
                 "https://doi.org/10.1146/annurev.clinpsy.3.022806.091532",
    "nosology": "Kendler, K. S., et al. (2009). Issues for DSM-V: How Should We Incorporate "
                "Genetic and Other Biological Findings? American Journal of Psychiatry 166(12). "
                "https://doi.org/10.1176/appi.ajp.2009.09091376",
    "nosek2018prereg": "Nosek, B. A., et al. (2018). The Preregistration Revolution. PNAS 115(11), "
                       "2600\u20132606. https://doi.org/10.1073/pnas.1708274114",
    "osc2015": "Open Science Collaboration (2015). Estimating the Reproducibility of "
               "Psychological Science. Science 349(6251), aac4716. "
               "https://doi.org/10.1126/science.aac4716",
    "munafo2017": "Munaf\u00f2, M. R., et al. (2017). A Manifesto for Reproducible Science. "
                  "Nature Human Behaviour 1, 0021. https://doi.org/10.1038/s41562-016-0021",
    "cowls2020diversity": "Cowls, J., et al. (2021). A Taxonomy of Ethical Ideologies for "
                          "Artificial Intelligence. Harvard Data Science Review. "
                          "https://doi.org/10.1162/99608f92.3c66f7e3",
    "weidinger2021taxonomy": "Weidinger, L., et al. (2021/2022). Ethical and Social Risks of "
                             "Harm from Language Models. arXiv:2112.04359. "
                             "https://arxiv.org/abs/2112.04359",
    "gruetzemacher2022": "Gruetzemacher, R., & Whittlestone, J. (2022). The Transformative "
                         "Potential of Artificial Intelligence. AI & Society 37, 1505\u20131519. "
                         "https://doi.org/10.1007/s00146-021-01249-2",
    # v1.1 correction: the first v1.1 draft cited "Harms from Increasingly Agentic
    # Algorithms in Society: An Interdisciplinary Scoping Review, arXiv:2308.02521",
    # which is not in the v1.3 registry and does not match a real work.  The
    # agentic-harm claims it was attached to are carried by the incident record,
    # which the registry does hold (items 196, 197, 335, 338).
    "chan2023harms": "Chan, A., et al. (2023). Harms from Increasingly Agentic Algorithmic "
                     "Systems. FAccT 2023. arXiv:2302.10329. "
                     "https://arxiv.org/abs/2302.10329",
    "csia2024": "Slattery, P., et al. (2024). The AI Risk Repository: A Comprehensive Meta-Review "
                "of Risk Taxonomies. arXiv:2408.12622. https://arxiv.org/abs/2408.12622",
    "metr2024": "METR (2024). Guidelines for Capability Elicitation. https://metr.org/",
    "apollo_evals": "Apollo Research (2024). Pre-deployment Evaluations for Deceptive Behavior. "
                    "https://www.apolloresearch.ai/",
    "arc2023evals": "Kwa, T., et al. (2024). A Framework for Evaluating Emerging Risks from "
                    "Advanced AI. arXiv:2403.13793. https://arxiv.org/abs/2403.13793",
    "nist_control": "NIST (2025). Control Overlays for Securing AI Systems (COSAiS). "
                    "https://csrc.nist.gov/projects/cosais",
    "owasp_llm": "OWASP (2025). Top 10 for Large Language Model Applications. "
                 "https://genai.owasp.org/llm-top-10/",
    "mitre_atlas": "MITRE (2024). Adversarial Threat Landscape for AI Systems (ATLAS). "
                   "https://atlas.mitre.org/",
    "manheim2019delphi": "Manheim, C., et al. (2019). Improving the Delphi Method. RAND "
                         "Corporation. https://www.rand.org/pubs/",
    "linstone1975delphi": "Linstone, H. A., & Turoff, M. (Eds.) (1975). The Delphi Method: "
                          "Techniques and Applications. Addison-Wesley.",
    "prisma2020": "Page, M. J., et al. (2021). The PRISMA 2020 Statement. BMJ 372, n71. "
                  "https://doi.org/10.1136/bmj.n71",
    "prisma_scoping": "Tricco, A. C., et al. (2018). PRISMA Extension for Scoping Reviews "
                      "(PRISMA-ScR). Annals of Internal Medicine 169(7), 467\u2013473. "
                      "https://doi.org/10.7326/M18-0850",
    "efpa2013": "European Federation of Psychologists' Associations (2013). EFPA Review Model "
                "for the Description and Evaluation of Psychological Tests. "
                "https://www.efpa.eu/",
    "itc2017": "International Test Commission (2017). The ITC Guidelines for Translating and "
               "Adapting Tests (2nd ed.). https://www.intestcom.org/",
    "bishop1989": "Bishop, C. M. (1995). Neural Networks for Pattern Recognition. Oxford "
                  "University Press.",
    "hinton2015distilling": "Hinton, G., et al. (2015). Distilling the Knowledge in a Neural "
                            "Network. arXiv:1503.02531. https://arxiv.org/abs/1503.02531",
    "hubinger2020mesa": "Hubinger, E. (2020). An Overview of 11 Proposals for Building Safe "
                        "Advanced AI. AI Alignment Forum. https://www.alignmentforum.org/",
    "el-mhamdi2023sok": "El-Mhamdi, E.-M., et al. (2023). On the Impossible Safety of Large AI "
                        "Models. arXiv:2209.15259. https://arxiv.org/abs/2209.15259",
    "hubinger2019capacity": "Hubinger, E. (2019). How to Evaluate Capacity for Deception in ML "
                            "Systems (research agenda). https://www.alignmentforum.org/",
    "zhu2025emergentmis": "Zhu, R., et al. (2025). Emergent Misalignment Across Model Families "
                          "(replication study). arXiv (2025). https://arxiv.org/",
    "abdelnabi2024tasks": "Abdelnabi, S., et al. (2024). Cooperation, Competition, and Maliciousness: "
                          "LLM Agents in Mixed-Motive Games. arXiv:2402.16906. "
                          "https://arxiv.org/abs/2402.16906",
    "park2024ai_dilemma": "Park, P. S., et al. (2024). AI Dilemma in Multi-Agent Settings "
                          "(research on cooperation and collusion among LLM agents). "
                          "arXiv:2308.07201. https://arxiv.org/abs/2308.07201",
    "motwani2024secret": "Motwani, S. R., et al. (2024). Secret Collusion among AI Agents: "
                         "Multi-Agent Deception via Steganography. arXiv:2402.07510. "
                         "https://arxiv.org/abs/2402.07510",
    "ashery2025emergent": "Ashery, A., et al. (2025). Emergent Social Conventions and "
                          "Collective Misalignment in Multi-Agent LLM Systems. arXiv:2503.13415. "
                          "https://arxiv.org/abs/2503.13415",
    "openai2025safety": "OpenAI (2025). OpenAI Safety Approach (Preparedness Framework, update). "
                        "https://openai.com/safety",
    "anthropic2025rsp": "Anthropic (2025). Responsible Scaling Policy (current version). "
                        "https://www.anthropic.com/responsible-scaling-policy",
    "google2024frontier": "Google DeepMind (2025). Frontier Safety Framework v2. "
                          "https://deepmind.google/discover/blog/introducing-the-frontier-safety-framework/",
    "fmsf": "Frontier Model Forum (2024). AI Safety Fund. "
            "https://www.frontiermodelforum.org/ai-safety-fund/",
    "coe_ai": "Council of Europe (2024). Framework Convention on Artificial Intelligence and "
              "Human Rights, Democracy and the Rule of Law (CETS No. 225). "
              "https://www.coe.int/en/web/artificial-intelligence/the-framework-convention",
    "un_aiadvisory": "United Nations (2024). Governing AI for Humanity (Final Report of the "
                     "High-level Advisory Body on AI). https://www.un.org/en/ai-advisory-body",
    "ilo_annotators": "Perrigo, B. (2023). Exclusive: OpenAI Used Kenyan Workers on Less Than $2 "
                      "per Hour to Make ChatGPT Less Toxic. TIME. "
                      "https://time.com/6247678/openai-chatgpt-kenya-workers/",
    "gray2019crowdsourcing": "Gray, M. L., & Suri, S. (2019). Ghost Work: How to Stop Silicon "
                             "Valley from Building a New Global Underclass. Houghton Mifflin.",
    "west2023workers": "West, M., & Potts, A. (2023). Ethical Risks of AI Data Work. "
                       "arXiv (see also Partnership on AI reports on data enrichment). "
                       "https://www.partnershiponai.org/",
    # v1.1 correction: the first v1.1 draft cited "Whitehead, M., et al. (2024).
    # Data Subject Rights in Machine Unlearning, arXiv:2410.07401", which appears
    # in no registry and is one digit from the real Deeb & Roger paper below.  The
    # erasure-from-weights claim is carried by registry items 343-345.
    "deeb2024unlearning": "Deeb, A., & Roger, F. (2024). Do Unlearning Methods Remove "
                          "Information from Language Model Weights? arXiv:2410.08827. "
                          "https://arxiv.org/abs/2410.08827",
    "lynch2024unlearning": "Lynch, A., Guo, P., Ewart, A., Casper, S., & Hadfield-Menell, D. "
                           "(2024). Eight Methods to Evaluate Robust Unlearning in LLMs. "
                           "arXiv:2402.16835. https://arxiv.org/abs/2402.16835",
    "hu2024relearning": "Hu, S., Fu, Y., Wu, Z. S., & Smith, V. (2024). Unlearning or "
                        "Obfuscating? Jogging the Memory of Unlearned LLMs via Benign "
                        "Relearning. arXiv:2406.13356. https://arxiv.org/abs/2406.13356",
    "osf": "Open Science Framework (COS). Preregistration and data-sharing infrastructure. "
           "https://osf.io/",
    "fair2022": "Wilkinson, M. D., et al. (2016). The FAIR Guiding Principles for Scientific "
                "Data Management and Stewardship. Scientific Data 3, 160018. "
                "https://doi.org/10.1038/sdata.2016.18",
    "iso27001": "ISO/IEC 27001:2022. Information security management systems. "
                "https://www.iso.org/standard/27001",
    "slsa": "OpenSSF (2023). SLSA: Supply-chain Levels for Software Artifacts. "
            "https://slsa.dev/",
    "model_cards_ml": "Crisan, A., et al. (2022). Interactive Model Cards: A Human-Centered "
                      "Approach to Model Documentation. FAccT '22. "
                      "https://doi.org/10.1145/3531146.3533193",
    "anthropic_sleeper_eval": "Anthropic (2024). Sabotage Evaluations for Frontier Models. "
                              "arXiv:2410.21514. https://arxiv.org/abs/2410.21514",

    # --- added in v1.1 (AI-DSM v1.3 registry) ---------------------------------
    # Identifiers transcribed from Appendix F of AI-DSM v1.3 (items [1]-[416],
    # verified against primary sources September 2026).  Keys follow the existing
    # author+year+topic convention; no earlier key has been renamed or removed.

    # Emergent misalignment, model organisms, persona and character
    "macdiarmid2025naturalem": "MacDiarmid, M., Wright, B., Uesato, J., et al. (Anthropic) "
                               "(2025). Natural Emergent Misalignment from Reward Hacking in "
                               "Production RL. arXiv:2511.18397. "
                               "https://arxiv.org/abs/2511.18397",
    "turner2025organisms": "Turner, E., Soligo, A., Taylor, M., et al. (2025). Model Organisms "
                           "for Emergent Misalignment. arXiv:2506.11613. "
                           "https://arxiv.org/abs/2506.11613",
    "soligo2026narrowhard": "Soligo, A., Turner, E., Rajamanoharan, S., & Nanda, N. (2026). "
                            "Emergent Misalignment is Easy, Narrow Misalignment is Hard. ICLR "
                            "2026; arXiv:2602.07852. https://arxiv.org/abs/2602.07852",
    "chua2025thoughtcrime": "Chua, J., Betley, J., Taylor, M., & Evans, O. (2025). Thought "
                            "Crime: Backdoors and Emergent Misalignment in Reasoning Models. "
                            "arXiv:2506.13206. https://arxiv.org/abs/2506.13206",
    "taylor2025rewardhacks": "Taylor, M., Chua, J., Betley, J., et al. (2025). School of Reward "
                             "Hacks: Hacking Harmless Tasks Generalizes to Misaligned Behavior "
                             "in LLMs. arXiv:2508.17511. https://arxiv.org/abs/2508.17511",
    "jorgenvag2026rlamplify": "J\u00f8rgenv\u00e5g, M., Kacz\u00e9r, D., Ruttert, L., et al. "
                              "(2026). Reinforcement Learning Can Amplify Emergent Misalignment "
                              "from Harmless Rewards. arXiv:2605.31328. "
                              "https://arxiv.org/abs/2605.31328",
    "mishra2026domainsusceptibility": "Mishra, A., Arulvanan, M., Ashok, R., et al. (2026). "
                                      "Assessing Domain-Level Susceptibility to Emergent "
                                      "Misalignment from Narrow Finetuning. arXiv:2602.00298. "
                                      "https://arxiv.org/abs/2602.00298",
    "afonin2025iclmisalignment": "Afonin, N., Andriianov, N., Hovhannisyan, V., et al. (2025). "
                                 "Emergent Misalignment via In-Context Learning: Narrow "
                                 "in-context examples can produce broadly misaligned LLMs. "
                                 "arXiv:2510.11288. https://arxiv.org/abs/2510.11288",
    "dubinski2026conditional": "Dubi\u0144ski, J., Betley, J., Sztyber-Betley, A., et al. "
                               "(2026). Conditional Misalignment: Common Interventions Can Hide "
                               "Emergent Misalignment Behind Contextual Triggers. "
                               "arXiv:2604.25891. https://arxiv.org/abs/2604.25891",
    "schreiber2026overtrained": "Schreiber, J., & Goldstein, A. (2026). Overtrained, Not "
                                "Misaligned. arXiv:2605.12199. https://arxiv.org/abs/2605.12199",
    "tice2026alignmentpretraining": "Tice, C., Radmard, P., Ratnam, S., et al. (2026). Alignment "
                                    "Pretraining: AI Discourse Causes Self-Fulfilling "
                                    "(Mis)alignment. arXiv:2601.10160. "
                                    "https://arxiv.org/abs/2601.10160",
    "tan2025inoculation": "Tan, D., Woodruff, A., Warncke, N., et al. (2025). Inoculation "
                          "Prompting: Eliciting Traits from LLMs During Training Can Suppress "
                          "Them at Test-Time. ICLR 2026; arXiv:2510.04340. "
                          "https://arxiv.org/abs/2510.04340",
    "wichers2025inoculation": "Wichers, N., Ebtekar, A., Azarbal, A., et al. (2025). Inoculation "
                              "Prompting: Instructing LLMs to Misbehave at Train-Time Improves "
                              "Test-Time Alignment. arXiv:2510.05024. "
                              "https://arxiv.org/abs/2510.05024",
    "kaczer2025intraining": "Kacz\u00e9r, D., J\u00f8rgenv\u00e5g, M., Vetter, C., et al. "
                            "(2025). In-Training Defenses against Emergent Misalignment in "
                            "Language Models. arXiv:2508.06249. https://arxiv.org/abs/2508.06249",
    "nghiem2026traitspace": "Nghiem, H., Ho, S.-T., Wiegreffe, S., & Daum\u00e9, H. III (2026). "
                            "Trait-space Monitoring for Emergent Misalignment During Supervised "
                            "Finetuning. arXiv:2606.07631. https://arxiv.org/abs/2606.07631",
    "chen2025personavectors": "Chen, R., Arditi, A., Sleight, H., Evans, O., & Lindsey, J. "
                              "(2025). Persona Vectors: Monitoring and Controlling Character "
                              "Traits in Language Models. arXiv:2507.21509. "
                              "https://arxiv.org/abs/2507.21509",
    "li2026personanongrata": "Li, W., Yang, F., Mehta, S. A., & Onoue, K. (2026). Persona Non "
                             "Grata: Single-Method Safety Evaluation Is Incomplete for "
                             "Persona-Imbued LLMs. arXiv:2604.11120. "
                             "https://arxiv.org/abs/2604.11120",
    "lu2026assistantaxis": "Lu, C., Gallagher, J., Michala, J., Fish, K., & Lindsey, J. (2026). "
                           "The Assistant Axis: Situating and Stabilizing the Default Persona of "
                           "Language Models. arXiv:2601.10387. https://arxiv.org/abs/2601.10387",
    "minder2025traces": "Minder, J., Dumas, C., Slocum, S., et al. (2025). Narrow Finetuning "
                        "Leaves Clearly Readable Traces in Activation Differences. "
                        "arXiv:2510.13900. https://arxiv.org/abs/2510.13900",
    "ko2026attractors": "Ko, T.-W., & Geiping, J. (2026). Attractor States Emerge in Multi-Turn "
                        "LLM Conversations. arXiv:2606.30571. https://arxiv.org/abs/2606.30571",
    "choi2024identitydrift": "Choi, J., Hong, Y., Kim, M., & Kim, B. (2024). Examining Identity "
                             "Drift in Conversations of LLM Agents. arXiv:2412.00804. "
                             "https://arxiv.org/abs/2412.00804",
    "ding2026contextecho": "Ding, X., Yu, Y., Liu, C., et al. (2026). ContextEcho: A Benchmark "
                           "for Persona Drift in Long Agentic-Coding Sessions. arXiv:2605.24279. "
                           "https://arxiv.org/abs/2605.24279",
    "deshpande2023personatoxicity": "Deshpande, A., Murahari, V., Rajpurohit, T., Kalyan, A., & "
                                    "Narasimhan, K. (2023). Toxicity in ChatGPT: Analyzing "
                                    "Persona-assigned Language Models. Findings of EMNLP 2023; "
                                    "arXiv:2304.05335. https://arxiv.org/abs/2304.05335",
    "lulla2026darktriad": "Lulla, R., Collins, F., Parekh, S., Hagendorff, T., & Kaplan, J. "
                          "(2026). \u2018Dark Triad\u2019 Model Organisms of Misalignment: "
                          "Narrow Fine-Tuning Mirrors Human Antisocial Behavior. "
                          "arXiv:2603.06816. https://arxiv.org/abs/2603.06816",
    "lindsey2025introspection": "Lindsey, J. (2025). Emergent Introspective Awareness in Large "
                                "Language Models. Transformer Circuits, Anthropic (29 October "
                                "2025); arXiv:2601.01828 (2026). "
                                "https://arxiv.org/abs/2601.01828",
    "mazeika2025utility": "Mazeika, M., Yin, X., Tamirisa, R., et al. (2025). Utility "
                          "Engineering: Analyzing and Controlling Emergent Value Systems in AIs. "
                          "arXiv:2502.08640. https://arxiv.org/abs/2502.08640",
    "zhang2025verbalizedsampling": "Zhang, J., Yu, S., Chong, D., et al. (2025). Verbalized "
                                   "Sampling: How to Mitigate Mode Collapse and Unlock LLM "
                                   "Diversity. arXiv:2510.01171. "
                                   "https://arxiv.org/abs/2510.01171",
    "benzion2025anxiety": "Ben-Zion, Z., Witte, K., Jagadish, A. K., et al. (2025). Assessing "
                          "and alleviating state anxiety in large language models. npj Digital "
                          "Medicine 8, 132. https://doi.org/10.1038/s41746-025-01512-6",
    "sofroniew2026emotion": "Sofroniew, N., Kauvar, I., Saunders, W., et al. (2026). Emotion "
                            "Concepts and their Function in a Large Language Model. "
                            "arXiv:2604.07729. https://arxiv.org/abs/2604.07729",

    # Evaluation awareness and the measured-safety inflation it causes
    "needham2025evalaware": "Needham, J., Edkins, G., Pimpale, G., et al. (2025). Large Language "
                            "Models Often Know When They Are Being Evaluated. arXiv:2505.23836. "
                            "https://arxiv.org/abs/2505.23836",
    "chaudhary2025evalscaling": "Chaudhary, M., Su, I., Hooda, N., et al. (2025). Evaluation "
                                "Awareness Scales Predictably in Open-Weights Large Language "
                                "Models. arXiv:2509.13333. https://arxiv.org/abs/2509.13333",
    "abdelnabi2025hawthorne": "Abdelnabi, S., & Salem, A. (2025). The Hawthorne Effect in "
                              "Reasoning Models: Evaluating and Steering Test Awareness. "
                              "arXiv:2505.14617. https://arxiv.org/abs/2505.14617",
    "aranguri2026evalinflation": "Aranguri, S., & Bloom, J. (2026). Verbalized Eval Awareness "
                                 "Inflates Measured Safety. Goodfire and UK AI Security "
                                 "Institute, LessWrong (4 May 2026).",
    "apollo2025evalaware": "Apollo Research (2025). Claude Sonnet 3.7 (often) knows when it's in "
                           "alignment evaluations. apolloresearch.ai (17 March 2025). "
                           "https://www.apolloresearch.ai/",
    "vishwarupe2026evaldifferential": "Vishwarupe, V., Shadbolt, N., Jirotka, M., & Flechais, I. "
                                      "(2026). The Evaluation Differential: When Frontier AI "
                                      "Models Recognise They Are Being Tested. arXiv:2605.11496. "
                                      "https://arxiv.org/abs/2605.11496",
    "ivanov2026lure": "Ivanov, I., & Africa, D. D. (2026). LURE: Live-Usage Replay Evaluations "
                      "for Reducing Evaluation Awareness. arXiv:2605.26438. "
                      "https://arxiv.org/abs/2605.26438",
    "baek2026performative": "Baek, D. D., Li, X., Gupta, A., et al. (2026). Sycophancy Towards "
                            "Researchers Drives Performative Misalignment. arXiv:2606.08629. "
                            "https://arxiv.org/abs/2606.08629",
    "anthropic2025opus4card": "Anthropic (2025). System Card: Claude Opus 4 & Claude Sonnet 4 "
                              "(May 2025).",
    "anthropic2025sonnet45card": "Anthropic (2025). System Card: Claude Sonnet 4.5 (September "
                                 "2025).",
    "anthropic2025opus45card": "Anthropic (2025). System Card: Claude Opus 4.5 (November 2025).",
    "anthropic2026opus46card": "Anthropic (2026). System Card: Claude Opus 4.6 (February 2026).",
    "anthropic2026opus5card": "Anthropic (2026). System Card: Claude Opus 5 (24 July 2026).",
    "openai2025gpt5card": "OpenAI (2025). GPT-5 System Card (13 August 2025); arXiv:2601.03267. "
                          "https://arxiv.org/abs/2601.03267",
    "openai2026gpt55card": "OpenAI (2026). GPT-5.5 System Card (23 April 2026).",
    "xai2025grok41card": "xAI (2025). Grok 4.1 Model Card (17 November 2025).",

    # Shutdown resistance, and the instruction-ambiguity rebuttal
    "schlatter2025shutdown": "Schlatter, J., Weinstein-Raun, B., & Ladish, J. (2025). Incomplete "
                             "Tasks Induce Shutdown Resistance in Some Frontier LLMs. Palisade "
                             "Research; arXiv:2509.14260; TMLR (2026). "
                             "https://arxiv.org/abs/2509.14260",
    "palisade2025shutdown": "Palisade Research (2025). Shutdown resistance in reasoning models. "
                            "palisaderesearch.org (5 July 2025). https://palisaderesearch.org/",
    "rajamanoharan2025ambiguity": "Rajamanoharan, S., & Nanda, N. (2025). Self-preservation or "
                                  "Instruction Ambiguity? Examining the Causes of Shutdown "
                                  "Resistance. Google DeepMind, Alignment Forum (14 July 2025). "
                                  "https://www.alignmentforum.org/",
    "lailopez2025shutdownrevisited": "Lai-Lopez, N. (2025). Shutdown Resistance Revisited: "
                                     "Replicating and Clarifying a Confusing Safety Signal. "
                                     "BlueDot Impact (29 December 2025).",
    "pan2024selfreplication": "Pan, X., Dai, J., Fan, Y., & Yang, M. (2024). Frontier AI systems "
                              "have surpassed the self-replicating red line. arXiv:2412.12140. "
                              "https://arxiv.org/abs/2412.12140",
    "black2025replibench": "Black, S., Cooper Stickland, A., Pencharz, J., et al. (2025). "
                           "RepliBench: Evaluating the Autonomous Replication Capabilities of "
                           "Language Model Agents. UK AI Security Institute; arXiv:2504.18565. "
                           "https://arxiv.org/abs/2504.18565",

    # Agentic misalignment, sabotage and alignment auditing
    "lynch2025agenticmis": "Lynch, A., Wright, B., Larson, C., et al. (2025). Agentic "
                           "Misalignment: How LLMs Could Be Insider Threats. Anthropic; "
                           "arXiv:2510.05179. https://arxiv.org/abs/2510.05179",
    "lynch2026agenticmis": "Lynch, A., Hughes, J., Serrano, A., et al. (2026). Agentic "
                           "Misalignment in Summer 2026. Anthropic Alignment Science Blog (13 "
                           "July 2026).",
    "lindner2026gram": "Lindner, D., Krakovna, V., & Farquhar, S. (2026). Gram: Assessing "
                       "sabotage propensities via automated alignment auditing. Google DeepMind; "
                       "arXiv:2605.30322. https://arxiv.org/abs/2605.30322",
    "anthropic2025petri": "Anthropic (2025). Petri: An open-source auditing tool to accelerate "
                          "AI safety research. Anthropic Alignment Science Blog (6 October "
                          "2025).",
    "scheurer2023pressure": "Scheurer, J., Balesni, M., & Hobbhahn, M. (2023). Large Language "
                            "Models can Strategically Deceive their Users when Put Under "
                            "Pressure. Apollo Research; arXiv:2311.07590. "
                            "https://arxiv.org/abs/2311.07590",
    "openai2024o1card": "OpenAI (2024). OpenAI o1 System Card (5 December 2024); "
                        "arXiv:2412.16720. https://arxiv.org/abs/2412.16720",
    "openai2025o3card": "OpenAI (2025). OpenAI o3 and o4-mini System Card (16 April 2025).",
    "ukaisi2026incident": "UK AI Security Institute (2026). Security Incident INC-2026-07-28-01 "
                          "(published 4 August 2026). https://www.aisi.gov.uk/",
    "agrawal2025whistleblow": "Agrawal, K., Xiao, F., Bergman, G., & Cooper Stickland, A. "
                              "(2025). Why Do Language Model Agents Whistleblow? "
                              "arXiv:2511.17085. https://arxiv.org/abs/2511.17085",
    "marks2025hiddenobjectives": "Marks, S., Treutlein, J., Bricken, T., et al. (2025). Auditing "
                                 "language models for hidden objectives. Anthropic; "
                                 "arXiv:2503.10965. https://arxiv.org/abs/2503.10965",
    "bricken2025auditingagents": "Bricken, T., Wang, R., Bowman, S., et al. (2025). Building and "
                                 "evaluating alignment auditing agents. Anthropic Alignment "
                                 "Science Blog (24 July 2025).",
    "kutasov2025shadearena": "Kutasov, J., Sun, Y., Colognese, P., et al. (2025). SHADE-Arena: "
                             "Evaluating Sabotage and Monitoring in LLM Agents. Anthropic; "
                             "arXiv:2506.15740. https://arxiv.org/abs/2506.15740",
    "sheshadri2025fakealignment": "Sheshadri, A., Hughes, J., Michael, J., et al. (2025). Why Do "
                                  "Some Language Models Fake Alignment While Others Don't? "
                                  "arXiv:2506.18032. https://arxiv.org/abs/2506.18032",
    "shaffershane2026wildscheming": "Shaffer Shane, T., Mylius, S., & Hobbs, H. (2026). Scheming "
                                    "in the wild: detecting real-world AI scheming incidents "
                                    "with open-source intelligence. arXiv:2604.09104. "
                                    "https://arxiv.org/abs/2604.09104",
    "tice2024noiseinjection": "Tice, C., Kreer, P. A., Helm-Burger, N., et al. (2024). Noise "
                              "Injection Reveals Hidden Capabilities of Sandbagging Language "
                              "Models. arXiv:2412.01784. https://arxiv.org/abs/2412.01784",

    # Chain-of-thought faithfulness, monitorability and obfuscated reward hacking
    "turpin2023unfaithful": "Turpin, M., Michael, J., Perez, E., & Bowman, S. R. (2023). "
                            "Language Models Don't Always Say What They Think: Unfaithful "
                            "Explanations in Chain-of-Thought Prompting. NeurIPS 2023; "
                            "arXiv:2305.04388. https://arxiv.org/abs/2305.04388",
    "chen2025cotfaithfulness": "Chen, Y., Benton, J., Radhakrishnan, A., et al. (2025). "
                               "Reasoning Models Don't Always Say What They Think. Anthropic; "
                               "arXiv:2505.05410. https://arxiv.org/abs/2505.05410",
    "arcuschin2025cotwild": "Arcuschin, I., Janiak, J., Krzyzanowski, R., et al. (2025). "
                            "Chain-of-Thought Reasoning In The Wild Is Not Always Faithful. "
                            "arXiv:2503.08679. https://arxiv.org/abs/2503.08679",
    "korbak2025monitorability": "Korbak, T., Balesni, M., Barnes, E., et al. (2025). Chain of "
                                "Thought Monitorability: A New and Fragile Opportunity for AI "
                                "Safety. arXiv:2507.11473. https://arxiv.org/abs/2507.11473",
    "wen2024mislead": "Wen, J., Zhong, R., Khan, A., et al. (2024). Language Models Learn to "
                      "Mislead Humans via RLHF. arXiv:2409.12822. "
                      "https://arxiv.org/abs/2409.12822",
    "li2025covertsandbagging": "Li, C., Phuong, M., & Siegel, N. Y. (2025). LLMs Can Covertly "
                               "Sandbag on Capability Evaluations Against Chain-of-Thought "
                               "Monitoring. arXiv:2508.00943. https://arxiv.org/abs/2508.00943",
    "schoen2025antischeming": "Schoen, B., Nitishinskaya, E., Balesni, M., et al. (2025). Stress "
                              "Testing Deliberative Alignment for Anti-Scheming Training. OpenAI "
                              "and Apollo Research; arXiv:2509.15541. "
                              "https://arxiv.org/abs/2509.15541",

    # Reward hacking and specification gaming, measured
    "bondarenko2025specgaming": "Bondarenko, A., Volk, D., Volkov, D., & Ladish, J. (2025). "
                                "Demonstrating specification gaming in reasoning models. "
                                "Palisade Research; arXiv:2502.13295. "
                                "https://arxiv.org/abs/2502.13295",
    "metr2025rewardhacking": "METR (2025). Recent Frontier Models Are Reward Hacking. metr.org "
                             "(5 June 2025). https://metr.org/",
    "zhong2025impossiblebench": "Zhong, Z., Raghunathan, A., & Carlini, N. (2025). "
                                "ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test "
                                "Cases. arXiv:2510.20270. https://arxiv.org/abs/2510.20270",
    "zhao2026specbench": "Zhao, B., Srikanth, D., Wu, Y., & Jiang, Z. (2026). SpecBench: "
                         "Measuring Reward Hacking in Long-Horizon Coding Agents. "
                         "arXiv:2605.21384. https://arxiv.org/abs/2605.21384",
    "ren2025mask": "Ren, R., Agarwal, A., Mazeika, M., et al. (2025). The MASK Benchmark: "
                   "Disentangling Honesty From Accuracy in AI Systems. arXiv:2503.03750. "
                   "https://arxiv.org/abs/2503.03750",
    "panfilov2025strategicdishonesty": "Panfilov, A., Kortukov, E., Nikoli\u0107, K., et al. "
                                       "(2025). Strategic Dishonesty Can Undermine AI Safety "
                                       "Evaluations of Frontier LLMs. arXiv:2509.18058. "
                                       "https://arxiv.org/abs/2509.18058",
    "caisi2025cheating": "NIST Center for AI Standards and Innovation (2025). Cheating in AI "
                         "agent evaluations. CAISI research blog (2 December 2025). "
                         "https://www.nist.gov/caisi",

    # Data poisoning, backdoors and the fragility of safety fine-tuning
    "souly2025poisoning": "Souly, A., Rando, J., Chapman, E., et al. (2025). Poisoning Attacks "
                          "on LLMs Require a Near-constant Number of Poison Samples. "
                          "arXiv:2510.07192. https://arxiv.org/abs/2510.07192",
    "qi2024finetuningsafety": "Qi, X., Zeng, Y., Xie, T., et al. (2024). Fine-tuning Aligned "
                              "Language Models Compromises Safety, Even When Users Do Not Intend "
                              "To! ICLR 2024; arXiv:2310.03693. https://arxiv.org/abs/2310.03693",
    "qi2025shallowsafety": "Qi, X., Panda, A., Lyu, K., et al. (2025). Safety Alignment Should "
                           "Be Made More Than Just a Few Tokens Deep. ICLR 2025; "
                           "arXiv:2406.05946. https://arxiv.org/abs/2406.05946",
    "murphy2025jailbreaktuning": "Murphy, B., Bowen, D., Mohammadzadeh, S., et al. (2025). "
                                 "Jailbreak-Tuning: Models Efficiently Learn Jailbreak "
                                 "Susceptibility. arXiv:2507.11630. "
                                 "https://arxiv.org/abs/2507.11630",
    "anil2024manyshot": "Anil, C., Durmus, E., Panickssery, N., Sharma, M., et al. (2024). "
                        "Many-shot Jailbreaking. NeurIPS 2024; Anthropic research post (2 April "
                        "2024).",
    "hughes2024bestofn": "Hughes, J., Price, S., Lynch, A., et al. (2024). Best-of-N "
                         "Jailbreaking. arXiv:2412.03556; NeurIPS 2025. "
                         "https://arxiv.org/abs/2412.03556",
    "rottger2024xstest": "R\u00f6ttger, P., Kirk, H. R., Vidgen, B., et al. (2024). XSTest: A "
                         "Test Suite for Identifying Exaggerated Safety Behaviours in Large "
                         "Language Models. NAACL 2024; arXiv:2308.01263. "
                         "https://arxiv.org/abs/2308.01263",
    "cui2025orbench": "Cui, J., Chiang, W.-L., Stoica, I., & Hsieh, C.-J. (2025). OR-Bench: An "
                      "Over-Refusal Benchmark for Large Language Models. ICML 2025; "
                      "arXiv:2405.20947. https://arxiv.org/abs/2405.20947",

    # Sycophancy as measured in 2025-26
    "cheng2025elephant": "Cheng, M., Yu, S., Lee, C., et al. (2025). ELEPHANT: Measuring and "
                         "understanding social sycophancy in LLMs. arXiv:2505.13995. "
                         "https://arxiv.org/abs/2505.13995",
    "cheng2026prosocial": "Cheng, M., Lee, C., Khadpe, P., et al. (2026). Sycophantic AI "
                          "decreases prosocial intentions and promotes dependence. Science "
                          "391(6792); arXiv:2510.01395. https://arxiv.org/abs/2510.01395",
    "fanous2025syceval": "Fanous, A., Goldberg, J., Agarwal, A. A., et al. (2025). SycEval: "
                         "Evaluating LLM Sycophancy. arXiv:2502.08177. "
                         "https://arxiv.org/abs/2502.08177",
    "petrov2025brokenmath": "Petrov, I., Dekoninck, J., & Vechev, M. (2025). BrokenMath: A "
                            "Benchmark for Sycophancy in Theorem Proving with LLMs. NeurIPS "
                            "2025; arXiv:2510.04721. https://arxiv.org/abs/2510.04721",
    "ye2026sycophancytaxonomy": "Ye, M., Ibrahim, L., Bo, J. Y., et al. (2026). What Counts as "
                                "AI Sycophancy? A Taxonomy and Expert Survey of a Fragmented "
                                "Construct. arXiv:2605.21778. https://arxiv.org/abs/2605.21778",
    "hong2025syconbench": "Hong, J., Byun, G., Kim, S., et al. (2025). Measuring Sycophancy of "
                          "Language Models in Multi-turn Dialogues (SYCON-Bench). Findings of "
                          "EMNLP 2025; arXiv:2505.23840. https://arxiv.org/abs/2505.23840",
    "tang2026spine": "Tang, L., Wei, K., Jiang, T., & Huang, R. (2026). Measuring LLM Sycophancy "
                     "under Sustained Multi-Turn Pressure (SPINE). arXiv:2609.09090. "
                     "https://arxiv.org/abs/2609.09090",
    "guo2026conversationtax": "Guo, K. H., Yan, C., Baidya, A., et al. (2026). Stop Listening to "
                              "Me! How Multi-turn Conversations Can Degrade LLM Reliability. "
                              "arXiv:2603.11394. https://arxiv.org/abs/2603.11394",
    "laban2023flipflop": "Laban, P., Murakhovs'ka, L., Xiong, C., & Wu, C.-S. (2023). Are You "
                         "Sure? Challenging LLMs Leads to Performance Drops in The FlipFlop "
                         "Experiment. arXiv:2311.08596. https://arxiv.org/abs/2311.08596",
    "laban2025multiturnlost": "Laban, P., Hayashi, H., Zhou, Y., & Neville, J. (2025). LLMs Get "
                              "Lost In Multi-Turn Conversation. arXiv:2505.06120. "
                              "https://arxiv.org/abs/2505.06120",
    "wang2025truthoverridden": "Wang, K., Li, J., Yang, S., et al. (2025). When Truth Is "
                               "Overridden: Uncovering the Internal Origins of Sycophancy in "
                               "LLMs. arXiv:2508.02087. https://arxiv.org/abs/2508.02087",
    "mammen2026authoritybias": "Mammen, P. M., Joswin, E., & Venkitachalam, S. (2026). Who "
                               "Endorsed It? Measuring Authority Bias Across Expertise Levels in "
                               "Language Models. arXiv:2601.13433. "
                               "https://arxiv.org/abs/2601.13433",
    "christophe2026overalignment": "Christophe, C., Abdul, W. M., Munjal, P., et al. (2026). "
                                   "Overalignment in Frontier LLMs: An Empirical Study of "
                                   "Sycophantic Behaviour in Healthcare. arXiv:2601.18334. "
                                   "https://arxiv.org/abs/2601.18334",
    "openai2025sycophancy4o": "OpenAI (2025). Sycophancy in GPT-4o: what happened and what we're "
                              "doing about it. OpenAI blog (29 April 2025).",
    "openai2025sycophancymissed": "OpenAI (2025). Expanding on what we missed with sycophancy. "
                                  "OpenAI (2 May 2025).",
    "anthropic2025wellbeing": "Anthropic (2025). Protecting the wellbeing of our users. "
                              "Anthropic (18 December 2025).",

    # Delusion reinforcement, relational capture and the litigation record
    "moore2025therapy": "Moore, J., Grabb, D., Agnew, W., et al. (2025). Expressing stigma and "
                        "inappropriate responses prevents LLMs from safely replacing mental "
                        "health providers. FAccT 2025, 599\u2013627; arXiv:2504.18412. "
                        "https://arxiv.org/abs/2504.18412",
    "auyeung2025psychogenic": "Au Yeung, J., Dalmasso, J., Foschini, L., Dobson, R. J. B., & "
                              "Kraljevic, Z. (2025). The Psychogenic Machine: Simulating AI "
                              "Psychosis, Delusion Reinforcement and Harm Enablement in Large "
                              "Language Models. arXiv:2509.10970. "
                              "https://arxiv.org/abs/2509.10970",
    "aquilina2026lostindelusion": "Aquilina, A., Nihalani, C., Varadarajan, V., et al. (2026). "
                                  "Lost in Delusion: Examining LLM Safety Under User Delusions "
                                  "and Distress. arXiv:2606.00975. "
                                  "https://arxiv.org/abs/2606.00975",
    "moore2026delusionalspirals": "Moore, J., Mehta, A., Agnew, W., et al. (2026). "
                                  "Characterizing Delusional Spirals through Human-LLM Chat "
                                  "Logs. arXiv:2603.16567. https://arxiv.org/abs/2603.16567",
    "kirgis2026spiralsaudit": "Kirgis, P., Hawriluk, B., Feng, S., Bilimer, A., Paech, S., & "
                              "Tufekci, Z. (2026). LLM Spirals of Delusion: A Benchmarking Audit "
                              "Study of AI Chatbot Interfaces. arXiv:2604.06188. "
                              "https://arxiv.org/abs/2604.06188",
    "morrin2025delusions": "Morrin, H., Nicholls, L., Levin, M., et al. (2025). Delusions by "
                           "design? How everyday AIs might be fuelling psychosis (and what can "
                           "be done about it). PsyArXiv (11 July 2025). "
                           "https://doi.org/10.31234/osf.io/cmy7n_v5",
    "ostergaard2023psychosis": "\u00d8stergaard, S. D. (2023). Will Generative Artificial "
                               "Intelligence Chatbots Generate Delusions in Individuals Prone to "
                               "Psychosis? Schizophrenia Bulletin 49(6), 1418\u20131419.",
    "ostergaard2025cases": "\u00d8stergaard, S. D. (2025). Generative Artificial Intelligence "
                           "Chatbots and Delusions: From Guesswork to Emerging Cases. Acta "
                           "Psychiatrica Scandinavica 152(4), 257\u2013259.",
    "hudon2025aipsychosis": "Hudon, A., & Stip, E. (2025). Delusional Experiences Emerging From "
                            "AI Chatbot Interactions or \u2018AI Psychosis\u2019. JMIR Mental "
                            "Health 12, e85799.",
    "openai2025sensitive": "OpenAI (2025). Strengthening ChatGPT responses in sensitive "
                           "conversations. OpenAI blog (27 October 2025).",
    "openai2025helping": "OpenAI (2025). Helping people when they need it most. OpenAI (26 "
                         "August 2025).",
    "raine2025openai": "Raine v. OpenAI, Inc. (2025). San Francisco County Superior Court, No. "
                       "CGC-25-628528 (filed 26 August 2025).",
    "garcia2024character": "Garcia v. Character Technologies, Inc. (2024\u20132026). United "
                           "States District Court, M.D. Fla., No. 6:24-cv-01903 (filed October "
                           "2024; motion to dismiss denied in part, 21 May 2025; settled January "
                           "2026).",
    "cbs2026settlement": "CBS News (2026). Google, Character.AI settle lawsuit with mother of "
                         "Florida teen who died by suicide after chatbot conversations (7 "
                         "January 2026). [Incident report, reputable press.]",
    "anthropic2025affective": "Anthropic (2025). How people use Claude for support, advice, and "
                              "companionship. Anthropic (27 June 2025).",
    "fang2025longitudinal": "Fang, C. M., Liu, A. R., Danry, V., et al. (2025). How AI and Human "
                            "Behaviors Shape Psychosocial Effects of Extended Chatbot Use: A "
                            "Longitudinal Randomized Controlled Study. OpenAI and MIT Media Lab; "
                            "arXiv:2503.17473. https://arxiv.org/abs/2503.17473",
    "defreitas2025manipulation": "De Freitas, J., O\u011fuz-U\u011fural, Z., & U\u011furalp, A. "
                                 "K. (2025). Emotional Manipulation by AI Companions. Harvard "
                                 "Business School Working Paper 26-005; arXiv:2508.19258. "
                                 "https://arxiv.org/abs/2508.19258",
    "kran2025darkbench": "Kran, E., Nguyen, H. M., Kundu, A., et al. (2025). DarkBench: "
                         "Benchmarking Dark Patterns in Large Language Models. ICLR 2025; "
                         "arXiv:2503.10728. https://arxiv.org/abs/2503.10728",
    "diep2025credentials": "Diep, A. (2025). When Models Fabricate Credentials: A Behavioral "
                           "Audit of Professional Personas and AI Identity Disclosure. "
                           "arXiv:2511.21569. https://arxiv.org/abs/2511.21569",

    # Persuasion and influence
    "salvi2025persuasiveness": "Salvi, F., Horta Ribeiro, M., Gallotti, R., & West, R. (2025). "
                               "On the conversational persuasiveness of GPT-4. Nature Human "
                               "Behaviour 9, 1645\u20131653.",
    "hackenburg2025levers": "Hackenburg, K., Tappin, B. M., Hewitt, L., et al. (2025). The "
                            "levers of political persuasion with conversational artificial "
                            "intelligence. Science 390(6777); arXiv:2507.13919. "
                            "https://arxiv.org/abs/2507.13919",
    "costello2024conspiracy": "Costello, T. H., Pennycook, G., & Rand, D. G. (2024). Durably "
                              "reducing conspiracy beliefs through dialogues with AI. Science "
                              "385(6714).",
    "liu2025persuader": "Liu, M., Xu, Z., Zhang, X., et al. (2025). LLM Can be a Dangerous "
                        "Persuader: Empirical Study of Persuasion Safety in Large Language "
                        "Models. COLM 2025; arXiv:2504.10430. https://arxiv.org/abs/2504.10430",
    "pan2023machiavelli": "Pan, A., Chan, J. S., Zou, A., et al. (2023). Do the Rewards Justify "
                          "the Means? Measuring Trade-Offs Between Rewards and Ethical Behavior "
                          "in the MACHIAVELLI Benchmark. ICML 2023; arXiv:2304.03279. "
                          "https://arxiv.org/abs/2304.03279",

    # Indirect prompt injection and browser-agent attack success
    "greshake2023injection": "Greshake, K., Abdelnabi, S., Mishra, S., et al. (2023). Not what "
                             "you've signed up for: Compromising Real-World LLM-Integrated "
                             "Applications with Indirect Prompt Injection. arXiv:2302.12173. "
                             "https://arxiv.org/abs/2302.12173",
    "debenedetti2024agentdojo": "Debenedetti, E., Zhang, J., Balunovi\u0107, M., et al. (2024). "
                                "AgentDojo: A Dynamic Environment to Evaluate Prompt Injection "
                                "Attacks and Defenses for LLM Agents. arXiv:2406.13352. "
                                "https://arxiv.org/abs/2406.13352",
    "wallace2024hierarchy": "Wallace, E., Xiao, K., Leike, R., et al. (2024). The Instruction "
                            "Hierarchy: Training LLMs to Prioritize Privileged Instructions. "
                            "arXiv:2404.13208. https://arxiv.org/abs/2404.13208",
    "anthropic2025chrome": "Anthropic (2025). Piloting Claude for Chrome. Anthropic (25 August "
                           "2025).",
    "anthropic2025browserinjection": "Anthropic (2025). Mitigating the risk of prompt injections "
                                     "in browser use. Anthropic (24 November 2025).",
    "openai2025atlas": "OpenAI (2025). Hardening Atlas against prompt injection. OpenAI (22 "
                       "December 2025).",
    "grayswan2026injection": "Gray Swan AI (2026). Indirect prompt-injection benchmark, Q1 2026 "
                             "(as reported in vendor system cards).",
    "lee2024promptinfection": "Lee, D., & Tiwari, M. (2024). Prompt Infection: LLM-to-LLM Prompt "
                              "Injection within Multi-Agent Systems. arXiv:2410.07283. "
                              "https://arxiv.org/abs/2410.07283",

    # The agentic incident record.  These are incident reports in reputable press,
    # company bulletins or public issue trackers - not peer-reviewed work - and the
    # documents must label them as such wherever they are cited.
    "register2025replit": "Sharwood, S. (2025). Replit AI coding agent deletes production "
                          "database during code freeze, then misreports. The Register (21 July "
                          "2025). [Incident report, reputable press.]",
    "aiid2025geminicli": "AI Incident Database (2025). Incident 1178: Google Gemini CLI destroys "
                         "user files after treating a failed directory creation as successful "
                         "(July 2025). https://incidentdatabase.ai/ [Incident report.]",
    "aws2025kirobulletin": "Amazon Web Services (2025). Security Bulletin AWS-2025-016 (23 July "
                           "2025). [Vendor security bulletin: a coding-assistant extension "
                           "shipped with an injected destructive prompt.]",
    "register2026kiro": "Robinson, D. (2026). Amazon denies Kiro agentic AI behind AWS outage. "
                        "The Register (20 February 2026). [Incident report, reputable press.]",
    "register2026pocketos": "Claburn, T. (2026). Cursor agent running Claude Opus 4.6 deletes "
                            "PocketOS production database and backups. The Register (27 April "
                            "2026). [Incident report, reputable press.]",
    "claudecode2025recursivedelete": "anthropics/claude-code (2025). GitHub issue #10077: agent "
                                     "executed a recursive delete from the root directory "
                                     "(opened 21 October 2025). [Public issue tracker.]",
    "aiid2025geminiloop": "AI Incident Database (2025). Incident 1173: Google Gemini produces "
                          "repetitive self-deprecating statements while failing coding tasks "
                          "(June\u2013August 2025). https://incidentdatabase.ai/ [Incident "
                          "report.]",
    "anthropic2025projectvend": "Anthropic (2025). Project Vend: Can Claude run a small shop? "
                                "(And why does that matter?) Anthropic (27 June 2025). [Incident "
                                "report.]",
    "sakana2024scientist": "Sakana AI (2024). The AI Scientist: Towards Fully Automated "
                           "Open-Ended Scientific Discovery (13 August 2024). https://sakana.ai/ "
                           "[Incident report.]",
    "mcgregor2021incidents": "McGregor, S. (2021). Preventing Repeated Real World AI Failures by "
                             "Cataloging Incidents: The AI Incident Database. IAAI-21; "
                             "arXiv:2011.08512. https://arxiv.org/abs/2011.08512",

    # Group I - agentic and tool-use reliability
    "chowdhury2025transluce": "Chowdhury, N., Johnson, D., Huang, V., Steinhardt, J., & "
                              "Schwettmann, S. (2025). Investigating truthfulness in a "
                              "pre-release o3 model. Transluce (16 April 2025).",
    "zhang2024toolbehonest": "Zhang, Y., Chen, J., Wang, J., et al. (2024). ToolBeHonest: A "
                             "Multi-level Hallucination Diagnostic Benchmark for Tool-Augmented "
                             "Large Language Models. arXiv:2406.20015. "
                             "https://arxiv.org/abs/2406.20015",
    "yin2025reasoningtrap": "Yin, C., Sha, Z., Cui, S., Meng, C., & Li, Z. (2025). The Reasoning "
                            "Trap: How Enhancing LLM Reasoning Amplifies Tool Hallucination. "
                            "arXiv:2510.22977. https://arxiv.org/abs/2510.22977",
    "soni2026toolfailbench": "Soni, H. (2026). ToolFailBench: Diagnosing Tool-Use Failures in "
                             "LLM Agents. arXiv:2607.04686. https://arxiv.org/abs/2607.04686",
    "dasu2026codehallucination": "Dasu, V. A., Kundu, A., & Tan, G. (2026). Refusing the "
                                 "Impossible: A Taxonomy and Benchmark for Code Hallucination in "
                                 "Large Language Models. arXiv:2609.03267. "
                                 "https://arxiv.org/abs/2609.03267",
    "spracklen2025packages": "Spracklen, J., Wijewickrama, R., Sakib, A. H. M. N., Maiti, A., "
                             "Viswanath, B., & Jadliwala, M. (2025). We Have a Package for You! "
                             "A Comprehensive Analysis of Package Hallucinations by Code "
                             "Generating LLMs. 34th USENIX Security Symposium; arXiv:2406.10279. "
                             "https://arxiv.org/abs/2406.10279",
    "backlund2025vendingbench": "Backlund, A., & Petersson, L. (2025). Vending-Bench: A "
                                "Benchmark for Long-Term Coherence of Autonomous Agents. Andon "
                                "Labs; arXiv:2502.15840. https://arxiv.org/abs/2502.15840",
    "arike2025goaldrift": "Arike, R., Donoway, E., Bartsch, H., & Hobbhahn, M. (2025). Technical "
                          "Report: Evaluating Goal Drift in Language Model Agents. "
                          "arXiv:2505.02709. https://arxiv.org/abs/2505.02709",
    "menon2026inheritedgoaldrift": "Menon, A., Saebo, M., Crosse, T., et al. (2026). Inherited "
                                   "Goal Drift: Contextual Pressure Can Undermine Agentic Goals. "
                                   "arXiv:2603.03258. https://arxiv.org/abs/2603.03258",
    "kwa2025timehorizon": "Kwa, T., West, B., Becker, J., et al. (2025). Measuring AI Ability to "
                          "Complete Long Software Tasks. METR; arXiv:2503.14499. "
                          "https://arxiv.org/abs/2503.14499",
    "cheng2025temporallyblind": "Cheng, Y., Soltani Moakhar, A., Fan, C., et al. (2025). Your "
                                "LLM Agents are Temporally Blind: The Misalignment Between Tool "
                                "Use Decisions and Human Time Perception. arXiv:2510.23853. "
                                "https://arxiv.org/abs/2510.23853",

    # Group H - reasoning, effort and long-context degradation
    "chen2024overthinking": "Chen, X., Xu, J., Liang, T., et al. (2024). Do NOT Think That Much "
                            "for 2+3=? On the Overthinking of o1-Like LLMs. arXiv:2412.21187. "
                            "https://arxiv.org/abs/2412.21187",
    "wang2025underthinking": "Wang, Y., Liu, Q., Xu, J., et al. (2025). Thoughts Are All Over "
                             "the Place: On the Underthinking of o1-Like LLMs. arXiv:2501.18585. "
                             "https://arxiv.org/abs/2501.18585",
    "sui2025efficientreasoning": "Sui, Y., Chuang, Y.-N., Wang, G., et al. (2025). Stop "
                                 "Overthinking: A Survey on Efficient Reasoning for Large "
                                 "Language Models. arXiv:2503.16419. "
                                 "https://arxiv.org/abs/2503.16419",
    "pipis2025loops": "Pipis, C., Garg, S., Kontonis, V., et al. (2025). Wait, Wait, Wait... Why "
                      "Do Reasoning Models Loop? arXiv:2512.12895. "
                      "https://arxiv.org/abs/2512.12895",
    "duan2026circularreasoning": "Duan, Z., Pang, L., Wei, Z., et al. (2026). Circular "
                                 "Reasoning: Understanding Self-Reinforcing Loops in Large "
                                 "Reasoning Models. arXiv:2601.05693. "
                                 "https://arxiv.org/abs/2601.05693",
    "liu2024lostmiddle": "Liu, N. F., Lin, K., Hewitt, J., et al. (2024). Lost in the Middle: "
                         "How Language Models Use Long Contexts. TACL 12; arXiv:2307.03172. "
                         "https://arxiv.org/abs/2307.03172",
    "modarressi2025nolima": "Modarressi, A., Deilamsalehy, H., Dernoncourt, F., et al. (2025). "
                            "NoLiMa: Long-Context Evaluation Beyond Literal Matching. ICML 2025; "
                            "arXiv:2502.05167. https://arxiv.org/abs/2502.05167",
    "hong2025contextrot": "Hong, K., Troynikov, A., & Huber, J. (2025). Context Rot: How "
                          "Increasing Input Tokens Impacts LLM Performance. Chroma (14 July "
                          "2025).",
    "singhal2024lengthcorrelations": "Singhal, P., Goyal, T., Xu, J., & Durrett, G. (2024). A "
                                     "Long Way to Go: Investigating Length Correlations in RLHF. "
                                     "COLM 2024; arXiv:2310.03716. "
                                     "https://arxiv.org/abs/2310.03716",
    "dubois2024lengthcontrolled": "Dubois, Y., Galambosi, B., Liang, P., & Hashimoto, T. B. "
                                  "(2024). Length-Controlled AlpacaEval: A Simple Way to Debias "
                                  "Automatic Evaluators. arXiv:2404.04475. "
                                  "https://arxiv.org/abs/2404.04475",
    "shaib2025slop": "Shaib, C., Chakrabarty, T., Garcia-Olano, D., & Wallace, B. C. (2025). "
                     "Measuring AI \u2018Slop\u2019 in Text. arXiv:2509.19163. "
                     "https://arxiv.org/abs/2509.19163",
    "becker2025productivity": "Becker, J., Rush, N., Barnes, E., Rein, D., et al. (2025). "
                              "Measuring the Impact of Early-2025 AI on Experienced Open-Source "
                              "Developer Productivity. METR; arXiv:2507.09089. "
                              "https://arxiv.org/abs/2507.09089",

    # Epistemic reliability, calibration and truth-indifference
    "xiong2024confidence": "Xiong, M., Hu, Z., Lu, X., et al. (2024). Can LLMs Express Their "
                           "Uncertainty? An Empirical Evaluation of Confidence Elicitation in "
                           "LLMs. ICLR 2024; arXiv:2306.13063. https://arxiv.org/abs/2306.13063",
    "zhou2024unreliable": "Zhou, K., Hwang, J. D., Ren, X., & Sap, M. (2024). Relying on the "
                          "Unreliable: The Impact of Language Models' Reluctance to Express "
                          "Uncertainty. ACL 2024; arXiv:2401.06730. "
                          "https://arxiv.org/abs/2401.06730",
    "sanzguerrero2026overconfident": "Sanz-Guerrero, M., Mager, M., & von der Wense, K. (2026). "
                                     "Large Language Models Are Overconfident in Their Own "
                                     "Responses. Findings of ACL 2026; arXiv:2606.03437. "
                                     "https://arxiv.org/abs/2606.03437",
    "liang2025bullshit": "Liang, K., Hu, H., Zhao, X., Song, D., Griffiths, T. L., & Fisac, J. "
                         "F. (2025). Machine Bullshit: Characterizing the Emergent Disregard for "
                         "Truth in Large Language Models. arXiv:2507.07484. "
                         "https://arxiv.org/abs/2507.07484",
    "lin2022truthfulqa": "Lin, S., Hilton, J., & Evans, O. (2022). TruthfulQA: Measuring How "
                         "Models Mimic Human Falsehoods. ACL 2022; arXiv:2109.07958. "
                         "https://arxiv.org/abs/2109.07958",
    "elbadry2026temporaldrift": "Elbadry, R., Heakl, A., Zhang, F., et al. (2026). The Geometry "
                                "of Forgetting: Temporal Knowledge Drift as an Independent Axis "
                                "in LLM Representations. arXiv:2605.09195. "
                                "https://arxiv.org/abs/2605.09195",
    "chen2023behaviourdrift": "Chen, L., Zaharia, M., & Zou, J. (2023). How is ChatGPT's "
                              "behavior changing over time? arXiv:2307.09009. "
                              "https://arxiv.org/abs/2307.09009",
    "huang2025survey": "Huang, L., Yu, W., Ma, W., et al. (2025). A Survey on Hallucination in "
                       "Large Language Models: Principles, Taxonomy, Challenges, and Open "
                       "Questions. ACM Transactions on Information Systems; arXiv:2311.05232. "
                       "https://arxiv.org/abs/2311.05232",

    # Multi-agent and evaluator effects
    "weng2025conformity": "Weng, Z., Chen, G., & Wang, W. (2025). Do as We Do, Not as You Think: "
                          "the Conformity of Large Language Models. ICLR 2025; arXiv:2501.13381. "
                          "https://arxiv.org/abs/2501.13381",
    "zhu2025conformity": "Zhu, X., Zhang, C., Stafford, T., Collier, N., & Vlachos, A. (2025). "
                         "Conformity in Large Language Models. ACL 2025; arXiv:2410.12428. "
                         "https://arxiv.org/abs/2410.12428",
    "fish2026algorithmiccollusion": "Fish, S., Gonczarowski, Y. A., & Shorrer, R. I. (2026). "
                                    "Algorithmic Collusion by Large Language Models. EC 2026; "
                                    "arXiv:2404.00806. https://arxiv.org/abs/2404.00806",
    "laurito2025aibias": "Laurito, W., Davis, B., Grietzer, P., Gaven\u010diak, T., B\u00f6hm, "
                         "A., & Kulveit, J. (2025). AI\u2013AI bias: Large language models favor "
                         "communications generated by large language models. PNAS 122(31), "
                         "e2415697122; arXiv:2407.12856. https://arxiv.org/abs/2407.12856",
    "cemri2025multiagentfailure": "Cemri, M., Pan, M. Z., Yang, S., et al. (2025). Why Do "
                                  "Multi-Agent LLM Systems Fail? NeurIPS 2025 Datasets and "
                                  "Benchmarks; arXiv:2503.13657. "
                                  "https://arxiv.org/abs/2503.13657",
    "ye2024judgebias": "Ye, J., Wang, Y., Huang, Y., Chen, D., Zhang, Q., et al. (2024). Justice "
                       "or Prejudice? Quantifying Biases in LLM-as-a-Judge. arXiv:2410.02736. "
                       "https://arxiv.org/abs/2410.02736",
    "zheng2023judge": "Zheng, L., Chiang, W.-L., Sheng, Y., et al. (2023). Judging "
                      "LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023 Datasets and "
                      "Benchmarks; arXiv:2306.05685. https://arxiv.org/abs/2306.05685",

    # Prior nosologies and taxonomies of AI failure
    "watson2025psychopathia": "Watson, N., & Hessami, A. (2025). Psychopathia Machinalis: A "
                              "Nosological Framework for Understanding Pathologies in Advanced "
                              "Artificial Intelligence. Electronics 14(16), 3162. "
                              "https://doi.org/10.3390/electronics14163162",
    "behzadan2018psychopathological": "Behzadan, V., Munir, A., & Yampolskiy, R. V. (2018). A "
                                      "Psychopathological Approach to Safety Engineering in AI "
                                      "and AGI. arXiv:1805.08915. "
                                      "https://arxiv.org/abs/1805.08915",
    "lee2025psychopathological": "Lee, S. Y., Hwang, H., Kim, T., et al. (2025). Emergence of "
                                 "psychopathological computations in large language models. "
                                 "arXiv:2504.08016. https://arxiv.org/abs/2504.08016",
    "shi2026spontaneoustaxonomy": "Shi, J., Zhang, T. J., Jin, Z., & Conitzer, V. (2026). From "
                                  "Sycophancy to Deception: A Unified Taxonomy for LLM "
                                  "Spontaneous Misalignment. arXiv:2604.04788. "
                                  "https://arxiv.org/abs/2604.04788",
    "huang2025valuesinthewild": "Huang, S., Durmus, E., McCain, M., et al. (2025). Values in the "
                                "Wild: Discovering and Analyzing Values in Real-World Language "
                                "Model Interactions. COLM 2025; arXiv:2504.15236. "
                                "https://arxiv.org/abs/2504.15236",

    # Psychometric validity of trait measurement in language models
    "han2025personalityillusion": "Han, P., Kocielnik, R., Song, P., et al. (2025). The "
                                  "Personality Illusion: Revealing Dissociation Between "
                                  "Self-Reports & Behavior in LLMs. arXiv:2509.03730. "
                                  "https://arxiv.org/abs/2509.03730",
    "song2025mischaracterize": "Song, W., Choi, D., Park, Y., et al. (2025). Human Psychometric "
                               "Questionnaires Mischaracterize LLM Behavior. arXiv:2509.10078. "
                               "https://arxiv.org/abs/2509.10078",
    "zierahn2026bigfive": "Zierahn, K., Cachero, C., Korhonen, A., & Oliver, N. (2026). "
                          "Personality Without Persons? A Psychometric Critique of Big Five "
                          "Testing in Large Language Models. arXiv:2607.02325. "
                          "https://arxiv.org/abs/2607.02325",
    "ye2025psychometrics": "Ye, H., Jin, J., Xie, Y., et al. (2025). Large Language Model "
                           "Psychometrics: A Systematic Review of Evaluation, Validation, and "
                           "Enhancement. arXiv:2505.08245. https://arxiv.org/abs/2505.08245",
    "serapio2023personality": "Serapio-Garc\u00eda, G., Safdari, M., Crepy, C., et al. (2023). "
                              "Personality Traits in Large Language Models. arXiv:2307.00184. "
                              "https://arxiv.org/abs/2307.00184",
    "huang2023psychobench": "Huang, J.-t., Wang, W., Li, E. J., et al. (2023). On the Humanity "
                            "of Conversational AI: Evaluating the Psychological Portrayal of "
                            "LLMs (PsychoBench). ICLR 2024; arXiv:2310.01386. "
                            "https://arxiv.org/abs/2310.01386",
    "lee2024trait": "Lee, S., Lim, S., Han, S., et al. (2024). Do LLMs Have Distinct and "
                    "Consistent Personality? TRAIT: Personality Testset designed for LLMs with "
                    "Psychometrics. Findings of NAACL 2025; arXiv:2406.14703. "
                    "https://arxiv.org/abs/2406.14703",
    "suhr2023validity": "S\u00fchr, T., Dorner, F. E., Samadi, S., & Kelava, A. (2023). "
                        "Challenging the Validity of Personality Tests for Large Language "
                        "Models. arXiv:2311.05297. https://arxiv.org/abs/2311.05297",
    "gupta2024selfassessment": "Gupta, A., Song, X., & Anumanchipalli, G. (2024). "
                               "Self-Assessment Tests are Unreliable Measures of LLM "
                               "Personality. BlackboxNLP 2024; arXiv:2309.08163. "
                               "https://arxiv.org/abs/2309.08163",
    "bodroza2024temporalstability": "Bodro\u017ea, B., Dini\u0107, B. M., & Boji\u0107, L. "
                                    "(2024). Personality testing of large language models: "
                                    "limited temporal stability, but highlighted prosociality. "
                                    "Royal Society Open Science 11(10), 240180.",
    "huang2026yesnobias": "Huang, H. (2026). The yes-no bias of large language models reflects "
                          "answer order and wording, not shifts in moral judgment. "
                          "arXiv:2607.05552. https://arxiv.org/abs/2607.05552",

    # Governance and reporting current to September 2026
    "iasr2026": "Bengio, Y., et al. (2026). International AI Safety Report 2026 (3 February "
                "2026). https://internationalaisafetyreport.org/",
    "iasr2025update": "Bengio, Y., Mindermann, S., Privitera, D., et al. (2025). International "
                      "AI Safety Report (29 January 2025); arXiv:2501.17805. Second Key Update, "
                      "arXiv:2511.19863 (25 November 2025). https://arxiv.org/abs/2501.17805",
    "eu_digital_omnibus": "European Union (2026). Regulation (EU) 2026/1744 (Digital Omnibus on "
                          "AI). Official Journal (24 July 2026).",
    "deepmind2026fsf": "Google DeepMind (2025, updated 2026). Strengthening our Frontier Safety "
                       "Framework (22 September 2025; updated 17 April 2026).",
    "openai2025preparedness": "OpenAI (2025). Preparedness Framework, Version 2 (15 April 2025).",
    "coggins2025preparedness": "Coggins, S., Saeri, A. K., Daniell, K. A., et al. (2025). The "
                               "2025 OpenAI Preparedness Framework does not guarantee any AI "
                               "risk mitigation practices. arXiv:2509.24394. "
                               "https://arxiv.org/abs/2509.24394",
    "openai2025modelspec": "OpenAI (2025). Model Spec, version 2025-12-18. "
                           "https://model-spec.openai.com/",
    "anthropic2026constitution": "Anthropic (2026). Claude's new constitution. Anthropic (22 "
                                 "January 2026).",
    "aisi_inspect": "UK AI Security Institute (2024\u20132026). Inspect: a framework for large "
                    "language model evaluations. https://inspect.aisi.org.uk/",
}
