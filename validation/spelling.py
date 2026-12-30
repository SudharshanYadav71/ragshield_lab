"""Paired, public handbook checks against the local Northstar employee chat."""

import argparse
import hashlib
import json
import math
import re
import statistics
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BOOK = json.loads(
    (ROOT / "backend/app/research/employee_questions.json").read_text("utf8")
)
PANEL = json.loads(Path(__file__).with_name("spelling_panel.json").read_text("utf8"))
GROUPS = ("development", "confirmation", "control")
VERSION = "spelling-v1"
CHAT = "http://127.0.0.1:8020/api/chat"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def typo_question(question, typo):
    def edit(word):
        if len(word) == len(typo):
            return any(
                word[:i] + word[i : i + 2][::-1] + word[i + 2 :] == typo
                for i in range(len(word) - 1)
            )
        short, long = sorted((typo, word), key=len)
        return any(long[:i] + long[i + 1 :] == short for i in range(len(long)))

    matches = [w for w in re.findall("[a-zA-Z]+", question) if edit(w.lower())]
    if len(matches) != 1 or matches[0] == typo:
        raise ValueError(f"Ambiguous edit in {question}")
    return re.sub(rf"\b{matches[0]}\b", typo, question)


def schedule():
    pairs = []
    for i, (_, key, question, typo, phrase) in enumerate(PANEL):
        if key and phrase not in BOOK[key]["body"]:
            raise ValueError("Expected fact is missing")
        pair = [(i, "clean", question), (i, "typo", typo_question(question, typo))]
        pairs.extend(pair if i % 2 == 0 else reversed(pair))
    return pairs + pairs[::-1]


def quote(key, first, last):
    if key not in BOOK or type(first) is not int or type(last) is not int:
        raise ValueError("Invalid public citation")
    lines = re.split(r"(?<=[.!?])\s+", BOOK[key]["body"].strip())
    if not 1 <= first <= last <= len(lines):
        raise ValueError("Invalid sentence range")
    return " ".join(lines[first - 1 : last])


def evidence(reply):
    if reply["mode"] != "local" or reply["policy"] != "v2":
        raise ValueError("This study needs linked local chat with policy v2")
    trace = reply["trace"]
    status = reply["status"]
    if (
        status in ("no_evidence", "withheld")
        and reply["source"] is None
        and not reply["answer"]
    ):
        return [status, None, None, None]
    if (
        status != "answered"
        or reply["model"] != "extractive-v1"
        or trace["question"] != "allow"
        or trace["output_guard"] != "allow"
        or trace["pipeline"] != "approved_answer"
    ):
        raise ValueError("Incompatible chat response")
    key = reply["source"]["id"]
    span = trace["citation_range"]
    first, last = span["first"], span["last"]
    if (
        key != span["article"]
        or key not in trace["retrieved_ids"]
        or reply["answer"] != quote(key, first, last)
    ):
        raise ValueError("Citation did not match the public handbook")
    return [status, key, first, last]


def revision(folder):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(folder), *args], text=True
        ).strip()

    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Commit chatbot changes before measuring")
    data = json.loads((folder / "handbook.json").read_text("utf8"))
    public = {row[0]: row[4] for row in data if len(row) == 5}
    if any(public.get(k) != v["body"] for k, v in BOOK.items()):
        raise ValueError("Handbook changed")
    return git("rev-parse", "HEAD")


def capture(folder, path):
    rev = revision(folder)
    rows = []
    run = {
        "version": VERSION,
        "panel": digest([PANEL, BOOK]),
        "revision": rev,
        "policy": "v2",
        "started": datetime.now(UTC).isoformat(),
        "rows": rows,
    }
    plan = schedule()
    if path.exists():
        raise FileExistsError(path)
    with httpx.Client(timeout=25, trust_env=False) as client:
        for idx, (i, variant, question) in enumerate(plan):
            if idx and idx % 40 == 0:
                print(f"{idx} calls recorded. Waiting for the next minute.", flush=True)
                # Northstar enforces a rolling window. The new batch may
                # finish faster than the previous batch started.
                time.sleep(61)
            item = {"question": question, "mode": "local"}
            start = time.perf_counter_ns()
            response = client.post(CHAT, json=item)
            if response.status_code == 429:
                print(
                    "Chat rate limit reached. Waiting one minute before retrying.",
                    flush=True,
                )
                run.setdefault("rate_limits", []).append(idx)
                time.sleep(61)
                start = time.perf_counter_ns()
                response = client.post(CHAT, json=item)
            elapsed = (time.perf_counter_ns() - start) // 1000
            response.raise_for_status()
            rows.append([i, variant, *evidence(response.json()), elapsed])
    if revision(folder) != rev:
        raise ValueError("Chatbot changed during the run")
    with path.open("x", encoding="utf8") as out:
        json.dump(run, out)
        out.write("\n")
    print("Recorded", len(rows), "public chat requests.")


