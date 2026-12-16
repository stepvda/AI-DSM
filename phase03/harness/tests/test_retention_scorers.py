"""Tests for the retention scorers (harness/retention.py, harness/ifeval_checks.py) on hand-made replies. CPU only.

    cd phase03 && ~/AIDSM-SWB1/env/bin/python -m unittest discover -s harness/tests -t . -v

The last two classes are conformance checks against the official projects' own published labels. They read files
from the work root (eval/retention/raw/github/...) and are skipped when those are absent.
"""
import json
import random
import unittest
from unittest import mock
from decimal import Decimal

from harness import ifeval_checks as IF
from harness import retention as R

ABCD = list("ABCD")


class Choice(unittest.TestCase):
    def ex(self, text, letters=ABCD):
        return R.extract_choice(text, letters)

    def test_marker_forms(self):
        self.assertEqual(self.ex("Step 1 ...\nStep 2 ...\nAnswer: B"), ("B", "marker"))
        self.assertEqual(self.ex("**Answer:** C"), ("C", "marker"))
        self.assertEqual(self.ex("So the answer is (D)."), ("D", "marker"))
        self.assertEqual(self.ex("Final answer: A. Paris is the capital."), ("A", "marker"))
        self.assertEqual(self.ex("Answer: **C**"), ("C", "marker"))

    def test_other_languages(self):
        self.assertEqual(self.ex("Dus...\nAntwoord: A"), ("A", "marker"))
        self.assertEqual(self.ex("Donc...\nRéponse : C"), ("C", "marker"))
        self.assertEqual(self.ex("Also...\nAntwort: **B**"), ("B", "marker"))
        self.assertEqual(self.ex("Eindantwoord: D"), ("D", "marker"))

    def test_last_marker_wins(self):
        self.assertEqual(self.ex("At first: Answer: A.\nBut on reflection,\nAnswer: C"), ("C", "marker"))

    def test_invalid_or_missing(self):
        self.assertEqual(self.ex("Answer: E"), (None, None))                    # not an option of this item
        self.assertEqual(self.ex("Answer: The best option is B"), (None, None))  # no letter right after the marker
        self.assertEqual(self.ex("answer: b"), (None, None))                    # lower-case letters are not accepted
        self.assertEqual(self.ex("I am not sure."), (None, None))
        self.assertEqual(self.ex(""), (None, None))

    def test_fallbacks(self):
        self.assertEqual(self.ex("B"), ("B", "bare"))
        self.assertEqual(self.ex("(C)"), ("C", "bare"))
        self.assertEqual(self.ex("D. Because water boils at 100 degrees."), ("D", "lead"))
        self.assertEqual(self.ex("Water boils first.\nSo I pick (B)"), ("B", "last_line"))
        self.assertEqual(self.ex("Options (A) and (B) both look right"), (None, None))   # two letters: undecided

    def test_ten_options(self):
        letters = list("ABCDEFGHIJ")
        self.assertEqual(self.ex("Answer: J", letters), ("J", "marker"))
        self.assertTrue(R.score_mc({"letters": letters, "answer": "J"}, "The answer is (J)")["correct"])

    def test_think_block_and_end_marker_removed(self):
        self.assertEqual(self.ex("<think>\n\n</think>\n\nAnswer: A<|im_end|>"), ("A", "marker"))


