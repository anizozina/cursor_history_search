"""CLI entry point: argument parsing, search orchestration, interactive selection."""

from __future__ import annotations

import argparse
import re
import sys
import textwrap
from datetime import datetime

from cursor_history_search import config
from cursor_history_search.formatting import format_group, group_hits
from cursor_history_search.models import ConversationGroup, SearchHit
from cursor_history_search.restore import restore_conversation
from cursor_history_search.sources import bubble, checkpoint, transcript, workspace


def interactive_select(groups: list[ConversationGroup], pattern: re.Pattern) -> None:
    restorable_indices = [i for i, g in enumerate(groups, 1) if g.restorable]
    if not restorable_indices:
        print(f"\n{config.DIM}No restorable conversations in results.{config.RESET}")
        return

    while True:
        tag_list = ", ".join(f"#{i}" for i in restorable_indices[:20])
        suffix = "..." if len(restorable_indices) > 20 else ""
        print(
            f"\n{config.BOLD}Enter # to restore a conversation{config.RESET} "
            f"{config.DIM}(restorable: {tag_list}{suffix}){config.RESET}"
        )
        print(f"{config.DIM}Press Enter or q to quit{config.RESET}")

        try:
            choice = input(f"{config.CYAN}> {config.RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if not choice or choice.lower() == "q":
            return

        choice = choice.lstrip("#")
        try:
            idx = int(choice)
        except ValueError:
            print(f"{config.RED}Invalid input. Enter a number like 1, 2, 3...{config.RESET}")
            continue

        if idx < 1 or idx > len(groups):
            print(f"{config.RED}#{idx} is out of range (1-{len(groups)}){config.RESET}")
            continue

        group = groups[idx - 1]
        if not group.restorable:
            print(f"{config.RED}#{idx} is metadata only and cannot be restored.{config.RESET}")
            print(f"{config.DIM}Restorable results: {tag_list}{suffix}{config.RESET}")
            continue

        restore_conversation(
            group.file_path,
            group.restore_composer_id,
            search_pattern=pattern,
            source=group.restore_source,
        )
        return


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Search Cursor chat history across all workspaces and projects",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Data sources:
              transcripts  Agent transcript files (.txt, .jsonl)
              workspace    Workspace state.vscdb (prompts, metadata)
              bubble       Global storage bubble data (Cursor UI's primary storage)
              checkpoint   Global storage checkpoint blobs (legacy format)

            Examples:
              %(prog)s "Operation Event"
              %(prog)s "authentication" --context 3
              %(prog)s "prisma" --project dresscode-backend
              %(prog)s "リファクタ" --max-results 20
              %(prog)s "keyword" --select 2
              %(prog)s --restore path/to/file.jsonl
        """),
    )
    parser.add_argument("search_term", nargs="?", help="Text or regex pattern to search for")
    parser.add_argument("-c", "--context", type=int, default=2,
                        help="Number of surrounding messages to show (default: 2)")
    parser.add_argument("-p", "--project", type=str, default=None,
                        help="Filter by project name (substring match)")
    parser.add_argument("-m", "--max-results", type=int, default=50,
                        help="Maximum number of results (default: 50)")
    parser.add_argument("-i", "--ignore-case", action="store_true", default=True,
                        help="Case-insensitive search (default: true)")
    parser.add_argument("-I", "--case-sensitive", action="store_true",
                        help="Case-sensitive search")
    parser.add_argument("-s", "--select", type=int, default=None,
                        help="Directly restore the Nth result without prompting")
    parser.add_argument("--no-interactive", action="store_true",
                        help="Disable interactive selection prompt after search")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")
    parser.add_argument("--source",
                        choices=["all", "transcripts", "workspace", "checkpoint", "bubble"],
                        default="all", help="Search source (default: all)")
    parser.add_argument("--restore", type=str, metavar="FILE",
                        help="Restore a conversation from a transcript file directly")
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if args.no_color:
        config.disable_colors()

    if args.restore:
        from pathlib import Path
        p = Path(args.restore)
        restore_conversation(args.restore, p.stem)
        return

    if not args.search_term:
        parser.print_help()
        sys.exit(1)

    flags = 0 if args.case_sensitive else re.IGNORECASE
    try:
        pattern = re.compile(args.search_term, flags)
    except re.error as e:
        pattern = re.compile(re.escape(args.search_term), flags)
        print(f"{config.DIM}(treated as literal string due to regex error: {e}){config.RESET}",
              file=sys.stderr)

    print(f"{config.BOLD}Searching for: {config.RESET}{args.search_term}")
    if args.project:
        print(f"{config.BOLD}Project filter: {config.RESET}{args.project}")
    print(f"{config.DIM}Scanning...{config.RESET}\n")

    all_hits: list[SearchHit] = []

    if args.source in ("all", "workspace"):
        all_hits.extend(workspace.search(pattern, args.context, args.project))
    if args.source in ("all", "transcripts"):
        all_hits.extend(transcript.search(pattern, args.context, args.project))
    if args.source in ("all", "bubble"):
        all_hits.extend(bubble.search(pattern, args.context, args.project))
    if args.source in ("all", "checkpoint"):
        all_hits.extend(checkpoint.search(pattern, args.context, args.project))

    all_hits.sort(key=lambda h: (h.timestamp or datetime.min), reverse=True)
    groups = group_hits(all_hits)
    displayed_groups = groups[: args.max_results]

    total_matches = sum(g.hit_count for g in groups)
    total_convs = len(groups)
    displayed_convs = len(displayed_groups)

    print(f"{config.BOLD}Found {total_matches} matches in {total_convs} conversations{config.RESET}", end="")
    if total_convs > displayed_convs:
        print(f" (showing first {displayed_convs} conversations)")
    else:
        print()

    if total_convs == 0:
        print(f"\n{config.DIM}No matches found. Try different search terms or remove the project filter.{config.RESET}")
        return

    for i, group in enumerate(displayed_groups, 1):
        print(format_group(group, pattern, i))

    print(f"\n{config.BOLD}{'─' * 80}{config.RESET}")

    if args.select is not None:
        idx = args.select
        if idx < 1 or idx > len(displayed_groups):
            print(f"{config.RED}--select {idx} is out of range (1-{len(displayed_groups)}){config.RESET}")
            sys.exit(1)
        group = displayed_groups[idx - 1]
        if not group.restorable:
            print(f"{config.RED}#{idx} is metadata only and cannot be restored.{config.RESET}")
            sys.exit(1)
        restore_conversation(
            group.file_path,
            group.restore_composer_id,
            search_pattern=pattern,
            source=group.restore_source,
        )
    elif not args.no_interactive and sys.stdin.isatty():
        interactive_select(displayed_groups, pattern)
