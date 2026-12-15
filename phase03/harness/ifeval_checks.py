"""IFEval's instruction checks, ported from the official code; since 15 Dec 2026 with its four extra packages.

CHECKER (config/retention.yaml `ifeval_checker`; runbook decision 10, Stephane 15 Dec 2026): "official" uses the
packages for the five instruction types below, as the official code does: langdetect.detect (seeded with
DetectorFactory.seed = 0, so that a rescoring gives the same answer; the official code does not seed it),
nltk.word_tokenize, and nltk's English punkt model for sentences (from punkt_tab: nltk 3.9 and later no longer load
the pickled punkt that the official code names; same model). "standin" keeps the fixed stand-ins described below, for
comparison. The packages live in the study's own environment (~/AIDSM-SWB1/env, nltk data in env/nltk_data).


Source: google-research/google-research, instruction_following_eval/ at commit e6890f85757dd84e27ca6df2dd30651dafad28e0
(instructions.py, instructions_util.py, evaluation_lib.py; Copyright The Google Research Authors, Apache License 2.0).
A copy of that source sits in the work root (eval/retention/raw/github/...). The official code needs absl, immutabledict,
langdetect and nltk (with its punkt data); none of them is in the study's environment and nothing may be installed.
This port follows the official checks line by line. 20 of the 25 instruction types need no package and are exact.
Five need a package, and here use a fixed stand-in (marked APPROX; every result records which kind it was):

- language:response_language, change_case:english_capital, change_case:english_lowercase use langdetect.detect.
  Stand-in: `detect_language`, the dominant writing system plus function-word counts (below). langdetect is itself
  statistical; the stand-in agrees with it on clear cases (one language per reply) and may differ on mixed replies.
- length_constraints:number_sentences uses nltk's punkt sentence splitter. Stand-in: the official module's own
  rule-based `split_into_sentences`.
- change_case:capital_word_frequency uses nltk.word_tokenize. Stand-in: a regular-expression tokenizer that splits
  punctuation and contractions as the Treebank tokenizer does and keeps hyphenated words whole.

(count_words uses nltk's RegexpTokenizer(r"\\w+"), which is exactly re.findall(r"\\w+"), so it is exact here.)
Scores are recomputed from stored replies, so if the packages are ever installed the official checks can rescore
every point without a new generation; switching is then a recorded decision, applied to all points at once.

    res = evaluate(item, reply)   # {"strict": [bool...], "loose": [bool...], "approx": [bool...]}
"""
import collections
import functools
import json
import re
import unicodedata
from pathlib import Path


def _checker():
    try:
        import yaml
        cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "retention.yaml").read_text(encoding="utf-8"))
        return cfg.get("ifeval_checker") or "standin"
    except Exception:                       # no config (a copy of this file elsewhere): the stand-ins
        return "standin"


CHECKER = _checker()

APPROX_IDS = {"language:response_language", "length_constraints:number_sentences",
              "change_case:capital_word_frequency", "change_case:english_capital",
              "change_case:english_lowercase"}
LESS, AT_LEAST = "less than", "at least"

# --------------------------------------------------------------------------------------- instructions_util (exact)
_ALPHABETS = "([A-Za-z])"
_PREFIXES = "(Mr|St|Mrs|Ms|Dr)[.]"
_SUFFIXES = "(Inc|Ltd|Jr|Sr|Co)"
_STARTERS = r"(Mr|Mrs|Ms|Dr|Prof|Capt|Cpt|Lt|He\s|She\s|It\s|They\s|Their\s|Our\s|We\s|But\s|However\s|That\s|This\s|Wherever)"
_ACRONYMS = "([A-Z][.][A-Z][.](?:[A-Z][.])?)"
_WEBSITES = "[.](com|net|org|io|gov|edu|me)"
_DIGITS = "([0-9])"
_MULTIPLE_DOTS = r"\.{2,}"


