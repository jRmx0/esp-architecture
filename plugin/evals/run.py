"""Run the eval cases in this folder: one `claude -p` per run, then the checks and the LLM grader.

Usage: python plugin/evals/run.py [--case GLOB] [--arm pstack|esp|all] [--runs N] [--max-cost-usd USD] [--out DIR]

A run that is already in --out is skipped, so the same command resumes a stopped suite.
"""

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

EVALS = Path(__file__).resolve().parent
PLUGIN = EVALS.parent
TOOLS = PLUGIN / "tools"
# Git Bash: a bare "bash" on Windows can resolve to WSL.
BASH = os.environ.get("EVAL_BASH") or (next(str(p / "bin" / "bash.exe") for p in Path(shutil.which("git")).resolve().parents
                                             if (p / "bin" / "bash.exe").exists()) if os.name == "nt" else "bash")
CLAUDE = shutil.which("claude")
PIO_DIR = Path.home() / ".platformio" / "penv" / "Scripts"
ARMS = {"pstack": ["pstack"], "esp": ["pstack", "esp-architecture"]}
LIMIT_RE = re.compile(r"hit your .{0,20}limit", re.I)
# The user's own CLAUDE.md stays out of every child session.
USER_SETTINGS = json.dumps({"claudeMdExcludes": [(Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "CLAUDE.md").as_posix()]})
# The orchestrating session's variables: a child that sees them thinks it is a nested session.
DROP_ENV = re.compile(r"^(CLAUDECODE|CLAUDE_CODE_(?!GIT_BASH_PATH).*|CLAUDE_PID|CLAUDE_EFFORT|CLAUDE_AGENT_SDK_VERSION|ORCA_.*)$")

ARCH_CHECKS = [
    ("brief", 'python "$TOOLS/validate_brief.py" --project .'),
    ("manifest", 'python "$TOOLS/validate_manifest.py" .esp-architecture/manifest --world .esp-architecture/brief/world.yaml'),
    ("records", 'python "$TOOLS/check_records.py" --project .'),
    ("diagrams", 'python "$TOOLS/generate_diagrams.py" --project . --check'),
    ("architecture", 'python "$TOOLS/check_architecture.py" --project .'),
]


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return (yaml.safe_load(m.group(1)) or {}, m.group(2).strip()) if m else ({}, text.strip())


def load_case(d):
    meta, prompt = front_matter(d / "prompt.md")
    checks = yaml.safe_load((d / "checks.yaml").read_text(encoding="utf-8")) if (d / "checks.yaml").exists() else {}
    graders = [front_matter(g) for g in sorted((d / "graders").glob("*.md"))]
    return {"name": d.name, "dir": d, "meta": meta, "prompt": prompt, "checks": checks or {},
            "criteria": [body for fm, body in graders if fm.get("type") == "llm"]}


def pstack_dir():
    if os.environ.get("PSTACK_DIR"):
        return Path(os.environ["PSTACK_DIR"])
    root = Path.home() / ".claude" / "plugins" / "cache" / "cursor-plugins" / "pstack"
    versions = sorted(root.iterdir(), key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)])
    return versions[-1]


def plugin_copy(base):
    """The plugin without evals/, so an agent cannot read the graders through its plugin folder."""
    dst = base / "esp-architecture"
    if not dst.exists():
        shutil.copytree(PLUGIN, dst, ignore=lambda d, names: ["evals", "__pycache__"] if Path(d) == PLUGIN else ["__pycache__"])
    return dst


def child_env(home):
    env = {k: v for k, v in os.environ.items() if not DROP_ENV.match(k)}
    # A home of its own for the child; the login stays in the real config folder.
    env.update(HOME=str(home), USERPROFILE=str(home), TOOLS=str(TOOLS),
               CLAUDE_CONFIG_DIR=os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude"),
               PLATFORMIO_CORE_DIR=str(Path.home() / ".platformio"),
               PATH=os.environ["PATH"] + os.pathsep + str(PIO_DIR))  # last: penv has its own python
    return env


def sh(cmd, cwd, env, timeout=1800):
    try:
        p = subprocess.run([BASH, "-c", cmd], cwd=cwd, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)[-4000:]
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def claude(args, prompt, cwd, env, timeout):
    try:
        p = subprocess.run([CLAUDE, "-p", *args, "--output-format", "json", "--no-session-persistence",
                            "--setting-sources", "project,local", "--strict-mcp-config",
                            "--settings", USER_SETTINGS],
                           cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, input=prompt)
        out = p.stdout
    except subprocess.TimeoutExpired as e:
        return {"is_error": True, "result": "timeout", "timed_out": True,
                "stdout": (e.stdout or b"")[-2000:].decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"is_error": True, "result": (out + p.stderr)[-2000:]}


