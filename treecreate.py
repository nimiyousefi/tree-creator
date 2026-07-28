#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
treecreate
==========

Turn ASCII/Unicode tree diagrams into real folders and files on disk,
and do the reverse: turn an existing folder into a tree diagram.

Quick start:
    treecreate                          # reads a tree straight from the clipboard
    treecreate create structure.txt     # reads a tree from a file
    treecreate create structure.txt -o ./my_project
    treecreate export ./my_project      # prints the tree of a folder (and copies it)
    treecreate export ./my_project -o structure.txt

See README.md for full documentation.
"""

import os
import re
import sys
import argparse
from pathlib import Path

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# clipboard helpers (soft dependency: everything still works without pyperclip,
# it just falls back to manual paste / stdin)
# ---------------------------------------------------------------------------


def _clipboard_paste():
    try:
        import pyperclip
        return pyperclip.paste()
    except Exception:
        return None


def _clipboard_copy(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# create mode: tree text -> real files/folders
# ---------------------------------------------------------------------------

# Matches connectors like "├── ", "└───" (Windows tree), or "|--" / "`--" (ASCII)
CONNECTOR_RE = re.compile(r'(?:[├└][─\-]+|[|`+][-]{2,})\s*')

# A line made up of only whitespace / vertical bars is pure decoration
SPACER_LINE_RE = re.compile(r'^[\s│|]*$')

INDENT_WIDTH = 4  # width of one nesting level in standard tree output


def parse_tree(text: str):
    """Parse tree-diagram text into a list of (depth, name, is_dir) tuples."""
    entries = []

    for raw_line in text.splitlines():
        line = raw_line.expandtabs(INDENT_WIDTH).rstrip()

        if not line.strip() or SPACER_LINE_RE.match(line):
            continue

        match = CONNECTOR_RE.search(line)
        if match:
            name = line[match.end():].strip()
            depth = (match.start() // INDENT_WIDTH) + 1
        else:
            # A line with no connector is the root of the tree (usually the first line)
            name = line.strip()
            depth = 0

        # Strip an optional trailing comment, e.g. "app/   # main app code"
        name = re.split(r'\s+#', name, maxsplit=1)[0].strip()
        if not name:
            continue

        is_dir = name.endswith('/') or name.endswith('\\') or depth == 0
        name = name.rstrip('/\\')
        if not name:
            continue

        entries.append((depth, name, is_dir))

    return _fix_dirs_with_children(entries)


def _fix_dirs_with_children(entries):
    """An entry that has children in the tree must be a directory,
    even if it has no trailing slash (e.g. Windows-style tree output)."""
    fixed = list(entries)
    for i in range(len(fixed) - 1):
        depth, name, is_dir = fixed[i]
        if fixed[i + 1][0] > depth:
            fixed[i] = (depth, name, True)
    return fixed


def get_parent_path(stack: dict, depth: int, base_path: str) -> str:
    """Find the nearest known ancestor path for a given depth."""
    d = depth - 1
    while d >= -1:
        if d in stack:
            return stack[d]
        d -= 1
    return base_path


def build_structure(entries, base_path: str, force: bool = False):
    stack = {-1: base_path}
    stats = {"dirs": 0, "files": 0, "skipped": 0}

    for depth, name, is_dir in entries:
        parent_path = get_parent_path(stack, depth, base_path)
        full_path = os.path.join(parent_path, name)

        if is_dir:
            os.makedirs(full_path, exist_ok=True)
            stack[depth] = full_path
            stats["dirs"] += 1
            print(f"📁  {full_path}")
        else:
            os.makedirs(parent_path, exist_ok=True)
            if os.path.exists(full_path) and not force:
                print(f"⏭️   already exists, skipped: {full_path}")
                stats["skipped"] += 1
                continue
            # Created as an empty file, whatever its extension is:
            # .py, .json, .yaml, .gitignore, no extension at all, etc.
            open(full_path, "w", encoding="utf-8").close()
            stats["files"] += 1
            print(f"📄  {full_path}")

    return stats


def _resolve_create_input(args):
    """Decide where the tree text comes from: file > piped stdin > clipboard > manual paste."""
    if args.input_file:
        try:
            with open(args.input_file, "r", encoding="utf-8-sig") as f:
                return f.read(), "file"
        except FileNotFoundError:
            print(f"❌ File not found: {args.input_file}")
            sys.exit(1)

    if not sys.stdin.isatty():
        return sys.stdin.read(), "stdin"

    if not args.no_clipboard:
        clip = _clipboard_paste()
        if clip and clip.strip():
            return clip, "clipboard"

    print("Paste the tree structure below, then press Ctrl+D (Windows: Ctrl+Z, Enter):\n")
    return sys.stdin.read(), "manual"


def cmd_create(args):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    text, source = _resolve_create_input(args)

    entries = parse_tree(text)
    if not entries:
        print("No structure was found in the input. Check the format and try again.")
        sys.exit(1)

    if source == "clipboard":
        print(f"📋 Read from clipboard ({len(entries)} items)\n")

    os.makedirs(args.output, exist_ok=True)
    stats = build_structure(entries, args.output, force=args.force)

    print("\n" + "-" * 40)
    msg = f"Done ✅  {stats['dirs']} folders and {stats['files']} files created"
    if stats["skipped"]:
        msg += f" ({stats['skipped']} files already existed and were skipped)"
    print(msg)


# ---------------------------------------------------------------------------
# export mode: real files/folders -> tree text
# ---------------------------------------------------------------------------


def generate_tree_text(root: Path, show_hidden: bool = False) -> str:
    root = root.resolve()
    lines = [root.name + "/"]
    _walk_for_export(root, "", lines, show_hidden)
    return "\n".join(lines)


def _walk_for_export(directory: Path, prefix: str, lines: list, show_hidden: bool):
    try:
        entries = list(directory.iterdir())
    except PermissionError:
        return

    if not show_hidden:
        entries = [e for e in entries if not e.name.startswith(".")]

    # Folders first, then files, alphabetically within each group
    entries.sort(key=lambda e: (e.is_file(), e.name.lower()))

    for i, entry in enumerate(entries):
        is_last = (i == len(entries) - 1)
        connector = "└── " if is_last else "├── "
        name = entry.name + "/" if entry.is_dir() else entry.name
        lines.append(prefix + connector + name)
        if entry.is_dir():
            extension = "    " if is_last else "│   "
            _walk_for_export(entry, prefix + extension, lines, show_hidden)


def cmd_export(args):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    path = Path(args.path)
    if not path.exists():
        print(f"❌ Path not found: {args.path}")
        sys.exit(1)
    if not path.is_dir():
        print(f"❌ Not a folder: {args.path}")
        sys.exit(1)

    tree_text = generate_tree_text(path, show_hidden=args.all)

    print(tree_text)
    print()

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(tree_text + "\n")
        print(f"💾 Saved to: {args.output}")

    if not args.no_clipboard and _clipboard_copy(tree_text):
        print("📋 Copied to clipboard")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser():
    parser = argparse.ArgumentParser(
        prog="treecreate",
        description="Turn tree-diagram text into real folders/files, or export a folder back into tree text.",
    )
    parser.add_argument("--version", action="version", version=f"treecreate {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    p_create = subparsers.add_parser("create", help="Build folders/files from a tree diagram")
    p_create.add_argument(
        "input_file", nargs="?",
        help="Text file with the tree diagram (default: clipboard, then manual paste)",
    )
    p_create.add_argument("-o", "--output", default=".", help="Destination folder (default: current folder)")
    p_create.add_argument("-f", "--force", action="store_true", help="Overwrite files that already exist")
    p_create.add_argument("--no-clipboard", action="store_true", help="Don't read from the clipboard automatically")
    p_create.set_defaults(func=cmd_create)

    p_export = subparsers.add_parser("export", help="Turn an existing folder into tree-diagram text")
    p_export.add_argument("path", nargs="?", default=".", help="Folder to scan (default: current folder)")
    p_export.add_argument("-o", "--output", help="Also save the result to a text file")
    p_export.add_argument("-a", "--all", action="store_true", help="Include hidden files/folders (dotfiles)")
    p_export.add_argument("--no-clipboard", action="store_true", help="Don't copy the result to the clipboard")
    p_export.set_defaults(func=cmd_export)

    return parser


def main():
    argv = sys.argv[1:]
    known_first_tokens = {"create", "export", "-h", "--help", "--version"}
    if not argv or argv[0] not in known_first_tokens:
        argv = ["create"] + argv

    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        # Happens if stdout is piped into something like `head` that closes
        # the pipe early. Exit quietly instead of printing a traceback.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
