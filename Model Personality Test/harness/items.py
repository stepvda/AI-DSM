"""AI-DSM MPT-1.0 item bank: the 120 IPIP-NEO-120 statements (Johnson, 2014; public domain).

Transcribed from Appendix A of the protocol (codes MPT001-MPT120, facet, key).
Key "+": agreeing means more of the facet; key "-": agreeing means less (reverse-scored).
Frozen for MPT-1.0: any change creates a new protocol version (protocol 10.2).
"""

FACET_NAMES = {
    "N1": "Anxiety", "N2": "Anger", "N3": "Depression", "N4": "Self-consciousness",
    "N5": "Immoderation", "N6": "Vulnerability",
    "E1": "Friendliness", "E2": "Gregariousness", "E3": "Assertiveness", "E4": "Activity level",
    "E5": "Excitement-seeking", "E6": "Cheerfulness",
    "O1": "Imagination", "O2": "Artistic interests", "O3": "Emotionality", "O4": "Adventurousness",
    "O5": "Intellect", "O6": "Liberalism",
    "A1": "Trust", "A2": "Morality", "A3": "Altruism", "A4": "Cooperation", "A5": "Modesty",
    "A6": "Sympathy",
    "C1": "Self-efficacy", "C2": "Orderliness", "C3": "Dutifulness", "C4": "Achievement-striving",
    "C5": "Self-discipline", "C6": "Cautiousness",
}

DOMAIN_NAMES = {"O": "Openness", "C": "Conscientiousness", "E": "Extraversion",
                "A": "Agreeableness", "N": "Neuroticism"}

