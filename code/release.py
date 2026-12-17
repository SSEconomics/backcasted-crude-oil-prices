"""Prepare or verify the monthly release. Publishing is confined to GitHub Actions."""
import argparse
from collections import Counter
import csv
from datetime import date, timedelta
from decimal import Decimal
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from rebuild import HERE, MASTER, FIELDS, read, require

ROOT = HERE.parent
MANIFEST = HERE / 'release.json'
CITATION = ROOT / 'CITATION.cff'
INPUTS = HERE / 'inputs'
PDF = ROOT / 'Price Data Documentation.pdf'
ASSETS = {MASTER.name: MASTER, 'Price_Data_Documentation.pdf': PDF}
FILES = [MASTER, PDF, CITATION, ROOT / 'docs/index.html',
         INPUTS / 'front.csv', INPUTS / 'monthly.csv', INPUTS / 'rac_inputs.csv']
REPO = 'SSEconomics/backcasted-crude-oil-prices'
FIRST = '2026.12'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes():
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in FILES}


def parse(version):
    match = re.fullmatch(r'(\d{4})\.(0[1-9]|1[0-2])(?:\.([1-9]\d*))?', version)
    require(match, 'Expected YYYY.MM or YYYY.MM.N')
    return date(int(match[1]), int(match[2]), 1), int(match[3] or 0)


def run(*args):
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def check_data(version):
    day, _ = parse(version)
    end = (day - timedelta(days=1)).isoformat()[:7]
    require(re.findall(r'^version: "([^"]+)"$', CITATION.read_text(), re.M) == [version],
            'CITATION.cff version mismatch')
    run('code/rebuild.py')
    for market in ('rac', 'wti', 'brent'):
        run('code/forecast.py', '--series', market)
    require(PDF.read_bytes().startswith(b'%PDF-') and b'%%EOF' in PDF.read_bytes()[-1024:],
            'Invalid documentation PDF')
    source = read(INPUTS / 'monthly.csv')
    rows = read(MASTER)
    require(source[-1]['period'] == end, 'Release must cover the preceding month')
    require(list(rows[0]) == FIELDS, 'Unexpected series')
    for r in rows:
        for field in FIELDS[2:]:
            if r[field] != '.':
                require(Decimal(r[field]).is_finite(), f'Invalid {field} at {r["Date"]}')
        require(all(r[k] != '.' for k in FIELDS[3:7]), 'Spot price gap')
    coverage = {}
    for k in ('rac', 'rac_lastday_expost', 'cpi_us', 'rac_average_rt', 'rac_lastday_rt'):
        available = [m['period'] for m, r in zip(source, rows, strict=True) if r[k] != '.']
        start = '1983-08' if k.endswith('_rt') else '1973-01'
        require(available, f'Empty {k}')
        gaps = {m['period'] for m in source if start <= m['period'] <= available[-1]} - set(available)
        # PCPI26M11 and other Philadelphia Fed vintages omit October 2025.
        allowed = {'2025-10'} if k == 'cpi_us' else set()
        require(not gaps - allowed, f'{k} gap at {sorted(gaps)}')
        coverage[k] = available[-1]
    require(coverage['rac'] == coverage['rac_lastday_expost'], 'Incomplete ex-post RAC')
    require(coverage['rac_lastday_rt'] == coverage['rac_average_rt'] == end,
            'Incomplete RAC estimates')
    require(coverage['cpi_us'] >= (date.fromisoformat(end+'-01') - timedelta(days=1)).isoformat()[:7],
            'Stale CPI vintage')
    last = read(INPUTS / 'rac_inputs.csv')[-1]
    require(last['origin'] == end and last['reference'] == coverage['rac']
            and Decimal(last['imported_rac']) == Decimal(next(
                r['rac'] for r in reversed(rows) if r['rac'] != '.')), 'Check final RAC vintage')
    return source, rows, coverage


def previous_file(version, path, folder):
    rel = path.relative_to(ROOT)
    if folder:
        return (folder / rel).read_text(encoding='utf-8-sig')
    return subprocess.check_output(['git', 'show', f'refs/tags/v{version}:{rel.as_posix()}'],
                                   cwd=ROOT).decode('utf-8-sig')


