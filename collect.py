#!/usr/bin/env python3
"""Collects the Packit builds and tests of a pull request into one JSON file.

    collect.py OWNER/REPO PULL_REQUEST OUTPUT.json    (public data only; GH_TOKEN is optional)

An answer that cannot be read or understood stops the program: the pull request keeps
its previous page, which is better than a wrong one.

The JSON is all that render.py knows:
    targets   the machines, in the order to show them: id, release, arch
    groups    the build, each test and the review. Its steps have one cell for each
              machine where they ran: state (ok, bad, wait or none), text and log.
              A bad cell also has message, cause (the number of its cause) and
              first (whether it is the failure that gave the cause its name)
    causes    equal first failures, with the machines they happened on. The kind is
              build, run, test, step or review: what failed
"""
import base64
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import NamedTuple

GITHUB = "https://api.github.com/"
PACKIT = "https://prod.packit.dev/api/"
REVIEW = "fedora-review"  # the identifier of the Packit job that runs it
MESSAGE_LIMIT = 160
# What tmt says of a step and Testing Farm of a test. A warning is a failed setup.
STATES = {
    "pass": "ok", "passed": "ok", "info": "ok",
    "fail": "bad", "failed": "bad", "error": "bad", "warn": "bad", "needs_inspection": "bad",
    "skip": "none", "skipped": "none", "not_applicable": "none",
}


class Check(NamedTuple):
    kind: str  # build, test or review
    target: str
    job: str  # the identifier in packit.yaml, often empty
    state: str
    url: str

    @property
    def number(self):
        return self.url.rsplit("/", 1)[1]


@dataclass
class Result:
    """What one step did on one machine."""
    kind: str  # build, run, test, step or review
    group: str
    step: str
    target: str
    state: str
    text: str
    log: str
    message: str = "failed"


@dataclass
class Findings:
    """Everything one check has to show."""
    results: list = field(default_factory=list)
    screenshots: list = field(default_factory=list)


# Reading

