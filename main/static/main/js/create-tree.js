(function (global) {
    'use strict';

    function escapeHtml(str) {
        if (str == null) return '';
        return String(str)
            .replace(/&/g,  '&amp;')
            .replace(/</g,  '&lt;')
            .replace(/>/g,  '&gt;')
            .replace(/"/g,  '&quot;')
            .replace(/'/g,  '&#39;');
    }

    // Внутренний кеш: единственный источник истины для open-состояния.
    // Заполняется при первом render() и обновляется на toggle.
    const openState = { cats: new Set(), subcats: new Set() };

    function catKey(name)          { return `cat:${name}`; }
    function subcatKey(cat, sub)   { return `sub:${cat}::${sub}`; }

    function isCatOpen(name)       { return openState.cats.has(name); }
    function isSubcatOpen(cat, sub){ return openState.subcats.has(`${cat}::${sub}`); }

    // ---------- Рендер ----------
    function buildHtml(treeData, objType, opts) {
        const options = Object.assign({ emptyText: 'Тут пусто' }, opts || {});
        const entries = Object.entries(treeData || {});

        if (!entries.length) {
            return `<div class="welcome-message">${escapeHtml(options.emptyText)}</div>`;
        }

        return entries.map(([catName, subcats]) => {
            const catOpen = isCatOpen(catName) ? ' open' : '';
            return `
                <details class="tree-cat"${catOpen} data-cat="${escapeHtml(catName)}">
                    <summary>${escapeHtml(catName)}</summary>
                    ${Object.entries(subcats || {}).map(([subcatName, items]) => {
                        const subOpen = isSubcatOpen(catName, subcatName) ? ' open' : '';
                        return `
                            <details class="tree-subcat"${subOpen}
                                     data-cat="${escapeHtml(catName)}"
                                     data-subcat="${escapeHtml(subcatName)}">
                                <summary>${escapeHtml(subcatName)}</summary>
                                ${(items || []).map(item => `
                                    <div class="tree-leaf"
                                         data-type="${escapeHtml(objType)}"
                                         data-id="${escapeHtml(item.id)}"
                                         tabindex="0">
                                        <span class="tree-leaf-title">${escapeHtml(item.title)}</span>
                                    </div>
                                `).join('')}
                            </details>
                        `;
                    }).join('')}
                </details>
            `;
        }).join('');
    }

    function bindToggleHandlers(container) {
        // Один listener на контейнер — ловим toggle bubbling
        if (container.__treeToggleBound) return;
        container.__treeToggleBound = true;

        container.addEventListener('toggle', (e) => {
            const details = e.target;
            if (!details.matches('details.tree-cat, details.tree-subcat')) return;

            const isOpen = details.open;
            const cat    = details.dataset.cat;
            const sub    = details.dataset.subcat;

            if (details.classList.contains('tree-cat')) {
                if (isOpen) openState.cats.add(cat);
                else        openState.cats.delete(cat);
            } else {
                if (isOpen) openState.subcats.add(`${cat}::${sub}`);
                else        openState.subcats.delete(`${cat}::${sub}`);
            }
        }, true); // capture — toggle не всплывает, ловим в capture-фазе
    }

    // Фильтрация дерева по тексту (ищет по short_name и designation)
    function filter(query, panelSelector = '.sidebar-panel') {
        const panel = document.querySelector(panelSelector);
        if (!panel) return;

        const q = (query || '').trim().toLowerCase();

        // 1. Если поиск пустой — показываем всё и возвращаем исходное состояние папок (openState)
        if (!q) {
            panel.querySelectorAll('.tree-leaf, .tree-subcat, .tree-cat').forEach(el => {
                el.style.display = '';
            });
            panel.querySelectorAll('details.tree-cat').forEach(cat => {
                cat.open = isCatOpen(cat.dataset.cat);
            });
            panel.querySelectorAll('details.tree-subcat').forEach(sub => {
                sub.open = isSubcatOpen(sub.dataset.cat, sub.dataset.subcat);
            });
            return;
        }

        // 2. Фильтруем конечные элементы (.tree-leaf)
        panel.querySelectorAll('.tree-leaf').forEach(leaf => {
            const text = leaf.textContent.toLowerCase();
            leaf.style.display = text.includes(q) ? '' : 'none';
        });

        // 3. Скрываем пустые подкатегории и раскрываем те, где есть совпадения
        panel.querySelectorAll('details.tree-subcat').forEach(sub => {
            const hasVisible = Array.from(sub.querySelectorAll('.tree-leaf'))
                .some(leaf => leaf.style.display !== 'none');
            sub.style.display = hasVisible ? '' : 'none';
            if (hasVisible) sub.open = true;
        });

        // 4. Скрываем пустые категории верхнего уровня и раскрываем те, где есть совпадения
        panel.querySelectorAll('details.tree-cat').forEach(cat => {
            const hasVisible = Array.from(cat.querySelectorAll('.tree-leaf'))
                .some(leaf => leaf.style.display !== 'none');
            cat.style.display = hasVisible ? '' : 'none';
            if (hasVisible) cat.open = true;
        });
    }


    function render(trees, types) {
        if (!trees) return;
        const list = types || ['devices', 'components'];

        list.forEach(type => {
            const key       = type === 'devices' ? 'devices_tree' : 'component_tree';
            const objType   = type === 'devices' ? 'device' : 'component';
            const container = document.getElementById(`tab-${type}`);

            if (!container || !trees[key]) return;

              if (!container.__treeRendered) {
                container.querySelectorAll('details.tree-cat[open]').forEach(el => {
                    const cat = el.dataset.cat || el.querySelector('summary')?.textContent.trim();
                    if (cat) openState.cats.add(cat);
                });
                container.querySelectorAll('details.tree-subcat[open]').forEach(el => {
                    const sub = el.dataset.subcat || el.querySelector('summary')?.textContent.trim();
                    const cat = el.dataset.cat || el.parentElement?.closest('details.tree-cat')?.querySelector('summary')?.textContent.trim();
                    if (cat && sub) openState.subcats.add(`${cat}::${sub}`);
                });
                container.__treeRendered = true;
            }

            container.innerHTML = buildHtml(trees[key], objType);
            bindToggleHandlers(container);
        });
    }

    function highlight(type, id, opts) {
        const options = Object.assign({
            tabSelector:   null,
            panelSelector: 'body',
            scroll:        true,
        }, opts || {});

        if (options.tabSelector) {
            const tabBtn = document.querySelector(options.tabSelector);
            if (tabBtn && !tabBtn.classList.contains('active')) tabBtn.click();
        }

        const panel = document.querySelector(options.panelSelector);
        if (!panel) return;

        panel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        const treeNode = panel.querySelector(
            `.tree-leaf[data-type="${type}"][data-id="${String(id)}"]`
        );

        if (treeNode) {
            let parent = treeNode.closest('details');
            while (parent) {
                parent.open = true;

                // Синхронизируем openState: highlight раскрывает ветку
                const cat = parent.dataset.cat;
                const sub = parent.dataset.subcat;
                if (sub) openState.subcats.add(`${cat}::${sub}`);
                else if (cat) openState.cats.add(cat);

                parent = parent.parentElement?.closest('details');
            }

            treeNode.classList.add('active');

            if (options.scroll) {
                treeNode.scrollIntoView({ block: 'center', behavior: 'smooth' });
            }
        }
    }

    global.createTree = { escapeHtml, buildHtml, render, highlight, filter };
})(window);