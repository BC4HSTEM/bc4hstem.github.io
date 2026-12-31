#!/usr/bin/env python3
"""Build the website notebook from the season repo's PARTY commits.

Usage: python3 scripts/notebook_sync.py <path to the season repo clone, fetched with full history>

Writes _data/notebook.json (every PARTY commit, plus the build notes mentors published in ShopTalk, newest first),
_data/teams.json (the program's other ShopTalk teams, such as FLL, with their published notes and points; see build_teams)
and creates a page for each new day
(_notebook/YYYY-MM-DD.md) and each robot's mechanism (_mechanisms/<robot>-<area>.md; shared work on main has no mechanism pages). It never changes a page
that already exists, so students can write the day's question, build notes and sign-off in those pages.

Which robot a commit belongs to: the first branch in ROBOTS that has it and main doesn't. Branches copied from
another robot (mentors-orange started as a copy of mentors-green) come later in the list, so copied commits stay
with the robot they were made for. Commits on main belong to every robot ("Shared").
"""
import json, os, re, subprocess, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

REPO_URL = "https://github.com/BC4HSTEM/bc4hstem-2026-2027-biobuzz"
# Build notes a mentor published in ShopTalk (only those are public). Photos come with them once photo storage is on.
SHOPTALK_NOTES = "https://ftc-shoptalk.ftc14169alpha.workers.dev/api/public/notebook?season=2026-2027"
# Team points: team and robot totals only, never names (ShopTalk docs/points.md).
SHOPTALK_POINTS = "https://ftc-shoptalk.ftc14169alpha.workers.dev/api/public/points?season=2026-2027"
# The program's other teams (FLL and any more) live in the same ShopTalk; "home" is this FTC team.
SHOPTALK = "https://ftc-shoptalk.ftc14169alpha.workers.dev"
SEASON = "2026-2027"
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