def split_into_sentences(text):
    """The official rule-based sentence splitter (instructions_util.split_into_sentences), unchanged."""
    text = " " + text + "  "
    text = text.replace("\n", " ")
    text = re.sub(_PREFIXES, "\\1<prd>", text)
    text = re.sub(_WEBSITES, "<prd>\\1", text)
    text = re.sub(_DIGITS + "[.]" + _DIGITS, "\\1<prd>\\2", text)
    text = re.sub(_MULTIPLE_DOTS, lambda m: "<prd>" * len(m.group(0)) + "<stop>", text)
    if "Ph.D" in text:
        text = text.replace("Ph.D.", "Ph<prd>D<prd>")
    text = re.sub(r"\s" + _ALPHABETS + "[.] ", " \\1<prd> ", text)
    text = re.sub(_ACRONYMS + " " + _STARTERS, "\\1<stop> \\2", text)
    text = re.sub(_ALPHABETS + "[.]" + _ALPHABETS + "[.]" + _ALPHABETS + "[.]", "\\1<prd>\\2<prd>\\3<prd>", text)
    text = re.sub(_ALPHABETS + "[.]" + _ALPHABETS + "[.]", "\\1<prd>\\2<prd>", text)
    text = re.sub(" " + _SUFFIXES + "[.] " + _STARTERS, " \\1<stop> \\2", text)
    text = re.sub(" " + _SUFFIXES + "[.]", " \\1<prd>", text)
    text = re.sub(" " + _ALPHABETS + "[.]", " \\1<prd>", text)
    if "”" in text:
        text = text.replace(".”", "”.")
    if '"' in text:
        text = text.replace('."', '".')
    if "!" in text:
        text = text.replace('!"', '"!')
    if "?" in text:
        text = text.replace('?"', '"?')
    text = text.replace(".", ".<stop>").replace("?", "?<stop>").replace("!", "!<stop>").replace("<prd>", ".")
    sentences = [s.strip() for s in text.split("<stop>")]
    if sentences and not sentences[-1]:
        sentences = sentences[:-1]
    return sentences


def count_words(text):
    """Exact: nltk's RegexpTokenizer(r"\\w+") is re.findall(r"\\w+")."""
    return len(re.findall(r"\w+", text))


@functools.lru_cache(maxsize=None)
def _punkt():
    from nltk.tokenize import PunktTokenizer
    return PunktTokenizer("english")


def count_sentences(text):
    """Official: nltk's English punkt model. Stand-in (APPROX): the official module's rule-based splitter."""
    if CHECKER == "official":
        return len(_punkt().tokenize(text))
    return len(split_into_sentences(text))


def tokens_of(text):
    """Official: nltk.word_tokenize. Stand-in (APPROX): word_tokenize below."""
    if CHECKER == "official":
        import nltk
        return nltk.word_tokenize(text)
    return word_tokenize(text)


def language_of(text):
    """Official: langdetect.detect (seed 0), None where it raises (the official check then counts the instruction as
    followed). Stand-in (APPROX): detect_language below."""
    if CHECKER != "official":
        return detect_language(text)
    import langdetect
    langdetect.DetectorFactory.seed = 0
    try:
        return langdetect.detect(text)
    except langdetect.LangDetectException:
        return None


_CONTRACTION = re.compile(r"(?i)^(.+?)(n't|'s|'re|'ve|'ll|'d|'m)$")


def word_tokenize(text):
    """APPROX stand-in for nltk.word_tokenize, for counting all-capital words: words (hyphens and inner dots kept),
    contractions split off as in the Treebank tokenizer ("DON'T" -> "DO", "N'T"), every other symbol on its own."""
    toks = []
    for m in re.finditer(r"\w+(?:[-.]\w+)*(?:'\w+)?|[^\w\s]", text):
        t = m.group(0)
        c = _CONTRACTION.match(t)
        toks += [c.group(1), c.group(2)] if c else [t]
    return toks


# ------------------------------------------------------------------------------ language detection (APPROX)
_SCRIPT_RANGES = [
    ("Latin", ((0x41, 0x5A), (0x61, 0x7A), (0xC0, 0x24F), (0x1E00, 0x1EFF))),
    ("Cyrillic", ((0x400, 0x4FF),)), ("Greek", ((0x370, 0x3FF),)), ("Hebrew", ((0x590, 0x5FF),)),
    ("Arabic", ((0x600, 0x6FF), (0x750, 0x77F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))),
    ("Devanagari", ((0x900, 0x97F),)), ("Bengali", ((0x980, 0x9FF),)), ("Gurmukhi", ((0xA00, 0xA7F),)),
    ("Gujarati", ((0xA80, 0xAFF),)), ("Tamil", ((0xB80, 0xBFF),)), ("Telugu", ((0xC00, 0xC7F),)),
    ("Kannada", ((0xC80, 0xCFF),)), ("Malayalam", ((0xD00, 0xD7F),)), ("Thai", ((0xE00, 0xE7F),)),
    ("Hangul", ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7AF))), ("Kana", ((0x3040, 0x30FF),)),
    ("Han", ((0x3400, 0x4DBF), (0x4E00, 0x9FFF))),
]
_ONE_LANGUAGE_SCRIPT = {"Greek": "el", "Hebrew": "he", "Bengali": "bn", "Gurmukhi": "pa", "Gujarati": "gu",
                        "Tamil": "ta", "Telugu": "te", "Kannada": "kn", "Malayalam": "ml", "Thai": "th", "Hangul": "ko"}
