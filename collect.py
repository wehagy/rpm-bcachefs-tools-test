#!/usr/bin/env python3
"""One JSON with the builds and tests of a pull request tested by Packit.

collect.py OWNER/REPO PR OUTPUT.json    (public data only; GH_TOKEN is optional)
"""
import base64, functools, gzip, html, json, os, re, struct, sys, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor

repo, pr, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]


def get(url, tries=3):
    if not url.startswith('https://'):
        raise ValueError('not an https address: ' + url)
    h = {'User-Agent': 'curl/8'}
    if url.startswith('https://api.github.com/') and os.environ.get('GH_TOKEN'):
        h['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    for n in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60).read()
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(2)


def js(url):
    return json.loads(get(url))


def secs(n):
    return f'{n} s' if n < 90 else f'{round(n / 60)} min'


e = html.escape
info = js(f'https://api.github.com/repos/{repo}/pulls/{pr}')
sha = info['head']['sha']
checks = js(f'https://api.github.com/repos/{repo}/commits/{sha}/check-runs?per_page=100&filter=latest')['check_runs']
# only Packit's: other checks have other names and nothing to show here
checks = [c for c in checks if re.match(r'(rpm-build|testing-farm):[^:]+-[^:]+(:|$)', c['name'])]
if not checks:
    sys.exit('no Packit builds or tests in this pull request yet')
rows, cells, shots, targets, problems = [], {}, [], set(), []


def put(group, row, target, state, text, link):
    if (group, row) not in rows:
        rows.append((group, row))
    cells[group, row, target] = (state, text, link)


def load(c):
    """Everything the page needs from one check, fetched in parallel."""
    kind, target, *ident = c['name'].split(':')
    d = {'check': c, 'kind': kind, 'target': target, 'ident': ident[0] if ident else '', 'phases': [], 'png': [], 'cases': []}
    if c['status'] != 'completed':
        return d
    job = c['details_url'].rsplit('/', 1)[1]
    if kind == 'rpm-build':
        d['build'] = js(f'https://prod.packit.dev/api/copr-builds/{job}')
        return d
    run = js(f'https://prod.packit.dev/api/testing-farm/{job}')
    d['url'] = run['web_url'] or c['details_url']
    try:
        xml = get(run['web_url'].rstrip('/') + '/results.xml').decode(errors='replace')
    except Exception:
        return d
    for m in re.finditer(r'<testcase name="([^"]+)" result="([^"]+)" time="(\d+)"(.*?)</testcase>', xml, re.S):
        name, result, t, body = m.groups()
        links = re.findall(r'href="([^"]+)"', body)
        # the last mention of each one: there the steps are in running order
        links = list(dict.fromkeys(links[::-1]))[::-1]
        d['cases'].append((name, result, int(t), links))
        for l in links:
            if re.search(r'/data/[^/]+/output\.txt$', l):
                d['phases'].append((name, l, get(l).decode(errors='replace')))
            elif l.endswith('.png'):
                d['png'].append((l, crop(get(l))))
            elif l.endswith('review.json'):
                d['review'] = len(json.loads(get(l)).get('issues') or [])
    return d


@functools.lru_cache(None)  # most machines draw the very same picture
def crop(png):
    """The picture without the black screen around the window; anything unusual comes back as it is."""
    w, h, depth, kind, _, _, lace = struct.unpack('>IIBBBBB', png[16:29])
    if depth != 8 or kind not in (2, 6) or lace:
        return png
    data, i = b'', 8
    while i < len(png):
        n = struct.unpack('>I', png[i:i + 4])[0]
        if png[i + 4:i + 8] == b'IDAT':
            data += png[i + 8:i + 8 + n]
        i += n + 12
    data, px = zlib.decompress(data), 3 if kind == 2 else 4
    size, prev, lines = w * px, bytearray(w * px), []
    for y in range(h):
        f, line = data[y * (size + 1)], bytearray(data[y * (size + 1) + 1:(y + 1) * (size + 1)])
        for x in range(size) if f else ():
            a, b = line[x - px] if x >= px else 0, prev[x]
            if f == 4:
                c = prev[x - px] if x >= px else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                a = a if pa <= pb and pa <= pc else b if pb <= pc else c
            line[x] = (line[x] + (a if f in (1, 4) else b if f == 2 else (a + b) // 2)) & 255
        lines.append(line)
        prev = line
    lit = [[x for x in range(w) if max(l[x * px:x * px + 3]) > 24] for l in lines]
    ys = [y for y, l in enumerate(lit) if l]
    if not ys:
        return png
    x0, x1 = min(l[0] for l in lit if l), max(l[-1] for l in lit if l) + 1
    raw = b''.join(b'\0' + bytes(lines[y][x0 * px:x1 * px]) for y in range(ys[0], ys[-1] + 1))

    def chunk(name, body):
        return struct.pack('>I', len(body)) + name + body + struct.pack('>I', zlib.crc32(name + body))
    return (png[:8] + chunk(b'IHDR', struct.pack('>IIBBBBB', x1 - x0, ys[-1] + 1 - ys[0], 8, kind, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def why(url):
    """The line of a build log that says what failed."""
    try:
        log = get(url)
        log = (gzip.decompress(log) if log[:2] == b'\x1f\x8b' else log).decode(errors='replace')
    except Exception:
        return 'failed'
    m = re.search(r'^test .+ FAILED$', log, re.M) or re.search(r'^error: .+', log, re.M)
    return m[0][:160] if m else 'failed'


with ThreadPoolExecutor(6) as pool:
    data = list(pool.map(load, checks))
data.sort(key=lambda d: (d['kind'] != 'rpm-build', d['ident'], 'x86_64' not in d['target'], 'rawhide' in d['target'], d['target']))

for d in data:
    c, t = d['check'], d['target']
    targets.add(t)
    good = c['conclusion'] == 'success'
    if d['kind'] == 'rpm-build':
        group, row = 'Package', 'Build'
    elif d['ident']:
        group, row = 'Fedora packaging rules', d['ident']
    else:
        group, row = 'Tests', 'Whole machine'
    if c['status'] != 'completed':
        put(group, row, t, 'wait', 'running', c['details_url'])
        continue
    if d['kind'] == 'rpm-build':
        b = d['build']
        n = (b.get('build_finished_time') or 0) - (b.get('build_start_time') or 0)
        put(group, row, t, 'ok' if good else 'bad', secs(n) if n > 0 else '', (not good and b.get('build_logs_url')) or b.get('web_url') or c['details_url'])
        if not good:
            problems.append((t, 'Build', 'Build', why(b.get('build_logs_url')), b.get('build_logs_url') or c['details_url']))
        continue
    if d['ident']:
        n = d.get('review')
        link = next((l for x in d['cases'] for l in x[3] if l.endswith('review.txt')), d['url'])
        text = 'did not finish' if n is None else f'{n} issue' + ('' if n == 1 else 's')
        put(group, row, t, 'ok' if good else 'bad', text, link)
        if not good:
            problems.append((t, d['ident'], d['ident'], text, link))
        continue
    found = []
    for name, link, log in d['phases']:
        title = re.search(r'^::   (.+)$', log, re.M)
        start = re.search(r':: \[ ([\d:]+) \]', log)
        title = re.sub(r'\.fc\d+$', '', title[1].strip()) if title else link.split('/')[-2]
        dur = re.search(r'Duration: (\d+)s', log)
        passed = 'RESULT: PASS' in log
        fail = re.search(r'\[   FAIL   \] :: (.+)', log)
        skip = re.search(r':: SKIP: (.+)', log)
        turn = int((re.search(r'-(\d+)/data/', link) or [0, 0])[1])
        found.append((name, (turn, start[1] if start else ''), title, passed, int(dur[1]) if dur else 0, fail, skip, link))
    for name, _, title, passed, dur, fail, skip, link in sorted(found, key=lambda x: x[1]):
        if passed and title in ('Setup', 'Cleanup'):
            continue
        # a step that says SKIP did not prove anything, so it is not a pass
        put(name.rsplit('/', 1)[1], title, t, 'bad' if not passed else 'none' if skip else 'ok', skip[1].strip() if passed and skip else secs(dur), link)
        if not passed:
            problems.append((t, name.rsplit('/', 1)[1], title, fail[1][:160] if fail else 'failed', link))
    if not found:
        put(group, row, t, 'ok' if good else 'bad', '' if good else 'failed', d['url'])
        if not good:
            problems.append((t, row, row, 'failed', d['url']))
    # in the order the test made them, which its log tells
    told = ''.join(x[2] for x in sorted(d['phases'], key=lambda x: int((re.search(r'-(\d+)/data/', x[1]) or [0, 0])[1])))
    shots += sorted(((t, l, p) for l, p in d['png']), key=lambda s: (told + s[1].rsplit('/', 1)[1]).index(s[1].rsplit('/', 1)[1]))

order = sorted(targets, key=lambda t: ('rawhide' in t, t.rsplit('-', 1)[0], t.rsplit('-', 1)[1] != 'x86_64', t))
done = [d for d in data if d['check']['status'] == 'completed']
passed = sum(d['check']['conclusion'] == 'success' for d in done)
waiting = len(data) - len(done)
ARCH = r'x86_64|aarch64|ppc64le|s390x'
names = {}
try:  # the sentences the tests already have
    fmf = get(f'https://raw.githubusercontent.com/{repo}/{sha}/tests/main.fmf').decode()
    names = dict(re.findall(r'^/([\w-]+):\n(?:  .*\n)*?  summary: (.+)', fmf, re.M))
except Exception:
    pass


def target(t):
    rel, arch = t.rsplit('-', 1)
    return {'id': t, 'release': rel.replace('fedora-', 'Fedora '), 'arch': arch}


groups = []
for g, row in sorted(rows, key=lambda x: ({'Package': 0, 'Fedora packaging rules': 2}.get(x[0], 1), rows.index(x))):
    if not groups or groups[-1]['name'] != g:
        groups.append({'name': g, 'summary': names.get(g, ''), 'kind': {'Package': 'build', 'Fedora packaging rules': 'review'}.get(g, 'test'), 'steps': []})
    groups[-1]['steps'].append({'title': row, 'cells': {t: dict(zip(('state', 'text', 'log'), cells[g, row, t])) for t in order if (g, row, t) in cells}})
runs, causes = {}, {}
for t, run, step, msg, url in problems:
    runs.setdefault((t, run == step), []).append((run, step, msg, url))
for (t, _), items in runs.items():
    run, step, msg, url = items[0]
    c = causes.setdefault((run, step, re.sub(ARCH, '<arch>', msg)), {'test': run, 'step': step, 'message': msg, 'where': [], 'also_failed_later': []})
    c['where'].append({'target': t, 'log': url})
    for a, b, m, _ in items[1:]:
        x = {'test': a, 'step': b, 'message': re.sub(ARCH, '<arch>', m)}
        if x not in c['also_failed_later']:
            c['also_failed_later'].append(x)
result = {
    'repo': repo, 'pr': pr, 'title': info['title'], 'url': info['html_url'], 'commit': sha, 'generated': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()),
    'checks': {'total': len(data), 'passed': passed, 'failed': len(done) - passed, 'running': waiting},
    'targets': [target(t) for t in order], 'groups': groups, 'causes': list(causes.values()),
    'screenshots': [{'target': t, 'name': l.rsplit('/', 1)[1][:-4], 'link': l, 'png_base64': base64.b64encode(p).decode()} for t, l, p in sorted(shots, key=lambda x: order.index(x[0]))]}
json.dump(result, open(out, 'w'), indent=1)
print(result['checks'], [(g['name'], g['summary'], len(g['steps'])) for g in groups], 'causes', len(causes), 'shots', len(shots))
