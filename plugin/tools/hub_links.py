"""Check links from ESP projects to sections of the esp-knowledge hub.

A hub link is https://github.com/jRmx0/esp-knowledge/blob/main/<file>.md#<anchor>. Other forms do not count.

  check --project P                     every hub link in P names a file and section at hub main. Exit 1 if not.
  refs --base REF                       (in the hub) list links in consumer projects to sections that the
                                        working tree changes or removes against REF. Exit 1 if a removed one is linked.
  pr-body --base REF --body-file F      (in the hub) the PR body's "## References" names every hit of refs,
                                        each with an issue URL or "no change: <reason>", or says "none" without hits.

Consumers are the `owner/repo` names in the hub INDEX.md section "## Projects that use this hub".
--github sets the clone base (default https://github.com/), so tests can use local repositories.
"""
import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

HUB = "jRmx0/esp-knowledge"
LINK = re.compile(r"https://github\.com/jRmx0/esp-knowledge/blob/main/([\w./-]+\.md)#([\w-]+)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
CONSUMER = re.compile(r"`([\w.-]+/[\w.-]+)`")
ISSUE = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+")


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


def sections(text):
    """{anchor: body} with GitHub's heading anchors. Headings inside code fences do not count."""
    out, seen, anchor, fence = {"": []}, {}, "", False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else HEADING.match(line)
        if m:
            slug = re.sub(r"[^\w\- ]", "", m[1].lower()).replace(" ", "-")
            n = seen.get(slug, 0)
            seen[slug] = n + 1
            anchor = f"{slug}-{n}" if n else slug
            out[anchor] = []
        else:
            out[anchor].append(line)
    return {a: "\n".join(b).strip() for a, b in out.items() if a}


def links(project):
    """[(file, line, hub_file, anchor)] for every hub link in the files of project that git does not ignore."""
    found = []
    for name in git("ls-files", "--cached", "--others", "--exclude-standard", cwd=project).splitlines():
        try:
            text = (pathlib.Path(project) / name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            found += [(name, i, m[1], m[2]) for m in LINK.finditer(line)]
    return found


def clone(source, into):
    git("clone", "--quiet", "--depth", "1", source, str(into))
    return into


def check(project, github):
    found = links(project)
    if not found:
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        hub = clone(f"{github}{HUB}", pathlib.Path(tmp) / "hub")
        broken = []
        for name, line, hub_file, anchor in found:
            path = hub / hub_file
            if not path.is_file():
                broken.append(f"{name}:{line}: {hub_file} is not in the hub")
            elif anchor not in sections(path.read_text(encoding="utf-8")):
                broken.append(f"{name}:{line}: {hub_file} has no section #{anchor}")
    print("\n".join(broken) or f"{len(found)} hub links resolve")
    return 1 if broken else 0


def changed_sections(base):
    """{(hub_file, anchor): 'changed' | 'removed'} of the working tree against base, run in the hub."""
    out = {}
    for name in git("ls-tree", "-r", "--name-only", base).splitlines():
        if not name.endswith(".md"):
            continue
        old = sections(git("show", f"{base}:{name}"))
        path = pathlib.Path(name)
        new = sections(path.read_text(encoding="utf-8")) if path.is_file() else {}
        for anchor, body in old.items():
            if anchor not in new:
                out[(name, anchor)] = "removed"
            elif new[anchor] != body:
                out[(name, anchor)] = "changed"
    return out


def consumers():
    text = pathlib.Path("INDEX.md").read_text(encoding="utf-8")
    part = text.split("## Projects that use this hub", 1)[1].split("\n## ", 1)[0]
    return [m[1] for row in part.splitlines() if row.startswith("|") for m in [CONSUMER.search(row)] if m]


def hits(base, github):
    """[(project, file, line, hub_file, anchor, status)] for links to changed or removed sections."""
    touched = changed_sections(base)
    if not touched:
        return []
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, repo in enumerate(consumers()):
            project = clone(f"{github}{repo}", pathlib.Path(tmp) / str(i))
            out += [(repo, name, line, f, a, touched[(f, a)])
                    for name, line, f, a in links(project) if (f, a) in touched]
    return out


def refs(base, github):
    found = hits(base, github)
    for repo, name, line, f, a, status in found:
        print(f"{repo} {name}:{line} {f}#{a} {status}")
    return 1 if any(h[5] == "removed" for h in found) else 0


def pr_body(base, github, body):
    m = re.search(r"^## References[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    part = m[1].strip() if m else ""
    if not part:
        print("the PR body has no ## References section, or it is empty")
        return 1
    missing = []
    for repo, name, line, f, a, status in hits(base, github):
        if not any(repo in row and f"{f}#{a}" in row and (ISSUE.search(row) or "no change:" in row)
                   for row in part.splitlines()):
            missing.append(f"{repo} {name}:{line} {f}#{a} {status}")
    if missing:
        print("## References does not name, with an issue URL or `no change: <reason>`:")
        print("\n".join(missing))
        return 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--github", default="https://github.com/")
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("check").add_argument("--project", default=".")
    sub.add_parser("refs").add_argument("--base", required=True)
    b = sub.add_parser("pr-body")
    b.add_argument("--base", required=True)
    b.add_argument("--body-file", required=True)
    a = p.parse_args(argv)
    try:
        if a.mode == "check":
            return check(a.project, a.github)
        if a.mode == "refs":
            return refs(a.base, a.github)
        return pr_body(a.base, a.github, pathlib.Path(a.body_file).read_text(encoding="utf-8"))
    except subprocess.CalledProcessError as e:
        print(f"git {' '.join(e.cmd[1:])} failed: {e.stderr.strip()}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
