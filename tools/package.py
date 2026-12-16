"""Verify the installed command or reproduce a complete wheel twice from a Git commit."""

import argparse
import base64
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = "axiom-axc"
EXAMPLES = ("midpoint.ax", "parcel.axm", "flows/totals.axf", "batches/readings.axb")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def version(source):
    project = tomllib.loads(source["pyproject.toml"].decode())["project"]
    require(project["name"] == DIST, "distribution name")
    return project["version"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_git():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, timeout=30)

    commit = git("rev-parse", "HEAD").decode("ascii").strip()
    epoch = git("show", "-s", "--format=%ct", commit).decode("ascii").strip()
    raw = git(
        "archive",
        "--format=zip",
        commit,
        "--",
        "pyproject.toml",
        "axiom",
        "examples",
        "docs/agent/coverage.json",
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        source = {p: z.read(p) for p in z.namelist() if not p.endswith("/")}
    return source, commit, epoch


def verify(wheel, source):
    v = version(source)
    stem = f"axiom_axc-{v}"
    require(wheel.name == f"{stem}-py3-none-any.whl", "wheel name or tags")
    info = f"{stem}.dist-info/"
    metadata = {
        info + member
        for member in ("WHEEL", "METADATA", "entry_points.txt", "top_level.txt", "RECORD")
    }
    package = {p for p in source if p.startswith("axiom/") and p.endswith((".py", ".c"))}
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        require(
            len(names) == len(set(names)) and set(names) == metadata | package, "wheel inventory"
        )
        for p in package:
            require(z.read(p) == source[p], f"source mismatch {p}")
        meta = BytesParser().parsebytes(z.read(info + "METADATA"))
        require(meta.get_all("Version") == [v] and meta.get_all("Name") == [DIST], "wheel metadata")
        require(
            z.read(info + "entry_points.txt").split()
            == [b"[console_scripts]", b"axc", b"=", b"axiom.cli:main"],
            "entry point",
        )
        record = info + "RECORD"
        rows = list(csv.reader(io.StringIO(z.read(record).decode())))
        require(len(rows) == len(names) and {r[0] for r in rows} == set(names), "RECORD inventory")
        for p, digest, length in rows:
            if p == record:
                require(digest == length == "", "RECORD self entry")
                continue
            data = z.read(p)
            expected = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            require(
                digest == "sha256=" + expected and length == str(len(data)), f"RECORD mismatch {p}"
            )
    return sha(wheel.read_bytes())


def invoke(*cmd, cwd, given=b"", code=0, **options):
    r = subprocess.run(cmd, input=given, stdout=subprocess.PIPE, cwd=cwd, timeout=120, **options)
    require(
        r.returncode == code,
        f"{Path(cmd[0]).name} exit {r.returncode}, expected {code}: {r.stdout[:500]!r}",
    )
    return r.stdout


def smoke(source, cwd, python, axc, *, minimal=False):
    for case in EXAMPLES:
        path = cwd / case
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source["examples/" + case])
    v = version(source)

    def cli(*args, code=0):
        return json.loads(invoke(axc, *args, "--json", cwd=cwd, code=code))

    script = (
        "import axiom, json, importlib.metadata as m; "
        "print(json.dumps([m.version('axiom-axc'),axiom.VERSION]))"
    )
    versions = json.loads(invoke(python, "-I", "-c", script, cwd=cwd))
    require(versions == [v, v] and cli("version") == {"version": v}, "stale installation")
    require(cli("docs", "start")["version"] == v, "bootstrap version")
    require(cli("run", "midpoint.ax", "0", "4294967295")["result"] == 2147483647, "midpoint")
    if minimal:
        require(cli("verify", "midpoint.ax", code=4)["code"] == "solver_missing", "missing solver")
        return
    require(cli("docs", "check") == json.loads(source["docs/agent/coverage.json"]), "docs drift")
    require(cli("module", "run", "parcel.axm", "255")["result"] == 215, "module")
    upgrades = cli("docs", "changes", "--since", "0.1.0.dev1", "--budget", "16384")
    require(upgrades["version"] == v and upgrades["changes"], "upgrade history")
    card = cli("docs", "get", "recipe.retire")
    original = source["examples/points.axm"]
    require(card["module"] == json.loads(original), "installed migration exercise")
    (cwd / "points.axm").write_bytes(original)
    migrated = cli(
        "module",
        "retire",
        "points.axm",
        "loyalty",
        "--using",
        "points",
        "--as",
        "bridge",
        "-o",
        "new.axm",
    )
    require(migrated.get("saved") and migrated["calls"] == 3, "module retirement")
    require(
        cli("module", "compare", "points.axm", "new.axm")["status"] == "proved",
        "migration relation",
    )
    require(cli("module", "run", "new.axm", "40")["result"] == 100, "migrated output")
    timer = source["examples/timer.axm"]
    require(cli("docs", "get", "recipe.defaults")["module"] == json.loads(timer), "settings recipe")
    (cwd / "timer.axm").write_bytes(timer)
    saved = cli(
        "module",
        "retire",
        "timer.axm",
        "old",
        "--using",
        "new",
        "--as",
        "bridge",
        "--defaults",
        "-o",
        "new-timer.axm",
    )
    require(saved.get("saved") and saved["verified"] == 3, "settings migration")
    require(saved.get("strategy") == "defaults/direct", "settings strategy")
    (cwd / "window.axm").write_bytes(source["examples/window.axm"])
    quiet = cli(
        "module", "retire", "window.axm", "old", "--using", "new", "--as", "bridge", "--defaults"
    )
    require(
        quiet["status"] == "proved" and quiet["search"]["old.quiet"]["probe_queries"] == 2,
        "neighboring results",
    )
    require(
        quiet["adapters"]["bridge.quiet"]["let"][0][2:] == ["47700", "second", "48599"],
        "quiet interval",
    )
    require(
        cli("module", "compare", "timer.axm", "new-timer.axm")["status"] == "proved",
        "timer comparison",
    )
    for n, expected in [(899999, False), (900000, True)]:
        require(
            cli("module", "run", "new-timer.axm", str(n))["result"] is expected, "timer boundary"
        )
    for case in ("midpoint", "retry"):
        require(cli("demo", case)["status"] == "passed", "native scalar")
    for group, example, data, expected in (
        (
            "flow",
            EXAMPLES[2],
            b"1\t2\t7\tblue\n1\t2\t5\tgold\n",
            b"0\t7\t1\t7\t4\n0\t12\t2\t7\t4\n",
        ),
        ("batch", EXAMPLES[3], bytes.fromhex("00090023000dffff"), bytes.fromhex("010004000100")),
    ):
        exe = cwd / (group + ".exe")
        cli(group, "build", example, "-o", str(exe))
        require(invoke(exe, "--stdio", given=data, cwd=cwd) == expected, "native " + group)
        require(
            not invoke(exe, given=data, cwd=cwd, code=2 if group == "flow" else 64),
            group + " effect grant",
        )


