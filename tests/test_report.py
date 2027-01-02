"""python3 -m unittest discover tests    (standard library only, no network)"""
import html.parser
import unittest
import urllib.error

from fake_web import RUNS, PullRequest, collect, log

X86, ARM = "fedora-45-x86_64", "fedora-45-aarch64"
PASSED = ("/tests/program", "passed", [("Window", "pass", log("Window"))], {})


def tested(*tests, **more):
    pull_request = PullRequest()
    pull_request.build(X86)
    pull_request.test(X86, *tests, **more)
    return pull_request


def cells(data):
    return {(group["name"], step["title"], target): cell
            for group in data["groups"] for step in group["steps"] for target, cell in step["cells"].items()}


class WhatFailed(unittest.TestCase):
    def assert_failed(self, pull_request, group, step, headline):
        data, page = pull_request.report()
        cell = cells(data)[group, step, X86]
        self.assertEqual((cell["state"], cell["cause"], cell["first"]), ("bad", 1, True))
        self.assertIn(headline, page)
        self.assertNotIn("Every test passed", page)
        return data, page

    def test_a_step(self):
        step = ("Window", "fail", log("Window", "FAIL", ":: [ 10:00:00 ] :: [   FAIL   ] :: No window"))
        data, _ = self.assert_failed(tested(("/tests/program", "failed", [step], {}), conclusion="failure"),
                                     "program", "Window", "“Window” failed")
        self.assertEqual(data["causes"][0]["message"], "No window")

    def test_a_step_whose_program_prints_the_word(self):
        step = ("Window", "fail", log("Window", "FAIL", "RESULT: PASS"))
        self.assert_failed(tested(("/tests/program", "failed", [step], {}), conclusion="failure"),
                           "program", "Window", "“Window” failed")

    def test_a_test_that_ended_without_a_step(self):
        self.assert_failed(tested(PASSED, ("/tests/update", "error", [], {}), conclusion="failure"),
                           "update", "Whole test", "The test “update” failed")

    def test_a_test_whose_steps_all_passed(self):
        self.assert_failed(tested(("/tests/program", "failed", PASSED[2], {}), conclusion="failure"),
                           "program", "Whole test", "The test “program” failed")

    def test_a_run_whose_tests_all_passed(self):
        self.assert_failed(tested(PASSED, conclusion="failure"), "Tests", "Whole machine", "The test run failed")

    def test_the_first_of_two_steps_with_one_name(self):
        steps = [("Window", "fail", log("Window", "FAIL")), ("Window", "pass", log("Window"))]
        self.assert_failed(tested(("/tests/program", "failed", steps, {}), conclusion="failure"),
                           "program", "Window", "“Window” failed")

    def test_a_step_named_build_is_not_the_build(self):
        step = ("Build", "fail", log("Build", "FAIL"))
        _, page = self.assert_failed(tested(("/tests/program", "failed", [step], {}), conclusion="failure"),
                                     "program", "Build", "“Build” failed")
        self.assertNotIn("The package did not build", page)

    def test_the_build_and_then_everything_else(self):
        pull_request = PullRequest()
        pull_request.build(X86, "failure")
        pull_request.test(X86, conclusion="failure")
        data, _ = self.assert_failed(pull_request, "Package", "Build", "The package did not build")
        self.assertEqual(data["causes"][0]["message"], "error: it broke")
        self.assertEqual(len(data["causes"]), 1)
        later = cells(data)["Tests", "Whole machine", X86]
        self.assertEqual((later["cause"], later["first"]), (1, False))

    def test_a_test_and_the_review_are_two_causes(self):
        pull_request = tested(("/tests/program", "failed", [("Window", "fail", log("Window", "FAIL"))], {}), conclusion="failure")
        pull_request.test(X86, ("/review", "failed", [], {"review.json": b'{"issues": [1]}'}), conclusion="failure", job="fedora-review")
        data, page = pull_request.report()
        found = cells(data)
        self.assertEqual([found["program", "Window", X86]["cause"], found["Fedora packaging rules", "fedora-review", X86]["cause"]], [1, 2])
        self.assertIn('<b class="no">1</b>', page)

    def test_the_same_failure_on_two_machines_is_one_cause(self):
        pull_request = PullRequest()
        for target in (X86, ARM):
            arch = target.rsplit("-", 1)[1]
            step = ("Window", "fail", log("Window", "FAIL", f":: [   FAIL   ] :: lib.{arch} is missing"))
            pull_request.test(target, ("/tests/program", "failed", [step], {}), conclusion="failure")
        data, _ = pull_request.report()
        self.assertEqual([len(cause["where"]) for cause in data["causes"]], [2])
        self.assertEqual(cells(data)["program", "Window", ARM]["message"], "lib.aarch64 is missing")


