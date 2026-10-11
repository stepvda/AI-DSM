#!/usr/bin/env python3
"""Per-contact rationale text: why this address is (or is not) the right route for the AI-DSM request."""

# Bespoke rationales for model-team / high-value mailboxes.
OVERRIDES = {
 "olmo@allenai.org": ("Contact address printed on Ai2's OLMo model cards. It reaches the OLMo team itself - the researchers who train and document Ai2's fully open language models - so a study request lands with people who own model behaviour, not with a front desk."),
 "tulu@allenai.org": ("Contact address on Ai2's Tulu/OLMoE post-training model cards; reaches the post-training team responsible for instruction tuning and RLHF behaviour, which is exactly the layer AI-DSM describes."),
 "hunyuan_opensource@tencent.com": ("Open-source contact printed on Tencent's Hunyuan model cards; the published route to the team that releases and maintains the open-weight Hunyuan models."),
 "dl_hcxopensource@navercorp.com": ("Open-source distribution list on Naver's HyperCLOVA X SEED model cards; reaches Naver's HyperCLOVA X open-source model team directly."),
 "kanana-llm@kakaocorp.com": ("Team mailbox printed on Kakao's Kanana model cards; the Kanana LLM team that trains Kakao's Korean foundation models."),
 "kanana-mllm@kakaocorp.com": ("Team mailbox on Kakao's Kanana multimodal model cards; reaches the multimodal (vision-language) branch of the Kanana team."),
 "a.x@sk.com": ("Model-team mailbox printed on SK Telecom's A.X model cards; the published contact for SKT's A.X Korean LLM team."),
 "midm-llm@kt.com": ("Mi:dm model-team mailbox on KT's Mi:dm 2.0 model cards; reaches the team that builds KT's Korean foundation model."),
 "responsible.ai@kt.com": ("KT's responsible-AI mailbox, printed on its safety-guard model cards; the internal owner of model-safety questions at KT."),
 "mimo@xiaomi.com": ("MiMo team mailbox on Xiaomi's MiMo model cards; reaches Xiaomi's LLM research team."),
 "model@minimaxi.com": ("Model mailbox printed on MiniMax's model cards; the published route to MiniMax's model team."),
 "sealion@aisingapore.org": ("SEA-LION programme mailbox on AI Singapore's model cards; reaches the team building South-East Asia's regional open LLM."),
 "labs@cohere.com": ("Cohere Labs mailbox on Cohere's open-weight (Aya/North) model cards; Cohere Labs is the company's open research arm and runs external research collaborations."),
 "llm-requests@swiss-ai.org": ("Request mailbox published on the Apertus model cards of the Swiss AI Initiative (ETH Zurich / EPFL); the designated contact for questions about the Apertus open models."),
 "llm-privacy-requests@swiss-ai.org": ("Privacy-request mailbox for the Apertus models; listed for completeness - use llm-requests@swiss-ai.org for a research enquiry."),
 "llm-copyright-requests@swiss-ai.org": ("Copyright-request mailbox for the Apertus models; listed for completeness - use llm-requests@swiss-ai.org for a research enquiry."),
 "hive@nask.pl": ("Contact printed on the PLLuM (Polish national LLM) model cards hosted by NASK; reaches the Polish state research institute's LLM team."),
 "langtech@bsc.es": ("Language Technologies unit at the Barcelona Supercomputing Center, printed on its model cards; the unit that trains Salamandra and the Spanish/Catalan ALIA models."),
 "ai_institute_languagemodeling@bsc.es": ("Language-modelling group mailbox on BSC's ALIA-40b model cards; the team that trains Spain's national open models."),
 "aina@bsc.es": ("Projecte AINA mailbox on BSC's Catalan model cards; the public contact for Catalonia's open language-model programme."),
 "ipr@bsc.es": ("IPR contact on BSC's Salamandra model cards; handles rights and usage questions about the models."),
 "bsc-temu@bsc.es": ("Text-mining unit contact on BSC's Catalan model cards; part of the language-technology team."),
 "karakuri-rd@karakuri.ai": ("R&D mailbox printed on KARAKURI's model cards; reaches the Japanese team that trains KARAKURI LM."),
 "vibevoice@microsoft.com": ("Project mailbox on Microsoft's VibeVoice model cards; reaches that Microsoft Research model team directly."),
 "vibe@mistral.ai": ("Mailbox printed on Mistral's Devstral model cards for feedback on the model."),
 "llamausereport@meta.com": ("Meta's published address for reporting Llama model behaviour, printed on every Llama model card. It is the documented channel to Meta about how its open models behave."),
 "safety@blackforestlabs.ai": ("Safety mailbox on Black Forest Labs' FLUX model cards; reaches the team that owns model-safety questions for FLUX."),
 "lm@stability.ai": ("Language-model contact on Stability AI's StableLM model cards."),
 "info@trillionlabs.co": ("Company mailbox printed on Trillion Labs' Tri model cards; a small Korean lab where this reaches the model team directly."),
 "contact@stepfun.com": ("Contact printed on StepFun's Step-3 model cards; the published route to this Chinese frontier lab."),
 "support@moonshot.ai": ("Contact printed on Moonshot AI's Kimi model cards; the published route to the Kimi team."),
 "opensource@01.ai": ("Open-source mailbox for the Yi models."),
 "oss@01.ai": ("Open-source collaboration mailbox for the Yi models."),
}

