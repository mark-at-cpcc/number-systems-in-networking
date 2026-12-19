/* course-questions.js
   Runs the self-check question sets on a course page. It adds no styles: every class it uses
   comes from _design/cpcc-course-design.css or _design/cpcc-engine.css, which are used unchanged.

   A question set is written in a Markdown file as a "::: questions" block (README.md, "Question
   sets"). assets/course-viewer.js reads the block and places it on the page as

       <div class="assessment-section" data-questions="self-check">
           <div class="assessment-header"> ... </div>
           <script type="application/json" class="questions-data"> ... </script>
       </div>

   and this script builds the questions inside that box. Every word a learner sees comes from the
   Markdown files: the questions from the page's own file, and the words on buttons and in messages
   from the label_q_ lines of content/index.md.

   How a set works. The learner chooses one answer for each question and selects "Check My
   Answers". The page marks each answer, shows the correct answer, and shows the explanation.
   "Try Again" clears the set. The set is ungraded, and nothing is kept or sent anywhere.

   A self-check set shows its answer key to anyone who opens the Markdown file. Use it only for
   practice that is meant to be checked by the learner. Graded quizzes belong in Canvas.
*/
(function () {
    'use strict';

    var LETTERS = 'ABCDEFGH';
    var sets = 0;
    /* On a narrow screen the pale gold backdrop of the set (the CPCC class "assessment-section")
       is left off, so that the answer text has room. On a wider screen it is kept. */
    var NARROW = window.matchMedia ? window.matchMedia('(max-width: 600px)') : null;

    /* ------------------------------------------------------------------ small helpers */
    function el(tag, cls, html) {
        var e = document.createElement(tag);
        if (cls) e.className = cls;
        if (html !== undefined && html !== null) e.innerHTML = html;
        return e;
    }

    function esc(s) {
        return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    /* 'Question {n} of {total}' with {n: 3, total: 4} -> 'Question 3 of 4' */
    function fill(text, values) {
        return String(text === undefined ? '' : text).replace(/\{(\w+)\}/g, function (m, key) {
            return Object.prototype.hasOwnProperty.call(values, key) ? values[key] : m;
        });
    }

    function button(cls, text) {
        var b = el('button', cls);
        b.type = 'button';
        b.textContent = text;
        return b;
    }

    /* A set of buttons that works as one group of radio buttons: one tab stop, the arrow keys
       move and choose, and the chosen button is reported to a screen reader. */
    function radioGroup(group, buttons, onChange) {
        var chosen = null, locked = false;

        function show() {
            buttons.forEach(function (b, k) {
                b.classList.toggle('selected', k === chosen);
                b.setAttribute('aria-checked', k === chosen ? 'true' : 'false');
                b.tabIndex = (chosen === null ? k === 0 : k === chosen) ? 0 : -1;
            });
        }

        function choose(k, tell) {
            chosen = k;
            show();
            if (tell && onChange) onChange(k);
        }

        group.setAttribute('role', 'radiogroup');
        buttons.forEach(function (b, k) {
            b.setAttribute('role', 'radio');
            b.addEventListener('click', function () { if (!locked) choose(k, true); });
            b.addEventListener('keydown', function (e) {
                var next = null;
                if (e.key === 'ArrowDown' || e.key === 'ArrowRight') next = (k + 1) % buttons.length;
                else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') next = (k - 1 + buttons.length) % buttons.length;
                else if (e.key === 'Home') next = 0;
                else if (e.key === 'End') next = buttons.length - 1;
                if (next === null || locked) return;
                e.preventDefault();
                buttons[next].focus();
                choose(next, true);
            });
        });
        show();

        return {
            value: function () { return chosen; },
            clear: function () { choose(null, false); },
            first: function () { return buttons[chosen === null ? 0 : chosen]; },
            lock: function () { locked = true; buttons.forEach(function (b) { b.disabled = true; }); },
            unlock: function () { locked = false; buttons.forEach(function (b) { b.disabled = false; }); }
        };
    }

    /* One question: its number, its text, and its choices. */
    function questionBlock(id, numberText, q, L) {
        var block = el('div', 'question-block question-block--stateful');
        var number = el('div', 'question-number');
        number.id = id + '-number';
        number.textContent = numberText;
        var text = el('p', 'question-text', q.q);
        text.id = id + '-text';
        block.appendChild(number);
        block.appendChild(text);

        var list = el('ul', 'mc-options');
        list.setAttribute('aria-labelledby', number.id + ' ' + text.id);
        /* The choices are shown in a random order (instructor ruling, December 18, 2026). The letters
           follow the order on the screen. order[k] is the choice, in the C5F2 order, shown in place k. */
        var texts = [];
        var options = q.opts.map(function (opt, k) {
            var li = el('li');
            li.setAttribute('role', 'none');
            var b = el('button', 'mc-option');
            b.type = 'button';
            b.appendChild(el('span', 'mc-letter', LETTERS.charAt(k)));
            var t = el('span', '');
            texts.push(t);
            b.appendChild(t);
            li.appendChild(b);
            list.appendChild(li);
            return b;
        });
        block.appendChild(list);
        var part = { order: [] };
        function shuffle() {
            var order = q.opts.map(function (opt, k) { return k; });
            for (var i = order.length - 1; i > 0; i--) {
                var j = Math.floor(Math.random() * (i + 1)), tmp = order[i];
                order[i] = order[j];
                order[j] = tmp;
            }
            order.forEach(function (o, k) { texts[k].innerHTML = q.opts[o]; });
            part.order = order;
        }
        shuffle();

        /* The "Not yet answered" note. It uses the CPCC warning box (black text on pale yellow), because
           the CPCC class "unanswered-note" is amber text on white, which is too faint to read easily. */
        var note = el('p', 'empty-warning');
        note.textContent = L.q_unanswered;
        block.appendChild(note);
        var explain = el('div', 'quiz-explain');
        block.appendChild(explain);

        function flag(on) {
            block.classList.toggle('unanswered-flag', on);
            note.classList.toggle('show', on);
        }

        part.block = block;
        part.options = options;
        part.explain = explain;
        part.flag = flag;
        part.shuffle = shuffle;
        part.answer = radioGroup(list, options, function () { flag(false); });
        return part;
    }

    /* ------------------------------------------------------------------ a self-check set */
    function selfCheck(box, data, uid) {
        var L = data.labels, total = data.items.length;

        var area = el('div', 'cpcc-quiz-area');
        area.setAttribute('data-questions-ui', '');
        var parts = data.items.map(function (q, k) {
            var part = questionBlock(uid + '-' + (k + 1), fill(L.q_number, { n: k + 1, total: total }), q, L);
            area.appendChild(part.block);
            return part;
        });
        box.appendChild(area);

        var row = el('div', 'assessment-controls');
        row.setAttribute('data-questions-ui', '');
        var check = button('btn-grade', L.q_check);
        var again = button('btn-reset', L.q_retry);
        row.appendChild(check);
        row.appendChild(again);
        box.appendChild(row);

        /* A message for the learner when a question has no answer yet. It is read out at once. */
        var warning = el('div', 'empty-warning');
        warning.setAttribute('role', 'alert');
        warning.setAttribute('data-questions-ui', '');
        box.appendChild(warning);

        /* The results box. Keyboard focus moves to it after the answers are checked, and a
           screen reader then reads the score and the lines under it. */
        var panel = el('div', 'results-summary');
        panel.id = uid + '-results';
        panel.setAttribute('data-questions-ui', '');
        panel.setAttribute('role', 'group');
        panel.tabIndex = -1;
        box.appendChild(panel);

        function showResults(score, lines) {
            var ids = [];
            panel.innerHTML = '';
            [el('div', 'results-score', esc(score))].concat(lines.filter(Boolean).map(function (line) {
                return el('p', '', esc(line));
            })).forEach(function (node, k) {
                node.id = panel.id + '-' + k;
                ids.push(node.id);
                panel.appendChild(node);
            });
            panel.setAttribute('aria-labelledby', ids.join(' '));
            panel.classList.add('show');
        }

        function clearWarning() {
            warning.classList.remove('show');
            warning.textContent = '';
        }

        check.addEventListener('click', function () {
            var missing = parts.filter(function (p) { return p.answer.value() === null; });
            parts.forEach(function (p) { p.flag(p.answer.value() === null); });
            if (missing.length) {
                warning.textContent = fill(L.q_missing, { n: missing.length });
                warning.classList.add('show');
                missing[0].answer.first().focus();
                return;
            }
            clearWarning();
            var right = 0;
            parts.forEach(function (p, k) {
                var q = data.items[k], picked = p.answer.value(), shown = p.order.indexOf(q.correct), ok = picked === shown;
                if (ok) right += 1;
                p.answer.lock();
                p.options.forEach(function (b, o) {
                    b.classList.remove('selected');
                    if (o === shown) b.classList.add(ok ? 'graded-correct' : 'graded-missed');
                    else if (o === picked) b.classList.add('graded-incorrect');
                });
                /* The result is stated in words as well as shown in color. */
                var verdict = ok ? L.q_correct : fill(L.q_incorrect, { letter: LETTERS.charAt(shown) });
                var box2 = el('div', 'callout callout-info');
                box2.appendChild(el('div', 'callout-content', '<p><strong>' + esc(verdict) + '</strong>' + (q.explain ? ' ' + q.explain : '') + '</p>'));
                p.explain.innerHTML = '';
                p.explain.appendChild(box2);
            });
            check.disabled = true;
            /* Each question is worth 100 divided by the number of questions (instructor ruling, December 18, 2026). */
            var points = Math.round(right * 10000 / total) / 100;
            showResults(fill(L.q_score, { right: right, total: total, points: points }),
                [right === total ? fill(L.q_all_correct, { total: total }) : L.q_some_wrong, L.q_self_check_note]);
            panel.focus();
        });

        again.addEventListener('click', function () {
            parts.forEach(function (p) {
                p.answer.unlock();
                p.answer.clear();
                p.flag(false);
                p.options.forEach(function (b) { b.classList.remove('graded-correct', 'graded-incorrect', 'graded-missed'); });
                p.explain.innerHTML = '';
                p.shuffle();
            });
            check.disabled = false;
            clearWarning();
            panel.classList.remove('show');
            panel.innerHTML = '';
            parts[0].answer.first().focus();
        });
    }

    /* ------------------------------------------------------------------ start */
    /* Safe to call more than once. index.html calls it after it has placed a page. */
    function init(root) {
        Array.prototype.forEach.call((root || document).querySelectorAll('[data-questions]'), function (box) {
            if (box.getAttribute('data-questions-ready')) return;
            box.setAttribute('data-questions-ready', '1');
            var source = box.querySelector('script.questions-data'), data;
            try { data = JSON.parse(source.textContent); } catch (e) { return; }
            if (!data || !data.items || !data.items.length) return;
            sets += 1;
            selfCheck(box, data, 'qs' + sets);
            if (NARROW) {
                var fit = function () { box.classList.toggle('assessment-section', !NARROW.matches); };
                if (NARROW.addEventListener) NARROW.addEventListener('change', fit);
                fit();
            }
        });
    }

    window.CourseQuestions = { init: init };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { init(); });
    else init();
})();
