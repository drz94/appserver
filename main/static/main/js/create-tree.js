(function (global) {
    "use strict";

    // Индикатор «Загрузка» показываем только если запрос длится дольше
    // этого порога — быстрые ответы (<150 мс) не мигают строкой.
    const LOADING_DELAY_MS = 150;

    function escapeHtml(str) {
        if (str == null) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    const openState = { cats: new Set(), subcats: new Set() };

    function isCatOpen(name) {
        return openState.cats.has(name);
    }

    function isSubcatOpen(path) {
        return openState.subcats.has(path);
    }

    // Служебные строки ветки (загрузка / пусто / ошибка) — в геометрии листа.
    function statusRowHtml(kind, text) {
        if (kind === "loading") {
            return `
                <div class="tree-status tree-status--loading" aria-busy="true">
                    <span class="tree-leaf-title">Загрузка<span class="tree-dots"><span>.</span><span>.</span><span>.</span></span></span>
                </div>
            `;
        }
        if (kind === "error") {
            return `
                <div class="tree-status tree-status--error"
                     role="button" tabindex="0" title="Повторить загрузку">
                    <span class="tree-leaf-title">${escapeHtml(text)}</span>
                    <span class="tree-retry" aria-hidden="true">↻</span>
                </div>
            `;
        }
        return `
            <div class="tree-status tree-status--muted tree-empty-branch">
                <span class="tree-leaf-title">${escapeHtml(text)}</span>
            </div>
        `;
    }

    // Бейдж статуса справа от зав. № (стили — tree-label.css).
    // Сервер присылает status (код) и status_label (текст);
    // нет статуса (паспорта, дашборд) — лист рисуется как раньше.
    function leafBadgeHtml(node) {
        if (!node || !node.status) return "";
        const label = node.status_label || node.status;
        return `<span class="tree-label tree-label--${escapeHtml(node.status)}">${escapeHtml(label)}</span>`;
    }

    function renderLeavesHtml(leaves, objType) {
        if (!leaves || !leaves.length) {
            return statusRowHtml("empty", "Пусто");
        }
        return leaves
            .map(
                (item) => `
            <div class="tree-leaf"
                 data-type="${escapeHtml(objType)}"
                 data-id="${escapeHtml(item.id)}"
                 tabindex="0">
                <span class="tree-leaf-title">${escapeHtml(item.title)}</span>
                ${leafBadgeHtml(item)}
            </div>
        `,
            )
            .join("");
    }

    // Рекурсивная отрисовка (поддерживает обычные ветки и lazy_branch)
    function renderBranchChildren(children, objType, depth, parentPath, opts) {
        return children
            .map((node) => {
                if (node.type === "leaf") {
                    return `
                    <div class="tree-leaf"
                         data-type="${escapeHtml(objType)}"
                         data-id="${escapeHtml(node.id)}"
                         tabindex="0">
                        <span class="tree-leaf-title">${escapeHtml(node.title)}</span>
                        ${leafBadgeHtml(node)}
                    </div>
                `;
                }
                // Ленивая ветка (папка Год в production)
                if (node.type === "lazy_branch") {
                    const params = escapeHtml(
                        JSON.stringify(node.lazy_params || {}),
                    );
                    const fullPath = `${parentPath}::${node.title}`;
                    // Открытость переживает перерисовку (как у обычных веток)
                    const lazyOpen = isSubcatOpen(fullPath) ? " open" : "";
                    // Прогресс по статусам: «2026 (0/1)», если сервер прислал
                    // by_status/total, а приложение передало doneStatuses
                    let title = node.title;
                    if (
                        global.filterByCompletition &&
                        node.by_status &&
                        opts.doneStatuses
                    ) {
                        const done = global.filterByCompletition.sumDone(
                            node.by_status,
                            opts.doneStatuses,
                        );
                        title = `${node.title} (${done}/${node.total})`;
                    }
                    // Контейнер пуст: индикатор ставит loadLazyBranch
                    // с задержкой LOADING_DELAY_MS (без мигания на быстрых ответах)
                    return `
                    <details class="tree-subcat tree-lazy"${lazyOpen}
                             data-path="${escapeHtml(fullPath)}"
                             data-lazy-params="${params}"
                             data-loaded="false">
                        <summary>${escapeHtml(title)}</summary>
                        <div class="tree-lazy-container"></div>
                    </details>
                `;
                }
                if (depth === 0) {
                    const catName = node.title;
                    const catOpen = isCatOpen(catName) ? " open" : "";
                    return `
                    <details class="tree-cat"${catOpen} data-cat="${escapeHtml(catName)}">
                        <summary>${escapeHtml(catName)}</summary>
                        ${renderBranchChildren(node.children || [], objType, depth + 1, catName, opts)}
                    </details>
                `;
                }
                const subcatName = node.title;
                const fullPath = `${parentPath}::${subcatName}`;
                const subOpen = isSubcatOpen(fullPath) ? " open" : "";
                return `
                <details class="tree-subcat"${subOpen}
                         data-cat="${escapeHtml(parentPath)}"
                         data-subcat="${escapeHtml(subcatName)}"
                         data-path="${escapeHtml(fullPath)}">
                    <summary>${escapeHtml(subcatName)}</summary>
                    ${renderBranchChildren(node.children || [], objType, depth + 1, fullPath, opts)}
                </details>
            `;
            })
            .join("");
    }

    function buildHtml(treeData, objType, opts) {
        const options = Object.assign(
            { emptyText: "Изделия не созданы" },
            opts || {},
        );
        if (
            treeData &&
            treeData.type === "branch" &&
            Array.isArray(treeData.children)
        ) {
            const emptyText = treeData.empty_message || options.emptyText;
            if (treeData.children.length === 0) {
                return `<div class="welcome-message">${escapeHtml(emptyText)}</div>`;
            }
            return renderBranchChildren(treeData.children, objType, 0, "", options);
        }
        // Старый формат (для совместимости)
        const entries = Object.entries(treeData || {});
        if (!entries.length) {
            return `<div class="welcome-message">${escapeHtml(options.emptyText)}</div>`;
        }
        return entries
            .map(([catName, subcats]) => {
                const catOpen = isCatOpen(catName) ? " open" : "";
                return `
                <details class="tree-cat"${catOpen} data-cat="${escapeHtml(catName)}">
                    <summary>${escapeHtml(catName)}</summary>
                    ${Object.entries(subcats || {})
                        .map(([subcatName, items]) => {
                            const fullPath = `${catName}::${subcatName}`;
                            const subOpen = isSubcatOpen(fullPath)
                                ? " open"
                                : "";
                            return `
                            <details class="tree-subcat"${subOpen}
                                     data-cat="${escapeHtml(catName)}"
                                     data-subcat="${escapeHtml(subcatName)}"
                                     data-path="${escapeHtml(fullPath)}">
                                <summary>${escapeHtml(subcatName)}</summary>
                                ${(items || [])
                                    .map(
                                        (item) => `
                                    <div class="tree-leaf"
                                         data-type="${escapeHtml(objType)}"
                                         data-id="${escapeHtml(item.id)}"
                                         tabindex="0">
                                        <span class="tree-leaf-title">${escapeHtml(item.title)}</span>
                                        ${leafBadgeHtml(item)}
                                    </div>
                                `,
                                    )
                                    .join("")}
                            </details>
                        `;
                        })
                        .join("")}
                </details>
            `;
            })
            .join("");
    }

    async function loadLazyBranch(details, leavesUrl) {
        if (
            details.dataset.loaded === "true" ||
            details.dataset.loading === "true"
        )
            return;
        if (!leavesUrl) return;
        const container = details.querySelector(".tree-lazy-container");
        if (!container) return;
        details.dataset.loading = "true";
        // Отложенный индикатор: быстрые ответы не мигают «Загрузкой»
        const showTimer = setTimeout(() => {
            container.innerHTML = statusRowHtml("loading");
        }, LOADING_DELAY_MS);
        try {
            const paramsObj = JSON.parse(details.dataset.lazyParams || "{}");
            const qs = new URLSearchParams(paramsObj).toString();
            const resp = await fetch(`${leavesUrl}?${qs}`);
            const data = await resp.json();
            if (data.success) {
                container.innerHTML = renderLeavesHtml(
                    data.leaves,
                    paramsObj.obj_type || "device",
                );
                details.dataset.loaded = "true";
            } else {
                container.innerHTML = statusRowHtml("error", "Ошибка загрузки");
            }
        } catch (err) {
            container.innerHTML = statusRowHtml("error", "Ошибка сети");
        } finally {
            clearTimeout(showTimer);
            details.dataset.loading = "false";
        }
    }

    function bindToggleHandlers(container, leavesUrl) {
        if (leavesUrl) container.__leavesUrl = leavesUrl;
        if (container.__treeToggleBound) return;
        container.__treeToggleBound = true;

        // Повтор загрузки по клику / Enter / пробелу на строке ошибки
        const retry = (target) => {
            const row = target.closest?.(".tree-status--error");
            if (!row || !container.contains(row)) return;
            const details = row.closest("details.tree-lazy");
            if (details) loadLazyBranch(details, container.__leavesUrl);
        };
        container.addEventListener("click", (e) => retry(e.target));
        container.addEventListener("keydown", (e) => {
            if (e.key !== "Enter" && e.key !== " ") return;
            if (!e.target.closest?.(".tree-status--error")) return;
            e.preventDefault();
            retry(e.target);
        });

        container.addEventListener(
            "toggle",
            (e) => {
                const details = e.target;
                if (!details.matches("details.tree-cat, details.tree-subcat"))
                    return;
                const isOpen = details.open;
                const cat = details.dataset.cat;
                const path =
                    details.dataset.path || `${cat}::${details.dataset.subcat}`;
                if (details.classList.contains("tree-cat")) {
                    if (isOpen) openState.cats.add(cat);
                    else openState.cats.delete(cat);
                } else {
                    if (isOpen) openState.subcats.add(path);
                    else openState.subcats.delete(path);
                }
                // Если это ленивая папка и ее открыли — грузим листья
                if (isOpen && details.classList.contains("tree-lazy")) {
                    loadLazyBranch(details, container.__leavesUrl);
                }
            },
            true,
        );
    }

    // Клиентский фильтр (остается для passport_manager)
    function filter(query, panelSelector = ".sidebar-panel") {
        const panel = document.querySelector(panelSelector);
        if (!panel) return;
        const q = (query || "").trim().toLowerCase();
        if (!q) {
            panel
                .querySelectorAll(".tree-leaf, .tree-subcat, .tree-cat")
                .forEach((el) => {
                    el.style.display = "";
                });
            panel.querySelectorAll("details.tree-cat").forEach((cat) => {
                cat.open = isCatOpen(cat.dataset.cat);
            });
            panel.querySelectorAll("details.tree-subcat").forEach((sub) => {
                const path =
                    sub.dataset.path ||
                    `${sub.dataset.cat}::${sub.dataset.subcat}`;
                sub.open = isSubcatOpen(path);
            });
            return;
        }
        panel.querySelectorAll(".tree-leaf").forEach((leaf) => {
            const text = leaf.textContent.toLowerCase();
            leaf.style.display = text.includes(q) ? "" : "none";
        });
        panel.querySelectorAll("details.tree-subcat").forEach((sub) => {
            const hasVisible = Array.from(
                sub.querySelectorAll(".tree-leaf"),
            ).some((leaf) => leaf.style.display !== "none");
            sub.style.display = hasVisible ? "" : "none";
            if (hasVisible) sub.open = true;
        });
        panel.querySelectorAll("details.tree-cat").forEach((cat) => {
            const hasVisible = Array.from(
                cat.querySelectorAll(".tree-leaf"),
            ).some((leaf) => leaf.style.display !== "none");
            cat.style.display = hasVisible ? "" : "none";
            if (hasVisible) cat.open = true;
        });
    }

    function render(trees, targets, opts = {}) {
        if (!trees) return;
        const list = targets || ["devices", "components"];
        list.forEach((target) => {
            let container = null;
            let treeData = null;
            let objType = "device";
            if (typeof target === "object" && target !== null) {
                container = document.getElementById(target.containerId);
                objType = target.objType || "device";
                treeData = target.key ? trees[target.key] : trees;
            } else {
                const key =
                    target === "devices" ? "devices_tree" : "component_tree";
                objType = target === "devices" ? "device" : "component";
                container = document.getElementById(`tab-${target}`);
                treeData = trees[key];
            }
            if (!container || !treeData) return;
            container.innerHTML = buildHtml(treeData, objType, opts);
            bindToggleHandlers(container, opts.leavesUrl);
            // Ленивые ветки, восстановленные открытыми (openState),
            // догружаем сами: toggle-событие при вставке innerHTML не срабатывает
            container
                .querySelectorAll("details.tree-lazy[open]")
                .forEach((d) => loadLazyBranch(d, container.__leavesUrl));
        });
    }

    function highlight(type, id, opts) {
        const options = Object.assign(
            {
                tabSelector: null,
                panelSelector: "body",
                scroll: true,
            },
            opts || {},
        );
        if (options.tabSelector) {
            const tabBtn = document.querySelector(options.tabSelector);
            if (tabBtn && !tabBtn.classList.contains("active")) tabBtn.click();
        }
        const panel = document.querySelector(options.panelSelector);
        if (!panel) return;
        panel
            .querySelectorAll(".tree-leaf")
            .forEach((d) => d.classList.remove("active"));
        const treeNode = panel.querySelector(
            `.tree-leaf[data-type="${type}"][data-id="${String(id)}"]`,
        );
        if (treeNode) {
            let parent = treeNode.closest("details");
            while (parent) {
                parent.open = true;
                const cat = parent.dataset.cat;
                const path =
                    parent.dataset.path || `${cat}::${parent.dataset.subcat}`;
                if (parent.classList.contains("tree-cat"))
                    openState.cats.add(cat);
                else openState.subcats.add(path);
                parent = parent.parentElement?.closest("details");
            }
            treeNode.classList.add("active");
            if (options.scroll) {
                // Прокручиваем только панель дерева, НЕ страницу
                const scroller = treeNode.closest('.tree-panel') || panel;
                const nodeRect = treeNode.getBoundingClientRect();
                const boxRect  = scroller.getBoundingClientRect();
                const delta    = (nodeRect.top - boxRect.top) - (boxRect.height - nodeRect.height) / 2;
                scroller.scrollTo({ top: scroller.scrollTop + delta, behavior: 'smooth' });
            }
        }
    }

    function bindTabs({
        tabSelector = ".tree-tab",
        panelSelector = ".tree-panel",
    } = {}) {
        const tabs = document.querySelectorAll(tabSelector);
        if (!tabs.length) return;
        tabs.forEach((tab) => {
            tab.addEventListener("click", () => {
                document
                    .querySelectorAll(`${tabSelector}, ${panelSelector}`)
                    .forEach((el) => el.classList.remove("active"));
                tab.classList.add("active");
                const targetPanel = document.getElementById(
                    `tab-${tab.dataset.tab}`,
                );
                if (targetPanel) targetPanel.classList.add("active");
            });
        });
    }

    function bindTreeSearch({
        inputId = "treeSearchInput",
        clearId = "treeSearchClear",
        panelSelector = ".sidebar-panel",
        searchUrl = null, // Если передан — поиск идет через сервер
        leavesUrl = null,
        targets = ["devices", "components"],
    } = {}) {
        const searchInput = document.getElementById(inputId);
        const searchClear = document.getElementById(clearId);
        if (!searchInput) return;
        let debounceTimer = null;
        const runServerSearch = async (q) => {
            try {
                const resp = await fetch(
                    `${searchUrl}?q=${encodeURIComponent(q)}`,
                );
                const data = await resp.json();
                if (!data.success) return;
                render(data, targets, { leavesUrl });
                // Если ввели поисковый запрос — автоматически раскрываем найденные ветки
                if (q.trim()) {
                    const panel = document.querySelector(panelSelector);
                    panel?.querySelectorAll("details").forEach((d) => {
                        d.open = true;
                    });
                }
            } catch (e) {
                console.error("Ошибка поиска по дереву:", e);
            }
        };
        const applySearch = () => {
            const val = searchInput.value;
            if (searchClear) searchClear.hidden = !val;
            if (searchUrl) {
                clearTimeout(debounceTimer);
                debounceTimer = setTimeout(() => runServerSearch(val), 300);
            } else if (global.createTree?.filter) {
                global.createTree.filter(val, panelSelector);
            }
        };
        searchInput.addEventListener("input", applySearch);
        searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                searchInput.value = "";
                applySearch();
            }
        });
        if (searchClear) {
            searchClear.addEventListener("click", () => {
                searchInput.value = "";
                applySearch();
                searchInput.focus();
            });
        }
    }

    function initAll(options = {}) {
        bindTabs(options.tabs);
        // search: false — поиск на этой странице обрабатывает само приложение
        // (например, главная фильтрует карточки, не трогая дерево)
        if (options.search !== false) bindTreeSearch(options.search);
    }

    function bindSelection({
        panelSelector = ".sidebar-panel",
        canLeave = async () => true,
        onSelect = async () => {},
    } = {}) {
        const panel = document.querySelector(panelSelector);
        if (!panel || panel.__treeSelectBound) return;
        panel.__treeSelectBound = true;
        panel.addEventListener("click", async (e) => {
            const item = e.target.closest(".tree-leaf");
            if (!item || item.classList.contains("active")) return;
            const allowed = await canLeave();
            if (!allowed) return;
            const type = item.dataset.type;
            const id = item.dataset.id;
            const ok = await onSelect(type, id, item);
            if (ok !== false) {
                panel
                    .querySelectorAll(".tree-leaf")
                    .forEach((d) => d.classList.remove("active"));
                item.classList.add("active");
            }
        });
    }

    global.createTree = {
        escapeHtml,
        buildHtml,
        render,
        highlight,
        filter,
        bindSelection,
        initAll,
        loadLazy: loadLazyBranch,
    };
})(window);