#!/usr/bin/env python3
"""Validate every Mermaid block in db/**/*.md with mermaid-cli (npx), rendering each to SVG.

Exit code 1 if any block fails. Uses PUPPETEER_EXECUTABLE_PATH if set, else tries system Chrome,
then a Playwright Chromium. Prints counts. Python 3 stdlib only.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def find_browser():
    env = os.environ.get('PUPPETEER_EXECUTABLE_PATH')
    if env and os.path.exists(env):
        return env
    cands = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
             '/Applications/Chromium.app/Contents/MacOS/Chromium', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser']
    cands += sorted(glob.glob(os.path.expanduser('~/Library/Caches/ms-playwright/chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium')), reverse=True)
    cands += sorted(glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium-*/chrome-linux/chrome')), reverse=True)
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def main():
    files = [os.path.join(HERE, 'README.md'), os.path.join(HERE, 'relationships.md')] + sorted(glob.glob(os.path.join(HERE, 'er', '*.md')))
    blocks = []
    for f in files:
        if not os.path.exists(f):
            continue
        txt = open(f, encoding='utf-8').read()
        for i, m in enumerate(re.finditer(r'```mermaid\n(.*?)\n```', txt, re.S), 1):
            blocks.append((os.path.relpath(f, HERE), i, m.group(1)))
    if not blocks:
        print('no mermaid blocks found')
        return 1
    tmp = tempfile.mkdtemp(prefix='mmd')
    browser = find_browser()
    env = dict(os.environ)
    if browser:
        env['PUPPETEER_EXECUTABLE_PATH'] = browser
    pcfg = os.path.join(tmp, 'p.json')
    json.dump({'args': ['--no-sandbox']}, open(pcfg, 'w'))
    mmdc = shutil.which('mmdc')
    base = [mmdc] if mmdc else ['npx', '-y', '@mermaid-js/mermaid-cli']
    results = []

    def run(item):
        rel, i, code = item
        name = re.sub(r'[^A-Za-z0-9]+', '_', rel) + '_%d' % i
        src = os.path.join(tmp, name + '.mmd')
        out = os.path.join(tmp, name + '.svg')
        open(src, 'w', encoding='utf-8').write(code)
        ok, msg = False, ''
        for _attempt in range(2):  # one retry: parallel puppeteer launches occasionally fail transiently
            try:
                p = subprocess.run(base + ['-q', '-p', pcfg, '-i', src, '-o', out], capture_output=True, text=True, timeout=240, env=env)
                ok = p.returncode == 0 and os.path.exists(out)
                msg = (p.stderr or p.stdout or '').strip()[-600:]
            except Exception as ex:
                ok, msg = False, str(ex)
            if ok:
                break
        return (rel, i, len(code), ok, msg)

    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(run, blocks))
    bad = [r for r in results if not r[3]]
    for rel, i, n, ok, msg in bad:
        print('FAIL %s block %d (%d chars)\n    %s' % (rel, i, n, msg.replace('\n', '\n    ')))
    print('mermaid blocks: %d, valid: %d, failed: %d (browser: %s)' % (len(results), len(results) - len(bad), len(bad), browser or 'default'))
    shutil.rmtree(tmp, ignore_errors=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
