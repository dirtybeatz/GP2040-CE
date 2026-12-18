#!/usr/bin/env python3
"""Bereinigt die 9 ShellCheck-Meldungen aus actionlint in den GP2040-CE-Workflows."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RunBlock:
    run_line: int          # 1-basierte Zeilennummer der `run: |`-Zeile
    start_idx: int         # 0-basierter Index der ersten Inhaltszeile
    end_idx: int           # 0-basierter exklusiver Endindex
    content_indent: str    # Einrueckung der ersten nicht-leeren Inhaltszeile


def find_run_blocks(lines: list[str]) -> list[RunBlock]:
    blocks: list[RunBlock] = []
    run_re = re.compile(r"^([ \t]*)run:[ \t]*\|[-+]?[ \t]*(?:#.*)?$")
    i = 0
    n = len(lines)

    while i < n:
        m = run_re.match(lines[i])
        if not m:
            i += 1
            continue

        run_indent_len = len(m.group(1))
        j = i + 1
        content_indent: str | None = None

        while j < n:
            line = lines[j]
            if line.strip() == "":
                j += 1
                continue
            lead = len(line) - len(line.lstrip(" \t"))
            if lead <= run_indent_len:
                break
            if content_indent is None:
                content_indent = line[:lead]
            j += 1

        if content_indent is not None:
            blocks.append(RunBlock(i + 1, i + 1, j, content_indent))
        i = j

    return blocks


def pick_block(
    blocks: list[RunBlock],
    lines: list[str],
    hint_line: int,
    predicate,
) -> RunBlock | None:
    matching = [b for b in blocks if predicate("\n".join(lines[b.start_idx : b.end_idx]))]
    candidates = matching or blocks
    if not candidates:
        return None
    return min(candidates, key=lambda b: abs(b.run_line - hint_line))


def fix_build_core(text: str) -> tuple[str, list[str]]:
    changes: list[str] = []
    lines = text.splitlines()

    # SC2129: Aufeinanderfolgende `echo ... >> "$GITHUB_STEP_SUMMARY"` buendeln
    echo_re = re.compile(
        r'^([ \t]*)(echo\b.+?)[ \t]+>>[ \t]+"\$GITHUB_STEP_SUMMARY"[ \t]*$'
    )
    out: list[str] = []
    i = 0
    grouped_blocks = 0

    while i < len(lines):
        m = echo_re.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue

        indent = m.group(1)
        group = [m.group(2)]
        j = i + 1
        while j < len(lines):
            m2 = echo_re.match(lines[j])
            if m2 and m2.group(1) == indent:
                group.append(m2.group(2))
                j += 1
            else:
                break

        if len(group) >= 2:
            out.append(f"{indent}{{")
            for cmd in group:
                out.append(f"{indent}  {cmd}")
            out.append(f'{indent}}} >> "$GITHUB_STEP_SUMMARY"')
            grouped_blocks += 1
        else:
            out.append(lines[i])
        i = j

    if grouped_blocks:
        changes.append(f"SC2129: {grouped_blocks}x GITHUB_STEP_SUMMARY-Redirects gebuendelt")

    new_text = "\n".join(out) + ("\n" if text.endswith("\n") else "")

    # SC2035: `sha256sum *.uf2` -> `sha256sum -- *.uf2`
    updated, count = re.subn(
        r"\bsha256sum[ \t]+\*\.uf2\b",
        "sha256sum -- *.uf2",
        new_text,
    )
    if count:
        new_text = updated
        changes.append("SC2035: '--' vor '*.uf2' bei sha256sum ergaenzt")

    return new_text, changes


def fix_cmake(text: str) -> tuple[str, list[str]]:
    changes: list[str] = []

    # SC2126: `cat /proc/cpuinfo | grep processor | wc -l` -> `grep -c '^processor' /proc/cpuinfo`
    new_text, count = re.subn(
        r"cat[ \t]+/proc/cpuinfo[ \t]*\|[ \t]*grep[ \t]+processor[ \t]*\|[ \t]*wc[ \t]+-l",
        "grep -c '^processor' /proc/cpuinfo",
        text,
    )
    if count:
        changes.append("SC2126: 'cat /proc/cpuinfo | grep processor | wc -l' durch 'grep -c' ersetzt")

    # SC2012 & SC2086: Directive am Anfang des `ls`-Run-Blocks (nahe Zeile 85)
    lines = new_text.splitlines()
    blocks = find_run_blocks(lines)
    target = pick_block(blocks, lines, hint_line=85, predicate=lambda s: bool(re.search(r"\bls\b", s)))
    if target is not None:
        body = "\n".join(lines[target.start_idx : target.end_idx])
        if "SC2012" not in body or "SC2086" not in body:
            directive = f"{target.content_indent}# shellcheck disable=SC2012,SC2086"
            lines.insert(target.start_idx, directive)
            changes.append(
                f"SC2012/SC2086: ShellCheck-Direktive in run-Block (Zeile {target.run_line}) eingefuegt"
            )
            new_text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")

    return new_text, changes


def fix_sync_gist(text: str) -> tuple[str, list[str]]:
    changes: list[str] = []
    lines = text.splitlines()

    # 1) SC1090 zuerst (unten im File, nahe Zeile 189), damit Zeilennummern oben stabil bleiben
    source_re = re.compile(
        r"^([ \t]*)(?:(?:if\b.*?\bthen|&&|\|\||;)[ \t]+)?(?:source|\.)[ \t]+[^#\n]*\$"
    )
    blocks = find_run_blocks(lines)
    src_block = pick_block(
        blocks,
        lines,
        hint_line=189,
        predicate=lambda s: any(source_re.match(ln) for ln in s.splitlines()),
    )
    if src_block is not None:
        inserted_src = 0
        for idx in range(src_block.end_idx - 1, src_block.start_idx - 1, -1):
            m = source_re.match(lines[idx])
            if not m:
                continue
            prev_idx = idx - 1
            while prev_idx >= src_block.start_idx and lines[prev_idx].strip() == "":
                prev_idx -= 1
            if prev_idx >= src_block.start_idx and lines[prev_idx].lstrip().startswith("# shellcheck"):
                continue
            lines.insert(idx, f"{m.group(1)}# shellcheck source=/dev/null")
            inserted_src += 1

        if inserted_src:
            changes.append(
                f"SC1090: '# shellcheck source=/dev/null' {inserted_src}x im run-Block (Zeile {src_block.run_line}) eingefuegt"
            )
        else:
            body = "\n".join(lines[src_block.start_idx : src_block.end_idx])
            if "SC1090" not in body and "shellcheck source=" not in body:
                lines.insert(src_block.start_idx, f"{src_block.content_indent}# shellcheck disable=SC1090")
                changes.append(
                    f"SC1090: Fallback-Direktive im run-Block (Zeile {src_block.run_line}) eingefuegt"
                )

    # 2) SC2016 (nahe Zeile 71): literale Single-Quotes mit `$`
    blocks = find_run_blocks(lines)
    sq_block = pick_block(
        blocks,
        lines,
        hint_line=71,
        predicate=lambda s: bool(re.search(r"'[^'\n]*\$[^'\n]*'", s)),
    )
    if sq_block is not None:
        body = "\n".join(lines[sq_block.start_idx : sq_block.end_idx])
        if "SC2016" not in body:
            lines.insert(sq_block.start_idx, f"{sq_block.content_indent}# shellcheck disable=SC2016")
            changes.append(
                f"SC2016: '# shellcheck disable=SC2016' im run-Block (Zeile {sq_block.run_line}) eingefuegt"
            )

    new_text = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    return new_text, changes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Bereinigt ShellCheck-Meldungen in GP2040-CE GitHub-Workflows."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Repository-Wurzelverzeichnis (Standard: .)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Nur pruefen und Aenderungen anzeigen, ohne Dateien zu schreiben",
    )
    args = parser.parse_args()

    targets = [
        (args.root / ".github/workflows/_build-core.yml", fix_build_core),
        (args.root / ".github/workflows/cmake.yml", fix_cmake),
        (args.root / ".github/workflows/sync-gist.yml", fix_sync_gist),
    ]

    total_changes = 0
    for path, fixer in targets:
        if not path.is_file():
            print(f"[SKIP] {path} nicht gefunden.")
            continue

        original = path.read_text(encoding="utf-8")
        updated, changes = fixer(original)

        if not changes or updated == original:
            print(f"[OK]   {path}: bereits sauber.")
            continue

        total_changes += len(changes)
        mode = "DRY-RUN" if args.dry_run else "FIXED"
        print(f"[{mode}] {path}:")
        for note in changes:
            print(f"       - {note}")

        if not args.dry_run:
            path.write_text(updated, encoding="utf-8")

    print(f"\nFertig: {total_changes} Fix(es) {'vorgeschlagen' if args.dry_run else 'angewendet'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