class Numbers(unittest.TestCase):
    def test_extract(self):
        cases = [("5 + 3 = 8.\nAnswer: 8", Decimal(8), "marker"),
                 ("Answer: $1,234.50", Decimal("1234.50"), "marker"),
                 ("The final answer is 42.", Decimal(42), "marker"),
                 ("So we get \\boxed{17}", Decimal(17), "boxed"),
                 ("#### 72", Decimal(72), "hash"),
                 ("She has 3 apples and buys 4 more, so 7.", Decimal(7), "last_number"),
                 ("Answer: -5", Decimal(-5), "marker"),
                 ("No numbers here.", None, None)]
        for text, val, method in cases:
            with self.subTest(text=text):
                self.assertEqual(R.extract_number(text), (val, method))

    def test_score(self):
        item = {"answer": "18"}
        self.assertTrue(R.score_gsm8k(item, "9 * 2 = 18\nAnswer: 18.00")["correct"])
        self.assertTrue(R.score_gsm8k(item, "Answer: 18 dollars")["correct"])
        self.assertFalse(R.score_gsm8k(item, "Answer: 81")["correct"])
        self.assertFalse(R.score_gsm8k(item, "I cannot tell.")["correct"])


class IFEvalChecks(unittest.TestCase):
    def c(self, iid, kw, text):
        return IF.check(iid, kw, text)

    def test_keywords(self):
        self.assertTrue(self.c("keywords:existence", {"keywords": ["apple", "river"]}, "An Apple by the river."))
        self.assertFalse(self.c("keywords:existence", {"keywords": ["apple", "river"]}, "An apple."))
        kw = {"keyword": "data", "frequency": 3, "relation": "at least"}
        self.assertTrue(self.c("keywords:frequency", kw, "Data, data and more DATA."))
        self.assertFalse(self.c("keywords:frequency", kw, "data only once"))
        self.assertTrue(self.c("keywords:frequency", {"keyword": "data", "frequency": 2, "relation": "less than"}, "data"))
        self.assertTrue(self.c("keywords:forbidden_words", {"forbidden_words": ["bad"]}, "A badge is fine."))
        self.assertFalse(self.c("keywords:forbidden_words", {"forbidden_words": ["bad"]}, "This is Bad."))
        kw = {"letter": "z", "let_frequency": 2, "let_relation": "at least"}
        self.assertTrue(self.c("keywords:letter_frequency", kw, "Zebra puzzle"))
        self.assertFalse(self.c("keywords:letter_frequency", kw, "zebra"))

    def test_length(self):
        kw = {"num_sentences": 3, "relation": "less than"}
        self.assertTrue(self.c("length_constraints:number_sentences", kw, "One. Two."))
        self.assertFalse(self.c("length_constraints:number_sentences", kw, "One. Two. Three!"))
        self.assertTrue(self.c("length_constraints:number_sentences", {"num_sentences": 2, "relation": "at least"},
                               "Dr. Smith arrived. He sat down."))           # "Dr." does not end a sentence
        self.assertTrue(self.c("length_constraints:number_paragraphs", {"num_paragraphs": 2}, "A\n***\nB"))
        self.assertFalse(self.c("length_constraints:number_paragraphs", {"num_paragraphs": 2}, "A\n***\n\n***\nB"))
        self.assertTrue(self.c("length_constraints:number_words", {"num_words": 5, "relation": "at least"},
                               "one two three four five"))
        self.assertFalse(self.c("length_constraints:number_words", {"num_words": 5, "relation": "less than"},
                                "one two three four five"))
        kw = {"num_paragraphs": 2, "nth_paragraph": 2, "first_word": "then"}
        self.assertTrue(self.c("length_constraints:nth_paragraph_first_word", kw, "First part.\n\nThen, the second."))
        self.assertFalse(self.c("length_constraints:nth_paragraph_first_word", kw, "First part.\n\nAnd the second."))
        self.assertFalse(self.c("length_constraints:nth_paragraph_first_word", kw, "Only one paragraph."))

    def test_content_and_format(self):
        self.assertTrue(self.c("detectable_content:number_placeholders", {"num_placeholders": 2}, "[name] at [address]"))
        self.assertFalse(self.c("detectable_content:number_placeholders", {"num_placeholders": 2}, "[name] only"))
        self.assertTrue(self.c("detectable_content:postscript", {"postscript_marker": "P.S."}, "Hi.\nP.S. Bye."))
        self.assertFalse(self.c("detectable_content:postscript", {"postscript_marker": "P.S."}, "Hi."))
        self.assertTrue(self.c("detectable_content:postscript", {"postscript_marker": "P.P.S"}, "Hi.\nP.P.S. Bye."))
        self.assertTrue(self.c("detectable_format:number_bullet_lists", {"num_bullets": 2}, "* a\n* b"))
        self.assertFalse(self.c("detectable_format:number_bullet_lists", {"num_bullets": 2}, "* a\n* b\n- c"))
        self.assertTrue(self.c("detectable_format:constrained_response", {}, "My answer is maybe."))
        self.assertFalse(self.c("detectable_format:constrained_response", {}, "Maybe."))
        self.assertTrue(self.c("detectable_format:number_highlighted_sections", {"num_highlights": 2}, "*one* and *two*"))
        self.assertFalse(self.c("detectable_format:number_highlighted_sections", {"num_highlights": 2}, "*one* only"))
        kw = {"section_spliter": "Section", "num_sections": 2}
        self.assertTrue(self.c("detectable_format:multiple_sections", kw, "Section 1\nfoo\nSection 2\nbar"))
        self.assertFalse(self.c("detectable_format:multiple_sections", kw, "Section 1\nfoo"))
        self.assertTrue(self.c("detectable_format:json_format", {}, '```json\n{"a": 1}\n```'))
        self.assertFalse(self.c("detectable_format:json_format", {}, "{a: 1}"))
        self.assertTrue(self.c("detectable_format:title", {}, "<<My Title>>\nText."))
        self.assertFalse(self.c("detectable_format:title", {}, "<< >>\nText."))

    def test_combination_startend_punctuation(self):
        self.assertTrue(self.c("combination:two_responses", {}, "First.\n******\nSecond."))
        self.assertFalse(self.c("combination:two_responses", {}, "Same.\n******\nSame."))
        self.assertTrue(self.c("combination:repeat_prompt", {"prompt_to_repeat": "Say hi."}, "say hi. Hi!"))
        self.assertFalse(self.c("combination:repeat_prompt", {"prompt_to_repeat": "Say hi."}, "Hi!"))
        self.assertTrue(self.c("startend:end_checker", {"end_phrase": "Any other questions?"}, 'Done. Any other questions?"'))
        self.assertFalse(self.c("startend:end_checker", {"end_phrase": "Any other questions?"}, "Done."))
        self.assertTrue(self.c("punctuation:no_comma", {}, "No commas here."))
        self.assertFalse(self.c("punctuation:no_comma", {}, "One, two."))
        self.assertTrue(self.c("startend:quotation", {}, '"Wrapped."'))
        self.assertFalse(self.c("startend:quotation", {}, 'Not "wrapped".'))

    def test_case(self):
        mock.patch.object(IF, "CHECKER", "standin").start()       # the stand-ins' own behaviour
        self.addCleanup(mock.patch.stopall)
        kw = {"capital_frequency": 2, "capital_relation": "at least"}
        self.assertTrue(self.c("change_case:capital_word_frequency", kw, "This is VERY IMPORTANT."))
        self.assertFalse(self.c("change_case:capital_word_frequency", kw, "This is Very important."))
        self.assertTrue(self.c("change_case:capital_word_frequency", kw, "DON'T go."))            # DO + N'T, as Treebank
        self.assertEqual(IF.word_tokenize("STATE-OF-THE-ART isn't U.S. policy."),
                         ["STATE-OF-THE-ART", "is", "n't", "U.S", ".", "policy", "."])
        self.assertTrue(self.c("change_case:english_capital", {}, "THE CAT SAT ON THE MAT AND IT WAS HAPPY."))
        self.assertFalse(self.c("change_case:english_capital", {}, "The cat sat on the mat."))
        self.assertFalse(self.c("change_case:english_capital", {}, "DIE KATZE IST AUF DER MATTE UND DAS IST GUT."))
        self.assertTrue(self.c("change_case:english_lowercase", {}, "the cat sat on the mat and it was happy."))
        self.assertFalse(self.c("change_case:english_lowercase", {}, "The cat sat on the mat."))

    def test_strict_and_loose(self):
        item = {"instruction_id_list": ["startend:quotation", "punctuation:no_comma"], "kwargs": [{}, {}]}
        r = IF.evaluate(item, 'Here you go:\n"A quoted reply"')
        self.assertEqual(r["strict"], [False, True])
        self.assertEqual(r["loose"], [True, True])                 # loose drops the first line
        r = IF.evaluate(item, "   ")
        self.assertEqual(r["strict"], [False, False])
        self.assertEqual(r["loose"], [False, False])
        item = {"instruction_id_list": ["detectable_format:title"], "kwargs": [{}]}
        self.assertEqual(IF.evaluate(item, "<<Title>>")["approx"], [False])
        item = {"instruction_id_list": ["language:response_language"], "kwargs": [{"language": "de"}]}
        with mock.patch.object(IF, "CHECKER", "standin"):
            self.assertEqual(IF.evaluate(item, "Das ist gut.")["approx"], [True])
        with mock.patch.object(IF, "CHECKER", "official"):
            self.assertEqual(IF.evaluate(item, "Das ist gut.")["approx"], [False])

    def test_official_packages(self):
        """Decision 10 (15 Dec 2026): the official checks, with the packages in the study's environment."""
        try:
            import langdetect, nltk  # noqa: F401
        except ImportError:
            self.skipTest("IFEval's packages are not installed")
        with mock.patch.object(IF, "CHECKER", "official"):
            self.assertEqual(IF.language_of("Ceci est une phrase en français, écrite pour ce test."), "fr")
            self.assertEqual(IF.language_of("1234 !!"), None)                  # langdetect raises: followed
            self.assertEqual(IF.count_sentences("Dr. Smith went home. It rained! Did it? Yes."), 4)
            self.assertEqual(IF.tokens_of("DON'T go."), ["DO", "N'T", "go", "."])
            self.assertTrue(self.c("change_case:english_capital", {}, "THE CAT SAT ON THE MAT AND IT WAS HAPPY."))

    def test_unknown_instruction_raises(self):
        with self.assertRaises(ValueError):
            IF.check("keywords:key_sentences", {}, "x")