class WhatIsNotAPass(unittest.TestCase):
    def test_everything_passed(self):
        data, page = tested(PASSED).report()
        self.assertEqual({cell["state"] for cell in cells(data).values()}, {"ok"})
        self.assertIn("Everything passed", page)

    def test_a_skipped_step(self):
        step = ("Help", "pass", log("Help", extra=":: [ 10:00:00 ] :: [ WARNING  ] :: SKIP: no such action"))
        data, page = tested(("/tests/program", "passed", [*PASSED[2], step], {})).report()
        self.assertEqual(cells(data)["program", "Help", X86]["text"], "no such action")
        self.assertIn("Skipped: Help, no such action", page)

    def test_a_check_packit_skipped(self):
        data, page = tested(PASSED, conclusion="neutral").report()
        self.assertEqual(cells(data)["Tests", "Whole machine", X86]["state"], "none")
        self.assertIn("Everything that ran passed", page)

    def test_a_review_without_an_answer(self):
        data, _ = tested(("/review", "passed", [], {}), job="fedora-review").report()
        self.assertEqual(cells(data)["Fedora packaging rules", "fedora-review", X86]["state"], "none")

    def test_another_job_is_not_the_review(self):
        data, page = tested(PASSED, job="smoke").report()
        self.assertIn(("program", "Window", X86), cells(data))
        self.assertNotIn("finds no issues", page)


class WhatStopsThePage(unittest.TestCase):
    def test_a_server_that_fails(self):
        pull_request = tested(PASSED)
        pull_request.answers[f"{RUNS}2/results.xml"] = 503
        with self.assertRaises(urllib.error.HTTPError):
            pull_request.report()

    def test_a_result_nobody_knows(self):
        with self.assertRaisesRegex(SystemExit, "Unknown result 'great' in /tests/program/Window"):
            tested(("/tests/program", "passed", [("Window", "great", log("Window"))], {})).report()

    def test_more_checks_than_one_answer_holds(self):
        pull_request = PullRequest()
        for number in range(101):
            pull_request.build(f"fedora-{number}-x86_64")
        with self.assertRaisesRegex(SystemExit, "More than 100 checks"):
            pull_request.report()


class HowItIsPutTogether(unittest.TestCase):
    def test_a_test_with_other_steps_elsewhere_is_listed_once(self):
        pull_request = tested(PASSED, ("/tests/proton", "passed", [("Install", "pass", log("Install"))], {}))
        pull_request.test("fedora-44-x86_64", ("/tests/program", "passed", [*PASSED[2], ("Help", "pass", log("Help"))], {}))
        data, _ = pull_request.report()
        self.assertEqual([group["name"] for group in data["groups"]], ["Package", "program", "proton"])

    def test_two_tests_with_one_last_name(self):
        data, _ = tested(("/a/smoke", "passed", PASSED[2], {}), ("/b/smoke", "passed", PASSED[2], {})).report()
        self.assertEqual([group["name"] for group in data["groups"]], ["Package", "/a/smoke", "/b/smoke"])

    def test_steps_and_pictures_keep_the_running_order(self):
        steps = [("Zoom", "pass", log("Zoom", extra="sent zoom.png")), ("About", "pass", log("About", extra="sent about.png"))]
        data, _ = tested(("/tests/program", "passed", steps, {"about.png": b"1", "zoom.png": b"2"})).report()
        self.assertEqual([step["title"] for step in data["groups"][1]["steps"]], ["Zoom", "About"])
        self.assertEqual([shot["name"] for shot in data["screenshots"]], ["zoom", "about"])

    def test_text_from_outside_stays_text(self):
        evil = "\"'></style><script>x</script>"
        step = ("Window", "fail", log("Window" + evil, "FAIL", ":: [   FAIL   ] :: " + evil))
        pull_request = tested(("/tests/" + evil, "failed", [step], {}), conclusion="failure")
        pull_request.answers[f"{collect.GITHUB}repos/o/r/pulls/1"]["title"] = evil
        _, page = pull_request.report()
        tags = []
        parser = html.parser.HTMLParser()
        parser.handle_starttag = lambda tag, attributes: tags.append(tag)
        parser.feed(page)
        self.assertNotIn("script", tags)
        self.assertIn("&lt;script&gt;", page)


if __name__ == "__main__":
    unittest.main()
