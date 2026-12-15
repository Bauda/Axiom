"""Explicit Linux gate. Do not silently skip an unavailable sandbox."""

import tempfile
import unittest
from pathlib import Path

from axiom.native import build

from .conventional import compile_rust, rust_source
from .judge import judge
from .sandbox import execute
from .tasks import sketch, tasks


class Boundary(unittest.TestCase):
    def test_rust(self):
        task = tasks()[0]
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "candidate"
            diagnostic = compile_rust(
                rust_source(sketch(task), "amount.saturating_sub(debit)"), path
            )
            self.assertEqual(diagnostic, "")
            self.assertEqual(judge(path, "native", task)["outcome"], "pass")
            sentinel = Path(work) / "outside"
            sentinel.write_text("test data")
            failure = compile_rust(
                rust_source(sketch(task), f'include_str!("{sentinel}").len() as u32'),
                Path(work) / "bad",
            )
            self.assertIn("couldn't read", failure)

    def test_old_calculation_controls(self):
        from .change_judge import grade_one
        from .changes import prepared
        from .recalculation import CASES

        task = CASES[0]
        data = prepared(task)
        edit = "if sandbox: return prior(listed=True)"
        for view, body, expected in [
            ("axiom-prior", edit, "pass"),
            ("python-prior", edit, "pass"),
            ("python-light", "author=False\n" + edit, "pass"),
            ("axiom-reuse", edit, "helper_disabled"),
            ("python-reuse", edit, "crash"),
            (
                "python",
                "return original(listed or sandbox, author, reviewed, blocked, sandbox)",
                "pass",
            ),
            ("rust", task.rust, "pass"),
            ("python-prior", "return prior(listed=1)", "crash"),
            ("axiom-prior", "return previous", "wrong"),
        ]:
            with self.subTest(view=view, body=body):
                answer = {"stage": "generated", "reply": {"output": body, "stop": "stop"}}
                g = grade_one(task, view, answer, data)
                self.assertEqual(g["outcome"], expected, g)

    def test_native(self):
        task = tasks()[0]
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "candidate"
            build(sketch(task).put("if ge amount debit sub amount debit 0"), path)
            self.assertEqual(judge(path, "native", task)["outcome"], "pass")

    def test_correct(self):
        result = judge(Path(__file__).parent / "fixtures/debit.py", "python", tasks()[0])
        self.assertEqual(result["outcome"], "pass", result)

    def test_negative(self):
        for source, want in [
            ("import sys\nfor s in sys.stdin:\n a,b=map(int,s.split());print(abs(a-b))", "wrong"),
            ("raise SystemExit(4)", "crash"),
            ("import sys;sys.stderr.write('bwrap: failure');sys.exit(1)", "crash"),
            ("while True: pass", "timeout"),
            ("print('z'*3000000)", "output_limit"),
        ]:
            with self.subTest(want=want), tempfile.TemporaryDirectory() as work:
                p = Path(work) / "candidate.py"
                p.write_text(source)
                self.assertEqual(judge(p, "python", tasks()[0], 0.5)["outcome"], want)

    def test_denials(self):
        with tempfile.TemporaryDirectory() as work:
            fn = Path(work) / "candidate.py"
            fn.write_text("""import os, socket
assert not os.path.exists('/proc')
assert not os.path.exists('/etc/passwd')
assert not os.path.exists('/mnt')
assert not os.path.exists('/home')
assert not os.environ.get('PATH')
for operation in (lambda: open('/test','w'),socket.socket,os.fork):
    try: operation()
    except OSError: continue
    raise RuntimeError('authority leaked')
print('limited')
""")
            proc = execute(fn, "python", b"")
            self.assertEqual(proc.stdout, b"limited\n", proc.stderr)
