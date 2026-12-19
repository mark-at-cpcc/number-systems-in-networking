#!/usr/bin/env python3
"""check_course.py - check the course files before they are published.

    python3 tools/check_course.py

What it checks
  - index.html and .nojekyll are in place.
  - Every content file can be read, and uses only the Markdown described in README.md.
  - The course map in content/index.md matches the item files.
  - Every link inside a content file points at a file that exists.
  - The three game files and the three CPCC design files are the files that were supplied.
  - No content file holds an answer key, except in a self-check question set ("::: questions self-check").
It also lists what the instructor still has to supply, and counts the review marks that remain.

A "High" finding means a page cannot be displayed correctly. The command then ends with an error,
and the deployment workflow stops before it publishes. Python standard library only.
"""
import hashlib
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coursemd  # noqa: E402


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    repo = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else coursemd.REPO
    findings = []                      # (severity, where, message)
    add = lambda sev, where, msg: findings.append((sev, where, msg))

    # 1. the access page
    for name in ('index.html', '.nojekyll'):
        if not os.path.exists(os.path.join(repo, name)):
            add('High', name, 'the file is missing; GitHub Pages needs it to serve the course')
    index_html = coursemd.read(os.path.join(repo, 'index.html')) if os.path.exists(os.path.join(repo, 'index.html')) else ''
    for ref in ('_design/cpcc-course-design.css', '_design/cpcc-engine.css', '_design/cpcc-course-design.js',
                'assets/course-access.js', 'assets/course-questions.js', 'assets/course-viewer.js'):
        if ref not in index_html:
            add('High', 'index.html', 'does not load %s' % ref)
        if not os.path.exists(os.path.join(repo, ref)):
            add('High', ref, 'the file is missing')

    # 2. every content file
    try:
        course, pages, log = coursemd.render_all(repo)
    except (coursemd.BuildError, OSError, KeyError) as e:
        print('High   %s' % e)
        print('check_course: STOPPED. The course files could not be read.')
        return 2
    for sev, where, msg in coursemd.PROBLEMS:
        add(sev, where, msg)

    # 3. the course map
    text = coursemd.read(os.path.join(repo, 'content', 'index.md'))
    parts = coursemd.split_course_map(text[text.find('\n---', 4) + 4:])
    if parts is None:
        add('High', 'content/index.md', 'has no "::: course-map" block, so index.html cannot list the course')
    elif [l.rstrip() for l in parts[1]] != coursemd.course_map_lines(course):
        add('High', 'content/index.md', 'the course map does not match the item files. Run: python3 tools/make_index.py')

    # 4. names and links
    keys, names = {}, {}
    for mod in course['modules']:
        for item in mod['items']:
            if item['item'] in names:
                add('High', item['path'], 'the item name "%s" is also used by %s' % (item['item'], names[item['item']]))
            names[item['item']] = item['path']
            if item['type'] == 'page':
                if item['page'] in keys:
                    add('High', item['path'], 'the page address "%s" is also used by %s' % (item['page'], keys[item['page']]))
                keys[item['page']] = item['path']
            if item['type'] == 'game' and not os.path.exists(os.path.join(repo, item['file'])):
                add('High', item['path'], 'the game file %s is missing' % item['file'])
            for target in re.findall(r'\]\(([^)\s]+)\)', item.get('body', '')):
                if re.match(r'^[a-z]+:', target):
                    continue
                full = posixpath.normpath(posixpath.join(posixpath.dirname(item['path']), target))
                if not os.path.exists(os.path.join(repo, full)):
                    add('High', item['path'], 'the link "%s" points at a file that does not exist' % target)
            # a self-check set shows its key by design; any other ticked list is a quiz that belongs in Canvas
            outside = re.sub(r'^::: questions self-check.*?^:::[ \t]*$', '', item.get('body', ''), flags=re.M | re.S)
            if re.search(r'^- \[(x| )\] ', outside, flags=re.M):
                add('High', item['path'], 'holds an answer key outside a self-check question set. Quiz files belong in the instructor package, not in this repository')

    # 5. supplied files
    for folder in ('games', '_design'):
        sums = os.path.join(repo, folder, 'SHA256SUMS')
        if not os.path.exists(sums):
            add('Medium', folder + '/SHA256SUMS', 'the list of file fingerprints is missing, so the files cannot be compared with the supplied files')
            continue
        for line in coursemd.read(sums).splitlines():
            if not line.strip():
                continue
            digest, name = line.split(None, 1)
            path = os.path.join(repo, name.strip())
            if not os.path.exists(path):
                add('High', name.strip(), 'the file is missing')
            elif sha256(path) != digest:
                add('Medium', name.strip(), 'differs from the supplied file. If the change is intended, update %s/SHA256SUMS' % folder)

    # report
    order = {'High': 0, 'Medium': 1, 'Low': 2}
    for sev, where, msg in sorted(findings, key=lambda f: (order.get(f[0], 9), f[1])):
        print('%-6s %s: %s' % (sev, where, msg))
    seen = []
    for where, need in coursemd.OPEN_INPUTS:
        if (where, need) not in seen:
            seen.append((where, need))
            print('Open   %s: %s' % (where, need))
    marks = sum(1 for w, t, n in log if t != '(the whole page)')
    whole = sum(1 for w, t, n in log if t == '(the whole page)')
    high = sum(1 for f in findings if f[0] == 'High')
    print('check_course: %d pages, %d modules, %d findings (%d High), %d open inputs, %d review marks and %d pages of new writing still marked'
          % (len(pages), len(course['modules']), len(findings), high, len(seen), marks, whole))
    return 1 if high else 0


if __name__ == '__main__':
    sys.exit(main())
