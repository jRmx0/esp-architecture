"""Claude Code hooks that run the esp-architecture checks.

usage: python check_hook.py post|stop   (the hook input JSON on stdin)

post  after an Edit or Write of a file in main/ or components/: report check_architecture.py violations.
stop  before the agent ends its turn: block the end while check_architecture.py or
      generate_diagrams.py --check fails. Blocks once per stop (not when stop_hook_active), and only
      when git shows changes under main/, components/ or .esp-architecture/ (always outside git).
Missing components are not a problem. Does nothing in a project without
.esp-architecture/manifest/architecture.yaml, or when ESP_ARCHITECTURE_HOOKS=off.
Prints the hook's JSON decision on stdout when it blocks; nothing otherwise.
"""
import json
import os
import pathlib
import subprocess
import sys

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"
MANIFEST = pathlib.Path(".esp-architecture/manifest/architecture.yaml")


def run(tool, project, *args):
    p = subprocess.run([sys.executable, str(TOOLS / tool), "--project", str(project), *args],
                       capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def code_changed(project):
    """False only when git reports a clean tree under the checked folders; True outside a git repo."""
    try:
        p = subprocess.run(["git", "status", "--porcelain", "--", "main", "components", ".esp-architecture"],
                           cwd=project, capture_output=True, text=True)
    except OSError:
        return True
    return p.returncode != 0 or bool(p.stdout.strip())


def decide(event, data, env):
    """The hook's JSON decision as a dict, or None to let the agent go on."""
    if env.get("ESP_ARCHITECTURE_HOOKS") == "off":
        return None
    project = pathlib.Path(env.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".").resolve()
    if not (project / MANIFEST).is_file():
        return None
    if event == "post":
        path = (data.get("tool_input") or {}).get("file_path")
        if not path:
            return None
        try:
            rel = (project / path).resolve().relative_to(project)
        except ValueError:
            return None
        if rel.parts[:1] not in (("main",), ("components",)):
            return None
        code, out = run("check_architecture.py", project)
        if code == 0:
            return None
        return {"decision": "block",
                "reason": f"esp-architecture: the code breaks the architecture. Fix it, or change the "
                          f"architecture through the skills.\n{out}"}
    # The agent saw the report on the first block; blocking again loops when it cannot fix it alone.
    if data.get("stop_hook_active") or not code_changed(project):
        return None
    failures = []
    for tool, args in (("check_architecture.py", ()), ("generate_diagrams.py", ("--check",))):
        code, out = run(tool, project, *args)
        if code:
            failures.append(f"{tool} {' '.join(args)}\n{out}".replace(" \n", "\n"))
    if not failures:
        return None
    return {"decision": "block",
            "reason": "esp-architecture: fix these before you end the turn.\n\n" + "\n\n".join(failures)}


def main():
    result = decide(sys.argv[1], json.load(sys.stdin), os.environ)
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