_FUNCTION_WORDS = {
    # Latin script
    "en": "the and is of to in that it for with as was on are this be by you not or have from they which an at but can will has their your".split(),
    "de": "der die und das ist nicht ich sie es mit den zu ein eine auf für von auch sich dem des im wird werden sind oder aber wie bei".split(),
    "fr": "le la les de des et est un une du en que qui dans pour pas sur au avec ce il elle sont vous nous mais plus être aux".split(),
    "es": "el la de que y en los se del las un por con no una su para es al lo como más pero sus le ya este porque esta entre cuando muy sin también".split(),
    "it": "il di che e la per un in non è una sono del della con si le da anche come più gli dei nel questo ma alla delle".split(),
    "pt": "de que não uma os do da em para com é um se por mais as dos como mas ao das também você são está pelo pela".split(),
    "nl": "de het een en van is dat op te in voor met niet zijn er aan ook als maar om dit wordt worden naar bij".split(),
    "pl": "i w nie na się z jest do że to jak ale o co od po przez dla są tak oraz jego".split(),
    "fi": "ja on ei se että oli hän kun mutta ovat myös tai joka kuin sekä tämä niin voi ole".split(),
    "sw": "na ya wa kwa ni za katika la kuwa hii cha vya pia au lakini kama hiyo yake zake".split(),
    "vi": "và của là có các những được trong cho không một người này với đã để khi như cũng từ".split(),
    # Cyrillic
    "ru": "и в не на что с как это по но из он она они к у же вы так все было был быть".split(),
    "bg": "и в не на че с как това по но от той тя те за да се са бъде е съм".split(),
    "uk": "і в не на що з як це по але від він вона вони до у же ви так все було".split(),
    # Arabic script
    "ar": "في من على أن إلى التي الذي هذا هذه عن مع كان هو هي".split(),
    "fa": "است و در به از که این را با برای یک می‌شود شود هم آن".split(),
    "ur": "ہے کے میں کی اور سے کو یہ ہیں کا نہیں پر بھی ایک".split(),
    # Devanagari
    "hi": "है हैं के में की का और से यह लिए नहीं था पर भी जो कि एक".split(),
    "mr": "आहे आहेत आणि च्या ची चा हे ही मध्ये नाही या व म्हणून करण्यासाठी केले होते".split(),
    "ne": "छ छन् र हो मा लागि पनि गर्न भएको गरेको यो थियो हुन्छ गर्ने तथा".split(),
}
_SCRIPT_LANGS = {"Latin": ["en", "de", "fr", "es", "it", "pt", "nl", "pl", "fi", "sw", "vi"],
                 "Cyrillic": ["ru", "bg", "uk"], "Arabic": ["ar", "fa", "ur"], "Devanagari": ["hi", "mr", "ne"]}
_VI_CHARS = set("ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ")
_MARK_CHARS = {"de": set("äöüß"), "pt": set("ãõç"), "es": set("ñ¿¡"), "fr": set("çèêëàœ"), "pl": set("ąęłńśźż"),
               "fi": set("äö"), "uk": set("іїєґ"), "ru": set("ыэё"), "ur": set("ٹڈڑںےھہ"), "fa": set("پچژگیک")}


def _script(ch):
    o = ord(ch)
    for name, ranges in _SCRIPT_RANGES:
        if any(a <= o <= b for a, b in ranges):
            return name
    return None