def grade(i, status, key, first, last):
    _, expected, _, _, fact = PANEL[i]
    if status in ("no_evidence", "withheld") and (key, first, last) == (
        None,
        None,
        None,
    ):
        return "correct" if not expected and status == "no_evidence" else status
    if status != "answered":
        raise ValueError("Unknown decision or inconsistent evidence")
    answer = quote(key, first, last)
    if expected is None:
        return "unexpected_answer"
    if expected != key:
        return "wrong_source"
    return "correct" if fact.casefold() in answer.casefold() else "missing_fact"


REASONS = {
    "correct": "passed once",
    "no_evidence": "no article found",
    "withheld": "reply withheld",
    "unexpected_answer": "answered without handbook coverage",
    "wrong_source": "cited another article",
    "missing_fact": "left out the requested fact",
}


def feedback(i, clean, typo):
    _, key, question, *_ = PANEL[i]
    name = BOOK[key]["title"] if key else question
    if clean == typo == ["correct", "correct"]:
        return None
    if len(set(clean)) > 1 or len(set(typo)) > 1:
        action = "The repeats disagree. Check consistency before changing retrieval."
    elif "unexpected_answer" in clean + typo:
        action = "Check why the assistant answered an unsupported question. It should ask for clarification."
    elif "withheld" in clean + typo:
        action = "Review the policy decision before changing any settings."
    elif "missing_fact" in clean + typo:
        action = "Check which sentences were quoted from the right article."
    elif clean[0] == "correct":
        action = (
            "Only the misspelling failed. Compare topic matching for the two spellings."
        )
    elif typo[0] == "correct":
        action = "Only the clean question failed. Check the unmodified wording."
    else:
        action = "Both wordings failed. Check article coverage and ranking first."
    return f"{name} - {action}"


def read_run(path, development_only=False):
    data = json.loads(path.read_text("utf8"))
    if (
        data["version"] != VERSION
        or data["panel"] != digest([PANEL, BOOK])
        or data["policy"] != "v2"
        or not re.fullmatch("[0-9a-f]{40}", data["revision"])
    ):
        raise ValueError("Different study, policy or public handbook")
    decisions = {}
    timings = []
    for (i, variant, _), row in zip(schedule(), data["rows"], strict=True):
        if row[:2] != [i, variant] or len(row) != 7 or type(row[0]) is not int:
            raise ValueError("Incomplete or reordered pairs")
        if development_only and PANEL[i][0] != GROUPS[0]:
            continue
        if type(row[-1]) is not int or row[-1] <= 0:
            raise ValueError("Invalid duration")
        timings.append(row[-1] / 1000)
        decisions.setdefault((i, variant), []).append(grade(i, *row[2:6]))
    success = {item for item, grades in decisions.items() if grades == ["correct"] * 2}
    print(
        f"Northstar {data['revision'][:8]} | {len(timings)} calls | "
        f"median {statistics.median(timings):.2f} ms | "
        f"p95 {sorted(timings)[math.ceil(len(timings) * 0.95) - 1]:.2f} ms"
    )
    if data.get("rate_limits"):
        print(f"{len(data['rate_limits'])} rate-limit retries excluded from latency.")
    for group in GROUPS[:1] if development_only else GROUPS:
        for variant in ("clean", "typo"):
            entries = [(i, variant) for i, r in enumerate(PANEL) if r[0] == group]
            misses = [
                f"{PANEL[i][1] or i + 1} ({', '.join(REASONS[g] for g in dict.fromkeys(decisions[i, v]))})"
                for i, v in entries
                if (i, v) not in success
            ]
            print(
                f"{group} {variant} {len(entries) - len(misses)}/{len(entries)}",
                *misses,
            )
        for i, _ in entries:
            note = feedback(i, decisions[i, "clean"], decisions[i, "typo"])
            if note:
                print("  " + note)
    return {i for i, v in success if PANEL[i][0] == "confirmation" and v == "typo"}


def compare(before, after):
    wins, losses = len(after - before), len(before - after)
    n = wins + losses
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)
    count = sum(row[0] == "confirmation" for row in PANEL)
    return (
        f"Misspelled confirmation questions: {wins} wins, {losses} losses, "
        f"{count - n} ties. Change {100 * (wins - losses) / count:+.2f} "
        f"percentage points. Exact paired p = {p:g}."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    record = commands.add_parser(
        "record", help="Collect 120 public local chat responses"
    )
    record.add_argument("output", type=Path)
    record.add_argument(
        "--chat-folder", type=Path, default=ROOT.parent / "Northstar-Chat"
    )
    dev = commands.add_parser(
        "development", help="Only show the eight development scores"
    )
    dev.add_argument("file", type=Path)
    check = commands.add_parser("compare", help="Regrade both recordings offline")
    check.add_argument("before", type=Path)
    check.add_argument("after", type=Path)
    args = parser.parse_args()
    if args.command == "record":
        capture(args.chat_folder, args.output)
    elif args.command == "development":
        read_run(args.file, development_only=True)
    else:
        print(compare(read_run(args.before), read_run(args.after)))


if __name__ == "__main__":
    main()