def judge(case, ws, env, final):
    if not case["criteria"]:
        return {"pass": True, "reason": "no llm grader", "cost": 0}
    sh("git add -A", ws, env)
    _, stat = sh("git diff --cached --stat start", ws, env)
    p = subprocess.run(["git", "diff", "--cached", "start"], cwd=ws, capture_output=True, text=True, encoding="utf-8", errors="replace")
    diff = p.stdout[:60000]
    prompt = (
        "You grade one finished coding session on an ESP-IDF project. The developer gave the task below and was not "
        "available to answer questions. Judge only from the final message and the diff. Separate deterministic checks "
        "already test the build and the architecture tools, and no hardware is available: do not fail a session for "
        "not flashing or not testing on a board, or for leaving the change uncommitted.\n\n"
        f"## Task\n{case['prompt']}\n\n## Criteria\n" + "\n\n".join(case["criteria"]) +
        f"\n\n## Final message of the agent\n{final[-6000:]}\n\n## Diff stat\n{stat}\n\n## Diff\n{diff}\n\n"
        "Check each criterion in turn. Then answer with one line of JSON and nothing after it: "
        '{"reason": "<one sentence per failed criterion, or why all hold>", "pass": true or false}'
    )
    votes, cost = [], 0.0
    with tempfile.TemporaryDirectory() as jd:  # outside the workspace: the judge sees only the prompt
        for _ in range(3):  # 2 of 3 votes, as claude plugin eval's llm grader
            r = claude(["--model", "sonnet", "--max-turns", "1"], prompt, jd, env, 600)
            cost += r.get("total_cost_usd", 0)
            m = re.findall(r'\{[^{}]*"pass"[^{}]*\}', r.get("result", ""))
            try:
                votes.append(json.loads(m[-1]) if m else {"pass": False, "reason": r.get("result", "")[:300]})
            except json.JSONDecodeError:
                votes.append({"pass": False, "reason": m[-1][:300]})
            if len(votes) == 2 and votes[0].get("pass") == votes[1].get("pass"):
                break
    passed = sum(bool(v.get("pass")) for v in votes) >= 2
    return {"pass": passed, "reason": next(v.get("reason") for v in votes if bool(v.get("pass")) == passed),
            "votes": [bool(v.get("pass")) for v in votes], "cost": cost}


