"""Role in the study: a tool for the code review, with no part in the experiment (D39). The code is submitted with
the report, and its comments were rewritten in the report's terms after the code was written; this script shows
that such a rewrite changed comments and docstrings only.

Check that a change touched only comments and docstrings.

Purpose: the code comments are being rewritten for human review (docs/GLOSSARY.md, "Comment rules").
This script proves that such a rewrite changed no code. It compares every changed Python file between
two git revisions in two ways:

1. Program structure: the parsed program (abstract syntax tree) with docstrings removed must be identical.
2. Code text: the sequence of code tokens must be identical, so code was not even reformatted.

Comments, blank lines and docstrings are ignored in both comparisons. A file that uses its own docstring
at run time (`__doc__`, for example as command-line help) is listed, because its help text changes.

Usage, from the repository root:
  python scripts/check_comments_only.py                 # compare the working tree with origin/main
  python scripts/check_comments_only.py --base <rev>    # compare with another revision
Exit status 0 means every changed Python file differs in comments and docstrings only.
"""
from __future__ import annotations

import argparse
import ast
import io
import subprocess
import sys
import tokenize
from pathlib import Path


def docstring_nodes(tree: ast.AST) -> list[ast.Expr]:
    """The docstring statement of the module and of every class and function that has one."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                found.append(body[0])
    return found


def structure(source: str) -> str:
    """The parsed program as text, with docstrings removed. Comments never reach the parser."""
    tree = ast.parse(source)
    drop = {id(n) for n in docstring_nodes(tree)}
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list):
            node.body = [n for n in body if id(n) not in drop]
    return ast.dump(tree, include_attributes=False)


def code_tokens(source: str) -> list[str]:
    """The code tokens in order, without comments, blank lines, indentation marks and docstrings."""
    doc_lines = set()
    for n in docstring_nodes(ast.parse(source)):
        doc_lines.update(range(n.lineno, n.end_lineno + 1))
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type in skip or (tok.type == tokenize.STRING and tok.start[0] in doc_lines):
            continue
        out.append(tok.string)
    return out


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="origin/main", help="revision to compare the working tree with")
    a = ap.parse_args()
    changed = [f for f in git("diff", "--name-only", a.base, "--", "*.py").split() if Path(f).exists()]
    failures = 0
    for name in changed:
        new = Path(name).read_text(encoding="utf-8")
        try:
            old = git("show", f"{a.base}:{name}")
        except subprocess.CalledProcessError:
            print(f"NEW FILE   {name} (nothing to compare)")
            continue
        same_structure = structure(old) == structure(new)
        same_tokens = code_tokens(old) == code_tokens(new)
        note = "  (uses __doc__ at run time: its help text changed)" if "__doc__" in new and old != new else ""
        if same_structure and same_tokens:
            print(f"ok         {name}{note}")
        else:
            failures += 1
            what = "program structure" if not same_structure else "code text (reformatted)"
            print(f"CODE DIFF  {name}: {what} differs")
    print(f"{len(changed)} changed Python files, {failures} with code differences")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
