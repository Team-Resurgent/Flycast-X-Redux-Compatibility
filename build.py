"""Makes site/reports.json for the compatibility page from the repository's issues.

A report is an issue whose title starts with "[Compat]" and whose body has the headings the page's form writes.
The issues are the only store: hide a report by closing it as "not planned", labelling it "invalid" or deleting it.

  build.py                    known.json only, to look at the page on this computer
  build.py --github           read the issues too (GITHUB_REPOSITORY, GITHUB_TOKEN)
  build.py --github --tidy    ... and label and close the issues that were read
  build.py --issues FILE      read issues from a file in the API's form (for tests)
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
REPO = os.environ.get("GITHUB_REPOSITORY", "Team-Resurgent/Flycast-X-Redux-Compatibility")
PREFIX = "[Compat]"
READ, UNREAD, HIDDEN = "compatibility", "unreadable report", "invalid"
MAX_NOTES = 600


class Unreadable(Exception):
    pass


def sections(body):
    """The text under each "### Heading". Notes come last and may hold anything, headings too."""
    body, _, notes = body.replace("\r\n", "\n").partition("\n### Notes\n")
    found = {"Notes": notes.strip()}
    for part in re.split(r"^### ", body, flags=re.M)[1:]:
        heading, _, text = part.partition("\n")
        found.setdefault(heading.strip(), text.strip())
    return found


def plain(text, longest):
    """Without control and direction characters, and no longer than allowed."""
    text = re.sub(r"[\x00-\x09\x0b-\x1f\x7f\u200e\u200f\u202a-\u202e\u2066-\u2069]", " ", text).strip()
    return text[:longest].rstrip()


def build_name(text):
    """The name of a build as its zip has it, however it was typed: "FLYCAST -2026 -12-27E" is 2026-12-27e. Anything
    else stays as it is."""
    found = re.search(r"(20\d\d)\s*-\s*(\d\d)\s*-\s*(\d\d)(?!\d)(?:\s*-?\s*([a-z])(?![a-z]))?", text, re.I)
    return f"{found[1]}-{found[2]}-{found[3]}{(found[4] or '').lower()}" if found else text


def read(issue, games, form):
    """A report from an issue; raises Unreadable with what is wrong."""
    found = sections(issue.get("body") or "")

    def choice(heading, options, needed=True):
        text = found.get(heading, "")
        for option in options:
            if text.lower() == option["label"].lower():
                return option["id"]
        if needed:
            raise Unreadable(f"{heading}: {'nothing is chosen' if not text else 'this is not one of the choices'}")
        return None

    game = found.get("Game ID", "")
    if game not in games:
        raise Unreadable("Game ID: this is not a game on the list")
    report = {"game": game, "result": choice("Result", form["results"]), "cpu": choice("CPU", form["cpus"]),
              "memory": choice("Memory", form["memory"])}
    if report["cpu"] != "stock":
        mhz = re.fullmatch(r"(\d{3,4})(?: ?MHz)?", found.get("CPU speed", ""), re.I)
        if not mhz or not 734 <= int(mhz[1]) <= 2000:
            raise Unreadable("CPU speed: this must be a number of MHz between 734 and 2000")
        report["mhz"] = int(mhz[1])
    build = plain(found.get("Flycast-X build", "").replace("\n", " "), 40)
    if not build:
        raise Unreadable("Flycast-X build: this is empty")
    report["build"] = build_name(build)
    for key, heading in (("region", "Game version"), ("image", "Disc image"), ("played", "Played")):
        value = choice(heading, form[key], needed=False)
        if value:
            report[key] = value
    ticked = {text.strip().lower() for text in found.get("Problems", "").split(",")}
    problems = [option["id"] for option in form["problems"] if option["label"].lower() in ticked]
    if problems:
        report["problems"] = problems
    # a photo or file added on GitHub stays there; its code would only be clutter in the notes
    notes = plain(re.sub(r"<img\b[^>]*>|!?\[[^\]\n]*\]\(https://github\.com/user-attachments/[^)\s]*\)", "", found["Notes"]), MAX_NOTES)
    if notes:
        report["notes"] = notes
    report["by"] = (issue.get("user") or {}).get("login") or "ghost"
    report["date"], report["time"] = issue["created_at"][:10], issue["created_at"]
    report["issue"] = issue["number"]
    return report


def is_report(issue):
    return "pull_request" not in issue and issue["title"].strip().lower().startswith(PREFIX.lower())


def labels(issue):
    return {label["name"] for label in issue.get("labels", [])}


def is_hidden(issue):
    return HIDDEN in labels(issue) or (issue["state"] == "closed" and issue.get("state_reason") == "not_planned")


def api(method, path, data=None):
    request = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}", method=method,
                                     data=None if data is None else json.dumps(data).encode())
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("X-GitHub-Api-Version", "2022-11-28")
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(request, timeout=30) as answer:
        text = answer.read()
    return json.loads(text) if text else None


def all_issues():
    issues, page = [], 1
    while True:
        some = api("GET", f"issues?state=all&sort=created&direction=asc&per_page=100&page={page}")
        issues += some
        if len(some) < 100:
            return issues
        page += 1


def tidy(issue, problem):
    """Keeps the list of open issues for real problems. Does nothing to an issue it has already dealt with."""
    number, has = issue["number"], labels(issue)
    if problem:
        if UNREAD not in has and issue["state"] == "open":
            api("POST", f"issues/{number}/labels", {"labels": [UNREAD]})
            api("POST", f"issues/{number}/comments", {"body": f"This report can't be shown on the compatibility page yet.\n\n"
                f"{problem}\n\nEdit the text above, or send a new report from the page, and it will be read again."})
        return
    if UNREAD in has:
        api("DELETE", f"issues/{number}/labels/{UNREAD.replace(' ', '%20')}")
    if READ not in has:
        api("POST", f"issues/{number}/labels", {"labels": [READ]})
        if issue["state"] == "open":
            api("PATCH", f"issues/{number}", {"state": "closed", "state_reason": "completed"})


def collect(issues, games, form):
    """The reports to show, and what was read or wrong for each issue. One person's newest report on a game with
    the same CPU, memory and build replaces their older ones; those on other builds stay, to show what changed."""
    newest, outcome = {}, []
    for issue in sorted(filter(is_report, issues), key=lambda i: i["number"]):
        if is_hidden(issue):
            continue
        try:
            report = read(issue, games, form)
        except Unreadable as problem:
            outcome.append((issue, str(problem)))
            continue
        outcome.append((issue, None))
        newest[report["by"], report["game"], report["cpu"], report["memory"], report["build"]] = report
    return list(newest.values()), outcome


def check_known(line, games, form):
    """One of our own results, from known.json; raises ValueError with what is wrong."""
    report = {"cpu": "stock", "memory": "64", **line, "by": None}
    report["memory"] = str(report["memory"])
    name = report.get("game")
    if name not in games:
        raise ValueError(f"there is no game with the id {name!r}")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(report.get("date"))):
        raise ValueError(f"{name}: the date must look like 2026-12-27")
    for key, words in (("result", [report.get("result")]), ("cpu", [report["cpu"]]), ("memory", [report["memory"]]),
                       ("problems", report.get("problems", []))):
        allowed = [option["id"] for option in form["results" if key == "result" else "cpus" if key == "cpu" else key]]
        for word in words:
            if word not in allowed:
                raise ValueError(f"{name}: {key} is {word!r}, but must be one of {', '.join(allowed)}")
    return report


def check_builds(builds, games):
    """The test builds of site/builds.json, newest first; raises ValueError with what is wrong."""
    if not builds:
        raise ValueError("there must be at least one build")
    names = [build.get("name") for build in builds]
    for name in names:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d[a-z]?", str(name)):
            raise ValueError(f"a build's name is {name!r}, but must look like 2026-12-27 or 2026-12-27b")
    if names != sorted(set(names), reverse=True):
        raise ValueError("the builds must be in order, newest first, each only once")
    for build in builds:
        if "zip" in build and not re.fullmatch(rf"[\w.-]*{build['name']}\.zip", str(build["zip"])):
            raise ValueError(f"{build['name']}: the zip is {build['zip']!r}, but its name must end in {build['name']}.zip")
        for game in build.get("test", []):
            if game not in games:
                raise ValueError(f"{build['name']}: there is no game with the id {game!r}")
        changes = build.get("changes")
        if not isinstance(changes, dict) or not changes:
            raise ValueError(f"{build['name']}: there are no changes")
        for texts in (build.get("highlights", []), build.get("known", []), *changes.values()):
            for text in texts if isinstance(texts, list) else [None]:
                if not isinstance(text, str) or text.count("**") % 2:
                    raise ValueError(f"{build['name']}: this must be a list of texts, each with ** before and after what is bold: {text!r}")


def add_times(lines, reports, blame):
    """Gives our own results the time their line in known.json was written, from "git blame --line-porcelain", to sort
    them among the others of that day. A line written on another day than its date keeps only the date."""
    written, fields = {}, {}
    for text in blame.splitlines():
        if not text.startswith("\t"):
            key, _, value = text.partition(" ")
            fields[key] = value
            continue
        try:
            line = json.loads(text.strip().rstrip(","))
        except ValueError:   # a bracket, or a result spread over several lines
            continue
        zone = datetime.strptime(fields["author-tz"], "%z").tzinfo
        written[json.dumps(line)] = datetime.fromtimestamp(int(fields["author-time"]), zone)
    for line, report in zip(lines, reports):
        time = written.get(json.dumps(line))
        if time and f"{time:%Y-%m-%d}" == report["date"]:
            report["time"] = f"{time.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--github", action="store_true")
    options.add_argument("--tidy", action="store_true")
    options.add_argument("--issues", type=Path)
    options = options.parse_args()

    load = lambda path: json.loads(path.read_text(encoding="utf-8"))
    games = {game["id"] for game in load(SITE / "games.json")}
    form = load(SITE / "form.json")
    try:
        known = load(HERE / "known.json")
        reports = [check_known(line, games, form) for line in known]
    except ValueError as problem:   # not JSON, or a wrong word in it
        sys.exit(f"known.json: {problem}")
    try:
        check_builds(load(SITE / "builds.json"), games)
    except ValueError as problem:
        sys.exit(f"builds.json: {problem}")
    add_times(known, reports, subprocess.run(["git", "blame", "--line-porcelain", "known.json"], cwd=HERE, check=True,
                                             capture_output=True, encoding="utf-8").stdout)

    issues = load(options.issues) if options.issues else all_issues() if options.github else []
    sent, outcome = collect(issues, games, form)
    text = json.dumps({"repo": REPO, "reports": reports + sent}, ensure_ascii=False, separators=(",", ":"))
    (SITE / "reports.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(reports)} known, {len(sent)} sent in")
    for issue, problem in outcome:
        if problem:
            print(f"issue {issue['number']} not read: {problem}")
        if options.tidy and options.github:
            tidy(issue, problem)


if __name__ == "__main__":
    main()