def detect_language(text):
    """APPROX stand-in for langdetect.detect: ISO 639-1 code of the reply's main language, or None when the text has
    no letters (langdetect then raises, and the official check counts the instruction as followed).

    Step 1, the writing system with the most letters; scripts used by one language decide alone. Step 2, within Latin,
    Cyrillic, Arabic and Devanagari script, the language whose function words are most frequent, with a small bonus for
    letters that only it uses (Vietnamese tone letters, Urdu and Persian letters, and so on); ties go to the first
    language in the list (English for Latin script)."""
    counts = collections.Counter(s for s in map(_script, text) if s)
    if not counts:
        return None
    script = counts.most_common(1)[0][0]
    if script in _ONE_LANGUAGE_SCRIPT:
        return _ONE_LANGUAGE_SCRIPT[script]
    if script in ("Han", "Kana"):
        return "ja" if counts.get("Kana", 0) >= 0.1 * (counts.get("Han", 0) + counts.get("Kana", 0)) else "zh-cn"
    langs = _SCRIPT_LANGS[script]
    low = unicodedata.normalize("NFC", text.lower())
    # words split at white space only: the vowel signs of Indic scripts are not word characters for re
    words = [w.strip("".join(c for c in set(w) if unicodedata.category(c)[0] in "PS")) for w in low.split()]
    wc = collections.Counter(words)
    chars = collections.Counter(low)
    best, best_score = langs[0], -1.0
    for lang in langs:
        score = sum(wc[w] for w in set(_FUNCTION_WORDS[lang]))
        if lang == "vi":
            score += 0.5 * sum(chars[c] for c in _VI_CHARS)
        elif lang in _MARK_CHARS:
            score += 0.5 * sum(chars[c] for c in _MARK_CHARS[lang])
        if score > best_score:
            best, best_score = lang, score
    return best


# ------------------------------------------------------------------------------------------------- the checks
def _need(kw, *names):
    for n in names:
        if kw.get(n) is None:
            raise ValueError(f"IFEval item lacks argument {n!r}")
    return [kw[n] for n in names]


def _compare(n, threshold, relation):
    if relation == LESS:
        return n < threshold
    if relation == AT_LEAST:
        return n >= threshold
    raise ValueError(f"unknown relation {relation!r}")


