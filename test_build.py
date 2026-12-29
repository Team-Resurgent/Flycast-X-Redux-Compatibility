"""Checks how build.py reads reports."""
import json
import unittest

import build

GAMES = {game["id"] for game in json.loads((build.SITE / "games.json").read_text(encoding="utf-8"))}
FORM = json.loads((build.SITE / "form.json").read_text(encoding="utf-8"))
GOOD = {"Game": "Crazy Taxi", "Game ID": "crazy-taxi", "Result": "Runs great", "CPU": "Stock CPU", "Memory": "64 MB",
        "Flycast-X build": "2026-12-27b"}


def issue(number=1, user="tester", title="[Compat] Crazy Taxi: Runs great", state="open", reason=None, labels=(), notes="", **fields):
    body = {**GOOD, **{key.replace("_", " "): text for key, text in fields.items()}, "Notes": notes}
    return {"number": number, "user": user and {"login": user}, "title": title, "state": state, "state_reason": reason,
            "labels": [{"name": name} for name in labels], "created_at": f"2026-12-{number:02}T10:00:00Z",
            "body": "\n".join(f"### {heading}\n{text}\n" for heading, text in body.items() if text is not None)}


def collect(*issues):
    reports, outcome = build.collect(issues, GAMES, FORM)
    return reports, [problem for _, problem in outcome]


class Reports(unittest.TestCase):
    def test_everything(self):
        reports, problems = collect(issue(Game_version="Europe", Disc_image="CDI", Played="An hour or more",
                                          Problems="Sound, Slowdown", notes="Slow in the tunnel"))
        self.assertEqual(problems, [None])
        self.assertEqual(reports, [{"game": "crazy-taxi", "result": "great", "cpu": "stock", "memory": "64", "build": "2026-12-27b",
                                    "region": "E", "image": "cdi", "played": "hour", "problems": ["slowdown", "sound"],
                                    "notes": "Slow in the tunnel", "by": "tester", "date": "2026-12-01",
                                    "time": "2026-12-01T10:00:00Z", "issue": 1}])

    def test_line_ends_of_a_browser(self):
        one = issue(notes="a\nb")
        one["body"] = one["body"].replace("\n", "\r\n")
        self.assertEqual(collect(one)[0][0]["notes"], "a\nb")

    def test_every_choice(self):
        for result in FORM["results"]:
            self.assertEqual(collect(issue(Result=result["label"]))[0][0]["result"], result["id"])
        for cpu in FORM["cpus"]:
            for memory in FORM["memory"]:
                report = collect(issue(CPU=cpu["label"], CPU_speed="850 MHz", Memory=memory["label"]))[0][0]
                self.assertEqual((report["cpu"], report["memory"]), (cpu["id"], memory["id"]))
                self.assertEqual(report.get("mhz"), None if cpu["id"] == "stock" else 850)

    def test_wrong(self):
        for fields in ({"Game_ID": "no-such-game"}, {"Game_ID": None}, {"Result": "Perfect"}, {"CPU": ""}, {"Memory": "512 MB"}, {"Memory": None}, {"Flycast-X build": " "},
                       {"CPU": "Overclocked CPU"}, {"CPU": "Upgraded CPU"},
                       {"CPU": "Upgraded CPU", "CPU_speed": "99999"}):
            reports, problems = collect(issue(**fields))
            self.assertEqual(reports, [], fields)
            self.assertTrue(problems[0], fields)
        empty = issue()
        empty["body"] = None
        self.assertEqual(collect(empty)[0], [])

    def test_photos_are_left_out_of_the_notes(self):
        url = "https://github.com/user-attachments/assets/1234-abcd"
        for photo in (f'<img width="800" alt="Image" src="{url}" />', f"![Image]({url})", f"[game.txt]({url})"):
            self.assertEqual(collect(issue(notes=f"Red screen\n\n{photo}"))[0][0]["notes"], "Red screen")
            self.assertNotIn("notes", collect(issue(notes=photo))[0][0])

    def test_notes_change_nothing_else(self):
        report = collect(issue(notes="x\n### Result\nCrashes\n### Notes\ny"))[0][0]
        self.assertEqual(report["result"], "great")
        self.assertEqual(len(collect(issue(notes="z" * 5000))[0][0]["notes"]), build.MAX_NOTES)
        self.assertNotIn("\u202e", collect(issue(notes="a\u202eb"))[0][0]["notes"])

    def test_newest_of_one_person_counts(self):
        reports, _ = collect(issue(3, Result="Crashes"), issue(2), issue(4, user="other"), issue(5, Memory="128 MB"),
                             issue(6, CPU="Upgraded CPU", CPU_speed="1400 MHz"))
        self.assertEqual({report["issue"] for report in reports}, {3, 4, 5, 6})

    def test_every_build_counts(self):
        reports, _ = collect(issue(1, Result="Crashes"), issue(2, **{"Flycast-X build": "2026-12-29"}), issue(3, **{"Flycast-X build": "2026-12-29"}))
        self.assertEqual({(report["issue"], report["build"], report["result"]) for report in reports},
                         {(1, "2026-12-27b", "crash"), (3, "2026-12-29", "great")})

    def test_hidden_and_other_issues(self):
        pull = {**issue(4), "pull_request": {}}
        self.assertEqual(collect(issue(1, labels=["invalid"]), issue(2, state="closed", reason="not_planned"), issue(3, title="It crashes"), pull),
                         ([], []))
        self.assertEqual(len(collect(issue(5, state="closed", reason="completed"))[0]), 1)

    def test_deleted_account(self):
        self.assertEqual(collect(issue(user=None))[0][0]["by"], "ghost")


