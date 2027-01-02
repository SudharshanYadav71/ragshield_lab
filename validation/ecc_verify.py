"""Local ECC verification for RAGShield development and saved Northstar evidence."""

import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "frontend"
REPORT = ROOT / ".local/ecc/verification.md"
TESTS = [
    f"tests/test_{name}.py"
    for name in (
        "automatic_feedback",
        "chat_feedback",
        "public_verification",
        "public_holds",
        "hold_study",
        "intelligence",
        "guarded_delivery",
        "external_evaluations",
        "validation_lab",
        "independent_component",
        "relevance_study",
        "ecc_verify",
    )
]
COMPONENTS = (
    "ChatFeedback",
    "Verification",
    "IndependentResults",
    "DefenceCoverage",
    "ValidationLab",
    "IndependentCompanion",
)


@dataclass
class PairScore:
    total: int
    either: int = 0
    both: int = 0
    joint: int = 0
    missed: int = 0
    extra: int = 0

    @property
    def passed(self):
        return self.total > 0 and self.joint == self.total


def score_pairs(report, panel):
    """Count a topic once. Feedback errors count individual question events."""
    score = PairScore(len(panel))
    for key, (fact, *_) in panel.items():
        gap = fact is None
        wanted = "abstained" if gap else "verified"
        rows = [report[phase][key] for phase in ("first", "second")]
        answers = [row["grade"] == wanted for row in rows]
        errors = sum(row["feedback"] is not gap for row in rows)
        score.either += any(answers)
        score.both += all(answers)
        score.joint += all(answers) and not errors
        if gap:
            score.missed += errors
        else:
            score.extra += errors
    return score


def evidence(northstar, log):
    from validation import relevance_study as study

    folder = ROOT / "docs/evidence-defence"
    book = study.public_book(northstar)
    audit = study.audit_all(folder, book)
    if study.PANEL.keys() & study.CONFIRMATION.keys():
        raise ValueError("Overlapping topics")
    log.extend(
        [
            "## Archived synthetic Northstar results",
            "",
            "The first three rows show earlier builds. Only the last two rows must pass.",
            "The first three scores count topics. Missed and extra reviews count individual questions.",
            "A documented question needs a verified answer without a review. An unsupported question needs an abstention and a review.",
            "",
            "| Panel and build | At least one correct | Both correct | Both correct with expected feedback | Missed reviews | Extra reviews |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    passed = True
    for name, label, panel in (
        ("baseline", "Development, initial", study.PANEL),
        ("repaired", "Development, first repair", study.PANEL),
        ("fresh", "Second panel, first run", study.CONFIRMATION),
        ("recheck", "Second panel, final", study.CONFIRMATION),
        ("final", "Development, final", study.PANEL),
    ):
        if len(panel) != 32 or audit[name]["undocumented"] != 8:
            raise ValueError("Unexpected panel size")
        report = json.loads((folder / f"relevance-{name}.json").read_text("utf8"))
        # Regrade the exact rows scored below against the public source sentences.
        study.summarize(report, book, panel)
        s = score_pairs(report, panel)
        log.append(
            f"| {label} | {s.either}/{s.total} | {s.both}/{s.total} | "
            f"{s.joint}/{s.total} | {s.missed} | {s.extra} |"
        )
        if name in ("final", "recheck") and not s.passed:
            passed = False
    log.append("")
    if not passed:
        raise ValueError("Final answer or feedback regression")
    return "Both final panels met the archived answer and feedback criteria."


def run(*cmd, cwd=ROOT):
    # Child processes use local toolchains, temporary databases and synthetic fixtures.
    keep = {
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "COMSPEC",
        "WINDIR",
        "TEMP",
        "TMP",
        "TMPDIR",
        "USERPROFILE",
        "HOME",
        "APPDATA",
        "LOCALAPPDATA",
        "LANG",
    }
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONUTF8="1", CI="true")
    subprocess.run(cmd, cwd=cwd, env=env, timeout=300, check=True)


def require_all(total, passed):
    if total <= 0 or passed != total:
        raise ValueError("Empty or incomplete suite")
    return f"{passed}/{total} tests passed."


def lint():
    run(
        sys.executable,
        "-m",
        "ruff",
        "check",
        "backend/app/feedback",
        "backend/app/api/validation_lab.py",
        "backend/app/research/case_results.py",
        "independent_evaluation/serve.py",
        "backend/app/research/cohorts.py",
        "backend/app/handbook_guard.py",
        "validation/relevance_study.py",
        "validation/guarded_delivery.py",
        "validation/provider_recovery.py",
        "validation/ecc_verify.py",
        *TESTS,
    )
    return "Ruff checked the selected Python files."


def backend(tmp):
    xml = tmp / "results.xml"
    run(sys.executable, "-m", "pytest", "-q", "--tb=short", *TESTS, f"--junitxml={xml}")
    cases = ET.parse(xml).findall(".//testcase")
    passed = sum(
        not any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))
        for case in cases
    )
    return require_all(len(cases), passed)