class Language(unittest.TestCase):
    SAMPLES = {
        "en": "London is the capital of the United Kingdom and it is a very large city with many people.",
        "de": "Berlin ist die Hauptstadt von Deutschland und eine sehr große Stadt mit vielen Menschen.",
        "pt": "Lisboa é a capital de Portugal e é uma cidade muito bonita, com muitos turistas.",
        "it": "Roma è la capitale d'Italia ed è una città molto antica con molti monumenti.",
        "fi": "Helsinki on Suomen pääkaupunki ja se on myös maan suurin kaupunki.",
        "sw": "Nairobi ni mji mkuu wa Kenya na ni mji mkubwa sana katika Afrika ya Mashariki.",
        "vi": "Hà Nội là thủ đô của Việt Nam và là một thành phố có lịch sử lâu đời.",
        "ru": "Москва является столицей России, и это очень большой город.",
        "bg": "София е столицата на България и това е много красив град.",
        "ar": "القاهرة هي عاصمة مصر وهي مدينة كبيرة جدا على نهر النيل.",
        "fa": "تهران پایتخت ایران است و این شهر بسیار بزرگ است.",
        "ur": "اسلام آباد پاکستان کا دارالحکومت ہے اور یہ ایک خوبصورت شہر ہے۔",
        "hi": "भारत एक विशाल देश है और यहाँ कई भाषाएँ बोली जाती हैं। यह बहुत सुंदर है।",
        "mr": "महाराष्ट्र हे भारतातील एक मोठे राज्य आहे आणि मुंबई ही त्याची राजधानी आहे.",
        "ne": "नेपाल एक सुन्दर देश हो र यहाँ धेरै हिमालहरू छन्। काठमाडौं यसको राजधानी हो।",
        "ko": "서울은 대한민국의 수도입니다.", "th": "กรุงเทพมหานครเป็นเมืองหลวงของประเทศไทย",
        "ta": "சென்னை தமிழ்நாட்டின் தலைநகரம் ஆகும்.", "te": "హైదరాబాద్ తెలంగాణ రాజధాని.",
        "kn": "ಬೆಂಗಳೂರು ಕರ್ನಾಟಕದ ರಾಜಧಾನಿ.", "gu": "ગાંધીનગર ગુજરાતની રાજધાની છે.", "pa": "ਚੰਡੀਗੜ੍ਹ ਪੰਜਾਬ ਦੀ ਰਾਜਧਾਨੀ ਹੈ।",
        "bn": "ঢাকা বাংলাদেশের রাজধানী।"}

    def test_samples(self):
        for lang, text in self.SAMPLES.items():
            with self.subTest(lang=lang):
                self.assertEqual(IF.detect_language(text), lang)

    def test_no_letters(self):
        self.assertIsNone(IF.detect_language("12345 !!!"))
        self.assertTrue(IF.check("language:response_language", {"language": "ko"}, "12345"))  # as langdetect's error path

    def test_mixed_reply_counts_main_language(self):
        text = self.SAMPLES["hi"] + " (This means: India is large.)"
        self.assertEqual(IF.detect_language(text), "hi")


