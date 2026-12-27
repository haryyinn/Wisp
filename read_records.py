"""For whoever runs the test, not for testers. Opens the locked files that testers send and turns them into tables.

    uv run python read_records.py setup     once, before Wisp goes to testers: makes the key and asks who you are
    uv run python read_records.py           reads every .wisp file in the folder "records" and writes the results next to them

The results are made anew each time. So when a tester wants their data gone, delete their files and run this again.
A file can come from anyone, so everything in it is treated as plain text: nothing in it is ever run."""

import csv
import json
import os
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE / "data" / "unlock.pem"  # opens the files. Never give it to anyone, and keep a copy somewhere safe
TESTING = HERE / "testing"  # goes to testers, with the lock but not the key
RECORDS = HERE / "records"
MOST = 50_000_000  # bytes in one file
WORKED = ("done", "answered")


def setup():
    for folder in (KEY.parent, TESTING, RECORDS):
        folder.mkdir(mode=0o700, exist_ok=True)
    lock = TESTING / "lock.pem"
    if KEY.exists() != lock.exists():
        raise SystemExit(f"Only one of {KEY} and {lock} is there, and they belong together. Bring the other one back from your copy first.")
    if not KEY.exists():
        subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:3072", "-nodes", "-sha256", "-days", "3650", "-subj", "/CN=Wisp test records", "-keyout", KEY, "-out", lock], check=True, capture_output=True, umask=0o077)
        print(f"Made the key. Keep a copy of {KEY} somewhere safe: without it, nobody can open what testers send.")
    if sys.stdin.isatty():
        maker = input("Your name, as testers will see it: ").strip()
        contact = input("How testers can reach you, such as an e-mail address: ").strip()
        (TESTING / "maker.json").write_text(json.dumps({"maker": maker, "contact": contact}, ensure_ascii=False, indent=2) + "\n")
    if not (TESTING / "google.json").exists():
        print("Google sign-in is not set up yet, so testers would type their address and nobody checks it. README.md says how to set it up.")


def main():
    testers = read(sorted(RECORDS.glob("*.wisp")))
    if not testers:
        raise SystemExit(f"There is nothing to read yet. Put the .wisp files that testers send in {RECORDS}.")
    results = RECORDS / "results"
    results.mkdir(exist_ok=True)
    rows = [row for tester in testers for row in tasks(tester)]
    faults = problems(testers, rows)
    _table(results / "tasks.csv", rows)
    _table(results / "problems.csv", faults)
    training = [each for tester in testers if tester["about"].get("agreed", {}).get("training", "no") != "no" for each in lessons(tester)]
    (results / "training.jsonl").write_text("".join(json.dumps(each, ensure_ascii=False) + "\n" for each in training))
    text = summary(testers, rows, faults, len(training))
    (results / "summary.md").write_text(text)
    print(f"{text}\nThe tables are in {results}")


# ---------- Reading ----------


def read(files):
    """One entry for each tester, with everything from all their files. Each file holds all they did so far, so most of it comes twice."""
    testers = {}
    for file in files:
        lines = unlock(file)
        if not lines or lines[0].get("kind") != "about":
            print(f"{file.name} could not be opened. It is damaged, or was not made for your key.")
            continue
        about = lines[0]
        known = testers.setdefault(plain(about.get("tester")), {"about": about, "lines": {}})
        if plain(about.get("saved")) >= plain(known["about"].get("saved")):
            known["about"] = about  # the newest answer counts, for example about training
        for line in lines[1:]:
            known["lines"][plain(line.get("kind")), plain(line.get("id")), plain(line.get("time"))] = line
    return list(testers.values())


def unlock(file):
    if file.stat().st_size > MOST:
        return []
    done = subprocess.run(["/usr/bin/openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", file, "-inkey", KEY], capture_output=True)
    try:
        lines = [json.loads(line) for line in done.stdout.decode().splitlines()] if done.returncode == 0 else []
    except (ValueError, RecursionError):
        return []
    return [_shaped(line) for line in lines if isinstance(line, dict)]


def _shaped(line):
    """What should be a list or a group of values is one, whoever made the file."""
    groups = {name: line.get(name) if isinstance(line.get(name), dict) else {} for name in ("person", "agreed", "mac")}
    return {**line, **groups, "steps": [step for step in line["steps"] if isinstance(step, dict)] if isinstance(line.get("steps"), list) else []}


def plain(value, most=2000):
    """One line of visible text, whatever it was."""
    text = value if isinstance(value, str) else "none" if value in (None, [], {}) else json.dumps(value, ensure_ascii=False)
    return " ".join("".join(letter if letter.isprintable() else " " for letter in text).split())[:most] or "none"


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else "none"


# ---------- The tables ----------


def tasks(tester):
    about, lines = tester["about"], tester["lines"].values()
    verdicts = {}
    for line in sorted((line for line in lines if line.get("kind") == "verdict"), key=lambda line: plain(line.get("time"))):
        verdicts.setdefault(plain(line.get("id")), {}).update({name: plain(line.get(name)) for name in ("worked", "note") if plain(line.get(name)) != "none"})
    for line in sorted((line for line in lines if line.get("kind") == "task"), key=lambda line: plain(line.get("time"))):
        said = verdicts.get(plain(line.get("id")), {})
        outcome = plain(line.get("outcome"))
        yield {
            "tester": plain(about["person"].get("name")), "email": plain(about["person"].get("email")), "email_checked_by": plain(about["person"].get("checked_by")),
            "time": plain(line.get("time")), "asked": plain(line.get("asked")), "how": plain(line.get("how")),
            "worked": said.get("worked") or ("yes" if outcome in WORKED else "no" if outcome == "failed" else "not finished"), "said_by": "the tester" if said.get("worked") else "Wisp",
            "outcome": outcome, "problem": plain(line.get("problem")), "what_went_wrong": said.get("note", "none"),
            "seconds": number(line.get("seconds")), "seconds_to_first_word": number(line.get("seconds_to_first_word")), "seconds_waiting_for_a_click": number(line.get("seconds_waiting_for_a_click")),
            "tools": ", ".join(f"{plain(step.get('tool'), 40)} ({plain(step.get('result'), 20)})" for step in line["steps"]) or "none", "asked_before": plain(line.get("asked_before")),
            "answer": plain(line.get("answer")), "mode": plain(line.get("mode")), "wisp": plain(line.get("version")),
            "mac": plain(about["mac"].get("chip")), "memory_gb": number(about["mac"].get("memory_gb")), "macos": plain(about["mac"].get("macos")), "id": plain(line.get("id")),
        }  # fmt: skip