def dashboard(tmp):
    run(
        "node",
        "node_modules/vite/bin/vite.js",
        "build",
        "--outDir",
        tmp / "dist",
        cwd=UI,
    )
    if not (tmp / "dist/index.html").is_file():
        raise ValueError("Missing dashboard build")
    output = tmp / "ui.json"
    files = [f"src/{name}.test.jsx" for name in COMPONENTS]
    if not all((UI / path).is_file() for path in files):
        raise FileNotFoundError("Missing dashboard test")
    run(
        "node",
        "node_modules/vitest/vitest.mjs",
        "run",
        "--maxWorkers=2",
        "--reporter=default",
        "--reporter=json",
        f"--outputFile.json={output}",
        *files,
        cwd=UI,
    )
    result = json.loads(output.read_text("utf8"))
    covered = {
        Path(row["name"]).name
        for row in result["testResults"]
        if row["assertionResults"]
    }
    if not all(Path(path).name in covered for path in files):
        raise ValueError("Missing component results")
    return "Build succeeded. " + require_all(
        result["numTotalTests"], result["numPassedTests"]
    )


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--northstar",
        type=Path,
        default=ROOT.parent / "Northstar-Chat",
        help="Companion directory containing handbook.json",
    )
    parser.add_argument(
        "--code-only", action="store_true", help="Omit the companion evidence audit"
    )
    options = parser.parse_args(args)
    log = [
        "# RAGShield verification",
        "",
        datetime.now(UTC).isoformat(timespec="seconds"),
        "",
        "Focused local checks. No live model, employee traffic or deployment was tested.",
        "",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        "\n".join(log + ["**Overall result** INCOMPLETE\n"]), encoding="utf8"
    )
    failed = False

    def stage(title, check, hint):
        nonlocal failed
        print(f"Checking {title}...", flush=True)
        try:
            log.append(f"- PASS **{title}**. {check()}")
        except (
            OSError,
            ImportError,
            ValueError,
            LookupError,
            TypeError,
            AttributeError,
            ArithmeticError,
            ET.ParseError,
            subprocess.SubprocessError,
        ) as exc:
            failed = True
            log.append(f"- FAIL **{title}** ({type(exc).__name__}). {hint}")

    with TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        stage(
            "Python lint",
            lint,
            "Check the Ruff output and installed development tools.",
        )
        stage(
            "Backend and research tests",
            lambda: backend(tmp),
            "Review the pytest failures, missing fixtures or skipped tests.",
        )
        stage(
            "Dashboard",
            lambda: dashboard(tmp),
            "Check Node, installed frontend dependencies and component results.",
        )
    if options.code_only:
        log.append("- NOT RUN **Northstar archive**. Code-only mode was selected.")
    else:
        log.append("")
        stage(
            "Northstar archive",
            lambda: evidence(options.northstar, log),
            "Check the companion handbook, paired evidence and final review counts.",
        )
    log.extend(["", "**Overall result** " + ("FAIL" if failed else "PASS"), ""])
    text = "\n".join(log)
    REPORT.write_text(text, encoding="utf8")
    print(text, REPORT, sep="\n")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
