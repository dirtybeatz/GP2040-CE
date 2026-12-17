#!/usr/bin/env python3
"""
Validator für GP2040-und-Makro-Studio:
Prüft alle Makro-JSON-Dateien (Makros/**/*.json) und
GitHub-Actions-Workflows (.github/workflows/*.yml|*.yaml)
auf Syntax-, Struktur- und Logikfehler.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print(
        "FEHLER: Das Paket 'PyYAML' fehlt. Bitte installieren mit:\n"
        "  pip install pyyaml",
        file=sys.stderr,
    )
    sys.exit(2)


# GP2040-CE Standardgrenzen & Konstanten
MAX_MACRO_INPUTS_DEFAULT = 30
MAX_MACRO_LABEL_LEN = 64
VALID_MACRO_TYPES = {1, 2, 3}  # 1=Press, 2=Hold Repeat, 3=Toggle
FRAME_US = 16666.6667          # 1 Frame bei 60 FPS in Mikrosekunden

DEPRECATED_ACTIONS = {
    "actions/checkout": (1, 2, 3),
    "actions/setup-python": (1, 2, 3, 4),
    "actions/setup-node": (1, 2, 3),
    "actions/upload-artifact": (1, 2, 3),
    "actions/download-artifact": (1, 2, 3),
    "actions/cache": (1, 2, 3),
}


@dataclass
class Issue:
    severity: str  # "ERROR" | "WARN"
    file: str
    message: str


@dataclass
class Report:
    json_checked: int = 0
    yaml_checked: int = 0
    issues: list[Issue] = field(default_factory=list)

    def error(self, path: Path, msg: str) -> None:
        self.issues.append(Issue("ERROR", path.as_posix(), msg))

    def warn(self, path: Path, msg: str) -> None:
        self.issues.append(Issue("WARN", path.as_posix(), msg))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "ERROR"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "WARN"]


class UniqueKeyLoader(yaml.SafeLoader):
    """YAML-Loader, der doppelte Schlüssel auf derselben Ebene meldet."""


def _construct_mapping_unique(
    loader: yaml.SafeLoader, node: yaml.nodes.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            mark = key_node.start_mark
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"Doppelter Schlüssel '{key}' in Zeile {mark.line + 1}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping_unique
)


def is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_step_dict(obj: Any) -> bool:
    return isinstance(obj, dict) and ("buttonMask" in obj or "duration" in obj)


def is_macro_object(obj: Any) -> bool:
    return isinstance(obj, dict) and ("macroInputs" in obj or "inputs" in obj)


def check_frame_alignment(duration_us: int) -> bool:
    """Prüft, ob ein Mikrosekundenwert auf einem 60-FPS-Raster liegt (±500 µs)."""
    if duration_us <= 0 or duration_us < 1000:
        return True
    frames = round(duration_us / FRAME_US)
    expected = frames * FRAME_US
    return abs(duration_us - expected) <= 500


def validate_macro_inputs(
    inputs: Any, path: Path, ctx: str, report: Report
) -> None:
    if not isinstance(inputs, list):
        report.error(path, f"{ctx}: Eingabeliste ist kein Array.")
        return

    if len(inputs) == 0:
        report.warn(path, f"{ctx}: Enthält 0 Eingabeschritte.")
        return

    if len(inputs) > MAX_MACRO_INPUTS_DEFAULT:
        report.warn(
            path,
            f"{ctx}: {len(inputs)} Schritte (GP2040-CE Standardlimit ist {MAX_MACRO_INPUTS_DEFAULT}).",
        )

    non_60fps_steps = 0
    for idx, step in enumerate(inputs):
        step_ctx = f"{ctx} -> Schritt[{idx}]"
        if not isinstance(step, dict):
            report.error(path, f"{step_ctx}: Muss ein JSON-Objekt sein.")
            continue

        if "buttonMask" not in step:
            report.error(path, f"{step_ctx}: Feld 'buttonMask' fehlt.")
        elif not is_strict_int(step["buttonMask"]) or step["buttonMask"] < 0:
            report.error(
                path,
                f"{step_ctx}: 'buttonMask' muss eine Ganzzahl >= 0 sein (ist: {step['buttonMask']!r}).",
            )

        duration = step.get("duration")
        if "duration" not in step:
            report.error(path, f"{step_ctx}: Feld 'duration' fehlt.")
        elif not is_strict_int(duration) or duration < 0:
            report.error(
                path,
                f"{step_ctx}: 'duration' muss eine Ganzzahl >= 0 sein (ist: {duration!r}).",
            )
        else:
            if duration == 0 and step.get("buttonMask", 0) != 0:
                report.warn(
                    path,
                    f"{step_ctx}: 'duration' ist 0 trotz aktivem 'buttonMask' ({step['buttonMask']}).",
                )
            if not check_frame_alignment(duration):
                non_60fps_steps += 1

        wait_duration = step.get("waitDuration", 0)
        if "waitDuration" in step:
            if not is_strict_int(wait_duration) or wait_duration < 0:
                report.error(
                    path,
                    f"{step_ctx}: 'waitDuration' muss eine Ganzzahl >= 0 sein (ist: {wait_duration!r}).",
                )
            elif not check_frame_alignment(wait_duration):
                non_60fps_steps += 1

    if non_60fps_steps > 0:
        report.warn(
            path,
            f"{ctx}: {non_60fps_steps} Timing-Wert(e) liegen außerhalb des 60-FPS-Rasters (16666 µs ± 500 µs).",
        )


def validate_macro_object(
    macro: Any, path: Path, ctx: str, report: Report
) -> None:
    if not isinstance(macro, dict):
        report.error(path, f"{ctx}: Makro-Eintrag muss ein Objekt sein.")
        return

    inputs_key = "macroInputs" if "macroInputs" in macro else "inputs" if "inputs" in macro else None
    if inputs_key is None:
        report.error(path, f"{ctx}: Weder 'macroInputs' noch 'inputs' vorhanden.")
    else:
        # Inaktiver leerer Slot in einem MacroBlock ist zulässig
        inputs = macro[inputs_key]
        if isinstance(inputs, list) and len(inputs) == 0 and macro.get("enabled") in (0, False):
            pass
        else:
            validate_macro_inputs(inputs, path, ctx, report)

    if "macroType" in macro:
        mtype = macro["macroType"]
        if not is_strict_int(mtype) or mtype not in VALID_MACRO_TYPES:
            report.error(
                path,
                f"{ctx}: Ungültiger 'macroType'={mtype!r} (erwartet: 1, 2 oder 3).",
            )

    if "macroLabel" in macro:
        label = macro["macroLabel"]
        if not isinstance(label, str):
            report.error(path, f"{ctx}: 'macroLabel' muss ein String sein.")
        elif len(label) > MAX_MACRO_LABEL_LEN:
            report.warn(
                path,
                f"{ctx}: 'macroLabel' ist {len(label)} Zeichen lang (Limit: {MAX_MACRO_LABEL_LEN}).",
            )

    for flag in ("enabled", "exclusive", "interruptible", "showFrames", "useMacroTriggerButton"):
        if flag in macro:
            val = macro[flag]
            if not (isinstance(val, bool) or (is_strict_int(val) and val in (0, 1))):
                report.warn(
                    path,
                    f"{ctx}: Flag '{flag}' hat ungewöhnlichen Wert {val!r} (erwartet: 0/1 oder true/false).",
                )


def walk_and_validate_macros(
    node: Any, path: Path, ctx: str, report: Report
) -> int:
    """
    Sucht rekursiv nach eingebetteten GP2040-CE-Makrostrukturen
    (z. B. macroAddon.macroList, macro.macroList, slots, banks, etc.)
    und gibt die Anzahl gefundener & geprüfter Makros zurück.
    """
    found = 0

    if is_macro_object(node):
        validate_macro_object(node, path, ctx, report)
        return 1

    if isinstance(node, list):
        if len(node) == 0:
            return 0
        if all(is_step_dict(item) for item in node):
            validate_macro_inputs(node, path, ctx, report)
            return 1
        if any(is_macro_object(item) for item in node):
            for idx, item in enumerate(node):
                validate_macro_object(item, path, f"{ctx}[{idx}]", report)
                found += 1
            return found
        for idx, item in enumerate(node):
            found += walk_and_validate_macros(item, path, f"{ctx}[{idx}]", report)
        return found

    if isinstance(node, dict):
        # Direkte Makro-Listen-Schlüssel bevorzugt prüfen
        for list_key in ("macroList", "macro_list", "macros", "slots"):
            if list_key in node and isinstance(node[list_key], list):
                macro_list = node[list_key]
                sub_ctx = f"{ctx}.{list_key}" if ctx else list_key
                if len(macro_list) == 0:
                    report.warn(path, f"{sub_ctx} ist leer.")
                for idx, entry in enumerate(macro_list):
                    if is_macro_object(entry):
                        validate_macro_object(entry, path, f"{sub_ctx}[{idx}]", report)
                        found += 1
                    elif isinstance(entry, list) and entry and all(is_step_dict(s) for s in entry):
                        validate_macro_inputs(entry, path, f"{sub_ctx}[{idx}]", report)
                        found += 1
                    else:
                        found += walk_and_validate_macros(
                            entry, path, f"{sub_ctx}[{idx}]", report
                        )
                return found

        # Rekursiv in verschachtelte Objekte/Arrays absteigen (z. B. macroAddon, banks, etc.)
        for key, value in node.items():
            if isinstance(value, (dict, list)):
                sub_ctx = f"{ctx}.{key}" if ctx else str(key)
                found += walk_and_validate_macros(value, path, sub_ctx, report)
        return found

    return 0


def check_json_references(
    node: Any, path: Path, repo_root: Path, report: Report
) -> int:
    """Prüft in Index-/Bank-Dateien, ob referenzierte .json-Pfade existieren."""
    refs_checked = 0
    if isinstance(node, dict):
        for val in node.values():
            refs_checked += check_json_references(val, path, repo_root, report)
    elif isinstance(node, list):
        for item in node:
            refs_checked += check_json_references(item, path, repo_root, report)
    elif isinstance(node, str) and node.lower().endswith(".json"):
        refs_checked += 1
        rel_candidate = (repo_root / path.parent / node).resolve()
        root_candidate = (repo_root / node.lstrip("/")).resolve()
        if not rel_candidate.exists() and not root_candidate.exists():
            report.warn(
                path,
                f"Referenzierte JSON-Datei '{node}' wurde im Repository nicht gefunden.",
            )
    return refs_checked


def validate_macro_json_file(path: Path, repo_root: Path, report: Report) -> None:
    report.json_checked += 1
    full_path = repo_root / path
    try:
        raw_bytes = full_path.read_bytes()
    except OSError as exc:
        report.error(path, f"Datei nicht lesbar: {exc}")
        return

    if not raw_bytes.strip():
        report.error(path, "Datei ist leer.")
        return

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        report.warn(path, "Datei enthält ein UTF-8 BOM (kann bei manchen Parsern Probleme machen).")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        report.error(path, f"Ungültige UTF-8-Kodierung: {exc}")
        return

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        report.error(
            path,
            f"JSON-Syntaxfehler in Zeile {exc.lineno}, Spalte {exc.colno}: {exc.msg}",
        )
        return

    if isinstance(data, list) and len(data) == 0:
        report.warn(path, "JSON-Array ist leer.")
        return

    # Bank-/Index-Datei (z. B. Makros/banks.json): benannte Makro-Slots mit eigener "steps"-Form
    if path.name.lower() == "banks.json":
        if not data:
            report.warn(path, "banks.json ist leer.")
        else:
            check_json_references(data, path, repo_root, report)
        return

    found = walk_and_validate_macros(data, path, "", report)
    if found > 0:
        return

    # Fallback: unbekannte Struktur mit konkreten Keys melden
    if isinstance(data, dict):
        keys_preview = list(data.keys())[:10]
        report.error(
            path,
            f"Keine Makro-Struktur erkannt. Top-Level-Keys: {keys_preview}",
        )
    else:
        report.error(
            path,
            f"Unbekannte Makro-JSON-Struktur (Typ: {type(data).__name__}).",
        )


def validate_workflow_file(
    path: Path, repo_root: Path, report: Report, pages_deployers: list[str]
) -> None:
    report.yaml_checked += 1
    full_path = repo_root / path
    try:
        raw_bytes = full_path.read_bytes()
    except OSError as exc:
        report.error(path, f"Datei nicht lesbar: {exc}")
        return

    if not raw_bytes.strip():
        report.error(path, "Workflow-Datei ist leer.")
        return

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        report.error(path, f"Ungültige UTF-8-Kodierung: {exc}")
        return

    for lineno, line in enumerate(text.splitlines(), start=1):
        if re.match(r"^\s*\t", line):
            report.error(
                path,
                f"Zeile {lineno}: Tab-Zeichen zur Einrückung gefunden (YAML erlaubt nur Leerzeichen).",
            )
            break

    try:
        data = yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        loc = f" (Zeile {mark.line + 1}, Spalte {mark.column + 1})" if mark else ""
        report.error(path, f"YAML-Fehler{loc}: {exc}")
        return

    if not isinstance(data, dict):
        report.error(path, "Workflow-Root muss ein YAML-Mapping sein.")
        return

    if "on" not in data and True not in data:
        report.error(path, "Pflichtfeld 'on:' (Trigger) fehlt.")
    else:
        trigger = data.get("on", data.get(True))
        if trigger is None:
            report.error(path, "Trigger 'on:' ist leer.")

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or len(jobs) == 0:
        report.error(path, "Pflichtfeld 'jobs:' fehlt oder enthält keine Jobs.")
        return

    uses_pages_deploy = False

    for job_id, job_cfg in jobs.items():
        if not isinstance(job_cfg, dict):
            report.error(path, f"Job '{job_id}': Muss ein YAML-Objekt sein.")
            continue

        if "uses" in job_cfg:
            uses_target = str(job_cfg["uses"])
            if uses_target.startswith("./"):
                rel_target = uses_target[2:].split("@", 1)[0]
                if not (repo_root / rel_target).exists():
                    report.error(
                        path,
                        f"Job '{job_id}': Lokaler Reusable-Workflow '{uses_target}' existiert nicht.",
                    )
            if "steps" in job_cfg:
                report.error(
                    path,
                    f"Job '{job_id}': Ein Job darf nicht gleichzeitig 'uses:' und 'steps:' enthalten.",
                )
            continue

        if "runs-on" not in job_cfg:
            report.error(path, f"Job '{job_id}': Pflichtfeld 'runs-on:' fehlt.")

        steps = job_cfg.get("steps")
        if not isinstance(steps, list) or len(steps) == 0:
            report.error(path, f"Job '{job_id}': Pflichtfeld 'steps:' fehlt oder ist leer.")
            continue

        for idx, step in enumerate(steps):
            if not isinstance(step, dict):
                report.error(path, f"Job '{job_id}' -> Step[{idx}]: Muss ein Objekt sein.")
                continue
            has_run = "run" in step
            has_uses = "uses" in step
            if not has_run and not has_uses:
                report.error(
                    path,
                    f"Job '{job_id}' -> Step[{idx}]: Weder 'run:' noch 'uses:' definiert.",
                )
            if has_run and has_uses:
                report.error(
                    path,
                    f"Job '{job_id}' -> Step[{idx}]: Darf nicht gleichzeitig 'run:' und 'uses:' enthalten.",
                )
            if has_uses:
                action_ref = str(step["uses"]).strip()
                if "actions/deploy-pages" in action_ref or "peaceiris/actions-gh-pages" in action_ref:
                    uses_pages_deploy = True

                match = re.match(r"^([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)@v(\d+)", action_ref)
                if match:
                    action_name, major = match.group(1), int(match.group(2))
                    if action_name in DEPRECATED_ACTIONS and major in DEPRECATED_ACTIONS[action_name]:
                        report.warn(
                            path,
                            f"Job '{job_id}' -> Step[{idx}]: Veraltete Action '{action_ref}' (Update empfohlen).",
                        )

    if uses_pages_deploy:
        pages_deployers.append(path.as_posix())


def format_markdown_summary(report: Report) -> str:
    lines = [
        "## Repo-Validierung (Makro-JSONs & Workflows)",
        "",
        f"- **Geprüfte Makro-JSONs:** {report.json_checked}",
        f"- **Geprüfte Workflows:** {report.yaml_checked}",
        f"- **Fehler:** {len(report.errors)}",
        f"- **Warnungen:** {len(report.warnings)}",
        "",
    ]

    if report.errors:
        lines.append("### Fehler")
        lines.append("| Datei | Meldung |")
        lines.append("|---|---|")
        for issue in report.errors:
            msg = issue.message.replace("|", "\\|")
            lines.append(f"| `{issue.file}` | {msg} |")
        lines.append("")

    if report.warnings:
        lines.append("### Warnungen")
        lines.append("| Datei | Meldung |")
        lines.append("|---|---|")
        for issue in report.warnings[:100]:
            msg = issue.message.replace("|", "\\|")
            lines.append(f"| `{issue.file}` | {msg} |")
        if len(report.warnings) > 100:
            lines.append(
                f"| ... | *und {len(report.warnings) - 100} weitere Warnungen* |"
            )
        lines.append("")

    if not report.errors and not report.warnings:
        lines.append("Alle geprüften Dateien sind syntaktisch und strukturell sauber.")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prüft Makro-JSONs und GitHub-Actions-Workflows."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Wurzelverzeichnis des Repositories (Standard: aktueller Ordner).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Auch Warnungen als Fehler (Exit-Code 1) werten.",
    )
    parser.add_argument(
        "--summary-file",
        type=Path,
        default=None,
        help="Optionaler Pfad für Markdown-Ausgabe (z. B. $GITHUB_STEP_SUMMARY).",
    )
    args = parser.parse_args()

    repo_root = args.root.resolve()
    report = Report()

    makros_dir = repo_root / "Makros"
    if makros_dir.exists():
        for json_file in sorted(makros_dir.rglob("*.json")):
            validate_macro_json_file(
                json_file.relative_to(repo_root), repo_root, report
            )
    else:
        report.warn(Path("Makros"), "Ordner 'Makros/' wurde nicht gefunden.")

    workflows_dir = repo_root / ".github" / "workflows"
    pages_deployers: list[str] = []
    if workflows_dir.exists():
        workflow_files = sorted(
            list(workflows_dir.glob("*.yml")) + list(workflows_dir.glob("*.yaml"))
        )
        for wf_file in workflow_files:
            validate_workflow_file(
                wf_file.relative_to(repo_root), repo_root, report, pages_deployers
            )
    else:
        report.warn(
            Path(".github/workflows"), "Ordner '.github/workflows/' wurde nicht gefunden."
        )

    if len(pages_deployers) > 1:
        report.warn(
            Path(".github/workflows"),
            f"Mehrere Workflows deployen auf GitHub Pages ({', '.join(pages_deployers)}) – mögliche Überschneidungen prüfen.",
        )

    print(f"Geprüfte Makro-JSONs : {report.json_checked}")
    print(f"Geprüfte Workflows   : {report.yaml_checked}")
    print(f"Fehler               : {len(report.errors)}")
    print(f"Warnungen            : {len(report.warnings)}")
    print("-" * 70)

    for issue in report.issues:
        print(f"[{issue.severity}] {issue.file}: {issue.message}")

    if args.summary_file:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)
        with args.summary_file.open("a", encoding="utf-8") as handle:
            handle.write(format_markdown_summary(report) + "\n")

    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())