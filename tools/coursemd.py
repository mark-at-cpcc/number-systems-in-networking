#!/usr/bin/env python3
"""coursemd.py - the course Markdown reader used by the checking tools.

The site is not built by this file. The repository is the site: index.html reads each Markdown
file in content/ in the learner's browser and displays it with the CPCC style sheets
(assets/course-viewer.js). This file reads the same Markdown in the same way, so that the tools
can check every page before it is published:

    python3 tools/check_course.py     checks every content file and lists what is still open
    python3 tools/make_index.py       rewrites the course map in content/index.md from the item files

It can also write a plain copy of every page (python3 tools/coursemd.py --reference DIR).
Those pages are a test reference for the viewer. They are not part of the site.

Python standard library only. Works with Python 3.8 or later.
The Markdown this file reads is described in README.md, "Writing a page".
"""
import argparse
import hashlib
import html
import json
import os
import posixpath
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

PART_ORDER = ['Learn', 'Apply', 'Assess', 'Reflect']
CANVAS_TYPES = ('quiz', 'assignment')      # items that run in Canvas; an index lists them as "in Canvas"


class BuildError(Exception):
    pass


PROBLEMS = []            # (severity, file, message)
OPEN_INPUTS = []         # (file, what the instructor still has to supply)
OPEN_LABEL = 'To be added by the instructor'


def problem(severity, where, message):
    PROBLEMS.append((severity, where, message))


# ============================================================================ files and headers
def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def split_front_matter(text, where):
    if not text.startswith('---\n'):
        raise BuildError('%s: the file must begin with a header between two --- lines' % where)
    end = text.find('\n---', 4)
    if end < 0:
        raise BuildError('%s: the header is not closed with ---' % where)
    meta = {}
    for n, line in enumerate(text[4:end].split('\n'), 2):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = re.match(r'^([A-Za-z_][\w-]*):\s*(.*)$', line)
        if not m:
            raise BuildError('%s line %d: a header line must look like  key: "value"' % (where, n))
        raw = m.group(2).strip()
        try:
            meta[m.group(1)] = json.loads(raw) if raw else ''
        except ValueError:
            meta[m.group(1)] = raw            # a bare word or sentence
    body = text[end + 4:]
    return meta, body.lstrip('\n')


def slug_of(filename):
    return re.sub(r'^\d+-', '', os.path.splitext(filename)[0])


def anchor(text):
    s = re.sub(r'<[^>]+>', '', text).lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'section'


# ============================================================================ inline Markdown
ALLOWED_INLINE_HTML = re.compile(r'^<(/?(?:sup|sub|kbd)|br ?/?)>')


