/* course-viewer.js
   Displays the course. The content of the course is the Markdown files in content/.
   index.html loads this script, and this script:

     1. reads content/index.md      the course settings and the course map
     2. reads the Markdown file named in the link, for example
            index.html?page=module-1/section-1-decimal
        (index.html with no page shows the Course Index)
     3. turns the Markdown into the CPCC components and places it in the page frame.

   It adds no styles. The look comes from _design/cpcc-course-design.css and _design/cpcc-engine.css,
   which are used unchanged. A "::: questions" block is placed on the page by this script and then run
   by assets/course-questions.js.
   The Markdown this script reads is described in README.md, "Writing a page".
   tools/coursemd.py reads the same Markdown the same way; the two are tested against each other.

   Add &review=1 to a link to see the review marks: new or changed wording is highlighted, and
   source notes are shown in [brackets].
*/
(function () {
    'use strict';

    var PART_ORDER = ['Learn', 'Apply', 'Assess', 'Reflect'];
    var OPEN_LABEL = 'To be added by the instructor';
    var LABELS = {
        module_index: 'Module Index',
        return_to_index: 'Return to Course Index',
        in_canvas: 'in Canvas',
        new_tab: 'opens in a new tab',
        objectives: 'Learning Objectives',
        objectives_intro: 'When you finish this section, you will be able to:',
        objectives_intro_module: 'When you finish this module, you will be able to:',
        tech_box: 'Technical Overview',
        plain_box: 'In Plain Terms',
        callout_tip: 'On the Job',
        callout_warning: 'Where Students Trip',
        answers: 'Show the Answers',
        solution: 'Show the Worked Solution',
        summary: 'In This Section You Learned',
        next: 'Next',
        next_in_canvas: 'Open it from your Canvas course.',
        last_item: 'This is the last item in the module.',
        all_new: 'This whole page is new writing.',
        review_banner: 'Review copy. Highlighted text is new or changed wording. Text in [brackets] names its source. Neither appears in the published site.',
        q_number: 'Question {n} of {total}',
        q_unanswered: 'Not yet answered.',
        q_check: 'Check My Answers',
        q_retry: 'Try Again',
        q_missing: 'Answer every question before you check your answers. Questions still to answer: {n}.',
        q_score: '{right} of {total} correct: {points} of 100 points',
        q_correct: 'Correct.',
        q_incorrect: 'Not correct. The correct answer is {letter}.',
        q_all_correct: 'All {total} answers are correct.',
        q_some_wrong: 'Read the explanation under each question. Select Try Again to answer the set again.',
        q_self_check_note: 'This activity is ungraded and allows for unlimited attempts.',
        loading: 'Loading the page.',
        not_found: 'This page was not found.',
        not_found_help: 'Check the link, or open the Course Index.',
        load_error: 'The page could not be loaded.',
        load_error_help: 'Reload the page. If you opened index.html from a folder on your computer, it cannot read the course files that way. Open the course from its web address.'
    };

    var query = new URLSearchParams(window.location.search);
    var REVIEW = query.get('review') === '1';

    /* ------------------------------------------------------------------ small helpers */
    function esc(s, quote) {
        s = String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
        if (quote) s = s.replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
        return s;
    }

    function normpath(path) {
        var out = [];
        path.split('/').forEach(function (part) {
            if (part === '' || part === '.') return;
            if (part === '..') { if (out.length && out[out.length - 1] !== '..') out.pop(); else out.push('..'); return; }
            out.push(part);
        });
        return out.join('/');
    }

    function dirname(path) {
        var k = path.lastIndexOf('/');
        return k < 0 ? '' : path.slice(0, k);
    }

    function anchor(text) {
        var s = text.replace(/<[^>]+>/g, '').toLowerCase();
        s = s.replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
        return s || 'section';
    }

    function pageHref(key) {
        return 'index.html?page=' + key + (REVIEW ? '&review=1' : '');
    }

    function indexHref() {
        return 'index.html' + (REVIEW ? '?review=1' : '');
    }

    /* 'content/module-1/02-section-1-decimal.md' -> 'module-1/section-1-decimal' */
    function pageKey(path) {
        var p = path.replace(/^content\//, '').replace(/\.(md|html)$/, '');
        var parts = p.split('/');
        parts[parts.length - 1] = parts[parts.length - 1].replace(/^\d+-/, '');
        return parts.join('/');
    }

    function splitFrontMatter(text, where) {
        text = text.replace(/\r\n/g, '\n');
        if (text.slice(0, 4) !== '---\n') throw new Error(where + ': the file must begin with a header between two --- lines');
        var end = text.indexOf('\n---', 4);
        if (end < 0) throw new Error(where + ': the header is not closed with ---');
        var meta = {};
        text.slice(4, end).split('\n').forEach(function (line) {
            if (!line.trim() || line.trim().charAt(0) === '#') return;
            var m = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(line);
            if (!m) return;
            var raw = m[2].trim();
            try { meta[m[1]] = raw ? JSON.parse(raw) : ''; } catch (e) { meta[m[1]] = raw; }
        });
        return { meta: meta, body: text.slice(end + 4).replace(/^\n+/, '') };
    }

    /* ------------------------------------------------------------------ inline Markdown */
    var ALLOWED_INLINE_HTML = /^<(\/?(?:sup|sub|kbd)|br ?\/?)>/;

    function Inline(where) {
        this.where = where || '';
        this.base = this.where.indexOf('content/') === 0 ? dirname(this.where) : null;
    }

    Inline.prototype.smart = function (s) {
        s = s.replace(/(^|[\s(\[])"/g, '$1“');
        s = s.replace(/"/g, '”');
        s = s.replace(/(^|[\s(\[“])'/g, '$1‘');
        return s.replace(/'/g, '’');
    };

    Inline.prototype.text = function (s) {
        return esc(this.smart(s), false);
    };

    Inline.prototype.link = function (label, url) {
        if (!/^[a-z]+:/.test(url) && this.base !== null) url = normpath(this.base + '/' + url);
        if (/^content\/.*\.md$/.test(url)) return '<a href="' + esc(pageHref(pageKey(url)), true) + '">' + label + '</a>';
        if (/^https?:\/\//.test(url) || ('/' + url).indexOf('/games/') >= 0) {
            return '<a href="' + esc(url, true) + '" target="_blank" rel="noopener">' + label + ' (opens in a new tab)</a>';
        }
        return '<a href="' + esc(url, true) + '">' + label + '</a>';
    };

    Inline.prototype.render = function (src) {
        var self = this, out = [], buf = [], i = 0, n = src.length, c, j, k, e, m, inner, note, need;

        function flush() {
            if (buf.length) { out.push(self.text(buf.join(''))); buf = []; }
        }

        while (i < n) {
            c = src.charAt(i);
            if (c === '\\' && i + 1 < n && '\\*`[]{}|<>#-.!_()'.indexOf(src.charAt(i + 1)) >= 0) {
                buf.push('\u0000' + src.charAt(i + 1));        /* kept out of the reach of the markup rules */
                i += 2;
                continue;
            }
            if (c === '`') {
                j = src.indexOf('`', i + 1);
                if (j > 0) {
                    flush();
                    out.push('<code>' + esc(src.slice(i + 1, j), false) + '</code>');
                    i = j + 1;
                    continue;
                }
            }
            if (src.startsWith('{{OPEN:', i)) {
                j = src.indexOf('}}', i);
                if (j > 0) {
                    flush();
                    need = src.slice(i + 7, j).trim();
                    out.push('<mark><strong>' + esc(OPEN_LABEL, true) + ':</strong> ' + self.text(need) + '</mark>');
                    i = j + 2;
                    continue;
                }
            }
            if (src.startsWith('{==', i)) {
                j = src.indexOf('==}', i);
                if (j >= 0) {
                    flush();
                    inner = self.render(src.slice(i + 3, j));
                    note = '';
                    k = j + 3;
                    if (src.startsWith('{>>', k)) {
                        e = src.indexOf('<<}', k);
                        if (e > 0) { note = src.slice(k + 3, e).trim(); k = e + 3; }
                    }
                    if (REVIEW) {
                        out.push('<mark>' + inner + '</mark>');
                        if (note) out.push(' <small>[' + self.text(note) + ']</small>');
                    } else {
                        out.push(inner);
                    }
                    i = k;
                    continue;
                }
            }
            if (src.startsWith('{>>', i)) {
                e = src.indexOf('<<}', i);
                if (e > 0) {
                    flush();
                    if (REVIEW) {
                        out.push('<small>[' + self.text(src.slice(i + 3, e).trim()) + ']</small>');
                    } else if (out.length && / $/.test(out[out.length - 1])) {
                        out[out.length - 1] = out[out.length - 1].replace(/ +$/, '');
                    }
                    i = e + 3;
                    continue;
                }
            }
            if (src.startsWith('**', i)) {
                j = src.indexOf('**', i + 2);
                if (j > 0) {
                    flush();
                    out.push('<strong>' + self.render(src.slice(i + 2, j)) + '</strong>');
                    i = j + 2;
                    continue;
                }
            }
            if (c === '*') {
                j = src.indexOf('*', i + 1);
                if (j > 0 && src.charAt(i + 1) !== ' ') {
                    flush();
                    out.push('<em>' + self.render(src.slice(i + 1, j)) + '</em>');
                    i = j + 1;
                    continue;
                }
            }
            if (c === '[') {
                m = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(src.slice(i));
                if (m) {
                    flush();
                    out.push(self.link(self.render(m[1]), m[2]));
                    i += m[0].length;
                    continue;
                }
            }
            if (c === '<') {
                m = ALLOWED_INLINE_HTML.exec(src.slice(i));
                if (m) {
                    flush();
                    out.push(m[0].replace('<br/>', '<br>').replace('<br />', '<br>'));
                    i += m[0].length;
                    continue;
                }
            }
            buf.push(c);
            i += 1;
        }
        flush();
        return out.join('').replace(/\u0000/g, '');
    };

    /* The reading text of an inline string, with no markup and no review marks. */
    Inline.prototype.plain = function (src) {
        var s = src.replace(/\{>>.*?<<\}/g, '');
        s = s.split('{==').join('').split('==}').join('');
        s = s.replace(/\*\*|\*|`/g, '');
        s = s.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');
        s = s.replace(/<\/?(?:sup|sub|kbd|br)\s*\/?>/g, '');
        s = s.replace(/\\(.)/g, '$1');
        return this.smart(s).trim();
    };

    /* ------------------------------------------------------------------ block Markdown */
    var LIST_RE = /^(-|\d+\.|[a-z]\.) +(.*)$/;

    function listKind(marker) {
        return marker === '-' ? 'ul' : (/^\d/.test(marker) ? 'ol' : 'ola');
    }

    function splitRow(line) {
        var cells = [], cur = [], i = 0, s = line.trim();
        if (s.charAt(0) === '|') s = s.slice(1);
        if (s.slice(-1) === '|' && s.slice(-2) !== '\\|') s = s.slice(0, -1);
        while (i < s.length) {
            if (s.charAt(i) === '\\' && s.charAt(i + 1) === '|') { cur.push('\\|'); i += 2; continue; }
            if (s.charAt(i) === '|') { cells.push(cur.join('').trim()); cur = []; }
            else cur.push(s.charAt(i));
            i += 1;
        }
        cells.push(cur.join('').trim());
        return cells;
    }

    function Page(course, item) {
        this.course = course;
        this.item = item;
        this.where = item ? item.path : 'content/index.md';
        this.inline = new Inline(this.where);
        this.level = 1;            /* level of the last heading in the page flow */
        this.ids = {};
        this.tables = 0;
    }

    Page.prototype.uid = function (text) {
        var base = anchor(text), k = this.ids[base] || 0;
        this.ids[base] = k + 1;
        return k ? base + '-' + (k + 1) : base;
    };

    /* A heading inside a styled box. The tag is fixed by the stylesheet; aria-level keeps the
       heading order right for screen readers. */
    Page.prototype.boxHeading = function (tag, text) {
        var want = Math.min(this.level + 1, 6);
        var aria = want !== parseInt(tag.charAt(1), 10) ? ' aria-level="' + want + '"' : '';
        return '<' + tag + aria + '>' + this.inline.render(text) + '</' + tag + '>';
    };

    Page.prototype.boxTitle = function (text) {
        var want = Math.min(this.level + 1, 6);
        return '<div class="callout-title" role="heading" aria-level="' + want + '">' + this.inline.render(text) + '</div>';
    };

    Page.prototype.blocks = function (lines, depth) {
        var out = [], i = 0, n = lines.length, line, m, j, kind, title, lvl, text, marker, items, para, rendered, tag, attr, self = this;
        depth = depth || 0;
        while (i < n) {
            line = lines[i];
            if (!line.trim()) { i += 1; continue; }
            m = /^:::\s*([a-z-]+)\s*(.*)$/.exec(line);
            if (m) {
                kind = m[1]; title = m[2].trim();
                j = i + 1;
                while (j < n && lines[j].trim() !== ':::') j += 1;
                out.push(this.fence(kind, title, lines.slice(i + 1, j)));
                i = j + 1;
                continue;
            }
            if (line.trim() === ':::') { i += 1; continue; }
            m = /^(#{1,6}) +(.*?)\s*#*$/.exec(line);
            if (m) {
                lvl = Math.min(Math.max(m[1].length, 2), 4);
                if (depth === 0) this.level = lvl;
                text = m[2];
                out.push('<h' + lvl + ' id="' + this.uid(this.inline.plain(text)) + '">' + this.inline.render(text) + '</h' + lvl + '>');
                i += 1;
                continue;
            }
            if (line.replace(/^\s+/, '').charAt(0) === '|') {
                j = i;
                while (j < n && lines[j].replace(/^\s+/, '').charAt(0) === '|') j += 1;
                out.push(this.table(lines.slice(i, j)));
                i = j;
                continue;
            }
            m = LIST_RE.exec(line);
            if (m) {
                kind = listKind(m[1]);
                items = [];
                while (i < n) {
                    m = LIST_RE.exec(lines[i]);
                    if (m && listKind(m[1]) === kind) { items.push(m[2]); i += 1; }
                    else if (lines[i].slice(0, 2) === '  ' && lines[i].trim() && items.length) { items[items.length - 1] += ' ' + lines[i].trim(); i += 1; }
                    else break;
                }
                tag = kind === 'ul' ? 'ul' : 'ol';
                attr = kind === 'ola' ? ' type="a"' : '';
                out.push('<' + tag + attr + '>\n' + items.map(function (t) { return '    <li>' + self.inline.render(t) + '</li>'; }).join('\n') + '\n</' + tag + '>');
                continue;
            }
            j = i;
            para = [];
            while (j < n && lines[j].trim() && !/^(:::|#{1,6} |\|)/.test(lines[j].replace(/^\s+/, '')) && !(j > i && LIST_RE.test(lines[j]))) {
                para.push(lines[j].trim());
                j += 1;
            }
            if (j === i) { para.push(lines[j].trim()); j += 1; }      /* a line no rule claims is shown as written */
            rendered = this.inline.render(para.join(' '));
            if (rendered.trim()) out.push('<p>' + rendered + '</p>');
            i = j;
        }
        return out;
    };

    Page.prototype.table = function (rows) {
        var self = this;
        if (rows.length < 2 || !/^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/.test(rows[1].trim())) return '';
        var head = splitRow(rows[0]);
        var align = splitRow(rows[1]).map(function (c) { return c.charAt(0) === ':' && c.slice(-1) === ':' ? 'text-center' : ''; });
        while (align.length < head.length) align.push('');
        function cls(k) { return k < align.length && align[k] ? ' class="' + align[k] + '"' : ''; }
        this.tables += 1;
        var cols = head.filter(function (h) { return h.trim(); }).map(function (h) { return self.inline.plain(h); }).join(', ');
        var label = ('Table ' + this.tables + '. Columns: ' + cols).slice(0, 140);
        var out = ['<div class="table-container" data-label="' + esc(label, true) + '">', '<table>',
            '    <thead><tr>' + head.map(function (h, k) { return '<th scope="col"' + cls(k) + '>' + self.inline.render(h) + '</th>'; }).join('') + '</tr></thead>',
            '    <tbody>'];
        rows.slice(2).forEach(function (r) {
            out.push('        <tr>' + splitRow(r).map(function (c, k) { return '<td' + cls(k) + '>' + self.inline.render(c) + '</td>'; }).join('') + '</tr>');
        });
        out.push('    </tbody>', '</table>', '</div>');
        return out.join('\n');
    };

    Page.prototype.fence = function (kind, title, lines) {
        var L = this.course.labels, body, m, variant, text, def, want, label;
        if (kind === 'objectives') {
            body = lines.filter(function (l) { return l.trim(); });
            var inner;
            if (body.length === 1 && body[0] === '@module') inner = this.autoObjectives(true);
            else if (body.length) inner = this.blocks(lines, 1).join('\n');
            else inner = this.autoObjectives(false);
            return '<div class="objectives-box objectives-box--plain">\n' + this.boxHeading('h3', title || L.objectives) + '\n' + inner + '\n</div>';
        }
        if (kind === 'tech-box' || kind === 'plain-box') {
            def = kind === 'tech-box' ? L.tech_box : L.plain_box;
            return '<div class="' + kind + '">\n' + this.boxTitle(title || def) + '\n<div class="callout-content">\n' + this.blocks(lines, 1).join('\n') + '\n</div>\n</div>';
        }
        if (kind === 'callout') {
            m = /^(tip|warning|info|danger)\b\s*(.*)$/.exec(title);
            if (m) { variant = m[1]; text = m[2]; } else { variant = 'info'; text = title; }
            def = variant === 'tip' ? L.callout_tip : (variant === 'warning' ? L.callout_warning : '');
            return '<div class="callout callout-' + variant + '">\n' + this.boxTitle(text || def) + '\n<div class="callout-content">\n' + this.blocks(lines, 1).join('\n') + '\n</div>\n</div>';
        }
        if (kind === 'definition') {
            want = Math.min(this.level + 1, 6);
            body = lines.map(function (l) { return l.trim(); }).filter(function (l) { return l; }).join(' ');
            return '<div class="definition">\n<div class="definition-term" role="heading" aria-level="' + want + '">' + this.inline.render(title) + '</div>\n' +
                '<p class="definition-text">' + this.inline.render(body) + '</p>\n</div>';
        }
        if (kind === 'key-concept') {
            return '<div class="key-concept key-concept--plain">\n' + this.boxHeading('h4', title) + '\n' + this.blocks(lines, 1).join('\n') + '\n</div>';
        }
        if (kind === 'answers') {
            label = L.answers + (title ? ': ' + title : '');
            return '<details class="answer">\n<summary>' + this.inline.render(label) + '</summary>\n<div class="reveal">\n' + this.blocks(lines, 1).join('\n') + '\n</div>\n</details>';
        }
        if (kind === 'solution') {
            /* data-earned keeps the solution open when the pointer moves away (a CPCC script option) */
            label = L.solution + (title ? ': ' + title : '');
            return '<div class="solution-toggle" data-earned="1">\n<div class="solution-bar">' + this.inline.render(label) + '</div>\n' +
                '<div class="solution-body">\n' + this.blocks(lines, 1).join('\n') + '\n</div>\n</div>';
        }
        if (kind === 'summary') {
            return '<div class="summary-box summary-box--plain">\n' + this.boxHeading('h3', title || L.summary) + '\n' + this.blocks(lines, 1).join('\n') + '\n</div>';
        }
        if (kind === 'references') {
            return '<div class="references-section">\n' + this.boxHeading('h3', title) + '\n' + this.blocks(lines, 1).join('\n') + '\n</div>';
        }
        if (kind === 'questions') {
            m = /^(self-check)\b\s*(.*)$/.exec(title);
            return this.questions(m ? m[2] : title, lines);
        }
        if (kind === 'module-map') {
            return moduleMap(this.course, this.item.module, this.item, Math.min(this.level + 1, 4));
        }
        if (kind === 'course-map') {
            var out = [], course = this.course;
            course.modules.forEach(function (mod) {
                out.push('<h2 id="' + anchor(mod.name) + '">' + esc(mod.name, false) + '</h2>');
                out.push(moduleMap(course, mod, null, 3, true));
            });
            this.level = 3;
            return out.join('\n');
        }
        return '';
    };

    /* A "::: questions self-check" block. Each question begins with "### number", then its text,
       then one "- [ ] choice" line for each choice with the correct one ticked "- [x]", then an
       optional "**Explanation:** text" line. The questions are handed to assets/course-questions.js
       as data; that script builds the buttons. */
    Page.prototype.questions = function (title, lines) {
        var self = this, items = [], q = null, labels = {}, key, m;
        lines.forEach(function (line) {
            var s = line.trim();
            if (!s) return;
            if ((m = /^### +(.*)$/.exec(s))) {
                q = { id: m[1].trim(), raw: [], opts: [], correct: -1, explain: '' };
                items.push(q);
                return;
            }
            if (!q) return;
            if ((m = /^- \[( |x)\] +(.*)$/.exec(s))) {
                if (m[1] === 'x') q.correct = q.opts.length;
                q.opts.push(self.inline.render(m[2]));
                return;
            }
            if ((m = /^\*\*Explanation:\*\* +(.*)$/.exec(s))) { q.explain = self.inline.render(m[1]); return; }
            if (!q.opts.length) q.raw.push(s);
        });
        for (key in this.course.labels) if (key.indexOf('q_') === 0) labels[key] = this.course.labels[key];
        var data = {
            mode: 'self-check', level: Math.min(this.level + 1, 6), labels: labels,
            items: items.map(function (it) {
                return { id: it.id, q: self.inline.render(it.raw.join(' ')), opts: it.opts, correct: it.correct, explain: it.explain };
            })
        };
        return '<div class="assessment-section" data-questions="self-check">\n' +
            (title ? '<div class="assessment-header">\n' + this.boxHeading('h3', title) + '\n</div>\n' : '') +
            '<script type="application/json" class="questions-data">' + JSON.stringify(data).replace(/</g, '\\u003c') + '</' + 'script>\n</div>';
    };

    Page.prototype.autoObjectives = function (wholeModule) {
        var course = this.course, self = this;
        var ids = (this.item.meta.mlos || []).map(String);
        if (wholeModule) {
            var number = this.item.module.key.split(' ').pop();
            ids = Object.keys(course.mlos).filter(function (k) { return k.indexOf(number + '.') === 0; }).sort();
        }
        var rows = ids.filter(function (id) { return course.mlos[id]; }).map(function (id) {
            return '    <li><strong>MLO ' + id + ':</strong> ' + self.inline.text(course.mlos[id]) + '</li>';
        });
        var intro = wholeModule ? course.labels.objectives_intro_module : course.labels.objectives_intro;
        return '<p>' + this.inline.text(intro) + '</p>\n<ul>\n' + rows.join('\n') + '\n</ul>';
    };

    /* ------------------------------------------------------------------ the course map */
    /* Reads the "::: course-map" block of content/index.md: a module for each ## heading, a part
       for each ### heading, and an item for each list line. */
    function parseCourseMap(lines) {
        var modules = [], mod = null, part = null, inCanvas = / \(([^()]*)\)$/;
        lines.forEach(function (line) {
            var m;
            if ((m = /^## +(.*)$/.exec(line))) {
                mod = { name: m[1].trim(), key: m[1].split(':')[0].trim(), items: [] };
                modules.push(mod);
                part = null;
                return;
            }
            if ((m = /^### +(.*)$/.exec(line))) { part = m[1].trim(); return; }
            if (!mod || !(m = /^- +(.*)$/.exec(line))) return;
            var text = m[1].trim(), item = { part: part, module: mod };
            /* " {not on the Course Index}": listed in the Module Index bar and the Next line only */
            if (/ \{not on the Course Index\}$/.test(text)) {
                item.hidden = true;
                text = text.replace(/ \{not on the Course Index\}$/, '');
            }
            var link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(text);
            if (link) {
                item.name = link[1];
                if (/^[a-z]+:/.test(link[2])) { item.type = 'video'; item.url = link[2]; }
                else {
                    var path = normpath('content/' + link[2]);
                    if (/\.md$/.test(path)) { item.type = 'page'; item.path = path; item.key = pageKey(path); }
                    else { item.type = 'game'; item.url = path; }
                }
            } else {
                item.type = 'quiz';
                item.name = text.replace(inCanvas, '');
                item.text = text;
            }
            mod.items.push(item);
        });
        return modules;
    }

    function itemEntry(course, item, current) {
        var L = course.labels, name = esc(item.name, false);
        if (item === current) return name;
        if (item.type === 'page') return '<a href="' + esc(pageHref(item.key), true) + '">' + name + '</a>';
        if (item.type === 'game' || item.type === 'video') {
            return '<a href="' + esc(item.url, true) + '" target="_blank" rel="noopener">' + name + ' (' + L.new_tab + ')</a>';
        }
        return esc(item.text, false);
    }

    function moduleMap(course, mod, current, headingLevel, courseIndex) {
        var out = [], items = mod.items.filter(function (it) { return !(courseIndex && it.hidden); });
        function list(items) {
            return '<ul>\n' + items.map(function (it) { return '    <li>' + itemEntry(course, it, current) + '</li>'; }).join('\n') + '\n</ul>';
        }
        if (items.some(function (it) { return it.part; })) {
            PART_ORDER.forEach(function (part) {
                var group = items.filter(function (it) { return it.part === part; });
                if (!group.length) return;
                out.push('<h' + headingLevel + '>' + part + '</h' + headingLevel + '>');
                out.push(list(group));
            });
        } else {
            out.push(list(items));
        }
        return out.join('\n');
    }

    function moduleIndex(course, item) {
        var L = course.labels, mod = item.module;
        var rows = ['<nav class="toc" id="tocNav" aria-label="' + esc(L.module_index, true) + '">',
            '    <div class="toc-header">' + esc(L.module_index, true) + ': ' + esc(mod.name, false) + '</div>'];
        mod.items.forEach(function (it) {
            if (it === item) rows.push('    <div class="toc-item current" id="tocCurrent">' + itemEntry(course, it, item) + '</div>');
            else rows.push('    <div class="toc-item">' + itemEntry(course, it, item) + '</div>');
        });
        rows.push('    <div class="toc-item"><a href="' + esc(indexHref(), true) + '" data-contents-link>' + esc(L.return_to_index, true) + '</a></div>');
        rows.push('</nav>');
        return rows.join('\n');
    }

    function nextLine(course, item) {
        var L = course.labels, items = item.module.items, k = items.indexOf(item);
        if (k + 1 >= items.length) return '';
        var nxt = items[k + 1], name = esc(nxt.name, false);
        if (nxt.type === 'quiz') {
            return '<p><strong>' + esc(L.next, true) + ':</strong> ' + name + ' (' + esc(L.in_canvas, true) + '). ' + esc(L.next_in_canvas, true) + '</p>';
        }
        return '<p><strong>' + esc(L.next, true) + ':</strong> ' + name + '</p>';
    }

    /* ------------------------------------------------------------------ loading and display */
    function fetchText(path) {
        return fetch(path, { cache: 'no-cache' }).then(function (r) {
            if (!r.ok) { var err = new Error('HTTP ' + r.status + ' for ' + path); err.status = r.status; throw err; }
            return r.text();
        });
    }

    function loadCourse() {
        return Promise.all([fetchText('content/index.md'), fetchText('content/objectives.md')]).then(function (texts) {
            var index = splitFrontMatter(texts[0], 'content/index.md');
            var labels = {}, key;
            for (key in LABELS) labels[key] = LABELS[key];
            for (key in index.meta) if (key.indexOf('label_') === 0) labels[key.slice(6)] = index.meta[key];
            var lines = index.body.split('\n'), a = -1, b = -1, i;
            for (i = 0; i < lines.length; i++) {
                if (a < 0 && lines[i].trim() === '::: course-map') a = i;
                else if (a >= 0 && lines[i].trim() === ':::') { b = i; break; }
            }
            var mlos = {};
            splitFrontMatter(texts[1], 'content/objectives.md').body.split('\n').forEach(function (line) {
                var m = /^- MLO (\d\.\d) \((\w+); CLO (\d)\): (.*)$/.exec(line);
                if (m) mlos[m[1]] = m[4].replace(/\\(.)/g, '$1');
            });
            return { meta: index.meta, body: index.body, labels: labels, mlos: mlos,
                     modules: a >= 0 && b > a ? parseCourseMap(lines.slice(a + 1, b)) : [] };
        });
    }

    function findItem(course, key) {
        var found = null;
        course.modules.forEach(function (mod) {
            mod.items.forEach(function (it) { if (it.type === 'page' && it.key === key) found = it; });
        });
        return found;
    }

    function setFrame(label, title, subtitle, navHtml, bodyHtml, footer, docTitle) {
        document.title = docTitle;
        document.querySelector('.module-label').innerHTML = label;
        document.querySelector('.module-title').innerHTML = title;
        document.querySelector('.module-subtitle').innerHTML = subtitle;
        var header = document.querySelector('.module-header');
        var oldNav = document.getElementById('tocNav');
        if (oldNav) oldNav.parentNode.removeChild(oldNav);
        if (navHtml) header.insertAdjacentHTML('afterend', navHtml);
        var main = document.getElementById('main');
        main.innerHTML = bodyHtml;
        main.removeAttribute('aria-busy');
        if (footer) document.querySelector('.footer-text').textContent = footer;
    }

    function activate() {
        if (window.CPCC && window.CPCC.init) window.CPCC.init();
        if (window.CourseQuestions && window.CourseQuestions.init) window.CourseQuestions.init();
        if (window.CourseAccess && window.CourseAccess.init) window.CourseAccess.init();
        if (window.location.hash.length > 1) {
            var target = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
            if (target) target.scrollIntoView();
        }
        document.documentElement.setAttribute('data-course-ready', '1');
    }

    function banner(course) {
        return REVIEW ? '<div class="callout callout-info"><div class="callout-content"><p>' + esc(course.labels.review_banner, true) + '</p></div></div>\n' : '';
    }

    function message(course, heading, help) {
        var L = course ? course.labels : LABELS;
        var title = course ? course.meta.title : document.querySelector('.module-title').textContent;
        setFrame(esc(course ? course.meta.index_label || '' : ''), esc(title, false), '', '',
            '<div class="callout callout-warning">\n<div class="callout-title" role="heading" aria-level="2">' + esc(heading, false) + '</div>\n' +
            '<div class="callout-content"><p>' + esc(help, false) + '</p><p><a href="' + esc(indexHref(), true) + '">' + esc(L.return_to_index, false) + '</a></p></div>\n</div>',
            course ? course.meta.footer : '', title);
        document.documentElement.setAttribute('data-course-ready', 'error');
    }

    function showIndex(course) {
        var pg = new Page(course, null), inl = new Inline('content/index.md');
        var body = pg.blocks(course.body.split('\n')).join('\n');
        setFrame(inl.render(course.meta.index_label), inl.render(course.meta.title), inl.render(course.meta.index_subtitle), '',
            banner(course) + body, course.meta.footer, course.meta.title);
        activate();
    }

    function showPage(course, item) {
        return fetchText(item.path).then(function (text) {
            var file = splitFrontMatter(text, item.path);
            item.meta = file.meta;
            var pg = new Page(course, item), inl = new Inline(item.path);
            var body = pg.blocks(file.body.split('\n')).join('\n');
            var nxt = nextLine(course, item);
            if (nxt) body += '\n' + nxt;
            if (file.meta.all_new && REVIEW) {
                body = '<div class="callout callout-info"><div class="callout-content"><p><mark>' + esc(course.labels.all_new, true) + '</mark> ' +
                    esc(file.meta.all_new, false) + '</p></div></div>\n' + body;
            }
            setFrame(inl.render(file.meta.label || ''), inl.render(file.meta.title || item.name), inl.render(file.meta.subtitle || ''),
                moduleIndex(course, item), banner(course) + body, course.meta.footer,
                inl.plain(file.meta.item || item.name) + ' | ' + course.meta.title);
            activate();
        });
    }

    function start() {
        var requested = query.get('page') || '';
        loadCourse().then(function (course) {
            if (!requested) return showIndex(course);
            var item = findItem(course, pageKey(requested.replace(/^\/+/, '')));
            if (!item) return message(course, course.labels.not_found, course.labels.not_found_help);
            return showPage(course, item).catch(function (err) {
                if (err && err.status === 404) message(course, course.labels.not_found, course.labels.not_found_help);
                else throw err;
            });
        }).catch(function (err) {
            if (window.console) window.console.error(err);
            message(null, LABELS.load_error, LABELS.load_error_help);
        });
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
    else start();
})();
