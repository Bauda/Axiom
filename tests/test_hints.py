"""Private text supplies evidence only. No draft can act as a checked program."""

import itertools
import unittest
from unittest.mock import patch

from axiom.call_expr import MAX_TEXT
from axiom.verify import z
from eval.hints.choose import identity, order, roster, verify_guides
from eval.hints.evidence import Evidence, Vocabulary, ranked
from eval.hints.extract import first
from eval.hints.report import validate
from eval.hints.search import prepare, select
from eval.rewire.study import inventory


class Guides(unittest.TestCase):
    def setUp(self):
        self.vocab = Vocabulary(["x", "y"], ["api.f", "api.g", "other.g"])

    def test_tolerant_and_limited(self):
        word = self.vocab.read("return api::f((x), api.g(y)) + missing(x)")
        self.assertEqual(word.order, ("api.f", "x", "api.g", "y", "x"))
        self.assertEqual(word.names, {"api.f", "api.g", "x", "y"})
        self.assertEqual(
            word.links - word.names, {("api.f", "x"), ("api.f", "api.g"), ("api.g", "y")}
        )
        self.assertEqual(self.vocab.read("g(x), f(y)").order, ("x", "api.f", "y"))
        self.assertEqual(self.vocab.read("bad.api.f(y) other::g(").order, ("y", "other.g"))
        self.assertEqual(self.vocab.read("))f(x(*+, y").order, ("api.f", "y"))
        self.assertFalse(self.vocab.read("f" * (MAX_TEXT + 1)).order)
        self.assertFalse(self.vocab.read("(" * 70 + "x").order)
        self.assertEqual(len(self.vocab.read("x " * 400).order), 256)
        self.assertEqual(self.vocab.read("unknown").links, frozenset())

    def test_argument_order_and_nesting(self):
        rows = [
            (t, self.vocab.read(t)) for t in ("api.g(f(x), y)", "f(y,api.g(x))", "f(x,api.g(y))")
        ]
        hint = self.vocab.read("api.f(x,api.g(y")
        self.assertEqual(ranked(rows, hint, "names", 3), rows)
        self.assertEqual(ranked(rows, hint, "links", 1), [rows[2]])
        self.assertEqual(ranked(rows, hint, "order", 1), [rows[2]])
        for method in ("names", "links", "order"):
            self.assertEqual(ranked(rows, self.vocab.read(""), method, 2), rows[:2])
        with self.assertRaises(ValueError):
            ranked(rows, hint, "guess", 1)

    def test_order_against_quadratic_reference(self):
        def lcs(a, b):
            v = [0] * (len(b) + 1)
            for x in a:
                prev = v
                v = [0]
                for i, y in enumerate(b):
                    v.append(prev[i] + 1 if x == y else max(v[-1], prev[i + 1]))
            return v[-1]

        words = [s for n in range(1, 6) for s in itertools.product("xy", repeat=n)]
        rows = [(i, Evidence(a, frozenset(a), frozenset(a))) for i, a in enumerate(words)]
        for _, h in rows:
            expected = sorted(
                rows, key=lambda r: -lcs(h.order, r[1].order) / (len(h.order) + len(r[1].order))
            )
            self.assertEqual(ranked(rows, h, "order", 17), expected[:17])

    def test_only_first_turn_of_direct_arms(self):
        job = dict(id="test", arm="calls")
        record = dict(job=job, prepare=0)
        e = dict(
            request=dict(type="model", kind="edit"),
            result=dict(
                output="x",
                visible_tokens=1,
                stop="stop",
                usage=dict(
                    prompt_tokens=64,
                    completion_tokens=13,
                    prompt_tokens_details=dict(cached_tokens=0),
                ),
            ),
            elapsed=0.1,
        )
        g = first(record, [e, {}])
        self.assertEqual(verify_guides([job], [g]), {"test": g})
        with self.assertRaises(ValueError):
            first({**record, "job": {**job, "arm": "menu"}}, [e])
        with self.assertRaises(ValueError):
            verify_guides([job], [{**g, "id": "another"}])
        with self.assertRaises(ValueError):
            verify_guides([job], [])

    def test_schedule_and_tampered_meter(self):
        tasks, menus = inventory()
        jobs = roster(tasks, menus)
        self.assertEqual(len(jobs), 360)
        blocks = list(order(tasks, jobs))
        self.assertEqual(len(blocks), 40)
        self.assertTrue(all(len(b) == 38 for _, b in blocks))
        w = identity("example", "names", jobs[0])
        r = dict(
            **w,
            first_ms=100,
            input=7,
            output=4,
            visible=1,
            status="exhausted",
            outcome="exhausted",
            search_ms=40,
            prep_ms=38,
            rank_ms=1,
            grade_ms=0,
            native_ms=0,
            total_ms=140,
            snapshot="",
            pool=0,
            examined=10,
            mentions=1,
            names=1,
            trials=0,
            output_digest="",
            missed=None,
            regressed=None,
            inputs=0,
        )
        ref = dict(id=w["id"], active_ms=221, input=7, output=4, visible=1, first=0, covered=0)
        validate(r, w, ref)
        for k, v in (
            ("visible", 5),
            ("total_ms", 149),
            ("snapshot", "fake"),
            ("outcome", "pass"),
            ("trials", 1),
            ("status", "proved"),
            ("id", "fake"),
        ):
            with self.assertRaises(ValueError):
                validate({**r, k: v}, w, ref)


@unittest.skipUnless(z, "verification extra")
class Checked(unittest.TestCase):
    def test_guide_cannot_skip_verification(self):
        # Both callees give 8 for input 1. Only one can run at 255.
        doc = dict(
            format=1,
            entry="client.run",
            bindings={
                "client.run": "def run x:u8 -> u8 effects pure body x",
                "api.safe": "def safe x:u8 -> u8 effects pure body min 8 add min x 248 7",
                "api.partial": "def partial x:u8 -> u8 effects pure pre lt x 32 body add x 7",
            },
        )
        examples = {"examples": [[[1], 8]]}
        info = prepare(doc, "client.run", examples)
        self.assertTrue(info.terms)
        for method in ("order", "names", "links"):
            got = select(doc, "client.run", examples, info, "api.partial(x", method)
            self.assertEqual(got["status"], "proved", got)
            self.assertEqual(got["expression"], "api.safe(x)")
        with (
            patch("eval.hints.search.connect", return_value={"status": "inconsistent"}),
            self.assertRaises(RuntimeError),
        ):
            select(doc, "client.run", examples, info, "api.safe(x)", "names")
        stopped = select(doc, "client.run", examples, info, "api.safe(x)", "names", limit=0)
        self.assertEqual((stopped["status"], stopped["snapshot"]), ("timeout", None))
        self.assertEqual(doc["bindings"]["client.run"].split()[-1], "x")