class Inline:
    """Inline Markdown to HTML. review=True shows review marks; False removes them."""

    def __init__(self, review=False, log=None, where=''):
        self.review, self.log, self.where = review, log, where
        # the folder of the content file, from the site root, for the links the file holds
        self.base = posixpath.dirname(where) if where.startswith('content/') else None

    def smart(self, s):
        s = re.sub(r'(^|[\s(\[])"', '\\1\u201c', s)
        s = s.replace('"', '\u201d')
        s = re.sub(r"(^|[\s(\[\u201c])'", '\\1\u2018', s)
        return s.replace("'", '\u2019')

    def text(self, s):
        return html.escape(self.smart(s), quote=False)

    def render(self, src):
        out, i, n, buf = [], 0, len(src), []

        def flush():
            if buf:
                out.append(self.text(''.join(buf)))
                del buf[:]

        while i < n:
            c = src[i]
            if c == '\\' and i + 1 < n and src[i + 1] in '\\*`[]{}|<>#-.!_()':
                buf.append('\x00' + src[i + 1])        # protected from smart quotes and markup
                i += 2
                continue
            if c == '`':
                j = src.find('`', i + 1)
                if j > 0:
                    flush()
                    out.append('<code>%s</code>' % html.escape(src[i + 1:j], quote=False))
                    i = j + 1
                    continue
            if src.startswith('{{OPEN:', i):
                j = src.find('}}', i)
                if j > 0:
                    flush()
                    need = src[i + 7:j].strip()
                    OPEN_INPUTS.append((self.where, need))
                    out.append('<mark><strong>%s:</strong> %s</mark>' % (html.escape(OPEN_LABEL), self.text(need)))
                    i = j + 2
                    continue
            if src.startswith('{==', i):
                j = src.find('==}', i)
                if j < 0:
                    problem('High', self.where, 'a {== mark is not closed with ==}')
                else:
                    flush()
                    inner_src = src[i + 3:j]
                    inner = self.render(inner_src)
                    note = ''
                    k = j + 3
                    if src.startswith('{>>', k):
                        e = src.find('<<}', k)
                        if e > 0:
                            note = src[k + 3:e].strip()
                            k = e + 3
                    if self.log is not None:
                        self.log.append((self.where, re.sub(r'\{>>.*?<<\}', '', inner_src), note))
                    if self.review:
                        out.append('<mark>%s</mark>' % inner)
                        if note:
                            out.append(' <small>[%s]</small>' % self.text(note))
                    else:
                        out.append(inner)
                    i = k
                    continue
            if src.startswith('{>>', i):
                e = src.find('<<}', i)
                if e > 0:
                    flush()
                    if self.log is not None:
                        self.log.append((self.where, '(note on the passage or table that follows)', src[i + 3:e].strip()))
                    if self.review:
                        out.append('<small>[%s]</small>' % self.text(src[i + 3:e].strip()))
                    elif out and out[-1].endswith(' '):
                        out[-1] = out[-1].rstrip(' ')
                    elif buf and buf[-1] == ' ':
                        buf.pop()
                    i = e + 3
                    continue
            if src.startswith('**', i):
                j = src.find('**', i + 2)
                if j > 0:
                    flush()
                    out.append('<strong>%s</strong>' % self.render(src[i + 2:j]))
                    i = j + 2
                    continue
            if c == '*':
                j = src.find('*', i + 1)
                if j > 0 and src[i + 1] != ' ':
                    flush()
                    out.append('<em>%s</em>' % self.render(src[i + 1:j]))
                    i = j + 1
                    continue
            if c == '[':
                m = re.match(r'\[([^\]]+)\]\(([^)\s]+)\)', src[i:])
                if m:
                    flush()
                    label, url = self.render(m.group(1)), m.group(2)
                    if not re.match(r'^[a-z]+:', url) and self.base is not None:
                        url = posixpath.normpath(posixpath.join(self.base, url))     # links are written relative to the content file
                    if re.match(r'^https?://', url) or '/games/' in '/' + url:
                        out.append('<a href="%s" target="_blank" rel="noopener">%s (opens in a new tab)</a>' % (html.escape(url), label))
                    else:
                        out.append('<a href="%s">%s</a>' % (html.escape(url), label))
                    i += m.end()
                    continue
            if c == '<':
                m = ALLOWED_INLINE_HTML.match(src[i:])
                if m:
                    flush()
                    out.append(m.group(0).replace('<br/>', '<br>').replace('<br />', '<br>'))
                    i += m.end()
                    continue
                problem('High', self.where, 'only <sup>, <sub>, <kbd> and <br> may be typed as HTML; found %r' % src[i:i + 20])
            buf.append(c)
            i += 1
        flush()
        return ''.join(out).replace('\x00', '')

    def plain(self, src):
        """The reading text of an inline string, with no markup and no review marks."""
        s = re.sub(r'\{>>.*?<<\}', '', src)
        s = s.replace('{==', '').replace('==}', '')
        s = re.sub(r'\*\*|\*|`', '', s)
        s = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', s)
        s = re.sub(r'</?(?:sup|sub|kbd|br)\s*/?>', '', s)
        s = re.sub(r'\\(.)', r'\1', s)
        return self.smart(s).strip()


# ============================================================================ block Markdown
FENCE_KINDS = ('objectives', 'tech-box', 'plain-box', 'callout', 'definition', 'key-concept',
               'answers', 'solution', 'summary', 'references', 'questions', 'module-map', 'course-map')
LIST_RE = re.compile(r'^(-|\d+\.|[a-z]\.) +(.*)$')


def split_row(line):
    cells, cur, i = [], [], 0
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|') and not s.endswith('\\|'):
        s = s[:-1]
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s) and s[i + 1] == '|':
            cur.append('\\|')
            i += 2
            continue
        if s[i] == '|':
            cells.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(s[i])
        i += 1
    cells.append(''.join(cur).strip())
    return cells