def get(url):
    """The content of an address, or None when there is nothing there."""
    if not url.startswith("https://"):
        raise ValueError(f"not an https address: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "packit-test-report"})
    if url.startswith(GITHUB) and os.environ.get("GH_TOKEN"):
        # unredirected: it never follows a redirect to another server
        request.add_unredirected_header("Authorization", f"Bearer {os.environ['GH_TOKEN']}")
    for wait in (5, 20, None):
        try:
            return urllib.request.urlopen(request, timeout=60).read()
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                return None
            if wait is None or error.code < 500 and error.code != 429:
                raise
        except OSError:
            if wait is None:
                raise
        time.sleep(wait)


def get_json(url):
    body = get(url)
    if body is None:
        sys.exit(f"Not found: {url}")
    return json.loads(body)


def get_text(url):
    """The text of a log, or an empty one when it was not kept."""
    body = get(url) or b""
    return (gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body).decode(errors="replace")


def find(pattern, text, default=""):
    match = re.search(pattern, text, re.M)
    return match[1].strip() if match else default


def duration(seconds):
    return f"{seconds} s" if seconds < 90 else f"{round(seconds / 60)} min"


def file_name(url):
    return url.rsplit("/", 1)[-1]


def known_state(result, where):
    if result not in STATES:
        sys.exit(f"Unknown result {result!r} in {where}")
    return STATES[result]


def read_checks(repo, commit):
    """Packit's builds and tests: the other checks have nothing to show here."""
    answer = get_json(f"{GITHUB}repos/{repo}/commits/{commit}/check-runs?per_page=100&filter=latest")
    if answer["total_count"] > 100:
        sys.exit("More than 100 checks, and only the first 100 were read")
    checks = []
    for check in answer["check_runs"]:
        packit_kind, target, job = (check["name"].split(":") + ["", ""])[:3]
        kind = {"rpm-build": "build", "testing-farm": "review" if job == REVIEW else "test"}.get(packit_kind)
        if check["app"]["slug"] != "packit-as-a-service" or not kind or "-" not in target:
            continue
        ended = {"success": "ok", "neutral": "none", "skipped": "none"}.get(check["conclusion"], "bad")
        checks.append(Check(kind, target, job, ended if check["status"] == "completed" else "wait", check["details_url"]))
    # the order of the causes and of the steps: the newest stable Fedora on x86_64 has the most to say
    order = {"build": 0, "test": 1, "review": 2}
    return sorted(checks, key=lambda c: (order[c.kind], c.job, "x86_64" not in c.target, "rawhide" in c.target, c.target))


def read_check(check):
    if check.state in ("wait", "none"):
        return Findings([whole_check(check, "running" if check.state == "wait" else "skipped by Packit", check.url)])
    return {"build": read_build, "test": read_tests, "review": read_review}[check.kind](check)


def whole_check(check, text, log, **more):
    """One result for a check that has no steps to tell."""
    kind, group, step = {
        "build": ("build", "Package", "Build"),
        "test": ("run", "Tests", "Whole machine"),
        "review": ("review", "Fedora packaging rules", REVIEW),
    }[check.kind]
    return Result(kind, group, step, check.target, **{"state": check.state, "text": text, "log": log, **more})


def read_build(check):
    build = get_json(f"{PACKIT}copr-builds/{check.number}")
    seconds = (build["build_finished_time"] or 0) - (build["build_start_time"] or 0)
    text = duration(seconds) if seconds > 0 else ""
    page = build["web_url"] or check.url
    if check.state == "ok":
        return Findings([whole_check(check, text, page)])
    log = build["build_logs_url"]
    return Findings([whole_check(check, text, log or page, message=why_not_built(get_text(log)) if log else "failed")])


def why_not_built(log):
    """The line that says it best: a failed test of a Rust program, or the first error of rpmbuild."""
    failed = find(r"^(test .+ FAILED)$", log) or find(r"^(error: .+)", log)
    return failed[:MESSAGE_LIMIT] or "failed"


def read_run(check):
    """The page of a Testing Farm run and its tests; no tests when it ended before the first one."""
    run = None
    if "/testing-farm/" in check.url:
        run = get_json(f"{PACKIT}testing-farm/{check.number}")["web_url"]
    xml = get(f"{run.rstrip('/')}/results.xml") if run else None
    # ElementTree reads no external entity, and expat stops the ones that grow without end
    return run or check.url, list(ElementTree.fromstring(xml).iter("testcase")) if xml else []


def log_links(element):
    """Every log once, where it was last mentioned: there they are in running order."""
    links = [log.get("href") for log in element.iter("log")]
    return list(dict.fromkeys(links[::-1]))[::-1]


def read_review(check):
    page, tests = read_run(check)
    files = {file_name(link): link for test in tests for link in log_links(test)}
    log = files.get("review.txt", page)
    answer = get(files["review.json"]) if "review.json" in files else None
    if answer is None:
        # a check that passed without its answer proved nothing
        state = "bad" if check.state == "bad" else "none"
        return Findings([whole_check(check, "did not finish", log, state=state, message="did not finish")])
    issues = len(json.loads(answer).get("issues") or [])
    text = f"{issues} issue" + ("" if issues == 1 else "s")
    return Findings([whole_check(check, text, log, message=text)])


def read_tests(check):
    page, tests = read_run(check)
    found = Findings()
    for test in tests:
        steps, told = read_steps(test, check.target)
        found.results += steps
        pictures = [link for link in log_links(test) if link.endswith(".png")]
        # the steps name their pictures, so their logs tell the order
        pictures.sort(key=lambda link: told.find(file_name(link)) if file_name(link) in told else len(told))
        found.screenshots += [{"target": check.target, "name": file_name(link)[:-4], "link": link,
                               "png_base64": base64.b64encode(get(link) or b"").decode()} for link in pictures]
    if check.state == "bad" and not any(result.state == "bad" for result in found.results):
        found.results.append(whole_check(check, "failed", page))
    elif not found.results:
        found.results.append(whole_check(check, "", page))
    return found


def read_steps(test, target):
    """The steps of one test and the text of their logs."""
    name = test.get("name")
    results, told = [], ""
    for step in test.iter("subresult"):
        link = next(iter(log_links(step)), "")
        log = get_text(link) if link else ""
        told += log
        state = known_state(step.get("result"), f"{name}{step.get('name')}")
        title = re.sub(r"\.fc\d+$", "", find(r"^::   (.+)$", log) or step.get("name").strip("/").replace("-", " "))
        if state == "ok" and title in ("Setup", "Cleanup"):
            continue
        text = duration(int(find(r"Duration: (\d+)s", log, "0")))
        skipped = find(r":: SKIP: (.+)", log)
        if state == "ok" and skipped:  # it did not prove anything, so it is not a pass
            state, text = "none", skipped
        message = find(r"\[   FAIL   \] :: (.+)", log)[:MESSAGE_LIMIT] or "failed"
        results.append(Result("step", name, title, target, state, text, link, message))
    state = known_state(test.get("result"), name)
    if not results or state == "bad" and not any(result.state == "bad" for result in results):
        # a crash, a time limit or a check of tmt: the test ended without a step that says so
        log = test.find(".//log[@name='testout.log']")
        results.append(Result("test", name, "Whole test", target, state, "", "" if log is None else log.get("href"),
                              "No step of this test says why: see its whole log"))
    return results, told


def read_summaries(repo, commit):
    """The sentence each test already has in tests/main.fmf."""
    fmf = get(f"https://raw.githubusercontent.com/{repo}/{commit}/tests/main.fmf") or b""
    return dict(re.findall(r"^/([\w-]+):\n(?:  .*\n)*?  summary: (.+)", fmf.decode(errors="replace"), re.M))


# Putting together

def find_causes(findings):
    """Equal first failures are one cause; what failed after the first one follows from it."""
    chains, unbuilt = [], {}
    for found in findings:
        failures = [result for result in found.results if result.state == "bad"]
        if not failures:
            continue
        target = failures[0].target
        if target in unbuilt:  # nothing can work there without the package
            unbuilt[target] += failures
            continue
        chains.append(failures)
        if failures[0].kind == "build":
            unbuilt[target] = failures
    causes, cause_of = {}, {}
    for first, *later in chains:
        arch = first.target.rsplit("-", 1)[1]

        def describe(result):
            return {"test": short(result.group), "step": result.step, "message": result.message.replace(arch, "<arch>")}
        cause = causes.setdefault((first.kind, *describe(first).values()), {
            "kind": first.kind, **describe(first), "message": first.message, "where": [], "also_failed_later": []})
        cause["where"].append({"target": first.target, "log": first.log})
        cause["also_failed_later"] += [x for x in map(describe, later) if x not in cause["also_failed_later"]]
        number = list(causes.values()).index(cause) + 1
        for result in (first, *later):
            cause_of[id(result)] = {"cause": number, "first": result is first, "message": result.message}
    return list(causes.values()), cause_of


def short(group):
    return group.rsplit("/", 1)[-1]


def group_results(results, targets, summaries, cause_of):
    """One group for the build, one for each test and one for the review, in that order."""
    kinds = {"build": "build", "review": "review"}  # the rest is a test
    groups = {}
    for result in results:
        group = groups.setdefault((kinds.get(result.kind, "test"), result.group), {})
        cells = group.setdefault(result.step, {})
        known = cells.get(result.target)
        if known is None or known["state"] != "bad":  # of two results in one place, the failure stays
            cells[result.target] = {"state": result.state, "text": result.text, "log": result.log, **cause_of.get(id(result), {})}
    names = [short(name) for _, name in groups]
    return [{
        "name": short(name) if names.count(short(name)) == 1 else name,
        "summary": summaries.get(short(name), "") if kind == "test" else "",
        "kind": kind,
        "steps": [{"title": title, "cells": {t: cells[t] for t in targets if t in cells}} for title, cells in steps.items()],
    } for (kind, name), steps in sorted(groups.items(), key=lambda item: ("build", "test", "review").index(item[0][0]))]


def describe_target(target):
    release, arch = target.rsplit("-", 1)
    return {"id": target, "release": release.replace("fedora-", "Fedora "), "arch": arch}


def report(repo, number):
    pull_request = get_json(f"{GITHUB}repos/{repo}/pulls/{number}")
    commit = pull_request["head"]["sha"]
    checks = read_checks(repo, commit)
    if not checks:
        sys.exit("No Packit builds or tests in this pull request yet")
    with ThreadPoolExecutor(6) as pool:
        findings = list(pool.map(read_check, checks))
    targets = sorted({check.target for check in checks},
                     key=lambda t: ("rawhide" in t, t.rsplit("-", 1)[0], not t.endswith("-x86_64"), t))
    causes, cause_of = find_causes(findings)
    states = [check.state for check in checks]
    return {
        "repo": repo, "pr": number, "title": pull_request["title"], "url": pull_request["html_url"], "commit": commit,
        "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "checks": {"total": len(checks), "passed": states.count("ok"), "failed": states.count("bad"), "running": states.count("wait")},
        "targets": [describe_target(target) for target in targets],
        "groups": group_results([r for found in findings for r in found.results], targets, read_summaries(repo, commit), cause_of),
        "causes": causes,
        "screenshots": sorted((shot for found in findings for shot in found.screenshots), key=lambda shot: targets.index(shot["target"])),
    }


if __name__ == "__main__":
    data = report(sys.argv[1], int(sys.argv[2]))
    with open(sys.argv[3], "w") as output:
        json.dump(data, output, indent=1)
    print(data["checks"], [(group["name"], len(group["steps"])) for group in data["groups"]],
          len(data["causes"]), "causes,", len(data["screenshots"]), "screenshots")
