document.addEventListener("DOMContentLoaded", function () {
    // =======================================================================
    // 0. Все видимые строки — здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:      "Начало работы",
        alertErrorTitle:   "Ошибка",
        emptyCards:        "Приборы не созданы",
        yearUnknown:       "Год не указан",
        allStatuses:       "Все",
        totalTitle:        'Всего',
        cardDaysProdTitle:       (days) => `Дней на производстве: ${days}`,
        panelTitle: (typeTitle, year, s, choices) => {
            const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({
                '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
            }[c]));
            const badges = (choices || []).map(({ key, label }) => {
                const n = s[key] || 0;
                return `<span class="stat-badge stat-${key}${n ? '' : ' is-zero'}"`
                    + ` title="${esc(label)}">${n}</span>`;
            }).join('');
            return `${esc(typeTitle)} <span class="stats-badges">`
                + `<span class="stat-badge stat-total" title="${UI_STRINGS.totalTitle}">${s.total || 0}</span>`
                + `<span class="stats-divider"></span>`
                + badges
                + `</span>`;
        },
    };

    const STORAGE_KEY = "main.return_open";
    const panelTitle = new PanelTitleManager(
        "main-panel-dynamic",
        "device-config-form-title"
    );

    // 1. Селектор фильтра по статусу.
    //    Пустой на старте — options наполняются из data.status_choices
    //    (DEVICE_STATUS_CHOICES) при открытии карточек.
    panelTitle.addSelect({
        id: "statusFilter",
        className: "filter",
        hidden: true,
        items: [{ value: "", label: UI_STRINGS.allStatuses }],
        onChange: (value) => {
            activeStatus = value;
            applyCardFilters();
        },
    });

    // 2. Селектор сортировки карточек
    panelTitle.addSelect({
        id: "cardSort",
        className: "filter",
        hidden: true,
        items: [
            { value: "serial", label: "По зав.№" },
            { value: "date", label: "По дате изменения статуса" },
            { value: "progress", label: "По кол-ву выполненных шагов" },
            { value: "days_production", label: "По кол-ву дней на производстве" },
            { value: "days_operation", label: "По кол-ву дней с последней операции" },
        ],
        onChange: (value) => {
            currentSort = value;
            const urlParams = new URLSearchParams(window.location.search);
            const openParam = urlParams.get("open");
            if (openParam) {
                const parts = openParam.split(":");
                const type = parts[0];
                const rawId = parts.slice(1).join(":");
                openCards(type, rawId, currentSort);
            }
        },
    });

    // =======================================================================
    // 1. DOM
    // =======================================================================
    const nodes = {
        treePanel:   document.querySelector(".sidebar-panel"),
        welcome:     document.getElementById("welcomeMessage"),
        cardsWrap:   document.getElementById("main-cards"),
        searchInput: document.getElementById("treeSearchInput"),
        searchClear: document.getElementById("treeSearchClear"),
    };

    let activeStatus = "";
    let currentSort = "serial";
    const urls = JSON.parse(document.getElementById("main-urls").textContent);

    // =======================================================================
    // 2. Дерево и поиск
    // =======================================================================
    const devicesTree   = JSON.parse(document.getElementById("devices-tree").textContent);
    const componentTree = JSON.parse(document.getElementById("component-tree").textContent);
    window.createTree.render(
        { devices_tree: devicesTree, component_tree: componentTree },
        ["devices", "components"]
    );
    nodes.treePanel.querySelectorAll("details").forEach((d) => {
        if (!d.parentElement.closest("details")) d.open = true;
    });
    window.createTree.initAll({ search: false });

    if (nodes.searchInput) {
        nodes.searchInput.addEventListener("input", () => {
            if (nodes.searchClear) nodes.searchClear.hidden = !nodes.searchInput.value;
            applyCardFilters();
        });
        nodes.searchInput.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                nodes.searchInput.value = "";
                if (nodes.searchClear) nodes.searchClear.hidden = true;
                applyCardFilters();
            }
        });
    }
    if (nodes.searchClear) {
        nodes.searchClear.addEventListener("click", () => {
            nodes.searchInput.value = "";
            nodes.searchClear.hidden = true;
            applyCardFilters();
            nodes.searchInput.focus();
        });
    }

    // Наполняем селектор статусами из ответа бэка (DEVICE_STATUS_CHOICES)
    // со счётчиками: «Сдан (5)». Выбор сохраняется между обновлениями.
    function fillStatusFilter(data) {
        const el = document.getElementById("statusFilter");
        if (!el) return;
        const stats = data.stats || {};
        el.innerHTML = "";
        const opts = [
            { value: "", label: `${UI_STRINGS.allStatuses} (${stats.total ?? 0})` },
            ...(data.status_choices || []).map((c) => ({
                value: c.key,
                label: `${c.label} (${stats[c.key] ?? 0})`,
            })),
        ];
        for (const o of opts) {
            const opt = document.createElement("option");
            opt.value = o.value;
            opt.textContent = o.label;
            el.appendChild(opt);
        }
        el.value = activeStatus;
        if (el.value !== activeStatus) {
            activeStatus = "";
            el.value = "";
        }
    }

    function applyCardFilters() {
        const q = (nodes.searchInput?.value || "").trim().toLowerCase();
        nodes.cardsWrap.querySelectorAll(".instance-card").forEach((c) => {
            const textOk   = !q || c.textContent.toLowerCase().includes(q);
            const statusOk = !activeStatus || c.dataset.status === activeStatus;
            c.style.display = textOk && statusOk ? "" : "none";
        });
    }

    window.createTree.bindSelection({
        panelSelector: ".sidebar-panel",
        onSelect: async (type, rawId) => {
            const ok = await openCards(type, rawId);
            return ok !== false;
        },
    });

    // =======================================================================
    // 3. Карточки и Сортировка
    // =======================================================================
    async function openCards(type, rawId, sortBy = "serial") {
        const [tplId, year] = String(rawId).split(":");
        if (!tplId) return false;
        currentSort = sortBy;

        const data = await window.apiHelper.get(
            `${urls.cards}?obj_type=${type}&template_id=${tplId}&year=${year || "none"}&sort_by=${sortBy}`
        );
        if (!data) return false;

        const yearLabel = data.year === "none" ? UI_STRINGS.yearUnknown : data.year;
        const titleEl = document.getElementById("device-config-form-title");
        if (titleEl) {
            titleEl.innerHTML = UI_STRINGS.panelTitle(
                data.type_title, yearLabel, data.stats, data.status_choices
            );
        }

        nodes.welcome.style.display   = "none";
        nodes.cardsWrap.replaceChildren(renderCards(data));
        nodes.cardsWrap.style.display = "block";

        // Наполняем и показываем селектор статусов
        fillStatusFilter(data);
        const statusFilterEl = document.getElementById("statusFilter");
        if (statusFilterEl) statusFilterEl.hidden = false;
        const sortEl = document.getElementById("cardSort");
        if (sortEl) {
            sortEl.hidden = false;
            sortEl.value = currentSort;
            // старый ?sort=operation больше не существует — откатываемся
            if (sortEl.value !== currentSort) {
                currentSort = "serial";
                sortEl.value = "serial";
            }
        }
        applyCardFilters();

        history.replaceState(
            { type, id: rawId, sort: sortBy }, "",
            `?open=${type}:${tplId}:${data.year}&sort=${sortBy}`
        );
        // Запоминаем состояние для возврата с любой внутренней страницы
        // (Журнал приборов, редакторы, настройки), а не только после клика по карточке
        try {
            sessionStorage.setItem(STORAGE_KEY, `${type}:${tplId}:${data.year}:${sortBy}`);
        } catch (err) { /* приватный режим / переполнение — не критично */ }
        return true;
    }

    nodes.cardsWrap.addEventListener("click", (e) => {
        const card = e.target.closest(".instance-card");
        if (!card) return;
        const openParam = new URLSearchParams(window.location.search).get("open");
        if (openParam) {
            try {
                sessionStorage.setItem(STORAGE_KEY, `${openParam}:${currentSort}`);
            } catch (err) { }
        }
    });
    //сколько дней прошло от сегодня
    const MS_PER_DAY = 86400000;
    const parseIso = (iso) => {
        const [y, m, d] = iso.split("-").map(Number);
        return new Date(y, m - 1, d);
    };
    const todayLocal = () => {
        const n = new Date();
        return new Date(n.getFullYear(), n.getMonth(), n.getDate());
    };
    const daysSince = (iso) =>
        iso ? Math.max(Math.round((todayLocal() - parseIso(iso)) / MS_PER_DAY), 0) : null;
    const daysBetween = (fromIso, toIso) =>
        (fromIso && toIso)
            ? Math.max(Math.round((parseIso(toIso) - parseIso(fromIso)) / MS_PER_DAY), 0)
            : null;
    const fmtDateRu = (iso) => {
        if (!iso) return "";
        const [y, m, d] = iso.split("-");
        return `${d}.${m}.${y}`;
    };
    const cardTpl = document.getElementById('instance-card-tpl');