class Page:
    """Renders one Markdown body to HTML with the CPCC components."""

    def __init__(self, course, item, review=False, log=None):
        self.course, self.item = course, item
        self.where = item['path'] if item else 'content/index.md'
        self.inline = Inline(review, log, self.where)
        self.level = 1                 # level of the last heading in the page flow
        self.ids = {}
        self.review = review

    # ---- helpers
    def uid(self, text):
        base = anchor(text)
        k = self.ids.get(base, 0)
        self.ids[base] = k + 1
        return base if not k else '%s-%d' % (base, k + 1)

    def box_heading(self, tag, text, cls=None):
        """A heading inside a styled box. The tag is fixed by the stylesheet; aria-level keeps the
        heading order right for screen readers."""
        want = min(self.level + 1, 6)
        attr = ' class="%s"' % cls if cls else ''
        aria = ' aria-level="%d"' % want if want != int(tag[1]) else ''
        return '<%s%s%s>%s</%s>' % (tag, attr, aria, self.inline.render(text), tag)

    def box_title(self, text):
        want = min(self.level + 1, 6)
        return '<div class="callout-title" role="heading" aria-level="%d">%s</div>' % (want, self.inline.render(text))

    # ---- blocks
    def blocks(self, lines, depth=0):
        out, i, n = [], 0, len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            # fenced component
            m = re.match(r'^:::\s*([a-z-]+)\s*(.*)$', line)
            if m:
                kind, title = m.group(1), m.group(2).strip()
                if kind not in FENCE_KINDS:
                    problem('High', self.where, 'unknown block "::: %s". Known blocks: %s' % (kind, ', '.join(FENCE_KINDS)))
                j = i + 1
                while j < n and lines[j].strip() != ':::':
                    if re.match(r'^:::\s*[a-z-]+', lines[j]):
                        problem('High', self.where, 'a ::: block cannot sit inside another ::: block (near "%s")' % lines[j].strip())
                    j += 1
                if j >= n:
                    problem('High', self.where, 'the block "::: %s" is not closed with :::' % kind)
                out.append(self.fence(kind, title, lines[i + 1:j]))
                i = j + 1
                continue
            if line.strip() == ':::':
                problem('High', self.where, 'a closing ::: has no opening block')
                i += 1
                continue
            # heading
            m = re.match(r'^(#{1,6}) +(.*?)\s*#*$', line)
            if m:
                lvl = len(m.group(1))
                if lvl == 1 or lvl > 4:
                    problem('High', self.where, 'headings in a page are ##, ### or #### (found "%s")' % line.strip())
                    lvl = min(max(lvl, 2), 4)
                if depth == 0:
                    if lvl > self.level + 1:
                        problem('Medium', self.where, 'heading level jumps from %d to %d at "%s"' % (self.level, lvl, m.group(2)))
                    self.level = lvl
                text = m.group(2)
                out.append('<h%d id="%s">%s</h%d>' % (lvl, self.uid(self.inline.plain(text)), self.inline.render(text), lvl))
                i += 1
                continue
            # table
            if line.lstrip().startswith('|'):
                j = i
                while j < n and lines[j].lstrip().startswith('|'):
                    j += 1
                out.append(self.table(lines[i:j]))
                i = j
                continue
            # list
            m = LIST_RE.match(line)
            if m:
                marker = m.group(1)
                kind = 'ul' if marker == '-' else ('ol' if marker[0].isdigit() else 'ola')
                items = []
                while i < n:
                    m = LIST_RE.match(lines[i])
                    if m and (('ul' if m.group(1) == '-' else ('ol' if m.group(1)[0].isdigit() else 'ola')) == kind):
                        items.append(m.group(2))
                        i += 1
                    elif lines[i].startswith('  ') and lines[i].strip() and items:
                        items[-1] += ' ' + lines[i].strip()
                        i += 1
                    else:
                        break
                tag, attr = ('ul', '') if kind == 'ul' else ('ol', '' if kind == 'ol' else ' type="a"')
                out.append('<%s%s>\n%s\n</%s>' % (tag, attr, '\n'.join('    <li>%s</li>' % self.inline.render(t) for t in items), tag))
                continue
            if line.lstrip().startswith('<') and not ALLOWED_INLINE_HTML.match(line.lstrip()):
                problem('High', self.where, 'HTML blocks are not part of the course Markdown (found "%s")' % line.strip()[:50])
            if re.match(r'^(```|~~~)', line):
                problem('High', self.where, 'code fences are not part of the course Markdown; use a table or `inline code`')
            # paragraph
            j = i
            para = []
            while j < n and lines[j].strip() and not re.match(r'^(:::|#{1,6} |\|)', lines[j].lstrip()) and not (j > i and LIST_RE.match(lines[j])):
                para.append(lines[j].strip())
                j += 1
            if j == i:                      # a line no rule claims is shown as written
                para.append(lines[j].strip())
                j += 1
            rendered = self.inline.render(' '.join(para))
            if rendered.strip():
                out.append('<p>%s</p>' % rendered)
            i = j
        return out

    def table(self, rows):
        if len(rows) < 2 or not re.match(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$', rows[1].strip()):
            problem('High', self.where, 'a table needs a header row and a |---|---| row (near "%s")' % rows[0].strip()[:50])
            return ''
        head = split_row(rows[0])
        align = []
        for c in split_row(rows[1]):
            align.append('text-center' if c.startswith(':') and c.endswith(':') else ('' ))
        while len(align) < len(head):
            align.append('')

        def cls(k):
            return ' class="%s"' % align[k] if k < len(align) and align[k] else ''

        out = ['<div class="table-container" data-label="%s">' % html.escape(self.table_label(head)), '<table>',
               '    <thead><tr>%s</tr></thead>' % ''.join('<th scope="col"%s>%s</th>' % (cls(k), self.inline.render(h)) for k, h in enumerate(head)),
               '    <tbody>']
        for r in rows[2:]:
            cells = split_row(r)
            if len(cells) != len(head):
                problem('High', self.where, 'a table row has %d cells and its header has %d (row "%s")' % (len(cells), len(head), r.strip()[:50]))
            out.append('        <tr>%s</tr>' % ''.join('<td%s>%s</td>' % (cls(k), self.inline.render(c)) for k, c in enumerate(cells)))
        out += ['    </tbody>', '</table>', '</div>']
        return '\n'.join(out)

    def table_label(self, head):
        self.tables = getattr(self, 'tables', 0) + 1
        cols = ', '.join(self.inline.plain(h) for h in head if h.strip())
        return ('Table %d. Columns: %s' % (self.tables, cols))[:140]

    def fence(self, kind, title, lines):
        if kind == 'objectives':
            head = self.box_heading('h3', title or self.course['labels']['objectives'])
            body = [l for l in lines if l.strip()]
            if body == ['@module']:
                inner = self.auto_objectives(whole_module=True)
            elif body:
                inner = '\n'.join(self.blocks(lines, 1))
            else:
                inner = self.auto_objectives()
            return '<div class="objectives-box objectives-box--plain">\n%s\n%s\n</div>' % (head, inner)
        if kind in ('tech-box', 'plain-box'):
            default = self.course['labels']['tech_box' if kind == 'tech-box' else 'plain_box']
            return '<div class="%s">\n%s\n<div class="callout-content">\n%s\n</div>\n</div>' % (
                kind, self.box_title(title or default), '\n'.join(self.blocks(lines, 1)))
        if kind == 'callout':
            m = re.match(r'^(tip|warning|info|danger)\b\s*(.*)$', title)
            if not m:
                problem('High', self.where, 'write a callout as "::: callout tip Title" (tip, warning, info or danger)')
                variant, text = 'info', title
            else:
                variant, text = m.group(1), m.group(2)
            default = {'tip': self.course['labels']['callout_tip'], 'warning': self.course['labels']['callout_warning']}.get(variant, '')
            return '<div class="callout callout-%s">\n%s\n<div class="callout-content">\n%s\n</div>\n</div>' % (
                variant, self.box_title(text or default), '\n'.join(self.blocks(lines, 1)))
        if kind == 'definition':
            want = min(self.level + 1, 6)
            body = ' '.join(l.strip() for l in lines if l.strip())
            return ('<div class="definition">\n<div class="definition-term" role="heading" aria-level="%d">%s</div>\n'
                    '<p class="definition-text">%s</p>\n</div>') % (want, self.inline.render(title), self.inline.render(body))
        if kind == 'key-concept':
            return '<div class="key-concept key-concept--plain">\n%s\n%s\n</div>' % (
                self.box_heading('h4', title), '\n'.join(self.blocks(lines, 1)))
        if kind == 'answers':
            label = self.course['labels']['answers'] + (': ' + title if title else '')
            return '<details class="answer">\n<summary>%s</summary>\n<div class="reveal">\n%s\n</div>\n</details>' % (
                self.inline.render(label), '\n'.join(self.blocks(lines, 1)))
        if kind == 'solution':
            # data-earned keeps the solution open when the pointer moves away (a CPCC script option)
            label = self.course['labels']['solution'] + (': ' + title if title else '')
            return ('<div class="solution-toggle" data-earned="1">\n<div class="solution-bar">%s</div>\n'
                    '<div class="solution-body">\n%s\n</div>\n</div>') % (self.inline.render(label), '\n'.join(self.blocks(lines, 1)))
        if kind == 'summary':
            return '<div class="summary-box summary-box--plain">\n%s\n%s\n</div>' % (
                self.box_heading('h3', title or self.course['labels']['summary']), '\n'.join(self.blocks(lines, 1)))
        if kind == 'references':
            return '<div class="references-section">\n%s\n%s\n</div>' % (
                self.box_heading('h3', title), '\n'.join(self.blocks(lines, 1)))
        if kind == 'questions':
            m = re.match(r'^(self-check)\b\s*(.*)$', title)
            if not m:
                problem('High', self.where, 'write a question set as "::: questions self-check Title"')
            return self.questions(m.group(2) if m else title, lines)
        if kind == 'module-map':
            return self.course['render_module_map'](self.item['module'], self.item, heading_level=min(self.level + 1, 4))
        if kind == 'course-map':
            return self.course['render_course_map'](self)
        return ''

    def questions(self, title, lines):
        """A "::: questions self-check" block. Each question begins with "### number", then its text, then one
        "- [ ] choice" line for each choice with the correct one ticked "- [x]", then an optional
        "**Explanation:** text" line. assets/course-questions.js builds the buttons from the data written here."""
        items, q = [], None
        for line in lines:
            s = line.strip()
            if not s:
                continue
            m = re.match(r'^### +(.*)$', s)
            if m:
                q = {'id': m.group(1).strip(), 'raw': [], 'opts': [], 'correct': -1, 'explain': ''}
                items.append(q)
                continue
            if q is None:
                problem('High', self.where, 'in a question set, each question begins with a "### number" line (found "%s")' % s[:50])
                continue
            m = re.match(r'^- \[( |x)\] +(.*)$', s)
            if m:
                if m.group(1) == 'x':
                    if q['correct'] >= 0:
                        problem('High', self.where, 'question %s has more than one ticked answer' % q['id'])
                    q['correct'] = len(q['opts'])
                q['opts'].append(self.inline.render(m.group(2)))
                continue
            m = re.match(r'^\*\*Explanation:\*\* +(.*)$', s)
            if m:
                q['explain'] = self.inline.render(m.group(1))
                continue
            if not q['opts']:
                q['raw'].append(s)
            else:
                problem('High', self.where, 'question %s: this line was not understood: "%s"' % (q['id'], s[:50]))
        if not items:
            problem('High', self.where, 'the question set has no questions')
        for q in items:
            if not q['raw']:
                problem('High', self.where, 'question %s has no text' % q['id'])
            if not 2 <= len(q['opts']) <= 8:
                problem('High', self.where, 'question %s needs 2 to 8 choices; it has %d' % (q['id'], len(q['opts'])))
            if q['correct'] < 0:
                problem('High', self.where, 'question %s has no ticked answer. Tick the correct choice: - [x]' % q['id'])
        labels = {k: v for k, v in self.course['labels'].items() if k.startswith('q_')}
        data = {'mode': 'self-check', 'level': min(self.level + 1, 6), 'labels': labels,
                'items': [{'id': q['id'], 'q': self.inline.render(' '.join(q['raw'])), 'opts': q['opts'],
                           'correct': q['correct'], 'explain': q['explain']} for q in items]}
        head = '<div class="assessment-header">\n%s\n</div>\n' % self.box_heading('h3', title) if title else ''
        return ('<div class="assessment-section" data-questions="self-check">\n%s'
                '<script type="application/json" class="questions-data">%s</script>\n</div>') % (
                    head, json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))

    def auto_objectives(self, whole_module=False):
        ids = [str(x) for x in self.item.get('mlos', [])]
        if whole_module:
            number = self.item['module'].split()[-1]
            ids = sorted(k for k in self.course['mlos'] if k.startswith(number + '.'))
        if not ids:
            problem('High', self.where, 'an empty "::: objectives" block needs  mlos: ["1.1", ...]  in the page header')
            return ''
        rows = []
        for mid in ids:
            if mid not in self.course['mlos']:
                problem('High', self.where, 'MLO %s is not in content/objectives.md' % mid)
                continue
            rows.append('    <li><strong>MLO %s:</strong> %s</li>' % (mid, self.inline.text(self.course['mlos'][mid]['text'])))
        intro = self.course['labels']['objectives_intro_module' if whole_module else 'objectives_intro']
        return '<p>%s</p>\n<ul>\n%s\n</ul>' % (self.inline.text(intro), '\n'.join(rows))


