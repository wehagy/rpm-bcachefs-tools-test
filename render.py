#!/usr/bin/env python3
"""render.py IN.json OUT.html: the test report as shelves of machines."""
import json
import re
import sys
from html import escape
from pathlib import Path

WORDS = {"ok": "passed", "bad": "failed", "wait": "still running", "none": "not run"}
MONITOR = '<path class="ink" d="M90 110h20v26h28v9H62v-9h28z"/><rect class="body" x="18" y="3" width="164" height="110" rx="5"/>'
# One drawing for each state, all on the same 200 by 150 ground. The outline alone tells them apart.
ART = {
    "ok": MONITOR + '<path class="screen" d="M25 10h150v95H25z"/>',
    "wait": MONITOR.replace('class="body"', 'class="body dash"') + '<path class="hour" d="M84 30h32M84 86h32M88 30c0 18 24 20 24 28s-24 10-24 28M112 30c0 18-24 20-24 28s24 10 24 28"/>',
    "bad": '<path class="ink" d="M122 141h62v8h-62zM158 141l10-17 10 5-7 12z"/><g transform="translate(0 25) rotate(-9 100 58)">'
           '<path class="body" d="M23 3h112l8 9 10-4 6 13 12-2 3 14 8 3v72q0 5-5 5H23q-5 0-5-5V8q0-5 5-5z"/>'
           '<path class="red" d="M25 10h107l9 12 9-4 5 14 12-2 3 13 5 2v60H25z"/>'
           '<path class="crack" d="M141 22l-9 17 8 13-15 20M132 39l-10-4M140 52l17 10 4 20"/></g>',
    "box": '<path class="kraft2" d="M48 46h104l16 20H32z"/><path class="kraft" d="M32 66h136v82H32z"/>'
           '<path class="tape" d="M93 46h14l2 20v18H91V66z"/>',
    "boxbad": '<path class="red2" d="M34 70L4 50l18-16 34 30zM166 70l30-24-20-14-32 32z"/><path class="ink" d="M34 70l14-14h104l14 14z"/>'
              '<path class="red" d="M34 70h96l6 14-9 10 15 18-4-21 10-9-5-12h23l-4 78H38z"/>',
    "boxwait": '<path class="body dash" d="M34 70L10 48l16-12 30 30zM166 70l24-22-16-12-30 30zM34 70h132v78H34z"/>'
               '<path class="hour" d="M88 84h24M88 134h24M91 84c0 16 18 18 18 25s-18 9-18 25M109 84c0 16-18 18-18 25s18 9 18 25"/>',
    "none": '<path class="body dash" d="M34 70h132v78H34z"/>',
}
SYMBOLS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="ok" viewBox="0 0 20 20"><circle cx="10" cy="10" r="9" fill="currentColor"/><path d="M5.5 10.5l3 3 6-6.5" class="cut"/></symbol>
<symbol id="bad" viewBox="0 0 20 20"><path d="M1 1h18v18H1z" fill="currentColor"/><path d="M6 6l8 8M14 6l-8 8" class="cut"/></symbol>
<symbol id="wait" viewBox="0 0 20 20"><path d="M4 2h12M4 18h12M5 2c0 6 10 7 10 8s-10 2-10 8M15 2c0 6-10 7-10 8s10 2 10 8" fill="none" stroke="currentColor" stroke-width="2"/></symbol>
<symbol id="none" viewBox="0 0 20 20"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="2.5 2.5"/></symbol></svg>"""


def both(words):
    words = list(words)
    return " and ".join([", ".join(words[:-1])] * (len(words) > 1) + words[-1:])


def count(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def mark(state):
    return f'<svg class="mark {state}" aria-hidden="true"><use href="#{state}"/></svg>'


def link(url, text, label="", css=""):
    if not re.match(r"https?://", url or ""):
        return f'<span class="{css}">{text}</span>'
    name = f' aria-label="{escape(label)}" title="{escape(label)}"' if label else ""
    return f'<a class="{css}" href="{escape(url)}" target="_blank" rel="noopener"{name}>{text}</a>'


def worst(states):
    return next((s for s in ("bad", "wait", "ok") if s in states), "none")


CSS = """:root{--wall:#fff;--paper:#f3f5f6;--ink:#1f2328;--soft:#59636e;--line:#d1d9e0;--shell:#fff;--screen:#1b2a26;--screentext:#d5eadf;
--kraft:#cda775;--kraft2:#b58d5a;--tape:#e8d3ae;--krafttext:#2f2110;--red:#bd2419;--red2:#8f170f;--ok:#17693f;--wait:#1d55a5;--link:#174f9c}
@media(prefers-color-scheme:dark){:root{--wall:#0d1117;--paper:#1a212a;--ink:#e9eef4;--soft:#a0abb8;--line:#3d444d;--shell:#39444a;--screen:#0b1210;--screentext:#bfe0cf;
--kraft:#9c7a4d;--kraft2:#7d6039;--tape:#c4a676;--krafttext:#140d04;--red:#c93025;--red2:#8d1d15;--ok:#62c793;--wait:#8db8f5;--link:#9cc3fa}}
*{box-sizing:border-box}
body{margin:0;background:var(--wall);color:var(--ink);font:16px/1.45 "Avenir Next","Segoe UI Variable Text","Segoe UI","Adwaita Sans",Cantarell,"Noto Sans",sans-serif;overflow-wrap:anywhere}
main{max-width:1060px;margin:auto;padding:24px 24px 32px}
h1,h2,h3,h4,h5,p,ol,ul,pre{margin:0;padding:0}ol,ul{list-style:none}
h1,h2,.shelf>h3,.face,.tag>b,.num{font-family:Bahnschrift,"DIN Alternate","Avenir Next","Adwaita Sans",Cantarell,"Noto Sans",sans-serif}
a{color:var(--link);text-underline-offset:3px}
a:focus-visible,summary:focus-visible,pre:focus-visible{outline:3px solid var(--link);outline-offset:2px}
small,.hint,.from,footer,.tally,.causes p{color:var(--soft);font-size:14px}
pre{font:13px/1.45 ui-monospace,"Cascadia Mono",Menlo,"Adwaita Mono","Noto Sans Mono",monospace;white-space:pre-wrap;max-height:9em;overflow:auto}
.mark{width:16px;height:16px;flex:none}.cut{fill:none;stroke:var(--wall);stroke-width:2.4}
.ok{color:var(--ok)}.bad{color:var(--red)}.wait{color:var(--wait)}.none{color:var(--soft)}
@media(prefers-color-scheme:dark){.bad{color:#ff8a7d}}
main>section{margin-top:28px}h2{font-size:21px;line-height:1.25}

h1{display:flex;align-items:center;gap:12px;font-size:44px;line-height:1.1}h1 .mark{width:38px;height:38px}
.lead{font-size:19px;margin:8px 0 4px;text-wrap:pretty}

.causes{margin-top:10px;display:grid;gap:18px}
.causes>li{display:grid;grid-template-columns:auto 1fr;gap:14px}
.num{align-self:start;background:var(--red);color:#fff;font-weight:700;font-size:20px;line-height:34px;width:34px;text-align:center}
.causes h3{font-size:20px;line-height:1.35;font-weight:600;text-wrap:pretty}.causes pre{margin:6px 0 0;color:var(--soft)}
.later{margin-top:6px;font-size:14px}.later summary{cursor:pointer;color:var(--soft)}.later li{margin:8px 0 0 16px}

/* Shelves. An open machine puts its steps under its own shelf, and nothing else moves. */
.shelf{display:grid;grid-template-columns:104px minmax(0,1fr);margin-top:18px}.shelf>h3{font-size:19px;line-height:1.2;padding-right:12px;align-self:start;margin-top:64px}
.row{display:grid;grid-template-columns:repeat(var(--c),minmax(0,1fr))}
.n1 .object,.n2 .object{width:min(84%,250px)}
summary{cursor:pointer}.row summary{list-style:none;display:flex;flex-direction:column}.row summary::-webkit-details-marker{display:none}
.gap{order:1;border-bottom:0}.gap::before{content:"";display:block;aspect-ratio:200/150;width:min(84%,216px)}.gap::after{content:"";display:block;height:7px;background:var(--ink)}
.row details[open]{grid-column:1/-1}
@supports selector(::details-content){.row details{display:contents}.row summary{order:1}.row details::details-content{order:2;grid-column:1/-1;min-width:0}}
.object{position:relative;width:min(84%,216px);aspect-ratio:200/150;margin:0 auto;container-type:inline-size}
.object>svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.object path,.object rect{stroke:var(--ink);stroke-width:2.5;stroke-linejoin:round}
.ink{fill:var(--ink)}.body{fill:var(--shell)}.screen{fill:var(--screen)}.red{fill:var(--red)}.red2{fill:var(--red2)}.kraft{fill:var(--kraft)}.kraft2{fill:var(--kraft2)}.tape{fill:var(--tape)}
.object .dash{fill:none;stroke:var(--wait);stroke-width:3;stroke-dasharray:8 6}.object.none .dash{stroke:var(--soft)}
.object .hour{fill:none;stroke:var(--wait);stroke-width:4;stroke-linecap:round}.object .crack{fill:none;stroke:#fff;stroke-width:2.5}
.wait .ink{fill:none;stroke:var(--wait);stroke-dasharray:8 6}
.face{position:absolute;left:12.5%;top:6.7%;width:75%;height:63.3%;display:flex;flex-direction:column;justify-content:center;font-size:clamp(11px,6.6cqw,16px);line-height:1.3;overflow:hidden;color:#fff}
.face b{font-size:clamp(13px,12.5cqw,27px);line-height:1.1}
.ok .face{color:var(--screentext);align-items:center}.ok .face:has(.shot){padding:0}
.tick{width:27cqw;height:27cqw}.tick .cut{stroke:var(--screen)}
.bad .face{top:23.3%;transform:rotate(-9deg);padding-left:6cqw}.object .no{font-size:30cqw;line-height:1}
.boxbad .face{left:24%;top:55%;width:40%;height:42%;transform:none;padding:0;align-items:center}
.box .face{left:16%;top:57%;width:68%;height:40%;align-items:center;color:var(--krafttext)}.box .face b{font-size:clamp(12px,10.5cqw,22px)}
.shot{display:block;width:100%;height:100%;background-size:cover;background-position:center}
.tag{border-top:7px solid var(--ink);padding:8px 12px 12px;flex:1;display:flex;flex-direction:column;gap:1px;align-items:center;text-align:center}
.tag>b{font-size:17px;line-height:1.25}.say{font-size:15px;line-height:1.35;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.say .mark{width:14px;height:14px;vertical-align:-2px;margin-right:6px}
.open{font-size:14px;color:var(--link);text-decoration:underline;text-underline-offset:3px}.open::after{content:"See the steps"}
details[open] .open::after{content:"Close"}details[open]>summary .tag{background:var(--paper)}summary:hover .tag{background:var(--paper)}
.panel{background:var(--paper);padding:18px 20px 22px;margin-bottom:8px}.panel h4{font-size:19px}
.steps{columns:2 300px;column-gap:36px}.steps section{break-inside:avoid;padding-top:16px}.steps h5{font-size:15px;margin-bottom:4px}
.steps li{display:flex;gap:10px;padding:3px 0;font-size:15px}.steps li .mark{margin-top:3px}.steps li>span{min-width:0}.steps .cut{stroke:var(--paper)}
.steps em{font-style:normal;font-weight:700}.steps .off{color:var(--soft)}.steps pre{color:var(--ink);margin:3px 0}
.photo{display:inline-block;width:100%;max-width:420px;break-inside:avoid;margin-top:18px;font-size:14px}.photo .shot{height:auto;aspect-ratio:950/600;border:1px solid var(--line);margin-bottom:5px}

.tests{margin-top:8px;border-top:1px solid var(--line)}.tests>li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:20px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}
.tests h3{font-size:17px;line-height:1.3}.tally{margin-top:2px}.tally span{display:block}.tally .ok,.tally .none{color:var(--soft)}.tally .bad,.tally .wait{font-weight:600}
.map{display:grid;grid-template-columns:auto repeat(var(--c),26px);align-items:center;font-size:13px;color:var(--soft)}.map .name{text-align:right;padding-right:8px;line-height:1}
.spot{display:grid;place-items:center;width:26px;height:26px}a.spot:hover{background:var(--paper)}footer{margin-top:24px}

@media(max-width:640px){main{padding:16px 14px 24px}h1{font-size:36px}.lead{font-size:17px}
.shelf{grid-template-columns:minmax(0,1fr)}.shelf>h3{margin:0 0 8px}.n4 .row,.n5 .row{--c:2}.causes h3{font-size:18px}
.object{width:92%}.tag{padding:7px 5px 10px}.say{font-size:14px}.tests>li{gap:10px}.panel{padding:14px 12px}}
@media(max-width:460px){.tests>li{grid-template-columns:minmax(0,1fr)}.map{justify-content:start}}"""


class Report:
    def __init__(self, data):
        self.d = data
        self.targets = {t["id"]: t for t in data["targets"]}
        self.names = {i: f'{t["release"]} {t["arch"]}' for i, t in self.targets.items()}
        self.shots = {s["target"]: s for s in data.get("screenshots", []) if re.fullmatch(r"[A-Za-z0-9+/=\s]+", s["png_base64"])}
        self.cause_of = {w["target"]: n for n, c in enumerate(data["causes"], 1) for w in c["where"]}
        self.machines = {i: self.machine(i) for i in self.targets}
        # A shelf is a release. When there is only one architecture, one shelf holds all the releases.
        archs, releases = (list(dict.fromkeys(t[k] for t in data["targets"])) for k in ("arch", "release"))
        shelf, self.tag, self.cols = ("release", "arch", archs) if len(archs) > 1 else ("arch", "release", releases)
        self.shelves = {}
        for i, t in self.targets.items():
            self.shelves.setdefault(t[shelf], {})[t[self.tag]] = i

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
        return g["summary"] or {"build": "The package builds", "review": "The package follows the Fedora packaging rules"}.get(g["kind"], g["name"])

    def machine(self, tid):
        """What this machine is (a computer, or a box when nothing but the build ran) and how it ended."""
        run = [(g, s, s["cells"][tid]) for g in self.d["groups"] for s in g["steps"] if tid in s["cells"]]
        state = worst([c["state"] for _, _, c in run])
        tests = [g for g in self.d["groups"] if g["kind"] == "test" and any(tid in s["cells"] for s in g["steps"])]
        first = next(((g, s) for g, s, c in run if c["state"] == "bad"), None)
        waiting = list(dict.fromkeys("the build" if g["kind"] == "build" else g["name"] for g, _, c in run if c["state"] == "wait"))
        if state == "bad":
            say = "Did not build" if first[0]["kind"] == "build" else f'Stopped at “{first[1]["title"]}”'
        elif state == "wait":
            done = sum(all(s["cells"].get(tid, {"state": "ok"})["state"] == "ok" for s in g["steps"]) for g in tests)
            waiting = waiting if len(waiting) < 5 else waiting[:3] + [f"and {len(waiting) - 3} more"]
            say = (f'{count(done, "test")} passed. ' if done else "") + "Running: " + ", ".join(waiting)
        elif state == "none":
            say = "Nothing ran here"
        else:
            say = (f'{count(len(tests), "test")} passed' + (", Fedora rules too" if any(g["kind"] == "review" for g, _, _ in run) else "")) if tests else "Built, never tested"
        art = state if tests or state == "none" else {"ok": "box", "bad": "boxbad", "wait": "boxwait"}[state]
        return {"state": state, "art": art, "say": say, "tests": tests}

    def message(self, tid, group, step):
        for c in self.d["causes"]:
            if tid in [w["target"] for w in c["where"]]:
                for f in [c, *c["also_failed_later"]]:
                    if f["step"] == step["title"] and f["test"] in (group["name"], step["title"]):
                        return f'<pre tabindex="0">{escape(f["message"])}</pre>'
        return ""

    def face(self, tid):
        m, body = self.machines[tid], ""
        if m["state"] == "bad":
            n = self.cause_of.get(tid)
            body = f'<b class="no">{n or "!"}</b>'
        elif m["art"] == "box":
            body = "<b>Only built</b>"
        elif m["art"] == "ok" and tid in self.shots:
            body = f'<i class="shot shot{list(self.shots).index(tid)}"></i>'
        elif m["art"] == "ok":
            body = '<svg class="tick"><use href="#ok"/></svg>'
        return f'<div class="object {m["art"]}" aria-hidden="true"><svg viewBox="0 0 200 150">{ART[m["art"]]}</svg><div class="face">{body}</div></div>'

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
                    rows += f'<li class="off">{mark("none")}<span>{name} <small>not run here</small></span></li>'
                    continue
                note = "" if c["state"] == "wait" else f' <small>{escape(c["text"])}</small>'
                label = f'Log of {s["title"]} on {self.names[tid]}'
                rows += (f'<li class="{c["state"]}">{mark(c["state"])}<span>{link(c["log"], name, label)} <em>{WORDS[c["state"]] if c["state"] != "ok" else ""}</em>'
                         f'{note}{self.message(tid, g, s) if c["state"] == "bad" else ""}</span></li>')
            out.append(f"<section><h5>{title}</h5><ol>{rows}</ol></section>")
        if absent:
            rows = "".join(f'<li class="off">{mark("none")}<span>{a}</span></li>' for a in absent)
            out.append(f'<section><h5>Not run on this machine</h5><ul>{rows}</ul></section>')
        shot = ""
        if tid in self.shots:
            pic = f'<i class="shot shot{list(self.shots).index(tid)}"></i>Open the screenshot'
            shot = link(self.shots[tid]["link"], pic, f"Open the screenshot from {self.names[tid]}", "photo")
        return f'<div class="panel"><h4>{escape(self.names[tid])}</h4><p class="hint">Every step is a link to its log.</p><div class="steps">{shot}{"".join(out)}</div></div>'

    def shelf(self, number, name, row):
        cells = ""
        for col in self.cols:
            if col not in row:
                cells += '<div class="gap"></div>'
                continue
            tid = row[col]
            m = self.machines[tid]
            cells += (f'<details name="shelf{number}"><summary>{self.face(tid)}<div class="tag"><b>{escape(col)}</b>'
                      f'<span class="say">{mark(m["state"] if m["art"] != "box" else "none")}{escape(m["say"])}</span><span class="open"></span></div></summary>{self.panel(tid)}</details>')
        return f'<section class="shelf"><h3>{escape(name)}</h3><div class="row">{cells}</div></section>'

    def verdict(self):
        ms, k = list(self.machines.values()), self.d["checks"]
        n = {s: sum(m["state"] == s for m in ms) for s in WORDS}
        boxes = sum(m["art"] == "box" for m in ms)
        fine, causes, of = n["ok"] - boxes, len(self.d["causes"]), f'of {count(len(ms), "machine")}'
        said = []
        if n["bad"] or k["failed"]:
            state, head = "bad", {0: "Something broke", 1: "One thing broke", 2: "Two things broke", 3: "Three things broke"}.get(causes, f"{causes} things broke")
            said.append(f'{k["failed"]} of {count(k["total"], "check")} failed, on {n["bad"]} {of}.')
        elif n["wait"] or k["running"]:
            state, head = "wait", "Still running"
            said.append("Nothing has failed so far.")
        elif n["ok"]:
            state, head = "ok", "Everything passed"
            said.append(f'{k["passed"]} of {count(k["total"], "check")}.')
        else:
            state, head = "none", "No results yet"
        if fine:
            said.append(f'{count(fine, "machine")} passed every test that ran there.')
        if boxes:
            said.append(f'{count(boxes, "machine")} only built the package: no tests ran there.')
        if n["wait"]:
            said.append(f'{count(n["wait"], "machine")} still running.')
        return f'<h1 class="{state}">{mark(state)}{head}</h1><p class="lead">{" ".join(said)}</p>'

    def causes(self):
        items = ""
        for n, c in enumerate(self.d["causes"], 1):
            where = self.places([w["target"] for w in c["where"]], {w["target"]: w["log"] for w in c["where"]})
            what = {"Build": "The package did not build", "Whole machine": "The test run failed"}.get(c["step"], f'“{escape(c["step"])}” failed')
            later = c["also_failed_later"]
            also = "".join(f'<li>{escape(f["test"])}: {escape(f["step"])}<pre tabindex="0">{escape(f["message"])}</pre></li>' for f in later)
            also = f'<details class="later"><summary>{count(len(later), "more step")} failed later on the same {"machines" if len(c["where"]) > 1 else "machine"}</summary><ul>{also}</ul></details>' if later else ""
            items += f'<li><span class="num">{n}</span><div><h3>{what} on {where}.</h3><pre tabindex="0">{escape(c["message"])}</pre>{also}</div></li>'
        return f'<section><h2>What broke</h2><p class="hint">Each architecture opens its log.</p><ol class="causes">{items}</ol></section>' if items else ""

    def tested(self):
        items = ""
        for g in self.d["groups"]:
            cells, tally = "", {w: [] for w in WORDS}
            for name, row in self.shelves.items():
                cells += f'<span class="name">{escape(name.replace("Fedora ", ""))}</span>'
                for col in self.cols:
                    tid = row.get(col)
                    ran = [(s, s["cells"][tid]) for s in g["steps"] if tid in s["cells"]]
                    state = worst([c["state"] for _, c in ran])
                    if not tid:
                        cells += "<span></span>"
                        continue
                    tally[state].append(tid)
                    if not ran:
                        cells += f'<span class="spot" title="{escape(self.names[tid])}: not run">{mark("none")}</span>'
                        continue
                    s, c = next(x for x in (ran if state != "ok" else ran[::-1]) if x[1]["state"] == state)
                    cells += link(c["log"], mark(state), f'{self.names[tid]}: {WORDS[state]}. Log of {s["title"]}', "spot")
            said = [f'<span class="{s}">{WORDS[s].capitalize()} on {"every machine" if len(tally[s]) == len(self.targets) else self.places(tally[s])}</span>' for s in ("bad", "wait", "ok", "none") if tally[s]]
            items += (f'<li><div><h3>{escape(self.title(g))}</h3><p class="tally">{"".join(said)}</p></div>'
                      f'<div class="map" style="--c:{len(self.cols)}">{cells}</div></li>')
        return (f'<section><h2>What was tested</h2><p class="hint">Each mark is one machine, in the same place as above. Select it to open the log.</p>'
                f'<ul class="tests">{items}</ul></section>')

    def page(self):
        d = self.d
        css = CSS
        css += "".join(f'.shot{n}{{background-image:url("data:image/png;base64,{"".join(s["png_base64"].split())}")}}' for n, s in enumerate(self.shots.values()))
        shelves = "".join(self.shelf(n, name, row) for n, (name, row) in enumerate(self.shelves.items()))
        pr = link(d["url"], f'{escape(d["repo"])} pull request {escape(str(d["pr"]))}')
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{escape(d["repo"])} {escape(str(d["pr"]))} test report</title><style>{css}</style></head><body>{SYMBOLS}<main>
<header>{self.verdict()}<p class="from">{pr}. {escape(d["title"])}</p></header>{self.causes()}
<section class="fleet n{min(len(self.cols), 5)}" style="--c:{min(len(self.cols), 4)}"><h2>The machines</h2><p class="hint">Each Fedora release is a shelf. Open a machine to see every step and its log.</p>{shelves}</section>
{self.tested()}<footer>Commit {escape(d["commit"][:10])}. Written {escape(d["generated"])}.</footer></main></body></html>"""


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(Report(json.loads(Path(sys.argv[1]).read_text())).page())