def problems(testers, rows):
    """What went wrong, the most frequent first: failed tasks, and faults in the microphone or the window."""
    found = defaultdict(list)
    for row in rows:
        if row["worked"] == "no":
            reason = row["problem"] if row["problem"] != "none" else row["what_went_wrong"] if row["what_went_wrong"] != "none" else "the tester said it did not work"
            found[row["tools"].split(" (")[0] if row["tools"] != "none" else "answer", reason].append((row["tester"], row["asked"], row["wisp"], row["time"]))
    for tester in testers:
        for line in tester["lines"].values():
            if line.get("kind") == "problem":
                found[plain(line.get("where")), plain(line.get("problem"))].append((plain(tester["about"]["person"].get("name")), "none", plain(line.get("version")), plain(line.get("time"))))
    return [
        {"times": len(cases), "testers": len({case[0] for case in cases}), "where": where, "problem": problem, "for_example": cases[-1][1], "wisp": ", ".join(sorted({case[2] for case in cases})), "last_seen": max(case[3] for case in cases)}
        for (where, problem), cases in sorted(found.items(), key=lambda each: -len(each[1]))
    ]  # fmt: skip


def lessons(tester):
    """For training: what was asked, what Wisp did and whether that was right. No names or addresses."""
    judged = {row["id"]: row for row in tasks(tester)}
    for line in tester["lines"].values():
        if line.get("kind") == "task":
            row = judged[plain(line.get("id"))]
            steps = [{"tool": plain(step.get("tool")), "with": step.get("with"), "result": plain(step.get("result"))} for step in line["steps"]]
            yield {"asked": plain(line.get("asked")), "steps": steps, "answer": str(line.get("answer")), "worked": row["worked"], "said_by": row["said_by"], "problem": row["problem"], "what_went_wrong": row["what_went_wrong"], "seconds": row["seconds"]}


def summary(testers, rows, faults, lessons):
    ended = [row for row in rows if row["worked"] != "not finished"]
    judged = [row for row in ended if row["said_by"] == "the tester"]
    share = lambda some: f"{sum(row['worked'] == 'yes' for row in some)} of {len(some)}" + (f" ({sum(row['worked'] == 'yes' for row in some) / len(some):.0%})" if some else "")
    times = lambda some: sorted(row["seconds"] for row in some if row["seconds"] != "none")
    middle = lambda some: f"{statistics.median(times(some)):.1f} s" if times(some) else "none"
    cell = lambda text: text.replace("|", "/")
    lines = [
        "# How the test is going", "",
        f"- Testers: {len(testers)}", f"- Tasks: {len(rows)}, of which {len(rows) - len(ended)} were stopped or declined by the tester", f"- Worked: {share(ended)}",
        f"- Of the tasks that testers judged themselves: {share(judged)}", f"- Time for a task: {middle(rows)} in the middle, {f'{times(rows)[-1]:.1f} s' if times(rows) else 'none'} at most",
        f"- Asked again straight away: {sum(row['asked_before'] == 'yes' for row in rows)}", f"- Examples for training: {lessons}, only from testers who allowed it", "",
        "## Testers", "", "| Tester | Tasks | Worked | Time in the middle | Mac |", "| --- | --- | --- | --- | --- |",
    ]  # fmt: skip
    for tester in testers:
        own = list(tasks(tester))
        about = tester["about"]
        lines.append(f"| {cell(plain(about['person'].get('name')))} | {len(own)} | {share([row for row in own if row['worked'] != 'not finished'])} | {middle(own)} | {cell(plain(about['mac'].get('chip')))}, {plain(about['mac'].get('memory_gb'))} GB, macOS {cell(plain(about['mac'].get('macos')))} |")
    lines += ["", "## What went wrong most", "", *([f"- {fault['times']}×, {fault['testers']} tester{'s' if fault['testers'] > 1 else ''}, {fault['where']}: {fault['problem']}" for fault in faults[:15]] or ["- Nothing so far."])]
    used = Counter(name.split(" (")[0] for row in rows if row["tools"] != "none" for name in row["tools"].split(", "))
    lines += ["", "## What they used most", "", *([f"- {tool}: {times}×" for tool, times in used.most_common(10)] or ["- Nothing so far."])]
    return "\n".join(lines) + "\n"


def _table(file, rows):
    """A spreadsheet would run a cell that starts with one of these signs as a formula."""
    safe = lambda value: f"'{value}" if isinstance(value, str) and value[0] in "=+-@" else value
    with open(file, "w", newline="", encoding="utf-8-sig") as target:
        if rows:
            table = csv.DictWriter(target, rows[0])
            table.writeheader()
            table.writerows({name: safe(value) for name, value in row.items()} for row in rows)


if __name__ == "__main__":
    os.umask(0o077)  # only you can read what testers sent
    setup() if sys.argv[1:] == ["setup"] else main()
