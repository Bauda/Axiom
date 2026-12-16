"""Check the compiler's live inventory, retrieval, negative fixtures and doc recipes."""

import ast
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from axiom import VERSION
from axiom.cli import dispatch
from axiom.core import ARITY, TYPES, Fault
from axiom.evaluate import run
from axiom.parse import parse
from axiom.reference import PREVIOUS, catalog, lookup
from axiom.repairs import RECOVERY
from axiom.session import MODES, OPERATIONS, Session, encoded, validate
from axiom.store import Store
from axiom.topics import BATCH, BEHAVIOR, CLI, EDIT, FLOW, MODULE, SEQUENCE, SESSION, STORE
from axiom.verify import verify, z

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "axiom"


def diagnostics():
    result = set()

    def literal(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            result.add(node.value)
        if isinstance(node, ast.IfExp):
            literal(node.body)
            literal(node.orelse)

    for path in PACKAGE.glob("*.py"):
        tree = ast.parse(path.read_bytes())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                if getattr(n.func, "id", None) in ("Fault", "require"):
                    literal(n.args[0])
                for kw in n.keywords:
                    if kw.arg == "code":
                        literal(kw.value)
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values, strict=True):
                    if getattr(k, "value", None) == "code":
                        literal(v)
    return result


def commands(file):
    tree = ast.parse((PACKAGE / file).read_bytes())
    # Extract the first literal from each matched command signature.
    return {
        item.value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.MatchSequence) and node.patterns
        for item in ast.walk(node.patterns[0])
        if isinstance(item, ast.MatchValue)
        and isinstance(item.value, ast.Constant)
        and not item.value.value.startswith("-")
    }