# ============================================================================ the course
DEFAULT_LABELS = {
    'module_index': 'Module Index',
    'return_to_index': 'Return to Course Index',
    'in_canvas': 'in Canvas',
    'new_tab': 'opens in a new tab',
    'objectives': 'Learning Objectives',
    'objectives_intro': 'When you finish this section, you will be able to:',
    'objectives_intro_module': 'When you finish this module, you will be able to:',
    'tech_box': 'Technical Overview',
    'plain_box': 'In Plain Terms',
    'callout_tip': 'On the Job',
    'callout_warning': 'Where Students Trip',
    'answers': 'Show the Answers',
    'solution': 'Show the Worked Solution',
    'summary': 'In This Section You Learned',
    'next': 'Next',
    'next_in_canvas': 'Open it from your Canvas course.',
    'last_item': 'This is the last item in the module.',
    'all_new': 'This whole page is new writing.',
    'q_number': 'Question {n} of {total}',
    'q_unanswered': 'Not yet answered.',
    'q_check': 'Check My Answers',
    'q_retry': 'Try Again',
    'q_missing': 'Answer every question before you check your answers. Questions still to answer: {n}.',
    'q_score': '{right} of {total} correct: {points} of 100 points',
    'q_correct': 'Correct.',
    'q_incorrect': 'Not correct. The correct answer is {letter}.',
    'q_all_correct': 'All {total} answers are correct.',
    'q_some_wrong': 'Read the explanation under each question. Select Try Again to answer the set again.',
    'q_self_check_note': 'This activity is ungraded and allows for unlimited attempts.',
    'review_banner': 'Review copy. Highlighted text is new or changed wording. Text in [brackets] names its source. Neither appears in the published site.',
}


