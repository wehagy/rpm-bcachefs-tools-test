#!/usr/bin/env python3
"""render.py IN.json OUT.html: the test report as shelves of machines.

collect.py writes the JSON and explains it.
"""
import json
import re
import sys
from html import escape
from pathlib import Path

# For readers who do not package software
GLOSSARY = {"x86_64": "x86_64 is Intel and AMD", "aarch64": "aarch64 is 64-bit ARM", "ppc64le": "ppc64le is IBM POWER", "s390x": "s390x is IBM Z"}
WORDS = {"ok": "passed", "bad": "failed", "wait": "still running", "none": "not run"}
# one family of drawings. Same 200 by 150 ground, same line, every foot on y=150, every break at the top right.
STAND = '<path class="shade" d="M89 116h22l3 27H86z"/><path class="shade" d="M62 150v-2q0-6 6-6h64q6 0 6 6v2z"/>'
MONITOR = STAND + '<rect class="body" x="20" y="4" width="160" height="112" rx="8"/>'
FLAPS = '<path class="{0}" d="M34 72L10 54l15-15 23 19zM166 72l27-20-14-15-27 21z"/>'
ART = {
    "ok": MONITOR + '<path class="screen" d="M27 11h146v92H27z"/>',
    "bad": '<path class="shade" d="M149 143l2-15 7 5 5-8 5 6 6-3 1 15z"/><path class="shade" d="M124 150v-2q0-6 6-6h64q6 0 6 6v2z"/>'
           '<g transform="translate(-14 18.5) rotate(-12 100 60)">'
           '<path class="body" d="M28 4h110l7 14 12-3 4 14 12-1 7 11v69q0 8-8 8H28q-8 0-8-8V12q0-8 8-8z"/>'
           '<path class="red" d="M27 11h105l8 16 12-3 4 14 12-1 5 9v57H27z"/>'
           '<path class="crack" d="M140 27l-13 15 5 17-13 15M127 42l-17-3M156 38l-5 17 11 14-3 16"/></g>',
    "wait": MONITOR,  # solid, because this machine exists. Dashes are only for what never ran.
    "box": '<path class="kraft2" d="M48 58h104l14 14H34z"/><path class="kraft" d="M34 72h132v78H34z"/><path class="tape" d="M92 58h16l2 14v15H90V72z"/>',
    "boxbad": '<path class="dark" d="M34 72l14-14h104l14 14v36h-62V72z"/>' + FLAPS.format("red2") +
              '<path class="red" d="M34 72h80l7 14 12-3 4 15 13-2 5 12 11-2v44H34z"/><path class="crack" d="M121 86l-9 13 6 13-8 12"/>',
    "boxwait": '<path class="body" d="M48 58h104l14 14v78H34V72z"/><path class="line" d="M34 72h132"/>',
    "none": '<path class="dash" d="M34 72h132v78H34z"/>',
}
# One symbol for each state, the same at every size
SYMBOLS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="ok" viewBox="0 0 20 20"><circle cx="10" cy="10" r="9" fill="currentColor"/><path d="M5.5 10.5l3 3 6-6.5" class="cut"/></symbol>
<symbol id="bad" viewBox="0 0 20 20"><path d="M1 1h18v18H1z" fill="currentColor"/><path d="M6 6l8 8M14 6l-8 8" class="cut"/></symbol>
<symbol id="wait" viewBox="0 0 20 20"><path d="M5 2c0 5 3.6 5.5 3.6 8S5 13 5 18h10c0-5-3.6-5.5-3.6-8S15 7 15 2zM3 2h14M3 18h14" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M6.5 17.5c.3-2.6 2-3.5 3.5-3.5s3.200.9 3.5 3.5z" fill="currentColor"/></symbol>
<symbol id="none" viewBox="0 0 20 20"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="2.5 2.5"/></symbol>
<symbol id="later" viewBox="0 0 20 20"><path d="M2 2h16v16H2zM6.5 6.5l7 7M13.5 6.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.6"/></symbol></svg>"""


def both(words):
    words = list(words)
    return " and ".join([", ".join(words[:-1])] * (len(words) > 1) + words[-1:])


def count(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def mark(state):
    return f'<svg class="mark {state}" aria-hidden="true"><use href="#{state}"/></svg>'


def numbered(n):
    """The first failure of a machine carries the number of its cause."""
    return f'<svg class="mark bad" viewBox="0 0 20 20" aria-hidden="true"><path d="M1 1h18v18H1z" fill="currentColor"/><text class="digit" x="10" y="15">{n}</text></svg>'


def link(url, text, label="", css=""):
    if not re.match(r"https?://", url or ""):
        return f'<span class="{css}">{text}</span>'
    name = f' aria-label="{escape(label)}" title="{escape(label)}"' if label else ""
    return f'<a class="{css}" href="{escape(url)}" target="_blank" rel="noopener"{name}>{text}</a>'


def worst(states):
    return next((s for s in ("bad", "wait", "ok") if s in states), "none")


def what_failed(cause):
    return {"build": "The package did not build", "run": "The test run failed",
            "test": f"The test “{cause['test']}” failed"}.get(cause["kind"], f"“{cause['step']}” failed")


def steps_on(group, machine):
    """The steps of a group that reported on this machine, each with its result there."""
    return [(step, step["cells"][machine]) for step in group["steps"] if machine in step["cells"]]


def outcome(group, machine):
    return worst([cell["state"] for _, cell in steps_on(group, machine)])


def decisive_step(group, machine):
    """The step a mark links to: the last one when all is well, else the first that explains the outcome."""
    state = outcome(group, machine)
    matching = [(step, cell) for step, cell in steps_on(group, machine) if cell["state"] == state]
    return matching[-1 if state == "ok" else 0]


CSS = """:root{--wall:#fff;--paper:#f3f5f6;--ink:#1f2328;--soft:#59636e;--line:#d1d9e0;--shell:#fff;--screen:#1b2a26;--screentext:#d5eadf;
--kraft:#dcc39c;--kraft2:#c7a97c;--tape:#f1e6cf;--krafttext:#2f2110;--red:#bd2419;--red2:#8f170f;--ok:#17693f;--wait:#1d55a5;--link:#174f9c;--badtext:var(--red);
--draw:#2b3138;--shade:#d5dbe1;--dark:#2b2320;--plank:#e9edf0;--ring:#8c959f}
@media(prefers-color-scheme:dark){:root{--wall:#0d1117;--paper:#1a212a;--ink:#e9eef4;--soft:#a0abb8;--line:#3d444d;--shell:#39444a;--screen:#0b1210;--screentext:#bfe0cf;
--kraft:#a58b66;--kraft2:#86704f;--tape:#c9b48f;--krafttext:#140d04;--red:#c93025;--red2:#8d1d15;--ok:#62c793;--wait:#8db8f5;--link:#9cc3fa;--badtext:#ff8a7d;
--draw:#95a1af;--shade:#4b5662;--dark:#120c0a;--plank:#222b35;--ring:#7d8894}}
*{box-sizing:border-box}
body{margin:0;background:var(--wall);color:var(--ink);font:16px/1.45 "Avenir Next","Segoe UI Variable Text","Segoe UI","Adwaita Sans",Cantarell,"Noto Sans",sans-serif;overflow-wrap:anywhere}
main{max-width:1060px;margin:auto;padding:24px 24px 32px}
h1,h2,h3,h4,h5,p,ol,ul,pre{margin:0;padding:0}ol,ul{list-style:none}
h1,h2,.shelf>h3,.face,.plate,.num{font-family:Bahnschrift,"DIN Alternate","Avenir Next","Adwaita Sans",Cantarell,"Noto Sans",sans-serif}
a{color:var(--link);text-underline-offset:3px}
a:focus-visible,summary:focus-visible,pre:focus-visible{outline:3px solid var(--link);outline-offset:2px}
small,.hint,.from,footer,.tally{color:var(--soft);font-size:14px}
pre{font:13px/1.45 ui-monospace,"Cascadia Mono",Menlo,"Adwaita Mono","Noto Sans Mono",monospace;white-space:pre-wrap;max-height:9em;overflow:auto}
.mark{width:16px;height:16px;flex:none}.cut{fill:none;stroke:var(--cut,var(--wall));stroke-width:2.4}
.ok{color:var(--ok)}.bad{color:var(--badtext)}.wait{color:var(--wait)}.none{color:var(--soft)}
/* wider gaps between sections than between shelves. */
main>section{margin-top:40px}h2{font-size:23px;line-height:1.25}

h1{display:flex;align-items:center;gap:12px;font-size:44px;line-height:1.1}h1 .mark{width:38px;height:38px}
.lead{font-size:19px;margin:8px 0 4px;text-wrap:pretty}

.causes{margin-top:10px;display:grid;gap:18px}
.causes>li{display:grid;grid-template-columns:auto 1fr;gap:14px}
.num{align-self:start;background:var(--red);color:#fff;font-weight:700;font-size:20px;line-height:34px;width:34px;text-align:center}
.causes h3{font-size:20px;line-height:1.35;font-weight:600;text-wrap:pretty}.causes pre{margin:6px 0 0;color:var(--soft)}
.later{margin-top:6px;font-size:14px}.later summary{cursor:pointer;color:var(--soft)}.later li{margin:8px 0 0 16px}

/* Shelves. An open machine puts its steps under its own shelf, and nothing else moves. */
.fleet{container-type:inline-size;--side:156px;--max:216px}.fleet.n1,.fleet.n2{--max:248px}
.shelf{display:grid;grid-template-columns:var(--side) minmax(0,1fr);margin-top:24px;--w:min((100cqw - var(--side))/var(--c)*.84,var(--max))}
/* the shelf edge is the label. Release and architectures sit on one line, one straight plank from side to side. */
.shelf>h3,.plate,.gap::after{background:var(--plank);border-top:2px solid var(--draw);min-height:36px;padding:6px 8px;font-size:17px;font-weight:700;line-height:22px}
.shelf>h3{margin-top:calc(var(--w)*.75);align-self:start;padding-left:12px;white-space:nowrap}.plate{text-align:center}
.row{display:grid;grid-template-columns:repeat(var(--c),minmax(0,1fr))}
summary{cursor:pointer}.row summary{list-style:none;display:flex;flex-direction:column}.row summary::-webkit-details-marker{display:none}
.gap{order:1}.gap::before,.gap::after{content:"";display:block}.gap::before{height:calc(var(--w)*.75)}
.row details[open]{grid-column:1/-1}
@supports selector(::details-content){.row details{display:contents}.row summary{order:1}.row details::details-content{order:2;grid-column:1/-1;min-width:0}}
/* the line keeps its weight at every size, and its own colour, so that only a failure is loud. */
.object{position:relative;width:var(--w);aspect-ratio:200/150;margin:0 auto;container-type:inline-size}
.object>svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.object path,.object rect{stroke:var(--draw);stroke-width:2;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.shade{fill:var(--shade)}.dark{fill:var(--dark)}.body{fill:var(--shell)}.screen{fill:var(--screen)}.red{fill:var(--red)}.red2{fill:var(--red2)}.kraft{fill:var(--kraft)}.kraft2{fill:var(--kraft2)}.tape{fill:var(--tape)}
.object .dash{fill:none;stroke:var(--ring);stroke-dasharray:6 5}.object .crack{fill:none;stroke:#fff;stroke-width:1.5;stroke-linecap:round}.line{fill:none}
.face{position:absolute;left:13.5%;top:7.4%;width:73%;height:61.3%;display:flex;flex-direction:column;justify-content:center;align-items:center;line-height:1.1;overflow:hidden;color:#fff}
.face .tick{width:27cqw;height:27cqw;color:var(--screentext);--cut:var(--screen)}
.object>.seal{inset:auto;left:80%;top:62%;width:max(20px,16%);height:auto;aspect-ratio:1;border-radius:50%;background:var(--wall);padding:2px;color:var(--ok)}
.bad .face{left:3%;top:30%;width:50%;transform:rotate(-12deg)}.face .no{font-size:32cqw;line-height:1}
.boxbad .face{left:18%;top:54%;width:42%;height:44%;transform:none}
.box .face{left:17%;top:59%;width:66%;height:40%;color:var(--krafttext)}.face b{font-size:clamp(12px,10.5cqw,22px)}
/* a running machine is on, and shows one block for each part of its run. */
.object.wait path,.object.wait rect,.boxwait path{stroke:var(--wait)}.wait .shade{fill:var(--wall)}.wait .body,.boxwait .body{fill:var(--wall)}
.wait .face,.boxwait .face{color:var(--wait);gap:5cqw}.boxwait .face{top:49%;height:50%}.sand{width:21cqw;height:21cqw}
.blocks{display:flex;flex-wrap:wrap;justify-content:center;gap:2.5cqw;max-width:90%}.blocks i{width:7cqw;height:7cqw;border:max(1.5px,1cqw) solid}.blocks .ok{background:currentColor;color:inherit}.blocks .wait{color:inherit}
.shot{display:block;width:100%;height:100%;background-size:cover;background-position:center}
/* the result itself opens the machine */
.say{padding:8px 10px 10px;flex:1;text-align:center;font-size:15px;line-height:1.4;text-wrap:balance}
.say .mark{width:15px;height:15px;vertical-align:-2px;margin-right:6px}.say u{text-decoration-color:var(--link);text-underline-offset:3px}
.say::after{content:"";display:inline-block;width:7px;height:7px;border:solid var(--link);border-width:0 2px 2px 0;transform:rotate(45deg);margin:0 3px 3px 9px}
details[open] .say::after{transform:rotate(225deg);margin-bottom:-1px}details[open]>summary .say,summary:hover .say{background:var(--paper)}
.panel{background:var(--paper);padding:18px 20px 22px;margin-bottom:8px}.panel h4{font-size:19px}
.steps{columns:2 300px;column-gap:36px}.steps section{break-inside:avoid;padding-top:16px}.steps h5{font-size:15px;margin-bottom:4px}
.steps li{display:flex;gap:10px;padding:3px 0;font-size:15px}.steps li .mark{margin-top:3px}.steps li>span{min-width:0}.steps .mark{--cut:var(--paper)}
.steps em{font-style:normal;font-weight:700}.steps .off{color:var(--soft)}.steps pre{color:var(--ink);margin:3px 0}
.photo{display:inline-block;width:100%;max-width:420px;break-inside:avoid;margin-top:18px;font-size:14px}.photo .shot{height:auto;aspect-ratio:950/600;border:1px solid var(--line);margin-bottom:5px}

.screens{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:18px;margin-top:10px}.screens .shot{height:auto;aspect-ratio:950/600;border:1px solid var(--line);margin-bottom:5px}
.tests{margin-top:8px;border-top:1px solid var(--line)}.tests>li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:20px;align-items:center;padding:16px 0;border-bottom:1px solid var(--line)}
.tests h3{font-size:17px;line-height:1.3}.tally{margin-top:2px}.tally span{display:block}.tally .bad,.tally .wait{font-weight:600}
.spot{display:grid;place-items:center;height:26px}a.spot:hover{background:var(--paper)}footer{margin-top:24px}

@media(max-width:640px){main{padding:16px 14px 24px}h1{font-size:36px}.lead{font-size:17px}
.fleet,.fleet.n1,.fleet.n2{--side:0px}.shelf{grid-template-columns:minmax(0,1fr)}.shelf>h3{margin:0 0 12px;white-space:normal;padding:0;min-height:0;background:none;border:0}.n4 .shelf,.n5 .shelf{--c:2}.causes h3{font-size:18px}
.plate{font-size:15px;padding:6px 2px}.say{font-size:14px;padding:7px 4px 10px}.tests>li{gap:10px}.panel{padding:14px 12px}}
.unseen{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
main>.first{margin-top:20px}.first .causes{margin:0}.rest{margin-top:16px;font-size:16px;text-wrap:pretty}
/* A healthy page is short: small shelves, side by side when they fit */
.calm .shelf{--w:112px}.calm .plate{font-size:15px}.calm .say{font-size:14px;padding:7px 6px 9px}
@media(min-width:800px){.line .wall{display:grid;grid-template-columns:repeat(var(--all),minmax(0,1fr));margin-top:14px}.line .shelf,.line .row{display:contents}
.line .shelf>h3{grid-column:span var(--each);margin:0 0 10px;padding:0;min-height:0;text-align:center;background:none;border:0}.line .row>:first-child:not([open]),.line .row>:first-child>summary{margin-left:12px}}
/* One line for each test, under one header that names the machines */
.lines>li{padding:7px 0;gap:16px}.lines h3{font-weight:600}.strip{display:flex;gap:10px}.strip>div{display:grid;grid-template-columns:repeat(var(--k),var(--w,54px));justify-items:center}
.lines .head{align-items:end;font-size:13px;color:var(--soft);padding:0 0 4px}.head .strip>div>*{line-height:1.3}.head b{grid-column:1/-1;font-size:13px;color:var(--ink)}
.tight{--w:26px}.tight .head .strip span{writing-mode:vertical-rl;transform:rotate(180deg);margin-top:4px}
@media(max-width:760px){.lines{--w:26px}.lines .head .strip span{writing-mode:vertical-rl;transform:rotate(180deg);margin-top:4px}}
@media(max-width:640px){.lines>li{grid-template-columns:minmax(0,1fr);gap:4px}.lines .strip{gap:4px}.lines .head p{display:none}}
.digit{font:700 14px/1 sans-serif;text-anchor:middle;fill:var(--wall)}.mark.later{color:var(--badtext);margin:0}
.key{display:flex;flex-wrap:wrap;gap:2px 18px;margin-bottom:10px}.key .mark{width:14px;height:14px;margin-right:5px;vertical-align:-2px}
@media(pointer:coarse){.lines .spot{width:100%;height:44px}}"""


class Report:
    def __init__(self, data):
        self.d = data
        self.targets = {t["id"]: t for t in data["targets"]}
        self.names = {i: f'{t["release"]} {t["arch"]}' for i, t in self.targets.items()}
        self.screens = {}
        for s in data.get("screenshots", []):
            if re.fullmatch(r"[A-Za-z0-9+/=\s]+", s["png_base64"]):
                self.screens.setdefault(s["target"], []).append(s)
        self.shots = {t: s[0] for t, s in self.screens.items()}  # the face of each machine
        # all the screens are shown from one machine: one that has them all, then the newest stable release, x86_64 first
        self.model = max(self.screens, default=None, key=lambda t: (len(self.screens[t]), "rawhide" not in t, "x86_64" in t, t))
        # the same picture from several machines is stored once
        self.pictures = list(dict.fromkeys("".join(s["png_base64"].split()) for s in [*self.shots.values(), *self.screens.get(self.model, [])]))
        self.picture = {t: self.index(s) for t, s in self.shots.items()}
        self.machines = {i: self.machine(i) for i in self.targets}
        # A shelf is a release. When there is only one architecture, one shelf holds all the releases.
        archs, releases = (list(dict.fromkeys(t[k] for t in data["targets"])) for k in ("arch", "release"))
        shelf, self.tag, self.cols = ("release", "arch", archs) if len(archs) > 1 else ("arch", "release", releases)
        self.shelves = {}
        for i, t in self.targets.items():
            self.shelves.setdefault(t[shelf], {})[t[self.tag]] = i
        k = data["checks"]  # calm: nothing failed and nothing is still running
        self.calm = k["passed"] > 0 and not k["failed"] + k["running"] and {m["state"] for m in self.machines.values()} <= {"ok", "none"}

    def index(self, shot):
        return self.pictures.index("".join(shot["png_base64"].split()))

    def places(self, ids, url=None):
        """Fedora 44 and 45 (x86_64 and aarch64); with url, each architecture links to its log."""
        by_release, same = {}, {}
        for i in (i for i in self.targets if i in ids):
            by_release.setdefault(self.targets[i]["release"], []).append(i)
        for release, tids in by_release.items():
            key = release if url else tuple(self.targets[i]["arch"] for i in tids)
            same.setdefault(key, []).append((release, tids))
        out = []
        for group in same.values():
            names = [name if n == 0 else name.replace("Fedora ", "") for n, (name, _) in enumerate(group)]
            archs = [link(url[i], escape(self.targets[i]["arch"]), f"Log from {self.names[i]}") if url else escape(self.targets[i]["arch"]) for i in group[0][1]]
            out.append(f"{escape(both(names))} ({both(archs)})")
        return both(out)

    def title(self, g):
        return g["summary"] or {"build": "The package builds", "review": "fedora-review finds no issues in the package"}.get(g["kind"], g["name"])

    def machine(self, tid):
        """What this machine is (a computer, or a box when nothing but the build ran) and how it ended."""
        groups = [g for g in self.d["groups"] if steps_on(g, tid)]
        parts = [outcome(g, tid) for g in groups]
        state = worst(parts)
        # a test whose every step was skipped here did not pass here
        all_tests = [g for g in groups if g["kind"] == "test"]
        tests = [g for g in all_tests if outcome(g, tid) != "none"]
        skipped = len(all_tests) - len(tests)
        say = {"bad": self.say_failed, "wait": self.say_running, "ok": self.say_passed, "none": self.say_nothing}[state](tid, groups, tests)
        if skipped:
            say += f'. {count(skipped, "test")} skipped'
        only_built = not tests and state != "none"
        art = {"ok": "box", "bad": "boxbad", "wait": "boxwait"}[state] if only_built else state
        return {"state": state, "art": art, "say": say, "tests": tests, "skipped": skipped, "parts": parts}

    def say_failed(self, tid, groups, tests):
        step, cell = self.first_failure(tid)
        cause = self.d["causes"][cell["cause"] - 1]
        if cause["kind"] == "build":
            return "Did not build"
        return f'First failed at “{step["title"]}”' if cause["kind"] == "step" else what_failed(cause)

    def first_failure(self, tid):
        failures = [(step, cell) for g in self.d["groups"] for step, cell in steps_on(g, tid) if cell["state"] == "bad"]
        return next(((step, cell) for step, cell in failures if cell["first"]), failures[0])

    def say_running(self, tid, groups, tests):
        short = {"build": "the build", "review": "fedora-review"}
        running = list(dict.fromkeys(short.get(g["kind"], g["name"]) for g in groups
                                     if any(cell["state"] == "wait" for _, cell in steps_on(g, tid))))
        if len(running) > 4:
            running = running[:3] + [f"and {len(running) - 3} more"]
        passed = sum(outcome(g, tid) == "ok" for g in tests)
        return (f'{count(passed, "test")} passed. ' if passed else "") + "Running: " + ", ".join(running)

    def say_passed(self, tid, groups, tests):
        if not tests:
            return "Built, not tested here"
        review = " and fedora-review" if any(g["kind"] == "review" for g in groups) else ""
        return f'{count(len(tests), "test")}{review} passed'

    def say_nothing(self, tid, groups, tests):
        return "Nothing ran here"

    def sign(self, cell):
        if cell["state"] != "bad":
            return mark(cell["state"])
        return numbered(cell["cause"]) if cell["first"] else mark("later")

    def word(self, cell):
        if cell["state"] == "ok":
            return '<span class="unseen">passed</span>'
        if cell["state"] != "bad":
            return WORDS[cell["state"]]
        return f'failed first, cause {cell["cause"]}' if cell["first"] else "failed later"

    def face(self, tid):
        m, body = self.machines[tid], ""
        if m["state"] == "bad":
            body = f'<b class="no">{self.first_failure(tid)[1]["cause"]}</b>'
        elif m["art"] == "box":
            body = "<b>Only built</b>"
        elif m["art"] == "ok" and tid in self.shots:
            body = f'<i class="shot shot{self.picture[tid]}"></i>'
        elif m["art"] == "ok":
            body = '<svg class="tick"><use href="#ok"/></svg>'
        elif m["state"] == "wait":
            body = f'<svg class="sand"><use href="#wait"/></svg><div class="blocks">{"".join(f"<i class={s}></i>" for s in m["parts"])}</div>'
        seal = '<svg class="seal"><use href="#ok"/></svg>' if 'class="shot' in body else ""
        return f'<div class="object {m["art"]}" aria-hidden="true"><svg viewBox="0 0 200 150">{ART[m["art"]]}</svg><div class="face">{body}</div>{seal}</div>'

    def panel(self, tid):
        """How far this machine got: each step in order, each one a link to its log."""
        out, absent = [], []
        for g in self.d["groups"]:
            title = escape(self.title(g))
            if not any(tid in s["cells"] for s in g["steps"]):
                absent.append(title)
                continue
            rows = ""
            for s in g["steps"]:
                c, name = s["cells"].get(tid), escape(s["title"])
                if not c:
                    rows += f'<li class="off">{mark("none")}<span>{name} <small>{"not run so far" if self.machines[tid]["state"] == "wait" else "not run here"}</small></span></li>'
                    continue
                note = "" if c["state"] == "wait" else f' <small>{escape(c["text"])}</small>'
                label = f'Log of {s["title"]} on {self.names[tid]}'
                message = f'<pre tabindex="0">{escape(c["message"])}</pre>' if c["state"] == "bad" else ""
                rows += (f'<li class="{c["state"]}">{self.sign(c)}<span>{link(c["log"], name, label)} <em>{self.word(c)}</em>'
                         f'{note}{message}</span></li>')
            out.append(f"<section><h5>{title}</h5><ol>{rows}</ol></section>")
        if absent:
            rows = "".join(f'<li class="off">{mark("none")}<span>{a}</span></li>' for a in absent)
            out.append(f'<section><h5>Not run on this machine</h5><ul>{rows}</ul></section>')
        shot = ""
        if tid in self.shots:
            pic = f'<i class="shot shot{self.picture[tid]}"></i>Open the screenshot'
            shot = link(self.shots[tid]["link"], pic, f"Open the screenshot from {self.names[tid]}", "photo")
            more = [link(s["link"], escape(self.caption(s)), f"Screenshot of {self.caption(s)} on {self.names[tid]}") for s in self.screens[tid][1:]]
            shot += f"<p>Other screens: {both(more)}</p>" if more else ""
        return f'<div class="panel"><h4>{escape(self.names[tid])}</h4><div class="steps">{shot}{"".join(out)}</div></div>'

    def caption(self, shot):
        return shot.get("name", "window").replace("-", " ").capitalize()

    def gallery(self):
        """Every screen once, large enough to see a missing icon or broken text."""
        shots = self.screens.get(self.model, [])
        if len(shots) < 2:
            return ""
        items = "".join("<li>" + link(s["link"], f'<i class="shot shot{self.index(s)}"></i>{escape(self.caption(s))}', f"Open the screenshot of {self.caption(s)}") + "</li>" for s in shots)
        others = " Open another machine to see its screens." if len(self.screens) > 1 else ""
        return f'<section><h2>The screens</h2><p class="hint">From {escape(self.names[self.model])}.{others}</p><ul class="screens">{items}</ul></section>'

    def shelf(self, number, name, row):
        cells = ""
        for col in self.cols:
            if col not in row:
                cells += '<div class="gap"></div>'
                continue
            tid = row[col]
            m = self.machines[tid]
            cells += (f'<details name="shelf{0 if self.calm else number}"><summary>{self.face(tid)}<b class="plate"><span class="unseen">{escape(name)} </span>{escape(col)}</b>'
                      f'<span class="say">{mark(m["state"] if m["art"] != "box" else "none")}<u>{escape(m["say"])}</u></span></summary>{self.panel(tid)}</details>')
        return f'<section class="shelf"><h3>{escape(name)}</h3><div class="row">{cells}</div></section>'

    def verdict(self):
        """The headline, and the counts that come after the causes when something broke."""
        k, causes = self.d["checks"], len(self.d["causes"])
        n = {s: sum(m["state"] == s for m in self.machines.values()) for s in WORDS}
        fine = [i for i, m in self.machines.items() if m["state"] == "ok" and m["tests"]]
        boxes = [i for i, m in self.machines.items() if m["art"] == "box"]
        said, skipped = [], any(m["skipped"] for m in self.machines.values())
        if n["bad"] or k["failed"]:
            state, head = "bad", {0: "Something broke", 1: "One thing broke", 2: "Two things broke", 3: "Three things broke"}.get(causes, f"{causes} things broke")
            said.append(f'{k["failed"]} of {count(k["total"], "check")} failed.')
            if fine:
                said.append(f"Every test {'that ran ' * skipped}passed on {self.places(fine)}.")
        elif n["wait"] or k["running"]:
            state, head = "wait", "Still running"
            said.append(f'Nothing has failed so far. {k["passed"]} of {count(k["total"], "check")} passed, {k["running"]} still running.')
        elif n["ok"]:
            state, head = "ok", "Everything that ran passed" if boxes or skipped else "Everything passed"
            said.append(f'{k["passed"]} of {count(k["total"], "check")} passed.' + (f" Tests ran on {self.places(fine)}." if fine else ""))
        else:
            state, head = "none", "No results yet"
        if boxes:
            said.append(f"Only the build ran on {self.places(boxes)}.")
        if state == "bad" and n["wait"]:
            said.append(f'{count(n["wait"], "machine")} still running.')
        title, said = f'<h1 class="{state}">{mark(state)}{head}</h1>', " ".join(said)
        return (title, said) if causes else (f'{title}<p class="lead">{said}</p>', "")

    def causes(self, rest):
        items = ""
        for n, c in enumerate(self.d["causes"], 1):
            where = self.places([w["target"] for w in c["where"]], {w["target"]: w["log"] for w in c["where"]})
            later = c["also_failed_later"]
            also = "".join(f'<li>{escape(f["test"])}: {escape(f["step"])}<pre tabindex="0">{escape(f["message"])}</pre></li>' for f in later)
            also = f'<details class="later"><summary>{count(len(later), "more step")} failed later on the same {"machines" if len(c["where"]) > 1 else "machine"}</summary><ul>{also}</ul></details>' if later else ""
            items += f'<li><span class="num">{n}</span><div><h3>{escape(what_failed(c))} on {where}.</h3><pre tabindex="0">{escape(c["message"])}</pre>{also}</div></li>'
        return (f'<section class="first"><h2 class="unseen">What broke</h2><ol class="causes">{items}</ol>'
                f'<p class="rest">{rest}</p><p class="hint">Each underlined architecture opens its log.</p></section>') if items else ""

    def tested(self):
        """One line for each test: what there is to say about it, and one mark for each machine."""
        tight = len(self.shelves) * len(self.cols) > 9
        rows = "".join(
            f'<li><div><h3>{escape(self.title(g))}</h3><p class="tally">{"".join(self.remarks(g))}</p></div>'
            f'<div class="strip">{self.strip(g)}</div></li>' for g in self.d["groups"])
        return (f'<section><h2>What was tested</h2><p class="hint key"><span>Each mark opens its log.</span>{self.legend()}</p>'
                f'<ul class="tests lines{" tight" if tight else ""}" style="--k:{len(self.cols)}">'
                f'<li class="head"><p></p><div class="strip">{self.strip_head(tight)}</div></li>{rows}</ul></section>')

    def strip_head(self, tight):
        html = ""
        for name, row in self.shelves.items():
            shelf_name = name.replace("Fedora ", "") if tight else name
            columns = "".join(f'<span>{escape(col.replace("Fedora ", "")) if col in row else ""}</span>' for col in self.cols)
            html += f"<div><b>{escape(shelf_name)}</b>{columns}</div>"
        return html

    def strip(self, group):
        return "".join("<div>" + "".join(self.spot(group, row.get(col)) for col in self.cols) + "</div>"
                       for row in self.shelves.values())

    def spot(self, group, tid):
        """The mark of one test on one machine; tid is None where the shelf has no such machine."""
        if tid is None:
            return "<span></span>"
        if not steps_on(group, tid):
            label = f"{escape(self.names[tid])}: not run"
            return f'<span class="spot" role="img" aria-label="{label}" title="{label}">{mark("none")}</span>'
        step, cell = decisive_step(group, tid)
        word = self.word(cell) if cell["state"] == "bad" else WORDS[cell["state"]]
        return link(cell["log"], self.sign(cell), f'{self.names[tid]}: {word}. Log of {step["title"]}', "spot")

    def machines_with(self, group, state):
        on_shelves = [row[col] for row in self.shelves.values() for col in self.cols if col in row]
        return [tid for tid in on_shelves if outcome(group, tid) == state]

    def remarks(self, group):
        not_run, running = self.machines_with(group, "none"), self.machines_with(group, "wait")
        said = self.say_failures(group) + self.say_skips(group) + self.say_gaps(group)
        if running:
            said.append(f'<span class="wait">Still running on {self.places(running)}</span>')
        if not_run and not said:
            said.append(f'<span>Ran on {len(self.targets) - len(not_run)} of {count(len(self.targets), "machine")}</span>')
        return said

    def say_failures(self, group):
        """Own failures first, then those that only followed an earlier one, by cause and step."""
        failures = {}
        for tid in self.machines_with(group, "bad"):
            step, cell = decisive_step(group, tid)
            followed = 0 if cell["first"] else cell["cause"]
            failures.setdefault((followed, group["steps"].index(step) + 1), []).append(tid)
        said, steps = [], len(group["steps"])
        for (followed, number), tids in sorted(failures.items()):
            # the steps after it did not prove anything there, so the reader must know how far the test got
            where = f" at step {number} of {steps}," if steps > 1 else ""
            if followed:
                comma = "," if where else ""
                said.append(f"<span>Failed later{comma}{where} on {self.places(tids)}</span>")
            else:
                said.append(f'<span class="bad">Failed{where} on {self.places(tids)}</span>')
        return said

    def say_skips(self, group):
        """Says where, unless every machine skipped it."""
        skips = {}
        for step in group["steps"]:
            for tid, cell in step["cells"].items():
                if cell["state"] == "none":
                    skips.setdefault((step["title"], cell["text"], len(step["cells"])), []).append(tid)
        said = []
        for (title, reason, total), tids in sorted(skips.items()):
            where = "" if len(tids) == total else f" on {self.places(tids)}"
            said.append(f"<span>Skipped{where}: {escape(title)}, {escape(reason)}</span>")
        return said

    def say_gaps(self, group):
        """A green mark must not hide a step that never ran on that machine."""
        gaps = {}
        for tid in self.machines_with(group, "ok"):
            missing = tuple(step["title"] for step in group["steps"] if tid not in step["cells"])
            if missing:
                gaps.setdefault(missing, []).append(tid)
        said = []
        for missing, tids in gaps.items():
            what = both(f"“{escape(t)}”" for t in missing) if len(missing) < 4 else f'{len(missing)} of {len(group["steps"])} steps'
            said.append(f"<span>Not run on {self.places(tids)}: {what}</span>")
        return said

    def legend(self):
        """Explains only the marks that are on the page."""
        groups = self.d["groups"]
        failures = {decisive_step(g, tid)[1]["first"] for g in groups for tid in self.machines_with(g, "bad")}
        key = ""
        if True in failures:
            key += f"<span>{numbered(1)}first failure on that machine, numbered as at the top</span>"
        if False in failures:
            key += f'<span>{mark("later")}failed later on the same machine</span>'
        if any(self.machines_with(g, "none") for g in groups):
            key += f'<span>{mark("none")}did not run there</span>'
        return key

    def page(self):
        d = self.d
        css = CSS
        css += "".join(f'.shot{n}{{background-image:url("data:image/png;base64,{p}")}}' for n, p in enumerate(self.pictures))
        shelves = "".join(self.shelf(n, name, row) for n, (name, row) in enumerate(self.shelves.items()))
        blocks = " On a running machine, each block is one part of the run, filled when it is done." if 'class="blocks"' in shelves else ""
        pr = link(d["url"], f'{escape(d["repo"])} pull request {escape(str(d["pr"]))}')
        places = len(self.shelves) * len(self.cols)
        calm = " calm" * self.calm + " line" * (self.calm and places <= 9)
        fleet = (f'<section class="fleet n{min(len(self.cols), 5)}{calm}" style="--c:{min(len(self.cols), 4)};--each:{len(self.cols)};--all:{places}"><h2>The machines</h2>'
                 f'<p class="hint">Open a machine to see every step and its log.{blocks}</p><div class="wall">{shelves}</div></section>')
        # when nothing is wrong, what was tested matters more than where
        body = self.tested() + self.gallery() + fleet if self.calm else fleet + self.tested() + self.gallery()
        known = [GLOSSARY[a] for a in dict.fromkeys(t["arch"] for t in d["targets"]) if a in GLOSSARY]
        known += ["rawhide is the Fedora in development"] * any("rawhide" in t["release"] for t in d["targets"])
        words = "<p>A check is one build, one run of all the tests or one fedora-review, on one machine.</p>" + (f"<p>{both(known)}.</p>" if known else "")
        still = " This page does not update by itself." if d["checks"]["running"] or any(m["state"] == "wait" for m in self.machines.values()) else ""
        headline, rest = self.verdict()
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{escape(d["repo"])} {escape(str(d["pr"]))} test report</title><style>{css}</style></head><body>{SYMBOLS}<main>
<header>{headline}<p class="hint">Commit {escape(d["commit"][:10])}, as of {escape(d["generated"])}.{still}</p></header>{self.causes(rest)}
{body}<footer><p class="from">{pr}. {escape(d["title"])}</p>{words}</footer></main></body></html>"""


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(Report(json.loads(Path(sys.argv[1]).read_text())).page())
