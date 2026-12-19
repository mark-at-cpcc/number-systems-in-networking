#!/usr/bin/env python3
"""accept_marks.py - remove the review marks from the content files after the review is finished.

    python3 tools/accept_marks.py --dry-run     lists what would change
    python3 tools/accept_marks.py               removes the marks

{==new or changed wording==} becomes plain wording, and each {>>source note<<} is removed.
The wording itself is not changed. Run tools/check_course.py afterward.
Keep a copy of the content log first (the instructor package has it); the notes are not kept anywhere else.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def clean(text):
    lines = []
    for line in text.split('\n'):
        new = re.sub(r' ?\{>>.*?<<\}', '', line)
        new = new.replace('{==', '').replace('==}', '')
        if line.strip() and not new.strip():
            continue                                  # a line that held only a note
        lines.append(new)
    out = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines))
    return out


def main():
    dry = '--dry-run' in sys.argv
    changed = 0
    for folder, _, files in sorted(os.walk(os.path.join(REPO, 'content'))):
        for name in sorted(files):
            if not name.endswith('.md'):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding='utf-8') as f:
                text = f.read()
            new = clean(text)
            if new != text:
                changed += 1
                marks = text.count('{==') + len(re.findall(r'\{>>', text))
                print('%s %s (%d marks)' % ('would change' if dry else 'changed', os.path.relpath(path, REPO), marks))
                if not dry:
                    with open(path, 'w', encoding='utf-8', newline='\n') as f:
                        f.write(new)
    print('%d files %s' % (changed, 'would change' if dry else 'changed'))


if __name__ == '__main__':
    main()
