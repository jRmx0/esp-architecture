"""Compare hand-drawn diagrams with generated ones as graphs, not as text.

usage: python compare_diagrams.py [--project DIR] [DIAGRAM ...]

For each diagram (default: every draft in <project>/.espstack/architecture/draft/ with a generated file of the
same name in .espstack/architecture/diagrams/), reads the first Mermaid flowchart of both files and compares:
boxes (by their label, under the labels of the subgraphs around them), the lines between them (with their
kind and label) and their classes. Ids, layout, empty pad boxes, invisible links (~~~), classDef styles and
the order of lines are ignored. A label's <br/> breaks are spaces; after <hr/> come its lines.
Exit 0 when all match, 1 with one difference per line otherwise.
"""
import argparse
import pathlib
import re
import sys

FENCE = re.compile(r"```mermaid\n(.*?)```", re.S)
SHAPE = r'(?:\(\[|\[\[|\[\(|\(\(|\{\{|\[/|\[\\|\[|\(|\{|>)'
CLOSE = r'(?:\]\)|\]\]|\)\]|\)\)|\}\}|/\]|\\\]|\]|\)|\})'
NODE = re.compile(rf'([A-Za-z_][\w-]*)\s*(?:{SHAPE}\s*(?:"((?:[^"\\]|\\.)*)"|([^\]\)\}}"]*?))\s*{CLOSE})?(?::::([\w,]+))?')
LINK = re.compile(r'\s*(<-->|<-\.->|---|-->|-\.->|-\.-|==>|===|--x|--o|~~~)\s*(?:\|([^|]*)\|)?\s*')
TEXT_LINK = re.compile(r'\s*(<?)(?<![-.=])--\s+("[^"]*"|[^-"][^>]*?)\s+(-->|---)\s*')
AMP = re.compile(r"\s*&\s*")  # a & b --> c: a link from each
UNDIRECTED = {"---", "-.-", "===", "<-->", "<-.->"}


def norm(text):
    """A label as (title, lines): tags dropped, <br/> a space in the title and a line break after <hr/>."""
    text = re.sub(r"#(\d+);", lambda m: chr(int(m.group(1))), text.replace("#quot;", '"').replace("&nbsp;", " "))
    text = text.replace(" ", " ")
    text = re.sub(r"</?(?:b|i|strong|em|small|span|div)(?:\s[^>]*)?>", "", text)  # span, div: SWB-15 badges
    title, rest = (re.split(r"<hr\s*/?>", text, maxsplit=1) + [""])[:2]
    title = " ".join(re.sub(r"<br\s*/?>", " ", title).split())  # split() also turns no-break spaces into spaces
    lines = tuple(" ".join(l.split()) for l in re.split(r"<br\s*/?>", rest) if l.strip())
    return title, lines


def parse(src):
    """{path: classes}, {(kind, a, b, label)}; a path is the tuple of titles from the outermost subgraph."""
    labels, parents, classes, links, stack = {}, {}, {}, [], []
    src = re.sub(r"\A\s*---\n.*?\n---\n", "", src, flags=re.S)  # frontmatter

    def declare(i, text):
        if text is not None:
            labels[i] = norm(text)
        labels.setdefault(i, (i, ()))
        parents.setdefault(i, stack[-1] if stack else None)

    for raw in src.splitlines():
        line = raw.split("%%")[0].strip()
        if not line or re.match(r"(flowchart|graph)\b|(classDef|linkStyle|style|direction|click)\b", line):
            continue
        m = re.match(rf'subgraph\s+([A-Za-z_][\w-]*)\s*(?:\[\s*"?(.*?)"?\s*\])?\s*$', line)
        if m:
            declare(m.group(1), m.group(2))
            stack.append(m.group(1))
            continue
        if line == "end":
            stack.pop()
            continue
        m = re.match(r"class\s+([\w,-]+)\s+([\w,-]+)\s*;?$", line)
        if m:
            for i in m.group(1).split(","):
                classes.setdefault(i, set()).update(m.group(2).split(","))
            continue
        line = TEXT_LINK.sub(lambda t: f" {t.group(1)}{t.group(3)}|{t.group(2)}| ", line)
        pos, prev, op = 0, [], None
        while pos < len(line):
            group = []
            while n := NODE.match(line, pos):
                i = n.group(1)
                declare(i, n.group(2) if n.group(2) is not None else n.group(3))
                if n.group(4):
                    classes.setdefault(i, set()).update(n.group(4).split(","))
                group.append(i)
                pos = n.end()
                if not (amp := AMP.match(line, pos)):
                    break
                pos = amp.end()
            if not group:
                break
            links += [(op, a, b) for a in prev for b in group]
            prev = group
            lk = LINK.match(line, pos)
            if not lk:
                break
            t, l = norm((lk.group(2) or "").strip().strip('"'))
            op, pos = (lk.group(1), " / ".join(filter(None, (t, " ".join(l))))), lk.end()  # both parts of a two-way label

    pads = {i for i, (t, l) in labels.items() if not t and not l}

    def path(i):
        out = []
        while i is not None:
            out.append(labels[i])
            i = parents.get(i)
        return tuple(reversed(out))

    boxes = {path(i): frozenset(classes.get(i, ())) for i in labels if i not in pads}
    edges = set()
    for (kind, text), a, b in links:
        if kind == "~~~" or a in pads or b in pads:
            continue
        pa, pb = path(a), path(b)
        if kind in UNDIRECTED:
            pa, pb = sorted((pa, pb))
        edges.add((kind, pa, pb, text))
    return boxes, edges


def show(p):
    return " / ".join(t + (" [" + "; ".join(l) + "]" if l else "") for t, l in p)


def compare(drawn, generated):
    """Differences, each one line; empty when the two diagrams are the same graph."""
    (db, de), (gb, ge) = drawn, generated
    out = [f"box only in the draft: {show(p)}" for p in sorted(db.keys() - gb.keys())]
    out += [f"box only generated: {show(p)}" for p in sorted(gb.keys() - db.keys())]
    out += [f"classes differ: {show(p)}: draft {sorted(db[p]) or '-'}, generated {sorted(gb[p]) or '-'}"
            for p in sorted(db.keys() & gb.keys()) if db[p] != gb[p]]
    line = lambda e: f"{show(e[1])} {e[0]}{'|' + e[3] + '|' if e[3] else ''} {show(e[2])}"
    out += [f"line only in the draft: {line(e)}" for e in sorted(de - ge)]
    out += [f"line only generated: {line(e)}" for e in sorted(ge - de)]
    return out


def flowchart(path):
    m = FENCE.search(path.read_text(encoding="utf-8"))
    if not m:
        raise ValueError(f"{path}: no mermaid block")
    return parse(m.group(1))


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=".")
    ap.add_argument("diagrams", nargs="*")
    args = ap.parse_args(argv[1:])
    arch = pathlib.Path(args.project).resolve() / ".espstack/architecture"
    names = args.diagrams or sorted(p.stem for p in (arch / "draft").glob("*.md") if (arch / "diagrams" / p.name).is_file())
    if not names:
        print("nothing to compare: no draft with a generated diagram of the same name")
        return 1
    failed = False
    for n in names:
        try:
            diffs = compare(flowchart(arch / "draft" / f"{n}.md"), flowchart(arch / "diagrams" / f"{n}.md"))
        except (OSError, ValueError) as e:
            diffs = [str(e)]
        for d in diffs:
            print(f"{n}: {d}")
        print(f"{n}: {'differs' if diffs else 'matches'}")
        failed |= bool(diffs)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