# Where each of those words came from, for the content log. "Package" is the CPCC Master Style Package.
LABEL_SOURCES = {
    'module_index': 'New. The package calls the bar "Unit Index"; this course has modules.',
    'return_to_index': 'Package (docs/STYLE-GUIDE.md).',
    'in_canvas': 'New. Marks an item that is opened from Canvas.',
    'new_tab': 'New. Added to every link that opens a new browser tab.',
    'objectives': 'Package (the Learning Objectives box).',
    'objectives_intro': 'New. The package line is "After completing this unit, you will be able to:".',
    'objectives_intro_module': 'New. The package line is "After completing this unit, you will be able to:".',
    'tech_box': 'Package (component title).',
    'plain_box': 'Package (component title).',
    'callout_tip': 'Package (component title).',
    'callout_warning': 'Package (component title).',
    'answers': 'New. The bar that opens the answers to a practice set.',
    'solution': 'New. The bar that opens a worked solution.',
    'summary': 'New. The package title is "In This Unit You Learned".',
    'next': 'Package (the Next line at the end of a page).',
    'next_in_canvas': 'New. Follows the Next line when the next item runs in Canvas.',
    'last_item': 'New. Ends the last page of a module.',
    'all_new': 'New. Shown only in review mode.',
    'q_number': 'New. The heading of each question in a question set.',
    'q_unanswered': 'Package (cpcc-quiz-engine.js).',
    'q_check': 'New. The button that checks a question set.',
    'q_retry': 'New. The button that clears a question set.',
    'q_missing': 'New. Shown when the learner checks a set with a question unanswered.',
    'q_score': 'New. The result line of a question set. Each question is worth 100 divided by the number of questions.',
    'q_correct': 'New. Shown on a correct answer.',
    'q_incorrect': 'New. Shown on an incorrect answer.',
    'q_all_correct': 'New. Shown when every answer is correct.',
    'q_some_wrong': 'New. Shown when an answer is incorrect.',
    'q_self_check_note': 'C5F2, Reflection Exemplar, Directions (word for word).',
    'review_banner': 'New. Shown only in review mode.',
}


