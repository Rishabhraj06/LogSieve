"""Command-line interface for LogSieve."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from logsieve import __version__
from logsieve.html_report import render_html_report
from logsieve.sieve import LogSieveAnalyzer, SieveReport

CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
GREEN = "\033[92m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _format_markdown(report: SieveReport) -> str:
    lines = [
        f"## LogSieve Root-Cause Summary (`{report.unique_clusters}` unique clusters from `{report.total_lines}` lines)",
        f"- **Noise Reduced:** `{report.noise_reduction_pct}%`",
        "",
    ]
    if report.earliest_root_cause:
        er = report.earliest_root_cause
        lines.extend([
            "### Earliest Causal Failure",
            f"- **Line {er.first_seen_line}** (`{er.language}`, occurred `{er.count}x`): `{er.root_exception}`",
        ])
        if er.hint:
            lines.append(f"- **Hint:** {er.hint}")
        lines.append("")

    if report.clusters:
        lines.append("### Deduplicated Clusters")
        for cl in report.clusters:
            lines.append(f"- **`{cl.count}x` [{cl.language}]** (line {cl.first_seen_line}): `{cl.root_exception}`")
    else:
        lines.append("No stack traces or error blocks detected.")
    return "\n".join(lines)


def _print_terminal(report: SieveReport) -> None:
    print(f"{BOLD}LogSieve v{__version__}{RESET} — {report.source}")
    print(
        f"Lines: {report.total_lines} | Unique Error Clusters: {(RED if report.clusters else GREEN)}{BOLD}{report.unique_clusters}{RESET} "
        f"| Noise Reduced: {CYAN}{report.noise_reduction_pct}%{RESET}\n"
    )
    if report.earliest_root_cause:
        er = report.earliest_root_cause
        print(f"{RED}{BOLD}Earliest Causal Failure (line {er.first_seen_line}, {er.count}x):{RESET} {er.root_exception}")
        if er.hint:
            print(f"  {GREEN}Hint:{RESET} {er.hint}")
        print()
    if report.clusters:
        print(f"{BOLD}Deduplicated Clusters ({len(report.clusters)}):{RESET}")
        for idx, cl in enumerate(report.clusters, start=1):
            print(f"{idx}. {YELLOW}[{cl.count}x | {cl.language}]{RESET} line {cl.first_seen_line} — {cl.root_exception}")
            if cl.hint:
                print(f"   Hint: {cl.hint}")
    else:
        print(f"{GREEN}No errors or tracebacks detected.{RESET}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="logsieve",
        description="Zero-LLM CI & crash-log stack-frame deduplicator and root-cause clusterer",
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_sieve = sub.add_parser("analyze", help="Deduplicate stack traces and isolate earliest root cause")
    p_sieve.add_argument("log_file", nargs="?", default="-", help="Path to log file or '-' for stdin")
    p_sieve.add_argument("--format", choices=("text", "json", "md"), default="text", help="Output format")
    p_sieve.add_argument("--html", metavar="FILE", help="Write interactive HTML cluster report")
    p_sieve.add_argument("--fail-on-error", action="store_true", help="Exit 1 if any error cluster found")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return 0

    if args.log_file == "-":
        text = sys.stdin.read()
        source = "<stdin>"
    else:
        fpath = Path(args.log_file)
        if not fpath.exists():
            print(f"[Error] Log file not found: {fpath}", file=sys.stderr)
            return 1
        text = fpath.read_text(encoding="utf-8", errors="replace")
        source = fpath.as_posix()

    report = LogSieveAnalyzer().analyze(text, source=source)

    if args.html:
        Path(args.html).write_text(render_html_report(report), encoding="utf-8")

    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif args.format == "md":
        print(_format_markdown(report))
    else:
        _print_terminal(report)

    if args.fail_on_error and report.clusters:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
