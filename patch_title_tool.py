
#!/usr/bin/env python3
"""
patch_title_tool.py

Lint, suggest, and generate kernel patch titles in the canonical
    [PATCH ...] subsystem: summary
format.

Usage examples:
    python3 patch_title_tool.py lint "net: fix skb leak in foo"
    python3 patch_title_tool.py suggest --files drivers/net/ethernet/intel/e1000/e1000_main.c
    python3 patch_title_tool.py generate --files drivers/net/... --summary "fix skb leak in foo"
"""

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# ---------------------------------------------------------------------------
# Canonical title grammar
#   [PATCH [vN] [n/m]] subsystem: summary
# ---------------------------------------------------------------------------

TITLE_RE = re.compile(
    r"""
    ^
    (?:\[PATCH(?:\s+v\d+)?(?:\s+\d+/\d+)?\]\s+)?
    (?P<subsystem>[^:\n]+?)
    :\s+
    (?P<summary>.+)$
    """,
    re.VERBOSE,
)

MAX_SUMMARY_LEN = 75

# ---------------------------------------------------------------------------
# Linting
# ---------------------------------------------------------------------------

def lint_title(title: str) -> list[str]:
    """Return a list of human-readable lint warnings/errors."""
    problems = []
    title = title.strip()

    m = TITLE_RE.match(title)
    if not m:
        problems.append(
            "Title does not match the canonical format 'subsystem: summary'."
        )
        return problems

    subsystem = m.group("subsystem").strip()
    summary = m.group("summary").strip()

    if not subsystem:
        problems.append("Subsystem part is empty.")
    if not summary:
        problems.append("Summary part is empty.")

    if re.fullmatch(
        r"[\w./\-]+\.(c|h|S|rst|txt|yaml|dts|dtsi)",
        summary,
        re.IGNORECASE,
    ):
        problems.append(
            "Summary looks like a bare filename. The summary should describe the change, not the file."
        )

    if len(summary) > MAX_SUMMARY_LEN:
        problems.append(
            f"Summary is {len(summary)} characters; canonical guidance limits it to "
            f"{MAX_SUMMARY_LEN} (ideally 70–75)."
        )

    if subsystem.endswith(":"):
        problems.append(
            "Subsystem part ends with a colon; remove the stray colon."
        )

    low_quality = {"fix", "update", "changes", "cleanup", "improve", "bugfix"}

    if summary.lower() in low_quality:
        problems.append(
            f"Summary '{summary}' is too generic; describe what is actually changed."
        )

    return problems

# ---------------------------------------------------------------------------
# Subsystem suggestion
# ---------------------------------------------------------------------------

def _find_get_maintainer(start: Path | None = None) -> Path | None:
    """Try to locate scripts/get_maintainer.pl upwards from start."""
    here = start or Path.cwd()

    for parent in [here, *here.parents]:
        candidate = parent / "scripts" / "get_maintainer.pl"

        if candidate.is_file():
            return candidate

    return None


def suggest_subsystem(
    files: list[str],
    get_maintainer: Path | None = None
) -> tuple[str | None, list[str]]:
    """
    Return (best_subsystem, all_subsystems).

    Uses get_maintainer.pl --subsystem -f <file> when available.
    Falls back to the first path component as a crude heuristic.
    """
    gm = get_maintainer or _find_get_maintainer()

    if gm is None:
        parts = []

        for f in files:
            p = Path(f)

            if p.parts:
                parts.append(p.parts[0])

        if not parts:
            return None, []

        common, _ = Counter(parts).most_common(1)[0]
        return common, [common]

    found: list[str] = []

    for f in files:
        try:
            out = subprocess.check_output(
                [sys.executable, str(gm), "--subsystem", "-f", f],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=30,
            ).strip()

        except (
            subprocess.CalledProcessError,
            FileNotFoundError,
            subprocess.TimeoutExpired,
        ):
            continue

        if out:
            for line in out.splitlines():
                line = line.strip()

                if line and not line.startswith("#"):
                    found.append(line)
                    break

    if not found:
        return None, []

    counter = Counter(found)
    best, _ = counter.most_common(1)[0]

    return best, list(counter.keys())

# ---------------------------------------------------------------------------
# Title generation
# ---------------------------------------------------------------------------

def generate_title(
    subsystem: str,
    summary: str,
    include_patch_prefix: bool = False
) -> str:
    """Build a well-formed title."""
    subsystem = subsystem.strip().rstrip(":")
    summary = summary.strip()

    title = f"{subsystem}: {summary}"

    if include_patch_prefix:
        title = f"[PATCH] {title}"

    return title

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Kernel patch title helper"
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    # lint
    p_lint = sub.add_parser(
        "lint",
        help="Lint a single title"
    )

    p_lint.add_argument(
        "title",
        help="Title string, e.g. 'net: fix foo'"
    )

    # suggest
    p_sug = sub.add_parser(
        "suggest",
        help="Suggest subsystem from changed files"
    )

    p_sug.add_argument(
        "--files",
        nargs="+",
        required=True,
        help="Changed file paths"
    )

    p_sug.add_argument(
        "--get-maintainer",
        type=Path,
        help="Path to get_maintainer.pl"
    )

    # generate
    p_gen = sub.add_parser(
        "generate",
        help="Generate a title"
    )

    p_gen.add_argument(
        "--files",
        nargs="+",
        help="Changed files (to auto-suggest subsystem)"
    )

    p_gen.add_argument(
        "--subsystem",
        help="Explicit subsystem (overrides --files)"
    )

    p_gen.add_argument(
        "--summary",
        required=True,
        help="One-line summary"
    )

    p_gen.add_argument(
        "--patch-prefix",
        action="store_true",
        help="Prepend [PATCH]"
    )

    p_gen.add_argument(
        "--get-maintainer",
        type=Path,
        help="Path to get_maintainer.pl"
    )

    args = parser.parse_args()

    if args.cmd == "lint":
        issues = lint_title(args.title)

        if not issues:
            print("✅ No issues found.")

        else:
            print("⚠️  Issues found:")

            for i in issues:
                print(f"  • {i}")

    elif args.cmd == "suggest":
        best, all_s = suggest_subsystem(
            args.files,
            args.get_maintainer
        )

        if best:
            print(f"Suggested subsystem: {best}")

            if len(all_s) > 1:
                print(f"  (also seen: {', '.join(all_s)})")

        else:
            print(
                "No subsystem suggestion available "
                "(missing get_maintainer.pl or MAINTAINERS)."
            )

    elif args.cmd == "generate":
        subsystem = args.subsystem

        if not subsystem:
            if not args.files:
                print(
                    "Error: supply --subsystem or --files for auto-suggestion.",
                    file=sys.stderr
                )
                sys.exit(1)

            best, _ = suggest_subsystem(
                args.files,
                args.get_maintainer
            )

            if not best:
                print(
                    "Could not determine subsystem; please pass "
                    "--subsystem explicitly.",
                    file=sys.stderr
                )
                sys.exit(1)

            subsystem = best

            print(
                f"ℹ️  Using suggested subsystem: {subsystem}"
            )

        title = generate_title(
            subsystem,
            args.summary,
            args.patch_prefix
        )

        print(title)

        issues = lint_title(title)

        if issues:
            print("\n⚠️  Generated title has issues:")

            for i in issues:
                print(f"  • {i}")


if __name__ == "__main__":
    main()