def load_course(repo):
    cdir = os.path.join(repo, 'content')
    meta, body = split_front_matter(read(os.path.join(cdir, 'index.md')), 'content/index.md')
    labels = dict(DEFAULT_LABELS)
    for k, v in meta.items():
        if k.startswith('label_'):
            labels[k[6:]] = v
    course = {'meta': meta, 'body': body, 'labels': labels, 'modules': [], 'mlos': {}, 'clos': []}

    # objectives
    ometa, obody = split_front_matter(read(os.path.join(cdir, 'objectives.md')), 'content/objectives.md')
    for line in obody.split('\n'):
        m = re.match(r'^- MLO (\d\.\d) \((\w+); CLO (\d)\): (.*)$', line)
        if m:
            course['mlos'][m.group(1)] = {'bloom': m.group(2), 'clo': int(m.group(3)), 'text': re.sub(r'\\(.)', r'\1', m.group(4))}
        m = re.match(r'^(\d)\. (.*) \((\w+)\)$', line)
        if m:
            course['clos'].append({'number': int(m.group(1)), 'text': re.sub(r'\\(.)', r'\1', m.group(2)), 'bloom': m.group(3)})

    # modules, in the order given in index.md
    for mdir in meta.get('modules', []):
        path = os.path.join(cdir, mdir)
        mmeta, mbody = split_front_matter(read(os.path.join(path, 'module.md')), 'content/%s/module.md' % mdir)
        mod = {'dir': mdir, 'key': mmeta['module'], 'title': mmeta['title'], 'name': '%s: %s' % (mmeta['module'], mmeta['title']),
               'statement': mbody.strip(), 'items': []}
        for fname in sorted(os.listdir(path)):
            if not re.match(r'^\d\d-.*\.md$', fname):
                continue
            rel = 'content/%s/%s' % (mdir, fname)
            imeta, ibody = split_front_matter(read(os.path.join(path, fname)), rel)
            item = dict(imeta)
            item.update({'path': rel, 'body': ibody, 'slug': slug_of(fname), 'dir': mdir, 'order': int(fname[:2]), 'mod': mod})
            for need in ('item', 'type'):
                if need not in item:
                    raise BuildError('%s: the header needs  %s:' % (rel, need))
            if item['type'] == 'page':
                item['page'] = '%s/%s' % (mdir, item['slug'])
                item['url'] = 'index.html?page=' + item['page']
                for need in ('label', 'title', 'subtitle'):
                    if not item.get(need):
                        problem('High', rel, 'a page header needs  %s:' % need)
            elif item['type'] == 'game':
                item['url'] = item['file']
            elif item['type'] == 'video':
                item['url'] = item.get('url') or ''
            mod['items'].append(item)
        course['modules'].append(mod)
    return course


def visible(item):
    """Videos are listed only after the instructor adds them."""
    return not (item['type'] == 'video' and (item.get('status') != 'ready' or not item.get('url')))


def item_entry(course, item, prefix, current=None, with_link=True):
    """One item as it appears in an index: a link, or plain text with where it runs."""
    L = course['labels']
    name = html.escape(item['item'], quote=False)
    if item is current:
        return name, True
    if item['type'] == 'page' and with_link:
        return '<a href="%s%s">%s</a>' % (prefix, item['url'], name), False
    if item['type'] == 'game' and with_link:
        return '<a href="%s%s" target="_blank" rel="noopener">%s (%s)</a>' % (prefix, item['url'], name, L['new_tab']), False
    if item['type'] == 'video' and with_link:
        return '<a href="%s" target="_blank" rel="noopener">%s (%s)</a>' % (html.escape(item['url']), name, L['new_tab']), False
    if item['type'] in CANVAS_TYPES:
        return '%s (%s)' % (name, L['in_canvas']), False
    return name, False


def module_index(course, item):
    mod = item['mod']
    L = course['labels']
    rows = ['<nav class="toc" id="tocNav" aria-label="%s">' % html.escape(L['module_index']),
            '    <div class="toc-header">%s: %s</div>' % (html.escape(L['module_index']), html.escape(mod['name'], quote=False))]
    for it in mod['items']:
        if not visible(it):
            continue
        text, is_current = item_entry(course, it, '', current=item)
        if is_current:
            rows.append('    <div class="toc-item current" id="tocCurrent">%s</div>' % text)
        else:
            rows.append('    <div class="toc-item">%s</div>' % text)
    rows.append('    <div class="toc-item"><a href="index.html" data-contents-link>%s</a></div>' % html.escape(L['return_to_index']))
    rows.append('</nav>')
    return '\n'.join(rows)


# An item whose header has course_index: "hidden" is left off the Course Index. It still appears in its
# module's Module Index bar and in the "Next" line (instructor errata, December 19, 2026: the Pre-Test).
HIDDEN_MARK = ' {not on the Course Index}'


