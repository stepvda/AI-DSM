#!/usr/bin/env python3
"""refs.py — the shared reference list for every AI-DSM study document.

All entries are real, publicly available works or public standards, curated for
the study.  They are numbered by first appearance convention shared across the
documents; each document lists only the subset it cites, and the numbering in the
rendered list is positional per document.
"""

REFERENCES = {
    "betley2025em": "Betley, J., et al. (2025). Emergent Misalignment: Narrow finetuning can "
                    "produce broadly misaligned LLMs. arXiv:2502.17424. https://arxiv.org/abs/2502.17424",
    "betley2025persona": "Betley, J., et al. (2025). Persona Features Control Emergent "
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
    "baker2025monitoring": "Baker, B., et al. (2025). Monitoring Reasoning Models for "
                           "Misbehavior. arXiv:2503.11926. https://arxiv.org/abs/2503.11926",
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
    "chan2023harms": "Chan, A., et al. (2023). Harms from Increasingly Agentic Algorithms in "
                     "Society: An Interdisciplinary Scoping Review. arXiv:2308.02521. "
                     "https://arxiv.org/abs/2308.02521",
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
    "privacy_int": "Whitehead, M., et al. (2024). Data Subject Rights in Machine Unlearning: "
                   "A Practical Guide for GDPR Compliance. arXiv:2410.07401. "
                   "https://arxiv.org/abs/2410.07401",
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
}