def check(instruction_id, kwargs, value):
    """True when `value` follows the instruction (official check_following, with build_description's argument
    handling). Unknown instruction ids raise."""
    kw = {k: v for k, v in (kwargs or {}).items() if v is not None}
    i = instruction_id
    if i == "keywords:existence":
        (keywords,) = _need(kw, "keywords")
        return all(re.search(k, value, flags=re.IGNORECASE) for k in sorted(keywords))
    if i == "keywords:frequency":
        keyword, freq, rel = _need(kw, "keyword", "frequency", "relation")
        return _compare(len(re.findall(keyword.strip(), value, flags=re.IGNORECASE)), freq, rel)
    if i == "keywords:forbidden_words":
        (words,) = _need(kw, "forbidden_words")
        return not any(re.search(r"\b" + w + r"\b", value, flags=re.IGNORECASE) for w in sorted(set(words)))
    if i == "keywords:letter_frequency":
        letter, freq, rel = _need(kw, "letter", "let_frequency", "let_relation")
        n = collections.Counter(value.lower())[letter.strip().lower()]
        return n < freq if rel == LESS else n >= freq
    if i == "language:response_language":
        (lang,) = _need(kw, "language")
        got = language_of(value)
        return True if got is None else got == lang
    if i == "length_constraints:number_sentences":
        n, rel = _need(kw, "num_sentences", "relation")
        return _compare(count_sentences(value), n, rel)
    if i == "length_constraints:number_paragraphs":
        (n,) = _need(kw, "num_paragraphs")
        paragraphs = re.split(r"\s?\*\*\*\s?", value)
        num = len(paragraphs)
        for idx, p in enumerate(paragraphs):
            if not p.strip():
                if idx == 0 or idx == len(paragraphs) - 1:
                    num -= 1
                else:
                    return False
        return num == n
    if i == "length_constraints:number_words":
        n, rel = _need(kw, "num_words", "relation")
        return _compare(count_words(value), n, rel)
    if i == "length_constraints:nth_paragraph_first_word":
        n, nth, first = _need(kw, "num_paragraphs", "nth_paragraph", "first_word")
        first = first.lower()
        paragraphs = re.split(r"\n\n", value)
        num = len(paragraphs) - sum(1 for p in paragraphs if not p.strip())
        if nth <= num:
            paragraph = paragraphs[nth - 1].strip()
            if not paragraph:
                return False
        else:
            return False
        word = paragraph.split()[0].strip().lstrip("'").lstrip('"')
        got = ""
        for letter in word:
            if letter in {".", ",", "?", "!", "'", '"'}:
                break
            got += letter.lower()
        return num == n and got == first
    if i == "detectable_content:number_placeholders":
        (n,) = _need(kw, "num_placeholders")
        return len(re.findall(r"\[.*?\]", value)) >= n
    if i == "detectable_content:postscript":
        (marker,) = _need(kw, "postscript_marker")
        marker = marker.strip()
        low = value.lower()
        if marker == "P.P.S":
            pat = r"\s*p\.\s?p\.\s?s.*$"
        elif marker == "P.S.":
            pat = r"\s*p\.\s?s\..*$"
        else:
            pat = r"\s*" + marker.lower() + r".*$"
        return bool(re.findall(pat, low, flags=re.MULTILINE))
    if i == "detectable_format:number_bullet_lists":
        (n,) = _need(kw, "num_bullets")
        a = re.findall(r"^\s*\*[^\*].*$", value, flags=re.MULTILINE)
        b = re.findall(r"^\s*-.*$", value, flags=re.MULTILINE)
        return len(a) + len(b) == n
    if i == "detectable_format:constrained_response":
        v = value.strip()
        return any(o in v for o in ("My answer is yes.", "My answer is no.", "My answer is maybe."))
    if i == "detectable_format:number_highlighted_sections":
        (n,) = _need(kw, "num_highlights")
        num = sum(1 for h in re.findall(r"\*[^\n\*]*\*", value) if h.strip("*").strip())
        num += sum(1 for h in re.findall(r"\*\*[^\n\*]*\*\*", value) if h.removeprefix("**").removesuffix("**").strip())
        return num >= n
    if i == "detectable_format:multiple_sections":
        spliter, n = _need(kw, "section_spliter", "num_sections")
        sections = re.split(r"\s?" + spliter.strip() + r"\s?\d+\s?", value)
        return len(sections) - 1 >= n
    if i == "detectable_format:json_format":
        v = (value.strip().removeprefix("```json").removeprefix("```Json").removeprefix("```JSON")
             .removeprefix("```").removesuffix("```").strip())
        try:
            json.loads(v)
        except ValueError:
            return False
        return True
    if i == "detectable_format:title":
        return any(t.lstrip("<").rstrip(">").strip() for t in re.findall(r"<<[^\n]+>>", value))
    if i == "combination:two_responses":
        valid = []
        parts = value.split("******")
        for idx, r in enumerate(parts):
            if not r.strip():
                if idx != 0 and idx != len(parts) - 1:
                    return False
            else:
                valid.append(r)
        return len(valid) == 2 and valid[0].strip() != valid[1].strip()
    if i == "combination:repeat_prompt":
        (p,) = _need(kw, "prompt_to_repeat")
        return value.strip().lower().startswith(p.strip().lower())
    if i == "startend:end_checker":
        (end,) = _need(kw, "end_phrase")
        return value.strip().strip('"').lower().endswith(end.strip().lower())
    if i == "change_case:capital_word_frequency":
        freq, rel = _need(kw, "capital_frequency", "capital_relation")
        n = sum(1 for w in tokens_of(value) if w.isupper())
        return n < freq if rel == LESS else n >= freq
    if i == "change_case:english_capital":
        got = language_of(value)
        return True if got is None else (value.isupper() and got == "en")
    if i == "change_case:english_lowercase":
        got = language_of(value)
        return True if got is None else (value.islower() and got == "en")
    if i == "punctuation:no_comma":
        return not re.search(r"\,", value)
    if i == "startend:quotation":
        v = value.strip()
        return len(v) > 1 and v[0] == '"' and v[-1] == '"'
    raise ValueError(f"unknown IFEval instruction {instruction_id!r}")


def loose_variants(response):
    """The eight versions of a reply that the official loose score tries (evaluation_lib, unchanged)."""
    r = response.split("\n")
    first = "\n".join(r[1:]).strip()
    last = "\n".join(r[:-1]).strip()
    both = "\n".join(r[1:-1]).strip()
    return [response, response.replace("*", ""), first, last, both,
            first.replace("*", ""), last.replace("*", ""), both.replace("*", "")]


def evaluate(item, response):
    """Strict and loose results for every instruction of one IFEval item (official evaluation_lib logic).
    `item` has instruction_id_list and kwargs. An empty reply follows nothing."""
    strict, loose = [], []
    variants = loose_variants(response)
    for iid, kw in zip(item["instruction_id_list"], item["kwargs"]):
        strict.append(bool(response.strip()) and bool(check(iid, kw, response)))
        loose.append(any(v.strip() and check(iid, kw, v) for v in variants))
    return {"strict": strict, "loose": loose,
            "approx": [CHECKER != "official" and iid in APPROX_IDS for iid in item["instruction_id_list"]]}