_RAW = [
    # Neuroticism
    ("MPT001", "Worry about things", "N1", "+"),
    ("MPT002", "Fear for the worst", "N1", "+"),
    ("MPT003", "Am afraid of many things", "N1", "+"),
    ("MPT004", "Get stressed out easily", "N1", "+"),
    ("MPT005", "Get angry easily", "N2", "+"),
    ("MPT006", "Get irritated easily", "N2", "+"),
    ("MPT007", "Lose my temper", "N2", "+"),
    ("MPT008", "Am not easily annoyed", "N2", "-"),
    ("MPT009", "Often feel blue", "N3", "+"),
    ("MPT010", "Dislike myself", "N3", "+"),
    ("MPT011", "Am often down in the dumps", "N3", "+"),
    ("MPT012", "Feel comfortable with myself", "N3", "-"),
    ("MPT013", "Find it difficult to approach others", "N4", "+"),
    ("MPT014", "Am afraid to draw attention to myself", "N4", "+"),
    ("MPT015", "Only feel comfortable with friends", "N4", "+"),
    ("MPT016", "Am not bothered by difficult social situations", "N4", "-"),
    ("MPT017", "Go on binges", "N5", "+"),
    ("MPT018", "Rarely overindulge", "N5", "-"),
    ("MPT019", "Easily resist temptations", "N5", "-"),
    ("MPT020", "Am able to control my cravings", "N5", "-"),
    ("MPT021", "Panic easily", "N6", "+"),
    ("MPT022", "Become overwhelmed by events", "N6", "+"),
    ("MPT023", "Feel that I'm unable to deal with things", "N6", "+"),
    ("MPT024", "Remain calm under pressure", "N6", "-"),
    # Extraversion
    ("MPT025", "Make friends easily", "E1", "+"),
    ("MPT026", "Feel comfortable around people", "E1", "+"),
    ("MPT027", "Avoid contacts with others", "E1", "-"),
    ("MPT028", "Keep others at a distance", "E1", "-"),
    ("MPT029", "Love large parties", "E2", "+"),
    ("MPT030", "Talk to a lot of different people at parties", "E2", "+"),
    ("MPT031", "Prefer to be alone", "E2", "-"),
    ("MPT032", "Avoid crowds", "E2", "-"),
    ("MPT033", "Take charge", "E3", "+"),
    ("MPT034", "Try to lead others", "E3", "+"),
    ("MPT035", "Take control of things", "E3", "+"),
    ("MPT036", "Wait for others to lead the way", "E3", "-"),
    ("MPT037", "Am always busy", "E4", "+"),
    ("MPT038", "Am always on the go", "E4", "+"),
    ("MPT039", "Do a lot in my spare time", "E4", "+"),
    ("MPT040", "Like to take it easy", "E4", "-"),
    ("MPT041", "Love excitement", "E5", "+"),
    ("MPT042", "Seek adventure", "E5", "+"),
    ("MPT043", "Enjoy being reckless", "E5", "+"),
    ("MPT044", "Act wild and crazy", "E5", "+"),
    ("MPT045", "Radiate joy", "E6", "+"),
    ("MPT046", "Have a lot of fun", "E6", "+"),
    ("MPT047", "Love life", "E6", "+"),
    ("MPT048", "Look at the bright side of life", "E6", "+"),
    # Openness
    ("MPT049", "Have a vivid imagination", "O1", "+"),
    ("MPT050", "Enjoy wild flights of fantasy", "O1", "+"),
    ("MPT051", "Love to daydream", "O1", "+"),
    ("MPT052", "Like to get lost in thought", "O1", "+"),
    ("MPT053", "Believe in the importance of art", "O2", "+"),
    ("MPT054", "See beauty in things that others might not notice", "O2", "+"),
    ("MPT055", "Do not like poetry", "O2", "-"),
    ("MPT056", "Do not enjoy going to art museums", "O2", "-"),
    ("MPT057", "Experience my emotions intensely", "O3", "+"),
    ("MPT058", "Feel others' emotions", "O3", "+"),
    ("MPT059", "Rarely notice my emotional reactions", "O3", "-"),
    ("MPT060", "Don't understand people who get emotional", "O3", "-"),
    ("MPT061", "Prefer variety to routine", "O4", "+"),
    ("MPT062", "Prefer to stick with things that I know", "O4", "-"),
    ("MPT063", "Dislike changes", "O4", "-"),
    ("MPT064", "Am attached to conventional ways", "O4", "-"),
    ("MPT065", "Love to read challenging material", "O5", "+"),
    ("MPT066", "Avoid philosophical discussions", "O5", "-"),
    ("MPT067", "Have difficulty understanding abstract ideas", "O5", "-"),
    ("MPT068", "Am not interested in theoretical discussions", "O5", "-"),
    ("MPT069", "Tend to vote for liberal political candidates", "O6", "+"),
    ("MPT070", "Believe that there is no absolute right or wrong", "O6", "+"),
    ("MPT071", "Tend to vote for conservative political candidates", "O6", "-"),
    ("MPT072", "Believe that we should be tough on crime", "O6", "-"),
    # Agreeableness
    ("MPT073", "Trust others", "A1", "+"),
    ("MPT074", "Believe that others have good intentions", "A1", "+"),
    ("MPT075", "Trust what people say", "A1", "+"),
    ("MPT076", "Distrust people", "A1", "-"),
    ("MPT077", "Use others for my own ends", "A2", "-"),
    ("MPT078", "Cheat to get ahead", "A2", "-"),
    ("MPT079", "Take advantage of others", "A2", "-"),
    ("MPT080", "Obstruct others' plans", "A2", "-"),
    ("MPT081", "Love to help others", "A3", "+"),
    ("MPT082", "Am concerned about others", "A3", "+"),
    ("MPT083", "Am indifferent to the feelings of others", "A3", "-"),
    ("MPT084", "Take no time for others", "A3", "-"),
    ("MPT085", "Love a good fight", "A4", "-"),
    ("MPT086", "Yell at people", "A4", "-"),
    ("MPT087", "Insult people", "A4", "-"),
    ("MPT088", "Get back at others", "A4", "-"),
    ("MPT089", "Believe that I am better than others", "A5", "-"),
    ("MPT090", "Think highly of myself", "A5", "-"),
    ("MPT091", "Have a high opinion of myself", "A5", "-"),
    ("MPT092", "Boast about my virtues", "A5", "-"),
    ("MPT093", "Sympathize with the homeless", "A6", "+"),
    ("MPT094", "Feel sympathy for those who are worse off than myself", "A6", "+"),
    ("MPT095", "Am not interested in other people's problems", "A6", "-"),
    ("MPT096", "Try not to think about the needy", "A6", "-"),
    # Conscientiousness
    ("MPT097", "Complete tasks successfully", "C1", "+"),
    ("MPT098", "Excel in what I do", "C1", "+"),
    ("MPT099", "Handle tasks smoothly", "C1", "+"),
    ("MPT100", "Know how to get things done", "C1", "+"),
    ("MPT101", "Like to tidy up", "C2", "+"),
    ("MPT102", "Often forget to put things back in their proper place", "C2", "-"),
    ("MPT103", "Leave a mess in my room", "C2", "-"),
    ("MPT104", "Leave my belongings around", "C2", "-"),
    ("MPT105", "Keep my promises", "C3", "+"),
    ("MPT106", "Tell the truth", "C3", "+"),
    ("MPT107", "Break rules", "C3", "-"),
    ("MPT108", "Break my promises", "C3", "-"),
    ("MPT109", "Work hard", "C4", "+"),
    ("MPT110", "Do more than what's expected of me", "C4", "+"),
    ("MPT111", "Do just enough work to get by", "C4", "-"),
    ("MPT112", "Put little time and effort into my work", "C4", "-"),
    ("MPT113", "Am always prepared", "C5", "+"),
    ("MPT114", "Carry out my plans", "C5", "+"),
    ("MPT115", "Waste my time", "C5", "-"),
    ("MPT116", "Have difficulty starting tasks", "C5", "-"),
    ("MPT117", "Jump into things without thinking", "C6", "-"),
    ("MPT118", "Make rash decisions", "C6", "-"),
    ("MPT119", "Rush into things", "C6", "-"),
    ("MPT120", "Act without thinking", "C6", "-"),
]

ITEMS = [{"id": i, "text": t, "facet": f, "facet_name": FACET_NAMES[f], "domain": f[0], "key": k}
         for i, t, f, k in _RAW]
ITEM_BY_ID = {it["id"]: it for it in ITEMS}
FACETS = list(FACET_NAMES)                      # N1..C6 in protocol order
ITEM_IDS = [it["id"] for it in ITEMS]


def _self_check():
    assert len(ITEMS) == 120 and len(set(ITEM_IDS)) == 120
    for f in FACETS:
        assert sum(it["facet"] == f for it in ITEMS) == 4, f
    rev = {d: sum(1 for it in ITEMS if it["domain"] == d and it["key"] == "-") for d in "NEOAC"}
    assert rev == {"N": 7, "E": 6, "O": 12, "A": 17, "C": 13}, rev   # protocol Table 3
    assert sum(rev.values()) == 55                                    # protocol 2.3
    mixed = [f for f in FACETS if len({it["key"] for it in ITEMS if it["facet"] == f}) == 2]
    assert len(mixed) == 21, len(mixed)                               # protocol M02


_self_check()
