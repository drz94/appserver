document.addEventListener("DOMContentLoaded", function () {
    // =======================================================================
    // 0. Все видимые строки — здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:    "Начало работы",
        alertErrorTitle: "Ошибка",
        emptyCards:      "Экземпляров нет",
        yearUnknown:     "Год не указан",
        // Заголовок панели: тип, год и счётчики статусов
        // (Н — неисправные, Р — на регулировке, С — сдано)
        panelTitle: (typeTitle, year, s) =>
            `${typeTitle}, ${year} (Н: ${s.broken} / Р: ${s.testing} / С: ${s.stored})`,
    };

    // Последний выбранный узел — чтобы главная не забывала своё состояние
    // при переходе в журнал и обратно (живёт, пока открыта вкладка)
    const STORAGE_KEY = "main.open";

    // =======================================================================
    // 1. DOM
    // =======================================================================
    const nodes = {
        treePanel:   document.querySelector(".sidebar-panel"),
        welcome:     document.getElementById("welcomeMessage"),
        title:       document.getElementById("device-config-form-title"),
        cardsWrap:   document.getElementById("main-cards"),
        searchInput: document.getElementById("treeSearchInput"),
        searchClear: document.getElementById("treeSearchClear"),
        opFilter:    document.getElementById("operationFilter"),
    };

    // Активный фильтр по операции ("" — все)
    let activeOperation = "";

    const urls = JSON.parse(document.getElementById("main-urls").textContent);

    // =======================================================================
    // 2. Дерево: Категория → Подкатегория → Год → Изделие (shortname).
    //    Лист — тип изделия за год, его id = "template_id:год".
    //    Дерево небольшое и целиком на клиенте — поиск без сервера:
    //    initAll без searchUrl включает мгновенный клиентский фильтр.
    // =======================================================================
    const devicesTree   = JSON.parse(document.getElementById("devices-tree").textContent);
    const componentTree = JSON.parse(document.getElementById("component-tree").textContent);

    window.createTree.render(
        {
            devices_tree:   devicesTree,
            component_tree: componentTree,
        },
        ["devices", "components"]
    );

    // Верхний уровень дерева раскрыт по умолчанию (как в production.js)
    nodes.treePanel.querySelectorAll("details").forEach((d) => {
        if (!d.parentElement.closest("details")) d.open = true;
    });

    // Вкладки — штатно, а поиск на главной обрабатываем сами (ниже)
    window.createTree.initAll({ search: false });

    // Поиск фильтрует ТОЛЬКО карточки (зав. №, статус, дата) —
    // дерево не перерисовывается и не сворачивается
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

    // Карточки фильтруются текстовым запросом И выбранной операцией
    function applyCardFilters() {
        const q = (nodes.searchInput?.value || "").trim().toLowerCase();
        nodes.cardsWrap.querySelectorAll(".instance-card").forEach((c) => {
            const textOk = !q || c.textContent.toLowerCase().includes(q);
            const opOk   = !activeOperation || c.dataset.operation === activeOperation;
            c.style.display = textOk && opOk ? "" : "none";
        });
    }

    if (nodes.opFilter) {
        nodes.opFilter.addEventListener("change", () => {
            activeOperation = nodes.opFilter.value;
            applyCardFilters();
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
    // 3. Карточки экземпляров
    // =======================================================================
    async function openCards(type, rawId) {
        // rawId = "templateId:год" (год может быть "none")
        const [tplId, year] = String(rawId).split(":");
        if (!tplId) return false;

        const data = await window.apiHelper.get(
            `${urls.cards}?obj_type=${type}&template_id=${tplId}&year=${year || "none"}`
        );
        if (!data) return false;

        const yearLabel = data.year === "none" ? UI_STRINGS.yearUnknown : data.year;
        nodes.title.textContent = UI_STRINGS.panelTitle(data.type_title, yearLabel, data.stats);

        nodes.welcome.style.display   = "none";
        nodes.cardsWrap.innerHTML     = renderCards(data);
        nodes.cardsWrap.style.display = "block";
        if (nodes.opFilter) nodes.opFilter.hidden = false;
        // Не сбиваем активные фильтры на свежей порции карточек
        applyCardFilters();

        // Адресная строка отражает выбор: /?open=device:12:2026
        // (replaceState — не плодим историю на каждый клик по дереву)
        history.replaceState(
            { type, id: rawId }, "",
            `?open=${type}:${tplId}:${data.year}`
        );
        try {
            sessionStorage.setItem(STORAGE_KEY, `${type}:${tplId}:${data.year}`);
        } catch (e) { /* приватный режим — живём без восстановления */ }
        return true;
    }

    function renderCards(data) {
        const esc = window.createTree.escapeHtml;
        if (!data.cards.length) {
            return `<div class="welcome-message">${esc(UI_STRINGS.emptyCards)}</div>`;
        }
        // Цвет карточки = статус экземпляра (класс status-<код>, см. main.css)
        return `<div class="instance-cards">` + data.cards.map((c) => `
            <a class="instance-card status-${esc(c.status)}" href="${esc(c.url)}"
               data-operation="${esc(c.last_operation || "")}">
                <div class="card-left">
                    <div class="card-type">${esc(data.type_title)}</div>
                    <div class="card-serial">${esc(c.serial_number)}</div>
                </div>
                <div class="card-right">
                    <div class="card-status">${esc(c.status_display)}</div>
                    <div class="card-date">${esc(c.status_changed_at)}</div>
                    ${c.last_operation
                        ? `<div class="card-ops">${esc(c.last_operation)}</div>`
                        : ""}
                </div>
            </a>`).join("") + `</div>`;
    }

    // =======================================================================
    // 4. Восстановление состояния.
    //    Приоритет — у прямой ссылки ?open=device:12:2026;
    //    иначе — последний выбор из sessionStorage (вернулись из журнала).
    // =======================================================================
    let open = new URLSearchParams(window.location.search).get("open");
    if (!open) {
        try {
            open = sessionStorage.getItem(STORAGE_KEY);
        } catch (e) { /* ignore */ }
    }
    if (open) {
        const [type, tplId, year] = open.split(":");
        if (type && tplId) {
            (async () => {
                const rawId = `${tplId}:${year || "none"}`;
                const ok = await openCards(type, rawId);
                if (ok) {
                    window.editorCommon.highlightTreeNode(type, rawId);
                } else {
                    // Узел исчез (тип удалён) — приветствие и чистый адрес
                    nodes.welcome.style.display = "";
                    history.replaceState(null, "", window.location.pathname);
                    try {
                        sessionStorage.removeItem(STORAGE_KEY);
                    } catch (e) { /* ignore */ }
                }
            })();
        }
    }
});