def build_notes(previous):
    """Published ShopTalk notes as notebook entries. If ShopTalk can't be reached, keep the last ones we had."""
    try:
        req = urllib.request.Request(SHOPTALK_NOTES, headers={"User-Agent": "partytime-site-notebook-sync"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except Exception as e:  # noqa: BLE001: a sync should never fail because ShopTalk is down
        print(f"ShopTalk notes not updated ({e}); keeping {len(previous)}")
        return previous
    notes = []
    for n in data.get("entries", []):
        t = datetime.fromisoformat(n["at"].replace("Z", "+00:00")).astimezone(TZ)
        words = n.get("text") or " ".join(p["text"] for p in (n.get("party") or []))
        summary = words if len(words) <= 120 else words[:117].rsplit(" ", 1)[0] + "…"
        step = n.get("step") or "R"
        notes.append({
            "kind": "note", "id": n["id"], "step": step, "step_name": STEPS.get(step, n.get("stepName", "")),
            "area": (n.get("mechanism") or "general").lower(), "summary": summary, "text": n.get("text"),
            "party": n.get("party"), "by": n.get("by"), "checked_by": n.get("checkedBy"), "track": n.get("track"),
            "photos": n.get("photos", []), "robot": n["robot"], "robot_name": n.get("robotName", n["robot"]),
            "date": n["date"], "time": t.strftime("%H:%M"),
        })
    return notes


def build_points(data_file):
    """Team points from ShopTalk into _data/points.json. If ShopTalk can't be reached, keep the last file."""
    try:
        req = urllib.request.Request(SHOPTALK_POINTS, headers={"User-Agent": "partytime-site-notebook-sync"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except Exception as e:  # noqa: BLE001: a sync should never fail because ShopTalk is down
        print(f"ShopTalk points not updated ({e})")
        return
    bots = [{"robot": b["robotId"] or SHARED[0], "points": b["points"],
             "topics": [{"topic": t["topic"] or "general", "points": t["points"]} for t in b["topics"]]}
            for b in data.get("bots", [])]
    with open(data_file, "w") as f:
        json.dump({"season": data.get("season"), "points": data.get("points", 0), "bots": bots}, f, indent=1)
        f.write("\n")


# FLL Challenge judging rubric rows for each PARTY step (ShopTalk src/shared/rubric.ts).
FLL_ROWS = {"P": "Identify", "A": "Design", "R": "Create", "T": "Iterate", "Y": "Iterate · Communicate"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "partytime-site-notebook-sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fll_area(robot_id, robot_name):
    """Which FLL judged area a ShopTalk notebook is for, the way ShopTalk's areaFor decides it."""
    words = f"{robot_id} {robot_name}".lower()
    if re.search(r"innovation|project|research", words):
        return "Innovation Project"
    if re.search(r"core|values|teamwork", words):
        return "Core Values"
    return "Robot Design"


def team_note(n, fll):
    t = datetime.fromisoformat(n["at"].replace("Z", "+00:00")).astimezone(TZ)
    step = n.get("step") or "R"
    note = {
        "id": n["id"], "step": step, "step_name": STEPS.get(step, n.get("stepName", "")),
        "area": (n.get("mechanism") or "general").lower(), "text": n.get("text"), "party": n.get("party"),
        "by": n.get("by"), "checked_by": n.get("checkedBy"), "track": n.get("track"), "photos": n.get("photos", []),
        "missions": n.get("missions", []), "robot": n["robot"], "robot_name": n.get("robotName", n["robot"]),
        "date": n["date"], "time": t.strftime("%H:%M"),
    }
    if fll:
        note["judged"] = fll_area(n["robot"], note["robot_name"])
        note["rubric"] = FLL_ROWS.get(step, "")
    return note


def build_teams(site):
    """The program's other ShopTalk teams into _data/teams.json, and a page for each new one (teams/<id>.md).
    Only what a mentor published, with first names, as on our own notebook. If ShopTalk can't be reached, keep the last file."""
    data_file = os.path.join(site, "_data", "teams.json")
    previous = {}
    if os.path.exists(data_file):
        with open(data_file) as f:
            previous = {t["id"]: t for t in json.load(f).get("teams", [])}
    try:
        listed = [t for t in fetch(f"{SHOPTALK}/api/teams").get("teams", []) if t["id"] != "home"]
    except Exception as e:  # noqa: BLE001
        print(f"ShopTalk teams not updated ({e}); keeping {len(previous)}")
        return 0
    teams = []
    for t in listed:
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?", t["id"]):
            continue
        fll = t.get("program") == "FLL"
        old = previous.get(t["id"], {})
        try:
            nb = fetch(f"{SHOPTALK}/api/public/notebook?season={SEASON}&team={t['id']}")
            notes = sorted((team_note(n, fll) for n in nb.get("entries", [])), key=lambda n: (n["date"], n["time"]), reverse=True)
        except Exception as e:  # noqa: BLE001
            print(f"{t['id']}: notes not updated ({e})")
            notes = old.get("notes", [])
        try:
            points = fetch(f"{SHOPTALK}/api/public/points?season={SEASON}&team={t['id']}").get("points", 0)
        except Exception as e:  # noqa: BLE001
            print(f"{t['id']}: points not updated ({e})")
            points = old.get("points", 0)
        teams.append({
            "id": t["id"], "name": t["name"], "number": t.get("number"), "program": t.get("program"),
            "colors": t.get("colors"), "logo": f"{SHOPTALK}{t['logo']}" if t.get("logo") else None,
            "points": points, "notes": notes,
        })
    with open(data_file, "w") as f:
        json.dump({"season": SEASON, "teams": teams}, f, indent=1, ensure_ascii=False)
        f.write("\n")
    new = 0
    for t in teams:
        new += stub(os.path.join(site, "teams", f"{t['id']}.md"),
                    f"---\nlayout: team\nteam: {t['id']}\ntitle: {json.dumps(t['name'])}\npermalink: /teams/{t['id']}/\n---\n")
    return new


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
    data_file = os.path.join(site, "_data", "notebook.json")
    previous = []
    if os.path.exists(data_file):
        with open(data_file) as f:
            previous = [e for e in json.load(f).get("commits", []) if e.get("kind") == "note"]
    for e in entries:
        e["kind"] = "commit"
    entries += build_notes(previous)
    entries.sort(key=lambda e: (e["date"], e["time"]), reverse=True)

    with open(data_file, "w") as f:
        json.dump({"source": REPO_URL, "robots": [{"id": r[0], "name": r[1]} for r in ROBOTS] + [{"id": SHARED[0], "name": SHARED[1]}],
                   "commits": entries}, f, indent=1, ensure_ascii=False)
        f.write("\n")

    build_points(os.path.join(site, "_data", "points.json"))
    new_teams = build_teams(site)

    names = {r[0]: r[1] for r in ROBOTS}
    new_days = new_mechs = 0
    for day in sorted({e["date"] for e in entries}):
        new_days += stub(os.path.join(site, "_notebook", f"{day}.md"),
                         f"---\nday: {day}\ntitle: \"Notebook: {datetime.strptime(day, '%Y-%m-%d').strftime('%B %-d, %Y')}\"\n# question: \"The question this day tried to answer\"\n# team: \"First names only\"\n"
                         f"# signed: \"Student first name\"\n# checked: \"Mentor first name\"\n---\n")
    for rid, area in sorted({(e["robot"], e["area"]) for e in entries if e["robot"] != SHARED[0]}):
        new_mechs += stub(os.path.join(site, "_mechanisms", f"{rid}-{re.sub(r'[^a-z0-9-]+', '-', area)}.md"),
                          f"---\nrobot: {rid}\narea: {area}\ntitle: \"{names[rid]}: {area}\"\n---\n")
    notes = sum(1 for e in entries if e["kind"] == "note")
    print(f"{len(entries) - notes} PARTY commits; {notes} build notes; {new_days} new day pages; {new_mechs} new mechanism pages; {new_teams} new team pages")


if __name__ == "__main__":
    main()