def on_course_index(item):
    return item.get('course_index') != 'hidden'


def render_module_map(course, mod, current=None, prefix='', heading_level=3, course_index=False):
    """The items of one module in order, under Learn, Apply, Assess and Reflect where the module has parts."""
    items = [it for it in mod['items'] if visible(it) and (on_course_index(it) or not course_index)]
    out = []
    if any(it.get('part') for it in items):
        for part in PART_ORDER:
            group = [it for it in items if it.get('part') == part]
            if not group:
                continue
            out.append('<h%d>%s</h%d>' % (heading_level, part, heading_level))
            out.append('<ul>\n%s\n</ul>' % '\n'.join('    <li>%s</li>' % item_entry(course, it, prefix, current)[0] for it in group))
    else:
        out.append('<ul>\n%s\n</ul>' % '\n'.join('    <li>%s</li>' % item_entry(course, it, prefix, current)[0] for it in items))
    return '\n'.join(out)


def next_line(course, item):
    L = course['labels']
    items = [it for it in item['mod']['items'] if visible(it)]
    k = items.index(item)
    if k + 1 >= len(items):
        return ''
    nxt = items[k + 1]
    name = html.escape(nxt['item'], quote=False)
    if nxt['type'] in CANVAS_TYPES:
        return '<p><strong>%s:</strong> %s (%s). %s</p>' % (html.escape(L['next']), name, html.escape(L['in_canvas']), html.escape(L['next_in_canvas']))
    return '<p><strong>%s:</strong> %s</p>' % (html.escape(L['next']), name)


FRAME = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="robots" content="noindex">
    <title>{title}</title>
    <base href="{base}">
    <link rel="icon" href="data:,">
    <link rel="stylesheet" href="_design/cpcc-course-design.css">
    <link rel="stylesheet" href="_design/cpcc-engine.css">
    <script src="_design/cpcc-course-design.js" defer></script>
    <script src="assets/course-access.js" defer></script>
    <script src="assets/course-questions.js" defer></script>
</head>
<body>
    <div class="course-container">
        <header class="module-header">
            <div class="module-label">{label}</div>
            <h1 class="module-title">{h1}</h1>
            <p class="module-subtitle">{subtitle}</p>
        </header>
{nav}
        <main class="content-area" id="main">
{banner}{body}
        </main>
        <footer class="module-footer">
            <p class="footer-text">{footer}</p>
        </footer>
    </div>
