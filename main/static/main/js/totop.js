(function () {
    'use strict';

    const SCROLL_THRESHOLD = 250;

    function isBtnActive(el) {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        return (
            !el.hidden &&
            !el.disabled &&
            style.display !== 'none' &&
            style.visibility !== 'hidden'
        );
    }

    function findHeaderButton(id, keyword) {
        const byId = document.getElementById(id);
        if (byId) return byId;

        return Array.from(document.querySelectorAll('.main-panel-header button, .header-actions button'))
            .find((b) => (b.title || b.textContent).toLowerCase().includes(keyword));
    }

    function makeIconClone(sourceBtn, fallbackSrc, fallbackAlt) {
        const clone = document.createElement('button');
        clone.type = 'button';
        clone.className = 'to-top-btn';

        const srcIcon = sourceBtn?.querySelector('svg, img');
        if (srcIcon) {
            clone.appendChild(srcIcon.cloneNode(true));
        } else {
            clone.innerHTML = `<img src="${fallbackSrc}" alt="${fallbackAlt}">`;
        }
        return clone;
    }

    function init() {
        const mainEdit = findHeaderButton('editBtn', 'редактировать');
        const mainSave = findHeaderButton('saveBtn', 'сохранить');

        const dock = document.createElement('div');
        dock.id = 'floatingDock';
        dock.className = 'floating-dock';

        const flEdit = makeIconClone(mainEdit, '/static/main/img/edit.svg', 'Редактировать');
        const flSave = makeIconClone(mainSave, '/static/main/img/save.svg', 'Сохранить');

        let toTopBtn = document.getElementById('toTopBtn');
        if (!toTopBtn) {
            toTopBtn = document.createElement('button');
            toTopBtn.id = 'toTopBtn';
            toTopBtn.type = 'button';
            toTopBtn.title = 'Наверх';
            toTopBtn.innerHTML = '<img src="/static/main/img/totop.svg" alt="Наверх">';
        }
        toTopBtn.className = 'to-top-btn';

        dock.append(flEdit, flSave, toTopBtn);
        document.body.appendChild(dock);

        let activeScroller = window;
        let isScrolledDown = false;

        function syncButtons() {
            toTopBtn.classList.toggle('is-visible', isScrolledDown);

            if (mainEdit) {
                const showEdit = isScrolledDown && isBtnActive(mainEdit);
                flEdit.classList.toggle('is-visible', showEdit);
                flEdit.title = mainEdit.title || mainEdit.textContent.trim() || 'Редактировать';
                const srcIcon = mainEdit.querySelector('svg, img');
                if (srcIcon) {
                    flEdit.innerHTML = '';
                    flEdit.appendChild(srcIcon.cloneNode(true));
                }
            }

            if (mainSave) {
                const showSave = isScrolledDown && isBtnActive(mainSave);
                flSave.classList.toggle('is-visible', showSave);
                flSave.title = mainSave.title || mainSave.textContent.trim() || 'Сохранить';
            }
        }

        function getScrollTop(target) {
            if (target === window || target === document) {
                return window.scrollY || document.documentElement.scrollTop || 0;
            }
            return target.scrollTop || 0;
        }

        document.addEventListener('scroll', (e) => {
            const target = e.target === document ? window : e.target;
            const top = getScrollTop(target);

            if (top > SCROLL_THRESHOLD) {
                activeScroller = target;
                isScrolledDown = true;
            } else if (target === activeScroller) {
                isScrolledDown = false;
            }
            syncButtons();
        }, { capture: true, passive: true });

        toTopBtn.addEventListener('click', () => {
            activeScroller.scrollTo({ top: 0, behavior: 'smooth' });
        });

        if (mainEdit) flEdit.addEventListener('click', () => mainEdit.click());
        if (mainSave) flSave.addEventListener('click', () => mainSave.click());

        const observer = new MutationObserver(syncButtons);
        [mainEdit, mainSave].forEach((el) => {
            if (el) {
                observer.observe(el, {
                    attributes: true,
                    attributeFilter: ['style', 'hidden', 'disabled', 'class', 'title'],
                    childList: true,
                    subtree: true,
                });
            }
        });

        syncButtons();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();