function renderCard(c, typeTitle) {
    const card = cardTpl.content.firstElementChild.cloneNode(true);
    const isStored = c.status === 'stored';

    // Для «Сдан» дни на производстве — до даты сдачи, остальные — до сегодня
    const daysProd   = (isStored ? daysBetween(c.created_at, c.status_changed_at) : null)
                       ?? daysSince(c.created_at);
    const daysOp     = daysSince(c.last_operation_at);
    const daysStatus = daysSince(c.status_changed_at);
    const noOps      = daysOp == null;

    card.href = c.url;
    card.classList.add(`status-${c.status}`);
    card.dataset.status   = c.status;
    card.dataset.progress = c.progress_ratio || 0;

    const show = {
        progress:       !!c.progress,
        next:           !!c.next_operation,
        days_op:        !isStored && !noOps,
        days_status:    !isStored,
        status_changed: !!c.status_changed_at,
        broken:         c.status === 'broken' && !!c.broken_description,
        ops:            !isStored && !!c.last_operation,
        executor:       !isStored && !!c.executor_name,
    };

    const fields = {
        type_title:           typeTitle,
        serial_number:        c.serial_number,
        progress:             c.progress,
        next_operation:       c.next_operation,
        created_at:           fmtDateRu(c.created_at),
        days_in_production:   daysProd,
        days_since_operation: daysOp,
        days_since_status:    daysStatus,
        status_changed_at:    fmtDateRu(c.status_changed_at),
        last_operation_at:    fmtDateRu(c.last_operation_at),
        status_display:       c.status_display,
        broken_description:   c.broken_description,
        last_operation:       c.last_operation,
        executor_name:        c.executor_name,
    };

    const titles = {
        type:           typeTitle,
        serial:         c.serial_number,
        status:         c.status_display,
        next:           c.next_operation,
        days_in_prod:   UI_STRINGS.cardDaysProdTitle(daysProd),
        status_changed: fmtDateRu(c.status_changed_at),
        broken:         c.broken_description,
        ops:            c.last_operation,
        executor:       c.executor_name,
    };

    card.querySelectorAll('[data-row]').forEach((el) => {
        if (!show[el.dataset.row]) el.remove();
    });
    card.querySelectorAll('[data-field]').forEach((el) => {
        el.textContent = fields[el.dataset.field] ?? '';
    });
    card.querySelectorAll('[data-title]').forEach((el) => {
        const t = titles[el.dataset.title];
        if (t) el.title = t;
    });

    return card;
}

    function renderCards(data) {
        if (!data.cards.length) {
            const empty = document.createElement('div');
            empty.className = 'welcome-message';
            empty.textContent = UI_STRINGS.emptyCards;
            return empty;
        }
        const wrap = document.createElement('div');
        wrap.className = 'instance-cards';
        for (const c of data.cards) wrap.appendChild(renderCard(c, data.type_title));
        return wrap;
    }

    // =======================================================================
    // 4. Восстановление состояния (только из URL)
    // =======================================================================
    const urlParams = new URLSearchParams(window.location.search);
    let open = urlParams.get("open");
    let sort = urlParams.get("sort") || "serial";
    if (!open) {
        try {
            const saved = sessionStorage.getItem(STORAGE_KEY);
            sessionStorage.removeItem(STORAGE_KEY); // одноразовое восстановление
            // Восстанавливаем только если пришли со внутренней страницы (например, из production)
            const cameFromInternal = document.referrer
                && new URL(document.referrer).origin === window.location.origin
                && new URL(document.referrer).pathname !== window.location.pathname;
            if (saved && cameFromInternal) {
                const parts = saved.split(":");
                open = parts.slice(0, 3).join(":");
                sort = parts[3] || "serial";
            }
        } catch (e) { /* ignore */ }
    }
    if (open) {
        const parts = open.split(":");
        const type = parts[0];
        const tplId = parts[1];
        const year = parts[2];
        if (type && tplId) {
            (async () => {
                currentSort = sort;
                const rawId = `${tplId}:${year || "none"}`;
                const ok = await openCards(type, rawId, sort);
                if (ok) {
                    window.editorCommon.highlightTreeNode(type, rawId);
                } else {
                    nodes.welcome.style.display = "";
                    history.replaceState(null, "", window.location.pathname);
                }
            })();
        }
    }
});