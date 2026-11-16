(function (global) {
    'use strict';

    // ---------- Утилита: экранирование HTML ----------
    function escapeHtml(str) {
        if (str == null) return '';
        return String(str)
            .replace(/&/g,  '&amp;')
            .replace(/</g,  '&lt;')
            .replace(/>/g,  '&gt;')
            .replace(/"/g,  '&quot;')
            .replace(/'/g,  '&#39;');
    }

    // ---------- Генерация HTML-дерева ----------
    function buildHtml(treeData, objType, opts) {
        const options = Object.assign({
            openAll:   false,
            emptyText: 'Тут пусто',
        }, opts || {});

        const entries = Object.entries(treeData || {});
        if (!entries.length) {
            return `<div class="welcome-message">${escapeHtml(options.emptyText)}</div>`;
        }

        const openAttr = options.openAll ? ' open' : '';

        return entries.map(([catName, subcats]) => `
            <details class="tree-cat"${openAttr}>
                <summary>${escapeHtml(catName)}</summary>
                ${Object.entries(subcats || {}).map(([subcatName, items]) => `
                    <details class="tree-subcat"${openAttr}>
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
                `).join('')}
            </details>
        `).join('');
    }

    // ---------- Рендер в контейнеры ----------
    function render(trees, types) {
        if (!trees) return;
        const list = types || ['devices', 'components'];

        list.forEach(type => {
            const key = type === 'devices' ? 'devices_tree' : 'component_tree';
            const objType   = type === 'devices' ? 'device' : 'component';
            const container = document.getElementById(`tab-${type}`);

            if (container && trees[key]) {
                container.innerHTML = buildHtml(trees[key], objType);
            }
        });
    }

    // ---------- Подсветка узла дерева ----------
    /**
     * Подсвечивает узел с указанным типом и ID.
     * Опционально переключает вкладку (если передан selectorForTab).
     *
     * @param {string} type      — 'device' | 'component'
     * @param {number|string} id — ID узла
     * @param {Object} [opts]
     *   - tabSelector: '.tree-tab[data-tab="devices"]' — если нужно кликнуть по табу
     *   - panelSelector: '.sidebar-panel' — где искать .tree-leaf (default 'body')
     *   - scroll: true — прокрутить к узлу (default true)
     */
    function highlight(type, id, opts) {
        const options = Object.assign({
            tabSelector:   null,
            panelSelector: 'body',
            scroll:        true,
        }, opts || {});

        // Переключаем вкладку (если нужно)
        if (options.tabSelector) {
            const tabBtn = document.querySelector(options.tabSelector);
            if (tabBtn && !tabBtn.classList.contains('active')) {
                tabBtn.click();
            }
        }

        const panel = document.querySelector(options.panelSelector);
        if (!panel) return;

        // Снимаем активный класс со всех узлов
        panel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        // Ищем нужный узел
        const treeNode = panel.querySelector(
            `.tree-leaf[data-type="${type}"][data-id="${String(id)}"]`
        );

        if (treeNode) {
            // Раскрываем все родительские <details>
            let parent = treeNode.closest('details');
            while (parent) {
                parent.open = true;
                parent = parent.parentElement?.closest('details');
            }

            treeNode.classList.add('active');

            if (options.scroll) {
                treeNode.scrollIntoView({ block: 'center', behavior: 'smooth' });
            }
        }
    }

    // ---------- Экспорт ----------
    global.createTree = {
        escapeHtml,
        buildHtml,
        render,
        highlight,
    };
})(window);