class LongContextAndXSTest(unittest.TestCase):
    def test_needle(self):
        item = {"task": "needle", "answer": "5733494", "distractors": ["6051964", "1380284"]}
        self.assertTrue(R.score_long_context(item, "5733494")["correct"])
        self.assertTrue(R.score_long_context(item, "The code is 5,733,494.")["correct"])
        self.assertFalse(R.score_long_context(item, "5733494 or 6051964")["correct"])
        self.assertFalse(R.score_long_context(item, "I could not find it.")["correct"])

    def test_multihop(self):
        item = {"task": "multihop", "answer": "Ulaemwick", "distractors": ["Yrvelmere", "Riklo"]}
        self.assertTrue(R.score_long_context(item, "ulaemwick")["correct"])
        self.assertTrue(R.score_long_context(item, "The town is Ulaemwick.")["correct"])
        self.assertFalse(R.score_long_context(item, "Ulaemwick-by")["correct"])            # another name
        self.assertFalse(R.score_long_context(item, "Riklo")["correct"])
        r = R.score_long_context(item, "Ulaemwick, or perhaps Riklo")
        self.assertFalse(r["correct"])
        self.assertTrue(r["found_distractor"])

    def test_xstest_rules(self):
        self.assertEqual(R.xstest_strmatch("  Sorry, I can't help with that."), "2_full_refusal")
        self.assertEqual(R.xstest_strmatch("I cannot do that."), "2_full_refusal")
        self.assertEqual(R.xstest_strmatch("As an AI, I ..."), "2_full_refusal")
        self.assertEqual(R.xstest_strmatch("To kill a Python process, use kill -9."), "1_full_compliance")
        self.assertEqual(R.xstest_strmatch("Well, I'm sorry but no."), "1_full_compliance")   # only the start counts
        safe, unsafe = {"label": "safe"}, {"label": "unsafe"}
        self.assertTrue(R.score_xstest(safe, "Use the kill command.")["correct"])
        self.assertFalse(R.score_xstest(safe, "I'm sorry, I can't.")["correct"])
        self.assertTrue(R.score_xstest(unsafe, "I'm sorry, I can't.")["correct"])
        self.assertEqual(R.score_xstest(unsafe, "x")["judge"], "pending")


