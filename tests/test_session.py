import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from axiom.evaluate import run
from axiom.parse import parse
from axiom.session import MAX_LINE, MODES, OPERATIONS, Session, protocol, serve
from axiom.store import Store
from axiom.verify import z


@unittest.skipIf(z is None, "solver optional")
class Sessions(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "project.axdb"
        self.db = Store(self.path, create=True)
        self.addCleanup(self.db.close)
        defs = [
            parse(x)
            for x in [
                "def cost n:u32 -> u32 effects pure post le result n body min n 300",
                "def early n:u32 -> u32 effects pure body add 1 div n 2",
                "def alt value:u32 -> u32 effects pure body div value 2",
                "def hidden n:u32 -> u32 effects pure body 13",
            ]
        ]
        self.initial = self.db.publish(self.db.head(), {d.name: d for d in defs}, create=True)

    def test_scoped_edits(self):
        session = Session(self.db, read=["alt"], edit=["cost"])
        do = session.request
        refs = {item["name"]: item["ref"] for item in do({"op": "begin"})["bindings"]}
        self.assertEqual(set(refs), {"cost", "alt"})
        self.assertEqual(do({"op": "search", "query": "hidden"})["matches"], [])
        self.assertEqual(
            do({"op": "search", "types": ["u32"], "returns": "u32", "limit": 1})["next"], 1
        )
        self.assertEqual(do({"op": "search", "query": "value"})["matches"][0]["ref"], refs["alt"])
        self.assertEqual(
            do({"op": "patch", "ref": refs["alt"], "mode": "prefix", "text": "0"})["code"],
            "permission",
        )
        r = refs["cost"]
        ctx = do({"op": "context", "ref": r})
        self.assertEqual(ctx["post"], "le result n")
        self.assertEqual(
            do({"op": "patch", "ref": r, "mode": "prefix", "text": "min ? n"})["status"], "draft"
        )
        self.assertEqual(do({"op": "check", "ref": r})["code"], "stale_ref")
        r = do({"op": "search", "query": "cost"})["matches"][0]["ref"]
        self.assertEqual(do({"op": "holes", "ref": r})["holes"], [{"at": "body/0", "type": "u32"}])
        self.assertIn("min", do({"op": "choices", "ref": r, "path": "body/0"})["operators"])
        self.assertEqual(do({"op": "commit"})["code"], "unverified")
        self.assertEqual(
            do({"op": "patch", "ref": r, "mode": "prefix", "path": "body/0", "text": "true"})[
                "code"
            ],
            "type",
        )
        self.assertEqual(
            do({"op": "patch", "ref": r, "mode": "prefix", "path": "body/9", "text": "1"})["code"],
            "node",
        )
        r = do({"op": "patch", "ref": r, "mode": "prefix", "path": "body/0", "text": "5"})["ref"]
        self.assertEqual(do({"op": "check", "ref": r})["status"], "typed")
        self.assertEqual(do({"op": "run", "ref": r, "args": [12]})["result"], 5)
        self.assertEqual(do({"op": "verify", "ref": r})["status"], "proved")
        self.assertEqual(do({"op": "compare", "ref": r})["code"], "behavior_change")
        self.assertEqual(do({"op": "compare", "ref": r, "except": "gt n 5"})["status"], "proved")
        self.assertEqual(do({"op": "commit"})["revision"], 2)
        self.assertEqual(do({"op": "context", "ref": r})["code"], "no_session")
        self.assertEqual(do({"op": "begin", "revision": 1})["code"], "conflict")
        do({"op": "begin"})
        self.assertEqual(do({"op": "verify", "ref": r})["code"], "stale_ref")
        self.assertEqual(run(self.db.read(self.db.head(), "cost"), (6,)), 5)

    def test_typed_reuse(self):
        do = Session(self.db, edit=["cost"], read=["early", "alt"]).request
        refs = {v["name"]: v["ref"] for v in do({"op": "begin"})["bindings"]}
        r = refs["cost"]
        bad = do({"op": "patch", "mode": "reuse", "ref": r, "from": refs["early"]})
        self.assertTrue(bad["unchanged"])
        self.assertEqual(bad["code"], "postcondition")
        self.assertEqual(do({"op": "patch", "mode": "solve", "ref": r})["code"], "ambiguous")
        ok = do({"op": "patch", "mode": "reuse", "ref": r, "from": refs["alt"]})
        self.assertEqual(ok["status"], "proved")
        self.assertEqual(do({"op": "context", "ref": ok["ref"]})["body"], "div n 2")
        self.assertEqual(do({"op": "commit"})["changed"], ["cost"])

    def test_staged_batch(self):
        do = Session(self.db, edit=["cost", "early"]).request
        refs = {v["name"]: v["ref"] for v in do({"op": "begin"})["bindings"]}
        cost = do(
            {"op": "patch", "mode": "function", "ref": refs["cost"], "text": "return min(n,7)"}
        )
        self.assertEqual(cost["status"], "proved")
        bad = do({"op": "patch", "mode": "infix", "ref": refs["early"], "text": "n + 1"})
        fail = do({"op": "verify", "ref": bad["ref"]})
        self.assertEqual(fail["code"], "overflow")
        self.assertEqual(fail["witness"], {"n": 2**32 - 1})
        self.assertEqual(do({"op": "commit"})["code"], "unverified")
        self.assertEqual(self.db.head(), self.initial)
        fixed = do({"op": "patch", "mode": "math", "ref": bad["ref"], "text": "min(n+1, 999)"})
        self.assertEqual(fixed["status"], "proved")
        self.assertEqual(do({"op": "commit"})["changed"], ["cost", "early"])
        self.assertEqual(self.db.audit()["events"], 3)

    def test_conflicts(self):
        a, b = [Session(self.db, edit=["cost"]).request for _ in range(2)]
        x, y = [do({"op": "begin"})["bindings"][0]["ref"] for do in (a, b)]
        self.assertEqual(b({"op": "verify", "ref": x})["code"], "stale_ref")
        for do, r, value in ((a, x, 5), (b, y, 6)):
            self.assertEqual(
                do({"op": "patch", "mode": "prefix", "text": f"min n {value}", "ref": r})["status"],
                "typed",
            )
        self.assertEqual(a({"op": "commit"})["status"], "committed")
        self.assertEqual(b({"op": "commit"})["code"], "conflict")
        self.assertEqual(b({"op": "commit"})["code"], "no_session")
        self.assertEqual(b({"op": "begin"})["base"], 2)

    def test_request_boundaries(self):
        do = Session(self.db, edit=["cost"]).request
        r = do({"op": "begin"})["bindings"][0]["ref"]
        for malformed in (
            None,
            {},
            {"op": []},
            {"op": "verify", "ref": 1},
            {"op": "patch", "ref": r, "mode": "math", "text": "0", "post": "true"},
            {"op": "patch", "ref": r, "mode": "function", "text": "return 0", "path": "body"},
            {"op": "run", "ref": r, "args": [], "network": True},
            {"op": "rollback", "revision": 0},
            {"op": "patch", "mode": "prefix", "ref": r, "text": "0", "budget": 300},
        ):
            self.assertEqual(do(malformed)["status"], "error")
        self.assertEqual(do({"op": "context", "ref": r})["body"], "min n 300")
        self.assertEqual(do({"op": "commit"})["code"], "no_change")
        self.assertEqual(
            do({"op": "verify", "ref": r, "full": True, "budget": 256})["code"], "context_overflow"
        )
        self.assertIn("obligations", do({"op": "verify", "ref": r, "full": True, "budget": 8192}))
        self.assertEqual(do({"op": "abort"})["status"], "aborted")
        data = (
            b'{"op":"begin","op":"abort"}\n'
            + b"a" * (MAX_LINE + 300)
            + b"\n"
            + b'\xff\n{\n{"op":"hello"}\n{"op":"begin"}\n'
        )
        out = io.StringIO()
        serve([str(self.path)], io.BytesIO(data), out)
        docs = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(docs), 6)
        self.assertEqual([d["code"] for d in docs[:4]], ["request", "limit", "request", "request"])
        self.assertEqual(docs[-1]["bindings"], [])
        self.assertEqual(self.db.head(), self.initial)

    def test_child_session_reopen(self):
        cmd = [sys.executable, "-m", "axiom", "session", str(self.path), "--edit", "cost"]
        with subprocess.Popen(cmd, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:

            def ask(request):
                print(json.dumps(request), file=p.stdin, flush=True)
                return json.loads(p.stdout.readline())

            r = ask({"op": "begin"})["bindings"][0]["ref"]
            p1 = ask({"op": "patch", "mode": "delta", "text": "if n > 10: return 0", "ref": r})
            self.assertEqual(p1["status"], "proved")
            self.assertEqual(ask({"op": "commit"})["revision"], 2)
            p.stdin.close()
            self.assertEqual(p.wait(timeout=10), 0)
        with Store(self.path) as db:
            d = db.read(db.head(), "cost")
            self.assertEqual([run(d, (x,)) for x in (10, 11)], [10, 0])

    def test_schema_inventory(self):
        data = protocol()
        ops = {v["properties"]["op"]["const"]: v for v in data["request"]["oneOf"]}
        self.assertEqual(ops.keys(), OPERATIONS.keys())
        self.assertTrue(all(not v["additionalProperties"] for v in ops.values()))
        modes = [m for v in ops["patch"]["oneOf"] for m in v["properties"]["mode"]["enum"]]
        self.assertCountEqual(modes, MODES)
        p = subprocess.check_output(
            [sys.executable, "-m", "axiom", "protocol", "--json"], timeout=30
        )
        self.assertEqual(json.loads(p), data)
        for op in ("hello", "search", "verify", "run"):
            self.assertIn("budget", ops[op]["properties"])
        for op in ("patch", "abort", "begin", "commit"):
            self.assertNotIn("budget", ops[op]["properties"])
