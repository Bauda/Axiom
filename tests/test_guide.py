import tempfile
import unittest
from pathlib import Path

from axiom.evaluate import run
from axiom.guide import GENERAL, HELP, STAGES, grammar
from axiom.parse import parse
from axiom.session import Session, protocol
from axiom.store import Store
from axiom.verify import z


class Grammar(unittest.TestCase):
    def test_exact_menu(self):
        for stage, choices in STAGES.items():
            rule = grammar(choices + GENERAL)
            self.assertEqual(len(rule.splitlines()), 1)
            for verb in HELP:
                self.assertEqual('"' + verb in rule, verb in choices + GENERAL, (stage, verb))
            self.assertEqual('"commit"' in rule, stage == "ready")
        request = next(
            x for x in protocol()["request"]["oneOf"] if x["properties"]["op"]["const"] == "guide"
        )
        self.assertEqual(request["properties"]["preview"], {"type": "boolean"})
        self.assertNotIn("budget", request["properties"])
        self.assertEqual(request["required"], ["op", "ref"])


@unittest.skipIf(z is None, "solver optional")
class Guide(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Store(Path(temp.name) / "db", create=True)
        self.addCleanup(self.db.close)
        self.old = self.db.publish(
            self.db.head(),
            {
                "b": parse("def b x:u8 -> u8 effects pure post le result 42 body min x 31"),
                "c": parse("def c -> u8 effects pure body 100"),
            },
            create=True,
        )
        self.session = Session(self.db, edit=["b"], read=["c"])
        self.do = self.session.request
        refs = self.do({"op": "begin"})["bindings"]
        self.initial = refs[0]["ref"]
        self.other = refs[1]["ref"]
        self.ref = self.do(
            {"op": "patch", "ref": self.initial, "mode": "prefix", "text": "add x 1"}
        )["ref"]

    def guide(self, line=None):
        req = {"op": "guide", "ref": self.ref}
        if line is not None:
            req["text"] = line
        result = self.do(req)
        self.ref = result.get("ref", self.ref)
        return result

    def test_end_to_end(self):
        self.assertEqual(self.guide()["stage"], "read")
        self.assertEqual(self.guide("commit")["observation"]["code"], "guide_action")
        context = self.guide("inspect")
        self.assertIn("le result 42", context["display"])
        self.assertNotIn(self.ref, context["display"])
        self.assertEqual(self.guide("verify")["observation"]["code"], "overflow")
        self.assertIn("repair", self.guide("docs error.overflow")["observation"]["example"])
        ref = self.ref
        self.assertEqual(self.guide("write return 44")["observation"]["code"], "contract_unproved")
        self.assertEqual(self.ref, ref)
        self.assertEqual(self.guide("write return min(x, 41)")["stage"], "review")
        self.assertNotEqual(self.ref, ref)
        self.assertEqual(self.do({"op": "guide", "ref": ref})["code"], "stale_ref")
        self.assertEqual(self.guide("commit")["observation"]["code"], "guide_action")
        self.assertEqual(self.guide("verify")["stage"], "ready")
        self.assertEqual(self.guide("commit\nabort")["observation"]["code"], "guide_action")
        self.assertEqual(self.guide("commit")["status"], "committed")
        self.assertEqual(run(self.db.read(self.db.head(), "b"), (255,)), 41)
        self.assertEqual(self.db.read(self.old, "c"), self.db.read(self.db.head(), "c"))
        self.assertEqual(self.guide()["code"], "no_session")

    def test_preview_uses_pinned_definition_after_rewrites(self):
        def step(text, flag=True):
            result = self.do({"op": "guide", "ref": self.ref, "text": text, "preview": flag})
            self.ref = result["ref"]
            return result

        for action in ("inspect", "verify", "write return 20"):
            self.assertNotIn("old -> edit", step(action)["display"])
        first = step("verify")
        self.assertIn("(255) 31 -> 20", first["display"])
        self.assertNotIn(self.ref, first["display"])
        self.assertNotIn("preview", first["observation"])
        self.assertEqual(first["stage"], "ready")
        self.assertEqual(self.db.head(), self.old)
        self.assertEqual(step("write return 19")["stage"], "review")
        self.assertNotIn("commit", step("commit")["actions"])
        second = step("verify")
        self.assertIn("(255) 31 -> 19", second["display"])
        self.assertNotIn("20 -> 19", second["display"])
        self.assertEqual(self.guide("write return 18")["stage"], "review")
        self.assertNotIn("old -> edit", self.guide("verify")["display"])
        self.assertEqual(self.guide("commit")["status"], "committed")
        self.assertEqual(run(self.db.read(self.db.head(), "b"), (255,)), 18)

    def test_preview_cannot_bypass_validation_or_expired_refs(self):
        q = {"op": "guide", "text": "inspect", "ref": self.ref}
        for v in (1, "true", None, [], {}):
            self.assertEqual(self.do({**q, "preview": v})["code"], "request")
        self.assertEqual(self.do({**q, "ref": self.initial, "preview": True})["code"], "stale_ref")
        self.assertEqual(
            self.do({"op": "verify", "ref": self.ref, "preview": True})["code"], "request"
        )
        self.assertEqual(self.guide()["stage"], "read")
        self.assertEqual(self.db.head(), self.old)

    def test_denials(self):
        self.assertEqual(self.do({"op": "guide", "ref": self.other})["code"], "permission")
        client = Session(self.db, edit=["b", "c"])
        ref = client.request({"op": "begin"})["bindings"][0]["ref"]
        self.assertEqual(client.request({"op": "guide", "ref": ref})["code"], "permission")
        for text in ("write return 9", "commit", "verify", "inspect extra", "begin", "docs", ""):
            self.assertEqual(self.guide(text)["observation"]["code"], "guide_action")
        self.assertEqual(self.guide("abort")["status"], "aborted")
        self.assertEqual(self.db.head(), self.old)

    def test_conflict(self):
        self.guide("inspect")
        self.guide("verify")
        self.guide("write return 14")
        self.assertIn("commit", self.guide("verify")["actions"])
        self.db.publish(self.old, {"b": self.db.read(self.old, "b").put("12")})
        r = self.guide("commit")
        self.assertEqual(r["observation"]["code"], "conflict")
        self.assertFalse(r["actions"])
        self.assertEqual(run(self.db.read(self.db.head(), "b"), (255,)), 12)

    def test_feedback_and_reproof(self):
        self.guide("inspect")
        self.guide("verify")
        self.assertEqual(self.guide("docs bad.topic")["observation"]["code"], "topic")
        self.assertEqual(self.guide("write return min(x,31)")["stage"], "edit")
        self.guide("write return 9")
        self.guide("verify")
        self.assertEqual(self.guide("write if x > 2: return 2\nreturn 1")["stage"], "review")
        self.assertNotIn("commit", self.guide()["actions"])
        ref = self.do({"op": "patch", "ref": self.ref, "mode": "prefix", "text": "0"})["ref"]
        self.assertEqual(self.do({"op": "guide", "ref": ref})["stage"], "read")