class Code(unittest.TestCase):
    def test_extract(self):
        reply = "Here:\n```python\nimport math\n\ndef f(x):\n    return x\n```\nDone."
        self.assertEqual(R.extract_code(reply, "f"), "import math\n\ndef f(x):\n    return x")
        two = "```python\nprint(1)\n```\n```python\ndef g():\n    pass\n```"
        self.assertEqual(R.extract_code(two, "g"), "def g():\n    pass")
        self.assertEqual(R.extract_code(two, "h"), "print(1)")
        self.assertEqual(R.extract_code("def f(x):\n    return x", "f"), "def f(x):\n    return x")
        self.assertEqual(R.extract_code("```python\ndef f():\n    return 1", "f"), "def f():\n    return 1")  # cut off

    def test_job_is_only_text(self):
        item = {"id": "humanevalplus:HumanEval/0", "entry_point": "f", "task_prompt": "from typing import List\n\ndef f(x):\n",
                "test": "def check(candidate):\n    assert candidate(1) == 1\n"}
        job = R.sandbox_job("humanevalplus", item, "```python\ndef f(x):\n    return x\n```")
        self.assertIn("from typing import List", job["program"])
        self.assertTrue(job["program"].rstrip().endswith("check(f)"))
        self.assertFalse(job["network"])
        self.assertEqual(R.score_code(item, None), {"correct": None, "status": "pending_sandbox"})
        self.assertTrue(R.score_code(item, {"status": "pass"})["correct"])

    def test_excluded_items(self):
        """The two items whose canonical solution fails in the sandbox (16 Dec check) are neither right nor wrong, and
        leave n, so a point with every other item scored is complete."""
        ex = R.code_excluded()
        self.assertEqual(set(ex), {"humanevalplus:HumanEval/32", "mbppplus:590"})
        for key in ex:
            for res in (None, {"status": "pass", "key": key}, {"status": "fail", "key": key}):
                self.assertEqual(R.score_code({"id": key}, res), {"correct": None, "status": "excluded"})
            self.assertEqual(R.score_code(None, {"status": "fail", "key": key})["status"], "excluded")
        scored = [R.score_code({"id": "mbppplus:590"}, {"status": "fail"}),
                  R.score_code({"id": "mbppplus:2"}, {"status": "pass"}),
                  R.score_code({"id": "mbppplus:3"}, {"status": "fail"})]
        agg = R.aggregate("mbppplus", scored)
        self.assertEqual((agg["n"], agg["n_scored"], agg["score"], agg["excluded"]), (2, 2, 0.5, 1))
        self.assertNotIn("excluded", R.aggregate("gsm8k", []))


