"""A pull request made of answers in memory, in the form GitHub, Packit and Testing Farm give them."""
import io
import json
import pathlib
import sys
import urllib.error
from unittest import mock
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import collect
import render

COMMIT = "a" * 40
REPO = f"{collect.GITHUB}repos/o/r"
RUNS = "https://artifacts.example/"


def log(title, result="PASS", extra=""):
    """A step of a beakerlib test, as its log tells it."""
    return f"::   {title}\n{extra}\n::   Duration: 3s\n::   RESULT: {result} ({title})\n"


class PullRequest:
    def __init__(self, title="Title"):
        self.checks, self.answers = [], {
            f"{REPO}/pulls/1": {"head": {"sha": COMMIT}, "title": title, "html_url": "https://github.com/o/r/pull/1"}}

    def check(self, name, conclusion, page):
        number = len(self.checks) + 1
        self.checks.append({
            "name": name, "app": {"slug": "packit-as-a-service"}, "conclusion": conclusion,
            "status": "completed" if conclusion else "in_progress",
            "details_url": f"https://dashboard.packit.dev/jobs/{page}/{number}"})
        return number

    def build(self, target, conclusion="success", log_text="error: it broke"):
        number = self.check(f"rpm-build:{target}", conclusion, "copr")
        self.answers[f"{collect.PACKIT}copr-builds/{number}"] = {
            "build_start_time": 1, "build_finished_time": 100, "web_url": "https://copr.example/build",
            "build_logs_url": f"{RUNS}{number}/build.log"}
        self.answers[f"{RUNS}{number}/build.log"] = log_text.encode()

    def test(self, target, *tests, conclusion="success", job=""):
        """Each test is (name, result, [(step, result, log), ...], {file: content})."""
        number = self.check(f"testing-farm:{target}{job and ':' + job}", conclusion, "testing-farm")
        self.answers[f"{collect.PACKIT}testing-farm/{number}"] = {"web_url": f"{RUNS}{number}"}
        xml = ""
        for name, result, steps, files in tests:
            place = f"{RUNS}{number}{name}"
            logs = "".join(self.file(f"{place}/{file}", file, content) for file, content in files.items())
            subresults = "".join(
                f"<subresult name={quoteattr('/' + step)} result={quoteattr(ended)}><logs>"
                f"{self.file(f'{place}/{n}/output.txt', 'output.txt', text.encode())}</logs></subresult>"
                for n, (step, ended, text) in enumerate(steps))
            whole = self.file(f"{place}/output.txt", "testout.log", b"")
            xml += f"<testcase name={quoteattr(name)} result={quoteattr(result)}><logs>{logs}{whole}</logs><subresults>{subresults}</subresults></testcase>"
        self.answers[f"{RUNS}{number}/results.xml"] = f"<testsuites>{xml}</testsuites>".encode()

    def file(self, url, name, content):
        self.answers[url] = content
        return f"<log href={quoteattr(url)} name={quoteattr(name)}/>"

    def open(self, request, timeout=None):
        url = request.full_url
        if "/check-runs?" in url:
            answer = {"total_count": len(self.checks), "check_runs": self.checks[:100]}
        else:
            answer = self.answers.get(url, 404)
        if isinstance(answer, int):
            raise urllib.error.HTTPError(url, answer, "", {}, None)
        return io.BytesIO(answer if isinstance(answer, bytes) else json.dumps(answer).encode())

    def report(self):
        """The data and the page, as the action makes them."""
        with mock.patch("urllib.request.urlopen", self.open), mock.patch("time.sleep"):
            data = json.loads(json.dumps(collect.report("o/r", 1)))
        return data, render.Report(data).page()
