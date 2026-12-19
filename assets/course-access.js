/* course-access.js
   Keyboard and screen reader support for three CPCC components. It adds no styles.

   1. Module Index bar (nav.toc). The CPCC script opens and closes the bar. This helper
      reports that state to screen readers (aria-expanded), keeps the hidden links out of
      the tab order while the bar is closed, closes the bar with Escape, and closes it when
      keyboard focus moves out of it.
   2. Worked solution bars (.solution-toggle). The same support as the Module Index bar:
      the open or closed state is reported, and a closed solution is not read out or reached
      by the Tab key.
   3. Wide tables (.table-container). A table that is wider than the screen scrolls sideways.
      This helper lets a keyboard user reach and scroll such a table, and does nothing to a
      table that fits.
*/
(function () {
    'use strict';

    function each(list, fn) { Array.prototype.forEach.call(list, fn); }

    function setupIndex(toc) {
        var current = toc.querySelector('.toc-item.current');
        if (!current || toc.getAttribute('data-access-ready')) return;
        toc.setAttribute('data-access-ready', '1');
        var others = Array.prototype.filter.call(toc.children, function (el) { return el !== current; });

        function sync() {
            var collapsible = toc.classList.contains('toc-collapsible');
            var open = !collapsible || toc.classList.contains('toc-expanded');
            if (collapsible) current.setAttribute('aria-expanded', open ? 'true' : 'false');
            each(others, function (el) {
                if (open) { el.removeAttribute('inert'); el.removeAttribute('aria-hidden'); }
                else { el.setAttribute('inert', ''); el.setAttribute('aria-hidden', 'true'); }
            });
        }

        new MutationObserver(sync).observe(toc, { attributes: true, attributeFilter: ['class'] });
        toc.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && toc.classList.contains('toc-expanded')) {
                toc.classList.remove('toc-expanded');
                current.focus();
            }
        });
        toc.addEventListener('focusout', function (e) {
            if (e.relatedTarget && !toc.contains(e.relatedTarget)) toc.classList.remove('toc-expanded');
        });
        sync();
    }

    function setupSolution(box) {
        var bar = box.querySelector('.solution-bar');
        var body = box.querySelector('.solution-body');
        if (!bar || !body || box.getAttribute('data-access-ready')) return;
        box.setAttribute('data-access-ready', '1');

        function sync() {
            var open = box.classList.contains('toc-expanded');
            bar.setAttribute('aria-expanded', open ? 'true' : 'false');
            if (open) { body.removeAttribute('inert'); body.removeAttribute('aria-hidden'); }
            else { body.setAttribute('inert', ''); body.setAttribute('aria-hidden', 'true'); }
            checkTables();
        }

        new MutationObserver(sync).observe(box, { attributes: true, attributeFilter: ['class'] });
        sync();
    }

    function checkTables() {
        each(document.querySelectorAll('.table-container'), function (box) {
            if (box.scrollWidth > box.clientWidth + 1) {
                box.setAttribute('tabindex', '0');
                box.setAttribute('role', 'region');
                box.setAttribute('aria-label', (box.getAttribute('data-label') || 'Table') + '. Scrolls sideways.');
            } else {
                box.removeAttribute('tabindex');
                box.removeAttribute('role');
                box.removeAttribute('aria-label');
            }
        });
    }

    var listening = false;

    /* Safe to call more than once. index.html calls it again after it has placed a page. */
    function init() {
        each(document.querySelectorAll('nav.toc'), setupIndex);
        each(document.querySelectorAll('.solution-toggle'), setupSolution);
        checkTables();
        if (!listening) {
            listening = true;
            window.addEventListener('resize', checkTables);
            document.addEventListener('toggle', checkTables, true);   /* a Show the Answers box was opened */
        }
    }

    window.CourseAccess = { init: init };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