</body>
</html>
"""


def indent(text, spaces):
    pad = ' ' * spaces
    return '\n'.join((pad + l) if l.strip() else l for l in text.split('\n'))


def render_all(repo, review=False, base='../'):
    """Reads every content file the way the viewer does. Returns the course, {page key: HTML text}, and the review log.
    The HTML is a reference for testing the viewer. The page key is what follows ?page= in a link; '' is the course index."""
    course = load_course(repo)
    log = []
    course['render_module_map'] = lambda mod_key, item, heading_level=3: render_module_map(course, item['mod'], item, '', heading_level)
    pages = {}
    meta = course['meta']
    footer = html.escape(meta['footer'], quote=False)
    banner = ('            <div class="callout callout-info"><div class="callout-content"><p>%s</p></div></div>\n'
              % html.escape(course['labels']['review_banner'])) if review else ''

    def course_map(page):
        out = []
        for mod in course['modules']:
            out.append('<h2 id="%s">%s</h2>' % (anchor(mod['name']), html.escape(mod['name'], quote=False)))
            out.append(render_module_map(course, mod, None, '', 3, course_index=True))
        page.level = 3
        return '\n'.join(out)

    course['render_course_map'] = course_map

    for mod in course['modules']:
        for item in mod['items']:
            if item['type'] != 'page':
                continue
            pg = Page(course, item, review, log)
            if not item['body'].strip():
                problem('High', item['path'], 'the page has no content yet')
            body = '\n'.join(pg.blocks(item['body'].split('\n')))
            nxt = next_line(course, item)
            if nxt:
                body += '\n' + nxt
            if item.get('all_new'):
                log.append((item['path'], '(the whole page)', item['all_new']))
                if review:
                    body = ('<div class="callout callout-info"><div class="callout-content"><p><mark>%s</mark> %s</p></div></div>\n'
                            % (html.escape(course['labels']['all_new']), html.escape(item['all_new'], quote=False))) + body
            inl = Inline(review, log, item['path'])
            pages[item['page']] = FRAME.format(
                title='%s | %s' % (html.escape(inl.plain(item['item']), quote=False), html.escape(meta['title'], quote=False)),
                base=base, label=inl.render(item['label']), h1=inl.render(item['title']), subtitle=inl.render(item['subtitle']),
                nav=indent(module_index(course, item), 8), banner=banner, body=indent(body, 12), footer=footer)

    pg = Page(course, None, review, log)
    body = '\n'.join(pg.blocks(course['body'].split('\n')))
    inl = Inline(review, log, 'content/index.md')
    pages[''] = FRAME.format(
        title=html.escape(meta['title'], quote=False), base=base,
        label=inl.render(meta['index_label']), h1=inl.render(meta['title']), subtitle=inl.render(meta['index_subtitle']),
        nav='', banner=banner, body=indent(body, 12), footer=footer).replace('\n\n        <main', '\n        <main')
    return course, pages, log


# ============================================================================ the course map in content/index.md
def course_map_lines(course):
    """The course map as Markdown. index.html reads this block to build the Course Index, the Module Index
    bar on every page, and the "Next" line. Links are written relative to content/."""
    L = course['labels']
    out = []
    for mod in course['modules']:
        out += ['## ' + mod['name'], '']
        items = [it for it in mod['items'] if visible(it)]
        groups = [(p, [it for it in items if it.get('part') == p]) for p in PART_ORDER] if any(it.get('part') for it in items) else [(None, items)]
        for part, group in groups:
            if not group:
                continue
            if part:
                out += ['### ' + part, '']
            for it in group:
                if it['type'] == 'page':
                    out.append('- [%s](%s/%s)' % (it['item'], it['dir'], os.path.basename(it['path'])))
                elif it['type'] == 'game':
                    out.append('- [%s](../%s)' % (it['item'], it['file']))
                elif it['type'] == 'video':
                    out.append('- [%s](%s)' % (it['item'], it['url']))
                else:
                    out.append('- %s (%s)' % (it['item'], L['in_canvas']))
                if not on_course_index(it):
                    out[-1] += HIDDEN_MARK
            out.append('')
    return out[:-1]


def split_course_map(body):
    """Returns (text before the block, the lines inside it, text after it), or None when there is no block."""
    lines = body.split('\n')
    try:
        a = next(k for k, l in enumerate(lines) if l.strip() == '::: course-map')
        b = next(k for k in range(a + 1, len(lines)) if lines[k].strip() == ':::')
    except StopIteration:
        return None
    return lines[:a + 1], lines[a + 1:b], lines[b:]


def write_course_map(repo):
    path = os.path.join(repo, 'content', 'index.md')
    text = read(path)
    end = text.find('\n---', 4) + 4
    parts = split_course_map(text[end:])
    if parts is None:
        raise BuildError('content/index.md has no "::: course-map" block')
    new = text[:end] + '\n'.join(parts[0] + course_map_lines(load_course(repo)) + parts[2])
    if new != text:
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new)
    return new != text


def write_content_log(path, log, labels=None):
    rows = ['# Content log', '',
            'Every passage below is new or changed wording. It is marked in the Markdown file, and it is highlighted when a page is opened in review mode',
            '(add `&review=1` to the page address). The note names where the wording or the facts came from.', '',
            'The last table lists the words on the page frame, the buttons, and the messages. They are the `label_` lines in `content/index.md`,',
            'and a change to a line there changes the words on every page.', '']
    last, seen, k = None, set(), 0
    for where, text, note in log:
        if (where, text, note) in seen:
            continue
        seen.add((where, text, note))
        if where != last:
            rows += ['', '## ' + where, '', '| # | New or changed wording | Source note |', '|---|---|---|']
            last, k = where, 0
        k += 1
        clean = re.sub(r'\*\*|`', '', text).replace('|', '\\|')
        rows.append('| %d | %s | %s |' % (k, clean, note.replace('|', '\\|')))
    if labels:
        rows += ['', '## Words on the page frame, the buttons, and the messages', '', '| Line in content/index.md | Wording | Source |', '|---|---|---|']
        for key in DEFAULT_LABELS:
            rows.append('| `label_%s` | %s | %s |' % (key, labels[key].replace('|', '\\|'), LABEL_SOURCES.get(key, 'New.')))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(rows) + '\n')


def main():
    ap = argparse.ArgumentParser(description='Read the course Markdown and report problems. With --reference, also write a test copy of every page.')
    ap.add_argument('--repo', default=REPO, help='the repository folder (default: the folder above tools/)')
    ap.add_argument('--reference', metavar='DIR', help='write a reference copy of every page to DIR, for testing the viewer')
    ap.add_argument('--review', action='store_true', help='with --reference: show the review marks')
    ap.add_argument('--log', metavar='FILE', help='write the content log (every marked passage) to FILE')
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)
    try:
        course, pages, log = render_all(repo, review=args.review)
    except BuildError as e:
        print('STOPPED: %s' % e)
        return 2
    if args.reference:
        out = os.path.abspath(args.reference)
        os.makedirs(out, exist_ok=True)
        for key, text in pages.items():
            with open(os.path.join(out, (key.replace('/', '__') or 'index') + '.html'), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
    if args.log:
        write_content_log(os.path.abspath(args.log), log, course['labels'])
    high = [p for p in PROBLEMS if p[0] == 'High']
    for sev, where, msg in PROBLEMS:
        print('%-6s %s: %s' % (sev, where, msg))
    seen = set()
    for where, need in OPEN_INPUTS:
        if (where, need) not in seen:
            seen.add((where, need))
            print('Open   %s: %s' % (where, need))
    print('coursemd: %d pages read, %d problems (%d High), %d open inputs' % (len(pages), len(PROBLEMS), len(high), len(seen)))
    return 1 if high else 0


if __name__ == '__main__':
    sys.exit(main())