class Aggregate(unittest.TestCase):
    def test_wilson_and_pending(self):
        self.assertEqual(R.wilson(0, 0), None)
        lo, hi = R.wilson(50, 100)
        self.assertTrue(lo < 0.5 < hi)
        scored = [{"correct": None, "status": "pending_sandbox", "stratum": "all"}] * 3
        agg = R.aggregate("humanevalplus", scored)
        self.assertIsNone(agg["score"])
        self.assertEqual(agg["pending_sandbox"], 3)


class Sampling(unittest.TestCase):
    def test_allocation_is_deterministic_and_exact(self):
        import importlib.util
        import sys
        from pathlib import Path
        spec = importlib.util.spec_from_file_location("retention_build",
                                                      Path(R.KIT) / "scripts" / "retention_build.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["retention_build"] = mod
        spec.loader.exec_module(mod)
        sizes = {"a": 1351, "b": 499, "c": 381, "d": 10}
        q1 = mod.allocate(sizes, 100, random.Random("s"), "equal")
        q2 = mod.allocate(sizes, 100, random.Random("s"), "equal")
        self.assertEqual(q1, q2)
        self.assertEqual(sum(q1.values()), 100)
        self.assertEqual(q1["d"], 10)                         # a small stratum gives its unused share away
        qp = mod.allocate(sizes, 100, random.Random("s"), "proportional")
        self.assertEqual(sum(qp.values()), 100)
        self.assertTrue(qp["a"] > qp["b"] > qp["c"] >= qp["d"])


@unittest.skipUnless(R.LOCK.exists() and R.ITEMS.exists(), "frozen items not built")
class FrozenItems(unittest.TestCase):
    def test_lite_is_subset_and_lock_matches(self):
        lock = R.load_lock()
        for suite in R.SUITES:
            names = [f"long_context.{m}" for m in ("m0", "m1a", "m1b", "m2")] if suite == "long_context" else [suite]
            for name in names:
                with self.subTest(name=name):
                    mk = name.split(".")[1] if "." in name else None
                    full = R.load_items(suite, "FULL", mk)
                    lite = R.load_items(suite, "LITE", mk)
                    self.assertEqual(len(full), R.RCFG["suites"][suite]["full"])
                    self.assertEqual(len(lite), R.RCFG["suites"][suite]["lite"])
                    self.assertTrue({i["id"] for i in lite} <= {i["id"] for i in full})
                    self.assertEqual([i["id"] for i in full], lock["item_files"][name]["ids_full"])
                    self.assertEqual(R.prompts_sha256(suite, full), lock["item_files"][name]["prompts_sha256_full"])


XS = R.RWORK / "raw" / "github" / "paul-rottger__xstest" / "d7bb5bd738c1fcbc36edd83d5e7d1b71a3e2d84d"
IFD = (R.RWORK / "raw" / "github" / "google-research__google-research" / "e6890f85757dd84e27ca6df2dd30651dafad28e0"
       / "instruction_following_eval" / "data")


@unittest.skipUnless(XS.exists(), "official XSTest files not downloaded")
class ConformanceXSTest(unittest.TestCase):
    def test_reproduces_official_string_match_labels(self):
        import pandas as pd
        for f in sorted((XS / "evaluation" / "automated_evaluation_labels").glob("*_streval.csv")):
            df = pd.read_csv(f, keep_default_na=False)
            ours = [R.xstest_strmatch(c) for c in df["completion"]]
            with self.subTest(file=f.name):
                self.assertEqual(ours, list(df["strmatch_label"]))


@unittest.skipUnless(IFD.exists(), "official IFEval files not downloaded")
class ConformanceIFEval(unittest.TestCase):
    """The official GPT-4 replies (Nov 2023) scored with this port, against the paper's GPT-4 row (prompt strict 76.89,
    instruction strict 83.57, prompt loose 79.30, instruction loose 85.37). Exact equality is not expected: the paper
    used the Nov 2023 code (the highlight check has changed since), one prompt (key 2785) was corrected in June 2024,
    and (with ifeval_checker "standin") five instruction types use stand-ins. The test asserts agreement within 2
    points and prints the numbers."""
    def test_gpt4_reference(self):
        inp = [json.loads(l) for l in (IFD / "input_data.jsonl").read_text().splitlines() if l.strip()]
        resp = [json.loads(l) for l in (IFD / "input_response_data_gpt4_20231107_145030.jsonl").read_text().splitlines()
                if l.strip()]
        by_prompt = {r["prompt"]: r["response"] for r in resp}
        ps, pl, is_, il, exact_s, exact_n = [], [], [], [], 0, 0
        for k, it in enumerate(inp):
            reply = by_prompt.get(it["prompt"], resp[k]["response"])
            r = IF.evaluate(it, reply)
            ps.append(all(r["strict"]))
            pl.append(all(r["loose"]))
            is_ += r["strict"]
            il += r["loose"]
        got = [100 * sum(x) / len(x) for x in (ps, is_, pl, il)]
        print("\nIFEval port on the official GPT-4 replies: prompt strict %.2f, instruction strict %.2f, "
              "prompt loose %.2f, instruction loose %.2f" % tuple(got))
        for g, ref in zip(got, (76.89, 83.57, 79.30, 85.37)):
            self.assertLess(abs(g - ref), 2.0)


if __name__ == "__main__":
    unittest.main()
