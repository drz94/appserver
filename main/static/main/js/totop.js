(function () {
    'use strict';

    const SCROLL_THRESHOLD = 250;

    function init() {
        const btn = document.getElementById('toTopBtn');
        if (!btn) return;

        let activeScroller = window;

        function getScrollTop(target) {
            if (target === window || target === document) {
                return window.scrollY || document.documentElement.scrollTop || 0;
            }
            return target.scrollTop || 0;
        }

        // Фаза захвата (true) ловит скролл внутри любого вложенного блока
        document.addEventListener('scroll', (e) => {
            const target = e.target === document ? window : e.target;
            const top = getScrollTop(target);

            if (top > SCROLL_THRESHOLD) {
                activeScroller = target;
                btn.classList.add('is-visible');
            } else if (target === activeScroller) {
                btn.classList.remove('is-visible');
            }
        }, { capture: true, passive: true });

        btn.addEventListener('click', () => {
            activeScroller.scrollTo({ top: 0, behavior: 'smooth' });
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();