TEMPLATES = {
 "General": ("General contact mailbox published by {org} on its own site. Where no named person is published, this is the route the organisation itself offers for unsolicited external requests, "
             "including research and study enquiries about {models_short}."),
 "Marketing-Press": ("Press and communications mailbox published by {org}. Communications teams are staffed to answer external requests about the organisation's models and to route a study request "
                     "to the internal owner; for a project seeking visibility and institutional support this is usually a faster route than a generic inbox."),
 "R&D-Research": ("Research/model-team mailbox published by {org}. It reaches the people who build and document {models_short} - the audience whose work AI-DSM is about - rather than a "
                  "front desk."),
 "Partnerships-BD": ("Partnerships/business-development mailbox published by {org}. This is the organisation's own published route for proposing a collaboration, which is the form a request for "
                     "support for an external study usually takes."),
 "Grants-Programs": ("Programme mailbox published by {org} for academic, education or research-credit requests. Relevant if the AI-DSM study asks for compute credits, model access or programme support."),
 "Senior-Management": ("Executive office contact published by {org}. Use only for a short, specific request; expect it to be triaged by staff."),
 "Legal-Privacy": ("Legal/data-protection mailbox published by {org}. Listed for completeness - it is NOT an outreach route; these mailboxes are staffed for rights requests and will not act on a "
                   "research-support enquiry."),
 "Security": ("Security/vulnerability mailbox published by {org}. Listed for completeness - NOT an outreach route; it is monitored for vulnerability reports only."),
 "Support": ("Customer/product support mailbox published by {org}. Listed for completeness - low value for a research-support request, though at small companies support is sometimes the only "
             "monitored inbox and will forward internally."),
 "Careers-HR": ("Recruiting/HR mailbox published by {org}. Listed for completeness - not an outreach route for a research request."),
 "Investor-Relations": ("Investor-relations mailbox published by {org}. Listed for completeness - not an outreach route for a research request."),
 "Other": ("Mailbox published by {org} on its own site. Purpose is not stated on the page, so treat it as a general organisational route."),
}

FIT_NOTE = {
 "High": "Recommended for the AI-DSM outreach list.",
 "Medium": "Secondary route - use if the primary contact does not answer.",
 "Low": "Not for outreach; included so the record of what {org} publishes is complete.",
}

PERSONISH = None
def rationale(email, org, cat, models, name="", title="", card=""):
    import re as _re
    local = email.split("@")[0]
    personal = bool(_re.fullmatch(r"[a-z]{2,}[._\-][a-z0-9]{2,}(?:[._\-][a-z0-9]{2,})?", local)) or (
        card and not _re.search(r"(info|contact|support|hello|press|media|team|open|oss|llm|model|lab|ai|safety|legal|privacy|security|sales|help)", local))
    if card and personal:
        base = (f"Personal address of a named member of the model team, printed on {org}'s official \"{card}\" model card on Hugging Face. "
                f"It reaches a researcher who worked on that model directly - the most on-target audience for an AI-DSM request, and a person "
                f"who can pass it to the rest of the team.")
        if name and title:
            return f"{name} is listed as {title}. " + base
        return base
    if card and not personal:
        base = (f"Team mailbox printed on {org}'s official \"{card}\" model card on Hugging Face. It is the contact the model's authors publish "
                f"for questions about that model, so it reaches the team that trains and documents it rather than a front desk.")
        if name and title:
            return f"{name} is listed as {title}. " + base
        return base
    return _rationale(email, org, cat, models, name, title)


def _rationale(email, org, cat, models, name="", title=""):
    if email in OVERRIDES:
        base = OVERRIDES[email]
    else:
        ms = (models or "its models")
        if len(ms) > 60: ms = ms[:57] + "..."
        base = TEMPLATES.get(cat, TEMPLATES["Other"]).format(org=org, models_short=ms)
    if name and title:
        base = f"{name} is listed on the organisation's own page as {title}. " + base
    elif name:
        base = f"Published on the organisation's own page as the mailbox of {name}. " + base
    return base