class Reference(unittest.TestCase):
    def test_inventory(self):
        names, records, _ = catalog()
        self.assertEqual(ARITY.keys(), BEHAVIOR.keys())
        self.assertEqual(OPERATIONS.keys(), SESSION.keys())
        self.assertEqual(set(MODES), EDIT.keys())
        self.assertEqual(diagnostics(), RECOVERY.keys())
        self.assertEqual(commands("cli.py") | {"session"}, CLI.keys())
        self.assertEqual(commands("workspace.py"), STORE.keys())
        self.assertEqual(commands("module_cli.py"), MODULE.keys())
        from axiom.batch import OPCODES

        self.assertEqual(set(OPCODES), SEQUENCE.keys())
        self.assertEqual(commands("batch_cli.py"), BATCH.keys())
        self.assertEqual(commands("flow_cli.py"), FLOW.keys())
        for prefix, inventory in (
            ("edit", MODES),
            ("session", OPERATIONS),
            ("cli", CLI),
            ("type", TYPES),
            ("error", RECOVERY),
            ("store", STORE),
            ("module", MODULE),
            ("flow", FLOW),
            ("batch", BATCH),
            ("sequence", SEQUENCE),
        ):
            self.assertEqual(
                {prefix + "." + name for name in inventory},
                {k for k in names if k.startswith(prefix + ".")},
            )
        self.assertTrue(all(set(r.get("related", ())) <= names.keys() for r in records.values()))
        for r in records.values():
            if "request" in r:
                validate(r["request"])
        self.assertEqual(
            tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"], VERSION
        )

    def test_digest_and_offline_versions(self):
        info = lookup("check")
        self.assertEqual(json.loads((ROOT / "docs/agent/coverage.json").read_bytes()), info)
        saved = catalog()[2]
        catalog.cache_clear()
        self.assertEqual(saved, catalog()[2])
        cli = subprocess.check_output(
            [sys.executable, "-m", "axiom", "docs", "check", "--json"], timeout=20
        )
        self.assertEqual(json.loads(cli), info)
        full = dispatch(["docs", "changes", "--since", "0.1.0.dev1", "--budget", "16384"])
        recent = lookup("changes", since=PREVIOUS)["changes"]
        self.assertTrue(recent)
        self.assertEqual(full["changes"][-len(recent) :], recent)
        self.assertEqual(lookup("changes", since=VERSION)["changes"], [])
        with self.assertRaisesRegex(Fault, "doc_version"):
            lookup("get", query="session.begin", version="unknown")
        with self.assertRaisesRegex(Fault, "topic"):
            lookup("get", query="effects.ambient_network")
        for args in [
            ["get"],
            ["start", "--offset", "1"],
            ["index", "--type", "string"],
            ["changes", "--since", "0.0"],
            ["get", "x", "--budget", "-1"],
            ["index", "--limit", "1", "--limit", "1"],
        ]:
            with self.assertRaises(Fault):
                dispatch(["docs", *args])

    def test_discovery_and_budget(self):
        result = dispatch(
            ["docs", "search", "safe integer arithmetic", "--type", "u32", "--budget", "400"]
        )
        self.assertEqual(result["items"][0]["id"], "arithmetic.add")
        self.assertLessEqual(len(encoded(result)), 400)
        single = dispatch(["docs", "get", "arithmetic.add", "--budget", "400"])
        self.assertEqual(single["arity"], 2)
        with self.assertRaisesRegex(Fault, "context_overflow") as err:
            lookup("get", query="arithmetic.add", budget=256)
        self.assertEqual(err.exception.info["required_bytes"], len(encoded(single)))
        start = 0
        ids = []
        while start is not None:
            result = lookup("index", offset=start, budget=1024)
            self.assertLessEqual(len(encoded(result)), 1024)
            self.assertTrue(result["items"])
            for hit in result["items"]:
                doc = lookup("get", query=hit["id"])
                self.assertEqual(doc["summary"], hit["summary"])
                ids.append(doc["id"])
            start = result["next"]
        self.assertEqual(ids, sorted(catalog()[0]))

    def test_cli_and_session_identity(self):
        call = Session(None).request
        for cmd, args in [
            ("start", {}),
            ("check", {}),
            ("get", {"query": "session.patch"}),
            ("error", {"query": "overflow"}),
            ("index", {"type": "bool", "offset": 1}),
            ("changes", {"since": PREVIOUS}),
        ]:
            self.assertEqual(call({"op": "docs", "action": cmd, **args}), lookup(cmd, **args))
        self.assertEqual(
            call({"op": "docs", "action": "error", "query": "overflow", "budget": 256})["code"],
            "context_overflow",
        )
        self.assertEqual(
            call({"op": "docs", "action": "get", "query": "../internal"})["code"], "topic"
        )

    def test_batch_examples(self):
        from axiom.batch import parse_batch
        from axiom.batch_runtime import encode, execute
        from axiom.batch_verify import verify_batch

        for topic in catalog()[1].values():
            if "batch" in topic:
                batch = parse_batch(topic["batch"])
                self.assertEqual(parse_batch(batch.source()), batch)
                raw = encode(batch.input, batch.sample)
                self.assertEqual(execute(batch, raw).hex(), topic["result"])
                if z:
                    self.assertEqual(verify_batch(batch)["status"], "proved")

    def test_flow_examples(self):
        from axiom.flow import parse_flow
        from axiom.flow_runtime import Machine, sample_frame
        from axiom.flow_verify import verify_flow

        for topic in catalog()[1].values():
            if "flow" in topic:
                flow = parse_flow(topic["flow"])
                self.assertEqual(Machine(flow).apply(sample_frame(flow)).decode(), topic["result"])
                self.assertEqual(parse_flow(flow.source()), flow)
                if z:
                    self.assertEqual(verify_flow(flow)["status"], "proved")

    def test_module_examples(self):
        from axiom.modular import Engine
        from axiom.modules import execute, resolve

        for topic in catalog()[1].values():
            if "module" in topic:
                module = resolve(topic["module"])
                self.assertEqual(execute(module, topic["args"]), topic["result"])
                if z:
                    self.assertEqual(Engine().verify(module)["status"], "proved")

    @unittest.skipIf(z is None, "solver optional")
    def test_wiring_recipe(self):
        from axiom.module_cli import document
        from axiom.modules import execute, resolve

        card = lookup("get", query="recipe.wiring")
        src, cases, name = "examples/rows.axm", "examples/rows.json", card["target"]
        self.assertEqual(document(src), card["module"])
        self.assertEqual(document(cases), card["example_data"])
        result = dispatch(["module", "suggest", src, name, cases])
        self.assertEqual(result["status"], "suggested")
        tree = result["decision"]["tree"]
        answers = {b["result"]: b["then"]["choice"] for b in tree["branches"]}
        self.assertEqual(set(answers), {4, min(20, tree["args"][0])})
        selected = result["options"][answers[4] - 1]
        self.assertEqual(selected["expression"], card["expression"])
        guided = dispatch(["module", "suggest", src, name, cases, "--hint", card["hint"]])
        self.assertEqual(guided["options"], result["options"])
        self.assertEqual(guided["advice"]["best"], [selected["choice"]])
        self.assertEqual(guided["advice"]["preferred"], selected["choice"])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "new.axm"
            saved = dispatch(
                [
                    "module",
                    "connect",
                    src,
                    name,
                    selected["expression"],
                    "--examples",
                    cases,
                    "-o",
                    str(path),
                ]
            )
            self.assertEqual(saved["status"], "proved")
            self.assertEqual(saved["before"], resolve(card["module"]).snapshot)
            self.assertEqual(saved["snapshot"], selected["snapshot"])
            module = resolve(document(path))
            self.assertEqual(execute(module, tuple(card["args"])), card["edited_result"])
            self.assertEqual(
                [execute(module, (n,)) for n in range(256)], [min(4, n) for n in range(256)]
            )

    @unittest.skipIf(z is None, "solver optional")
    def test_composition_recipe(self):
        from axiom.cli import dispatch
        from axiom.module_cli import document
        from axiom.modules import execute, resolve

        example = lookup("get", query="recipe.compose")
        original = Path("examples/layout-gap.axm")
        self.assertEqual(document(original), example["draft_module"])
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "layout.axm"
            result = dispatch(
                ["module", "compose", str(original), example["target"], "-o", str(output)]
            )
            self.assertEqual(result["status"], "proved")
            self.assertTrue(result["saved"])
            self.assertEqual(dispatch(["module", "verify", str(output)])["status"], "proved")
            module = resolve(document(output))
            self.assertEqual(execute(module, tuple(example["args"])), example["result"])
            self.assertEqual(module.snapshot, result["snapshot"])
            for n in range(31):
                self.assertEqual(execute(module, (n,)), (n + 1) * 8)
            self.assertEqual(result["search"]["filtered"], 2)

    @unittest.skipIf(z is None, "solver optional")
    def test_module_recipe(self):
        from axiom.modules import execute, resolve
        from axiom.revision import Editor

        recipe = lookup("get", query="recipe.revise")
        doc = lookup("get", query="language.module")["module"]
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "changed.axm"
            editor = Editor(doc, "fee", output)
            self.assertEqual(
                [editor.request(q)["status"] for q in recipe["commands"]], recipe["expected"]
            )
            self.assertEqual(execute(resolve(json.loads(output.read_bytes())), (6,)), 4)

    def test_examples(self):
        for topic in catalog()[1].values():
            if "source" in topic:
                with self.subTest(topic=topic["id"]):
                    d = parse(topic["source"])
                    self.assertEqual(run(d, tuple(topic.get("args", ()))), topic["result"])
                    if z:
                        self.assertEqual(verify(d)["status"], "proved")

    def test_repairs(self):
        for code in RECOVERY:
            doc = lookup("error", query=code)
            if "example" not in doc:
                continue
            with self.subTest(code=code):
                ex = doc["example"]
                with self.assertRaises(Fault) as cm:
                    run(parse(ex["invalid"]), tuple(ex["args"]))
                self.assertEqual(cm.exception.code, code)
                d = parse(ex["repair"])
                self.assertEqual(run(d, tuple(ex["retry"])), ex["result"])
                if z:
                    self.assertEqual(verify(d)["status"], "proved")

    @unittest.skipIf(z is None, "solver optional")
    def test_recipe(self):
        doc = lookup("get", query="recipe.change")
        with tempfile.TemporaryDirectory() as temp, Store(Path(temp) / "t.db", create=True) as db:
            db.publish(db.head(), {"clamp": parse(doc["base"])}, create=True)
            do = Session(db, edit=["clamp"]).request
            refs = {}
            results = []
            for req in doc["requests"]:
                response = do(
                    {key: refs.get(val, val) if key == "ref" else val for key, val in req.items()}
                )
                if req["op"] == "begin":
                    refs["REF"] = response["bindings"][0]["ref"]
                if req["op"] == "patch":
                    refs["NEW"] = response["ref"]
                results.append(response.get("result", response.get("status", req["op"])))
            self.assertEqual(results, doc["expected"])
            self.assertEqual(run(db.read(db.head(), "clamp"), (42,)), 9)
