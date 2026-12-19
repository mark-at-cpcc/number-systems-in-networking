#!/usr/bin/env python3
"""make_index.py - rewrite the course map in content/index.md from the item files.

Run it after you add, remove, rename, or reorder a file in content/, or after you add a video:

    python3 tools/make_index.py

The course map is the block between "::: course-map" and ":::" in content/index.md. index.html
reads it to build the Course Index, the Module Index bar on every page, and the "Next" line.
Everything else in content/index.md is left as it is.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coursemd  # noqa: E402

if __name__ == '__main__':
    repo = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else coursemd.REPO
    changed = coursemd.write_course_map(repo)
    print('content/index.md: the course map %s' % ('was rewritten' if changed else 'is already current'))