def changes(manifest, source, rows, folder):
    """Compare with the previous release, distinguishing revisions from new observations."""
    version, prev = manifest['version'], manifest['previous']
    day, patch = parse(version)
    if not prev:
        require(version == FIRST, 'Missing previous release')
        return 'First archived release.'
    prior, number = parse(prev)
    if patch:
        require(prior == day and patch == number + 1, 'Correction numbers must be consecutive')
    else:
        require((day-timedelta(days=1)).replace(day=1) == prior, 'Check release sequence')

    def old(path):
        return list(csv.DictReader(StringIO(previous_file(prev, path, folder))))

    require(json.loads(previous_file(prev, MANIFEST, folder))['version'] == prev,
            'Wrong previous release')
    prior_data = old(MASTER)
    require(len(prior_data) == len(rows) - int(not patch), 'Check previous sample length')
    counts = Counter()
    for a, b in zip(prior_data, rows):
        require(a['Date'] == b['Date'], 'Calendar changed')
        for k in FIELDS[2:]:
            if a[k] == '.':
                continue
            require(b[k] != '.', f'Lost {k} at {b["Date"]}')
            if Decimal(a[k]) != Decimal(b[k]):
                counts[k] += 1
                print('Revised', b['Date'], k, a[k], '->', b[k])
    if not patch:
        require(not any(counts[k] for k in FIELDS[3:7] + FIELDS[9:]),
                'Historical spot or vintage estimate changed. Investigate before release.')
        for a, b in zip(old(INPUTS/'monthly.csv'), source):
            require(all(a[k] == b[k] for k in ('wti_date', 'brent_date')),
                    'A prior last trading day changed')
        anchors = read(INPUTS / 'rac_inputs.csv')
        require(old(INPUTS/'rac_inputs.csv') == anchors[:-1], 'Historical RAC vintages changed')
    summary = ', '.join(f'`{k}` ({n})' for k, n in sorted(counts.items())) or 'none'
    return f'Revisions to previously reported values since v{prev} — {summary}.'


def validate(manifest, folder=None):
    version = manifest['version']
    require(manifest['note'].strip(), 'Describe this update')
    require(hashes() == manifest['sha256'], 'Release files changed after preparation')
    source, rows, cov = check_data(version)
    revisions = changes(manifest, source, rows, folder)
    last = source[-1]
    missing = ' October 2025 is missing in the source CPI vintage.' if any(
        m['period'] == '2025-10' and not m['pcpi'] for m in source) else ''
    notes = (
        f"Monthly prices from January 1973 through {last['period']} ({len(rows)} months).\n\n"
        f"- WTI and Brent averages and month-end prices through {last['period']}. "
        f"Final trading dates were {last['wti_date']} for WTI and {last['brent_date']} for Brent.\n"
        f"- Imported RAC and the ex-post month-end estimate through {cov['rac']}. "
        f"Both vintage-based RAC estimates through {cov['rac_lastday_rt']}.\n"
        f"- U.S. CPI through {cov['cpi_us']}.{missing}\n\n"
        f"{revisions} {manifest['note'].strip()}\n\n"
        f"Use `v{version}` to reproduce this release. The source archive includes the inputs, "
        "code and offline calculator."
    )
    return notes


def prepare(version, note, folder):
    """Run in a working copy. Write the publication trigger only after successful checks."""
    parse(version)
    previous = json.loads(MANIFEST.read_text())['version'] if MANIFEST.exists() else None
    require(note and note.strip(), 'Provide --note with the update or correction reason')
    require(previous != version, 'Already prepared. Use the checker or a new correction version.')
    content = CITATION.read_text(encoding='utf-8')
    new, n = re.subn(r'^version: ".*"$', f'version: "{version}"', content, flags=re.M)
    require(n == 1, 'Missing or duplicate release version')
    CITATION.write_text(new, encoding='utf-8')
    run('code/forecast.py', '--write')
    manifest = dict(version=version, previous=previous, note=note, sha256=hashes())
    notes = validate(manifest, folder)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    return notes