def one_run(case, arm, base, plugins, model, dry=False):
    tmp = Path(tempfile.mkdtemp(prefix="espa-", dir=base))
    home = tmp / "home"
    home.mkdir()
    ws = tmp / case["checks"].get("workdir", "project")
    ws.mkdir()
    env = child_env(home)
    code, out = sh(f'sh "{(case["dir"] / "scaffold.sh").as_posix()}"', ws, env)
    if code:
        sys.exit(f"{case['name']}: scaffold failed: {out}")
    sh('git init -q -b development && printf ".pio/\\nbuild/\\nsdkconfig*\\n!sdkconfig.defaults\\nmanaged_components/\\ndependencies.lock\\n" >> .git/info/exclude && git config user.name dev && git config user.email dev@example.com && git add -A && git commit -qm start --allow-empty && git tag start',
       ws, env)
    meta = case["meta"]
    args = ["--model", model, "--max-turns", str(meta.get("max_turns", 80)), "--permission-mode", "bypassPermissions"]
    for p in ARMS[arm]:
        args += ["--plugin-dir", str(plugins[p])]
    started = time.time()
    if not dry:
        r = claude(args, case["prompt"], ws, env, int(meta.get("timeout_seconds", 1800)))
        if r.get("is_error") and LIMIT_RE.search(str(r.get("result", ""))):
            return None  # a usage limit is not a result: the caller waits and runs it again
        if r.get("is_error") and "Not logged in" in str(r.get("result", "")):
            sys.exit("claude is not logged in for the child session")
    if dry:  # no agent: the checks of the untouched fixture
        r = {"result": "", "num_turns": 0, "total_cost_usd": 0}
    text = str(r.get("result", ""))
    duration = time.time() - started
    checks = {}
    sh("git add -A", ws, env)  # new files count in the checks' git diff start
    if case["checks"].get("architecture", True) and (ws / ".esp-architecture").exists():
        for name, cmd in ARCH_CHECKS:
            checks[name] = sh(cmd, ws, env)
    elif case["checks"].get("architecture", True) != "optional":
        checks["architecture_present"] = (1, "no .esp-architecture/")
    for c in case["checks"].get("checks", []):
        checks[c["name"]] = sh(c["run"], ws, env)
    grade = {"pass": False, "reason": "dry", "cost": 0} if dry else judge(case, ws, env, text)
    if LIMIT_RE.search(str(grade["reason"])):
        return None
    if case["checks"].get("build"):
        checks["build"] = sh("pio run" + (f' -e {case["checks"]["build"]}' if isinstance(case["checks"]["build"], str) else ""),
                             ws, env, 1800)
    usage = r.get("usage", {})
    result = {
        "case": case["name"], "arm": arm, "model": model,
        "pass": not r.get("is_error") and all(c == 0 for c, _ in checks.values()) and grade["pass"],
        "error": text[:500] if r.get("is_error") else None,
        "checks": {k: {"ok": c == 0, "out": o[-1500:]} for k, (c, o) in checks.items()},
        "judge": grade, "turns": r.get("num_turns"), "cost_usd": r.get("total_cost_usd", 0),
        "tokens": {k: usage.get(k, 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")},
        "duration_s": round(duration), "final_message": text[-3000:], "workspace": str(ws),
    }
    return result


def summarize(out, cases):
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("*/*.json"))]
    lines = ["| case | arm | runs | pass | mean cost $ | mean turns |", "|---|---|---|---|---|---|"]
    totals = {}
    for c in cases:
        for arm in ARMS:
            rs = [r for r in rows if r["case"] == c["name"] and r["arm"] == arm]
            if not rs:
                continue
            n, k = len(rs), sum(r["pass"] for r in rs)
            cost = sum(r["cost_usd"] + r["judge"]["cost"] for r in rs)
            lines.append(f"| {c['name']} | {arm} | {n} | {k}/{n} | {cost / n:.2f} | {sum(r['turns'] or 0 for r in rs) / n:.0f} |")
            t = totals.setdefault(arm, [0, 0, 0.0, 0])
            t[0] += n; t[1] += k; t[2] += cost; t[3] += sum(r["turns"] or 0 for r in rs)
    lines += ["", "| arm | runs | pass rate | total cost $ | cost per passing run $ | mean turns |", "|---|---|---|---|---|---|"]
    for arm, (n, k, cost, turns) in totals.items():
        per_pass = f"{cost / k:.2f}" if k else "-"
        lines.append(f"| {arm} | {n} | {k / n:.0%} | {cost:.2f} | {per_pass} | {turns / n:.0f} |")
    text = "\n".join(lines) + "\n"
    (out / "summary.md").write_text(text, encoding="utf-8")
    return text, sum(t[2] for t in totals.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="*")
    ap.add_argument("--arm", default="all", choices=["all", *ARMS])
    ap.add_argument("--runs", type=int)
    ap.add_argument("--model", default="opus")
    ap.add_argument("--max-cost-usd", type=float, default=50.0)
    ap.add_argument("--out", type=Path, default=EVALS / "results" / "latest")
    ap.add_argument("--dry", action="store_true", help="no agent and no judge: run the checks on the untouched fixture")
    a = ap.parse_args()
    cases = [load_case(d) for d in sorted(EVALS.iterdir())
             if (d / "prompt.md").exists() and fnmatch.fnmatch(d.name, a.case)]
    arms = list(ARMS) if a.arm == "all" else [a.arm]
    a.out.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.gettempdir()) / "espa-work"
    base.mkdir(exist_ok=True)
    plugins = {"pstack": pstack_dir(), "esp-architecture": plugin_copy(Path(tempfile.mkdtemp(dir=base)))}
    print(f"pstack: {plugins['pstack']}", flush=True)
    for case in cases:
        for rep in range(a.runs or case["meta"].get("runs", 3)):
            for arm in arms:  # arms interleave, so a stop leaves both arms with the same reps
                path = a.out / case["name"] / f"{arm}-{rep + 1}.json"
                if path.exists():
                    continue
                _, spent = summarize(a.out, cases)
                if spent >= a.max_cost_usd:
                    print(f"cost ceiling reached: ${spent:.2f}", flush=True)
                    print(summarize(a.out, cases)[0])
                    return 2
                print(f"{case['name']} {arm} {rep + 1}", flush=True)
                while (r := one_run(case, arm, base, plugins, a.model, a.dry)) is None:
                    print(f"  usage limit at {time.strftime('%H:%M')}: waiting 15 min, then the same run again", flush=True)
                    time.sleep(900)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(r, indent=1), encoding="utf-8")
                failed = [k for k, v in r["checks"].items() if not v["ok"]]
                print(f"  pass={r['pass']} cost=${r['cost_usd']:.2f} turns={r['turns']} failed={failed} judge={r['judge']['pass']}", flush=True)
    text, spent = summarize(a.out, cases)
    print(text)
    print(f"total ${spent:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