class Known(unittest.TestCase):
    LINE = {"game": "ikaruga", "result": "playable", "date": "2026-12-26"}

    def test_right(self):
        self.assertEqual(build.check_known(self.LINE, GAMES, FORM), {**self.LINE, "cpu": "stock", "memory": "64", "by": None})
        more = {**self.LINE, "cpu": "upgraded", "memory": 128, "mhz": 1400, "problems": ["sound"]}
        self.assertEqual(build.check_known(more, GAMES, FORM)["memory"], "128")

    def test_wrong(self):
        for change in ({"game": "ikarugo"}, {"result": "Great"}, {"date": "26/12/2026"}, {"cpu": "fast"}, {"memory": "512"}, {"problems": ["fps"]}):
            with self.assertRaises(ValueError, msg=change):
                build.check_known({**self.LINE, **change}, GAMES, FORM)


class Builds(unittest.TestCase):
    ONE = {"name": "2026-12-27b", "test": ["ikaruga"], "changes": {"Fixed": ["**Ikaruga**: sound"]}}

    def test_names(self):
        for typed, name in (("2026-12-27e", "2026-12-27e"), ("2026-12-27-b", "2026-12-27b"), ("2026-12-29", "2026-12-29"),
                            ("FLAYCAST REDUX -2026 -12-27E-", "2026-12-27e"), ("Flycast-X-Redux-2026-12-29.zip", "2026-12-29"),
                            ("2026-12-27 build", "2026-12-27"), ("the newest", "the newest"), ("12/27", "12/27")):
            self.assertEqual(collect(issue(**{"Flycast-X build": typed}))[0][0]["build"], name)

    def test_right(self):
        build.check_builds([{**self.ONE, "name": "2026-12-29", "zip": "Flycast-X-Redux-2026-12-29.zip"}, self.ONE], GAMES)
        build.check_builds(json.loads((build.SITE / "builds.json").read_text(encoding="utf-8")), GAMES)

    def test_wrong(self):
        for change in ({"name": "29 December"}, {"test": ["ikarugo"]}, {"zip": "Flycast-X-Redux-2026-12-27.zip"}, {"zip": "../2026-12-27b.zip"}, {"changes": {}},
                       {"known": "text"}, {"highlights": ["**not closed"]}):
            with self.assertRaises(ValueError, msg=change):
                build.check_builds([{**self.ONE, **change}], GAMES)
        for builds in ([], [self.ONE, self.ONE], [self.ONE, {**self.ONE, "name": "2026-12-29"}]):   # none, twice, oldest first
            with self.assertRaises(ValueError):
                build.check_builds(builds, GAMES)


class Tidying(unittest.TestCase):
    def calls(self, one, problem=None):
        made = []
        real, build.api = build.api, lambda method, path, data=None: made.append((method, path))
        try:
            build.tidy(one, problem)
        finally:
            build.api = real
        return made

    def test_once(self):
        self.assertEqual(self.calls(issue()), [("POST", "issues/1/labels"), ("PATCH", "issues/1")])
        self.assertEqual(self.calls(issue(labels=[build.READ])), [])
        self.assertEqual(self.calls(issue(), "wrong"), [("POST", "issues/1/labels"), ("POST", "issues/1/comments")])
        self.assertEqual(self.calls(issue(labels=[build.UNREAD]), "wrong"), [])
        self.assertEqual(self.calls(issue(labels=[build.UNREAD]))[0], ("DELETE", "issues/1/labels/unreadable%20report"))


class Times(unittest.TestCase):
    def test_time_of_a_known_result(self):
        line = {"game": "crazy-taxi", "result": "great", "date": "2026-12-27"}
        blame = "\n".join(["0123 1 1 1", "author-time 1798330406", "author-tz +1100", "\t[",
                           "0123 2 2 1", "author-time WHEN", "author-tz +1100", "\t" + json.dumps(line) + ","])
        for seconds, time in ((1798361606, "2026-12-27T08:53:26Z"), (1798361606 + 86400, None)):   # that day, and the next
            report = dict(line)
            build.add_times([line], [report], blame.replace("WHEN", str(seconds)))
            self.assertEqual(report.get("time"), time)


if __name__ == "__main__":
    unittest.main()