def build(source, epoch, directory):
    src, out = directory / "src", directory / "dist"
    (src / "axiom").mkdir(parents=True)
    for name, data in source.items():
        path = Path(name)
        if name == "pyproject.toml" or (
            path.parent == Path("axiom") and path.suffix in (".py", ".c")
        ):
            (src / path).write_bytes(data)
    invoke(
        "uv",
        "build",
        "--wheel",
        "--offline",
        "--quiet",
        "--python",
        sys.executable,
        "--out-dir",
        out,
        cwd=src,
        env=dict(os.environ, SOURCE_DATE_EPOCH=epoch),
    )
    (wheel,) = out.glob("*.whl")
    return wheel, verify(wheel, source)


def package(source, commit, epoch, root, target):
    require(not target.exists(), "use a new output directory")
    first, key = build(source, epoch, root / "one")
    second, other = build(source, epoch, root / "two")
    require(key == other and first.read_bytes() == second.read_bytes(), "nonreproducible wheel")
    env = root / "env"
    invoke("uv", "venv", "--offline", "--quiet", "--python", sys.executable, env, cwd=root)
    folder = env / ("Scripts" if os.name == "nt" else "bin")
    python = folder / ("python.exe" if os.name == "nt" else "python")
    axc = folder / ("axc.exe" if os.name == "nt" else "axc")
    for minimal in (True, False):
        arg = str(first) if minimal else f"{first}[verify,native]"
        invoke("uv", "pip", "install", "--offline", "--quiet", "--python", python, arg, cwd=root)
        smoke(source, root / ("base" if minimal else "full"), python, axc, minimal=minimal)
    target.mkdir(parents=True)
    shutil.copyfile(first, target / first.name)
    require(verify(target / first.name, source) == key, "copy")
    (target / "SHA256SUMS").write_bytes(f"{key}  {first.name}\n".encode("ascii"))
    return {"commit": commit, "sha256": key, "wheel": first.name}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="offline with uv, write to a new directory")
    args = parser.parse_args()
    source, commit, epoch = read_git()
    result = {"commit": commit}
    with tempfile.TemporaryDirectory() as work:
        if args.build:
            result = package(source, commit, epoch, Path(work), args.build)
        else:
            executable = shutil.which("axc")
            require(executable, "axc is not on PATH")
            smoke(source, Path(work), sys.executable, Path(executable).absolute())
    print(json.dumps({"version": version(source), **result, "status": "checked"}, sort_keys=True))


if __name__ == "__main__":
    main()
