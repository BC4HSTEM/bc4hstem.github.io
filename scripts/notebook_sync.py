#!/usr/bin/env python3
"""Build the website notebook from the season repo's PARTY commits.

Usage: python3 scripts/notebook_sync.py <path to the season repo clone, fetched with full history>

Writes _data/notebook.json (every PARTY commit, newest first) and creates a page for each new day
(_notebook/YYYY-MM-DD.md) and each robot's mechanism (_mechanisms/<robot>-<area>.md; shared work on main has no mechanism pages). It never changes a page
that already exists, so students can write the day's question, build notes and sign-off in those pages.

Which robot a commit belongs to: the first branch in ROBOTS that has it and main doesn't. Branches copied from
another robot (mentors-orange started as a copy of mentors-green) come later in the list, so copied commits stay
with the robot they were made for. Commits on main belong to every robot ("Shared").
"""
import json, os, re, subprocess, sys
from datetime import datetime
from zoneinfo import ZoneInfo

REPO_URL = "https://github.com/BC4HSTEM/bc4hstem-2026-2027-biobuzz"
TZ = ZoneInfo("America/New_York")
ROBOTS = [  # (id, name, branch), in priority order
    ("green", "Green Bot", "origin/bots/green/main"),
    ("orange", "Orange Bot", "origin/bots/orange/main"),
    ("mentors-green", "Mentor Green Bot", "origin/bots/mentors/green/main"),
    ("mentors-orange", "Mentor Orange Bot", "origin/bots/mentors/orange/main"),
]
SHARED = ("shared", "Shared")
STEPS = {"P": "Pinpoint the Problem", "A": "Analyze & Brainstorm", "R": "Rapid Prototype & Build",
         "T": "Test & Measure", "Y": "Ask why! Reflect & Iterate"}
SUBJECT = re.compile(r"^([PARTY])\(([^)]+)\):\s*(.+)$")
FIELDS = {"problem": "problem", "root cause": "root_cause", "did": "did", "result": "result", "next": "next"}
FIELD_LINE = re.compile(r"^(Problem|Root cause|Did|Result|Next):\s*(.*)$", re.I)
SEP = "\x1e"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout


def branch_exists(repo, ref):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--verify", "-q", ref], capture_output=True).returncode == 0


def commits(repo, rev_range):
    out = git(repo, "log", "--no-merges", f"--format=%H%x1f%aI%x1f%B{SEP}", *rev_range)
    for chunk in out.split(SEP):
        chunk = chunk.strip("\n")
        if chunk:
            sha, when, body = chunk.split("\x1f", 2)
            yield sha, when, body


def parse(body):
    lines = body.strip().splitlines()
    m = SUBJECT.match(lines[0].strip()) if lines else None
    if not m:
        return None
    entry = {"step": m.group(1), "area": m.group(2).strip().lower(), "summary": m.group(3).strip()}
    key = None
    for line in lines[1:]:
        s = line.strip()
        if not s or s.lower().startswith("co-authored-by:"):
            key = None if not s else key
            continue
        f = FIELD_LINE.match(s)
        if f:
            key = FIELDS[f.group(1).lower()]
            entry[key] = f.group(2).strip()
        elif key:
            entry[key] = (entry[key] + " " + s).strip()
    return entry


def stub(path, text):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return True
    return False


def main():
    repo = sys.argv[1] if len(sys.argv) > 1 else "season"
    site = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    seen, entries = set(), []
    sources = [(rid, name, [f"origin/main..{branch}"]) for rid, name, branch in ROBOTS if branch_exists(repo, branch)]
    sources.append((SHARED[0], SHARED[1], ["origin/main"]))
    for rid, name, rev_range in sources:
        for sha, when, body in commits(repo, rev_range):
            if sha in seen:
                continue
            seen.add(sha)
            e = parse(body)
            if not e:
                continue
            t = datetime.fromisoformat(when).astimezone(TZ)
            e.update(sha=sha, short=sha[:7], url=f"{REPO_URL}/commit/{sha}", robot=rid, robot_name=name,
                     step_name=STEPS[e["step"]], date=t.strftime("%Y-%m-%d"), time=t.strftime("%H:%M"))
            entries.append(e)
    entries.sort(key=lambda e: (e["date"], e["time"]), reverse=True)

    with open(os.path.join(site, "_data", "notebook.json"), "w") as f:
        json.dump({"source": REPO_URL, "robots": [{"id": r[0], "name": r[1]} for r in ROBOTS] + [{"id": SHARED[0], "name": SHARED[1]}],
                   "commits": entries}, f, indent=1, ensure_ascii=False)
        f.write("\n")

    names = {r[0]: r[1] for r in ROBOTS}
    new_days = new_mechs = 0
    for day in sorted({e["date"] for e in entries}):
        new_days += stub(os.path.join(site, "_notebook", f"{day}.md"),
                         f"---\nday: {day}\ntitle: \"Notebook: {datetime.strptime(day, '%Y-%m-%d').strftime('%B %-d, %Y')}\"\n# question: \"The question this day tried to answer\"\n# team: \"First names only\"\n"
                         f"# signed: \"Student first name\"\n# checked: \"Mentor first name\"\n---\n")
    for rid, area in sorted({(e["robot"], e["area"]) for e in entries if e["robot"] != SHARED[0]}):
        new_mechs += stub(os.path.join(site, "_mechanisms", f"{rid}-{re.sub(r'[^a-z0-9-]+', '-', area)}.md"),
                          f"---\nrobot: {rid}\narea: {area}\ntitle: \"{names[rid]}: {area}\"\n---\n")
    print(f"{len(entries)} PARTY commits; {new_days} new day pages; {new_mechs} new mechanism pages")


if __name__ == "__main__":
    main()