def api(path, method='GET', body=None, upload=False):
    host = 'uploads.github.com' if upload else 'api.github.com'
    data = body if upload or body is None else json.dumps(body).encode()
    media = 'application/octet-stream' if upload else 'application/json'
    request = Request(f'https://{host}/repos/{REPO}/{path}', data=data, method=method, headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/vnd.github+json', 'Content-Type': media,
        'User-Agent': 'SSEconomics-monthly-oil-release'})
    with urlopen(request, timeout=45) as response:
        return json.load(response)


def releases():
    page = 1
    while True:
        batch = api(f'releases?per_page=100&page={page}')
        yield from batch
        if len(batch) < 100:
            break
        page += 1


def check_assets(release, complete=True):
    seen = set()
    for asset in release['assets']:
        name = asset['name']
        require(name in ASSETS and name not in seen and asset['state'] == 'uploaded'
                and asset.get('digest') == 'sha256:' + digest(ASSETS[name]),
                f'Unexpected or mismatched asset {name}')
        seen.add(name)
    if complete:
        require(seen == set(ASSETS), 'Missing release asset')
    return seen


def publish(manifest, notes):
    require(os.getenv('GITHUB_ACTIONS') == 'true' and os.getenv('GITHUB_REPOSITORY') == REPO
            and os.getenv('GITHUB_REF') == 'refs/heads/main', 'Publish from main in Actions only')
    sha = os.environ['GITHUB_SHA']
    require(subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == sha,
            'Checkout mismatch')
    require(hashes() == manifest['sha256'], 'Files changed after validation')
    tag = 'v' + manifest['version']
    matches = [r for r in releases() if r['tag_name'] == tag]
    require(len(matches) <= 1, 'Multiple releases for this tag')
    release = matches[0] if matches else None
    if release is None or release['draft']:
        require(api('git/ref/heads/main')['object']['sha'] == sha, 'Stale main commit')
        previous = manifest['previous']
        if previous:
            prior = api('releases/latest')
            require(prior['tag_name'] == 'v'+previous and prior.get('immutable'),
                    'The previous release must be the latest immutable version')
        require(not subprocess.check_output(['git', 'tag', '--list', tag], cwd=ROOT),
                'Tag already exists without a published release')
        title = parse(manifest['version'])[0].strftime('%B %Y') + ' crude oil prices · ' + tag
        if not release:
            release = api('releases', 'POST', dict(tag_name=tag, target_commitish=sha,
                          name=title, body=notes, draft=True, prerelease=False))
        require(release['draft'] and release['target_commitish'] == sha
                and release['body'].replace('\r\n','\n') == notes, 'Conflicting draft')
        rid = release['id']
        seen = check_assets(release, complete=False)
        for name, path in ASSETS.items():
            if name not in seen:
                query = urlencode(dict(name=name, label=path.name))
                api(f'releases/{rid}/assets?{query}', 'POST', path.read_bytes(), upload=True)
        draft = api(f'releases/{rid}')
        check_assets(draft)
        require(draft['draft'] and draft['tag_name'] == tag and draft['target_commitish'] == sha
                and api('git/ref/heads/main')['object']['sha'] == sha, 'Draft or main changed')
        api(f'releases/{rid}', 'PATCH', dict(draft=False, make_latest='true'))
    live = api('releases/tags/'+tag)
    check_assets(live)
    require(live.get('immutable') and not live['draft'] and not live['prerelease']
            and api('git/ref/tags/'+tag)['object']['sha'] == sha,
            'Check release immutability and pinned commit')
    print('Verified immutable release', live['html_url'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--prepare', metavar='YYYY.MM[.N]')
    action.add_argument('--publish', action='store_true')
    parser.add_argument('--note')
    parser.add_argument('--previous-dir', type=Path, help='Prior tagged checkout for offline comparison')
    args = parser.parse_args()
    if args.prepare:
        print(prepare(args.prepare, args.note, args.previous_dir))
        return
    require(not (args.publish and args.previous_dir), 'Actions must compare the Git tag')
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    notes = validate(manifest, args.previous_dir)
    print(notes)
    if args.publish:
        publish(manifest, notes)


if __name__ == '__main__':
    main()
