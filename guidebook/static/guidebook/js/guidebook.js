document.addEventListener("DOMContentLoaded", function () {
    // =======================================================================
    // 0. Все видимые строки страницы — здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle: "Начало работы",
        rootLabel:    "Справка",
        prevLabel:    "Предыдущая",
        nextLabel:    "Следующая",
        loadingText:  "Загрузка…",
        errorTitle:   "Не удалось загрузить статью",
        errorText:    "Проверьте, что маршрут guidebook:article подключён.",
        retryLabel:   "Повторить",
    };

    const readJson = (id, fallback = null) => {
        const el = document.getElementById(id);
        if (!el) return fallback;
        try {
            return JSON.parse(el.textContent);
        } catch (e) {
            return fallback;
        }
    };

    const esc = window.createTree.escapeHtml;

    // =======================================================================
    // 1. DOM и данные страницы
    // =======================================================================
    const urls     = readJson("guidebook-urls", {});
    const treeData = readJson("guidebook-tree", { children: [] });
    const initial  = readJson("guidebook-initial", "");

    const nodes = {
        treePanel:   document.querySelector(".sidebar-panel"),
        mainPanel:   document.querySelector(".main-panel-content"),
        welcome:     document.getElementById("gbWelcome") || document.getElementById("welcomeMessage"),
        articleWrap: document.getElementById("guidebook-article"),
    };

    if (!nodes.articleWrap && nodes.mainPanel) {
        const wrap = document.createElement("div");
        wrap.id = "guidebook-article";
        wrap.style.display = "none";
        nodes.mainPanel.appendChild(wrap);
        nodes.articleWrap = wrap;
    }

    const panelTitle = new PanelTitleManager(
        "main-panel-dynamic",
        "device-config-form-title"
    );

    const articleCache = {};
    let currentId      = "";
    let loadSeq        = 0;

    // =======================================================================
    // 2. Дерево и поиск
    // =======================================================================
    function renderTree(data) {
        if (!data) return;
        window.createTree.render(
            { guidebook_tree: data },
            [{ containerId: "tab-guidebook", key: "guidebook_tree", objType: "article" }]
        );
        nodes.treePanel.querySelectorAll("details").forEach((d) => {
            if (!d.parentElement.closest("details")) d.open = true;
        });
    }

    renderTree(treeData);
    window.createTree.initAll();

    window.createTree.bindSelection({
        panelSelector: ".sidebar-panel",
        onSelect: async (type, rawId) => {
            const ok = await openArticle(rawId);
            return ok !== false;
        },
    });

    // =======================================================================
    // 3. Рендер статьи, навигация и сброс состояния
    // =======================================================================
    function renderArticleHtml(article) {
        const pagerBtn = (item, dir) => item ? `
            <button type="button" class="btn gb-pager-btn ${dir}" data-article="${esc(item.id)}">
                <small>${dir === "prev" ? UI_STRINGS.prevLabel : UI_STRINGS.nextLabel}</small>
                <span>${esc(item.title)}</span>
            </button>` : "<span></span>";

        const pager = (article.prev || article.next) ? `
            <div class="form-divider"></div>
            <div class="gb-pager">
                ${pagerBtn(article.prev, "prev")}
                ${pagerBtn(article.next, "next")}
            </div>` : "";

        return `
            <div class="gb-article">
                <div class="gb-article-body">${article.html}</div>
                ${pager}
            </div>`;
    }

    function renderErrorHtml(rawId, message) {
        return `
            <div class="gb-article">
                <div class="gb-error">
                    <div class="gb-error-title">${esc(UI_STRINGS.errorTitle)}</div>
                    <div class="gb-error-text">${esc(message || UI_STRINGS.errorText)}</div>
                    <button type="button" class="btn gb-btn" data-retry="${esc(rawId)}">${esc(UI_STRINGS.retryLabel)}</button>
                </div>
            </div>`;
    }

    async function openArticle(rawId, { pushHistory = true } = {}) {
        if (!rawId) return false;
        currentId = rawId;

        if (nodes.welcome) nodes.welcome.style.display = "none";
        nodes.articleWrap.style.display = "block";

        let article = articleCache[rawId];
        if (!article) {
            const seq = ++loadSeq;
            nodes.articleWrap.innerHTML = `<div class="gb-article"><div class="gb-loading">${esc(UI_STRINGS.loadingText)}</div></div>`;

            const data = await window.apiHelper.get(
                `${urls.article}?id=${encodeURIComponent(rawId)}`
            );
            if (seq !== loadSeq || currentId !== rawId) return false;

            if (!data || !data.article) {
                nodes.articleWrap.innerHTML = renderErrorHtml(rawId, data && data.error);
                return false;
            }

            article = data.article;
            articleCache[rawId] = article;
        }

        const fullTitle = article.section
            ? `${article.section} · ${article.title}`
            : article.title;
        panelTitle.setTitle(fullTitle);
        nodes.articleWrap.innerHTML = renderArticleHtml(article);
        nodes.articleWrap.scrollTop = 0;

        if (pushHistory) {
            const targetUrl = `?article=${encodeURIComponent(article.id)}`;
            if (window.location.search !== targetUrl) {
                history.replaceState({ article: article.id }, "", targetUrl);
            }
        }

        return true;
    }

    function resetInterface() {
        currentId = "";

        nodes.articleWrap.style.display = "none";
        nodes.articleWrap.innerHTML     = "";
        if (nodes.welcome) nodes.welcome.style.display = "flex";

        nodes.treePanel.querySelectorAll(".tree-leaf").forEach((d) => d.classList.remove("active"));
        panelTitle.setTitle(UI_STRINGS.initialTitle);

        history.replaceState(null, "", window.location.pathname);
    }

    // Клики по кнопкам «Предыдущая / Следующая», хлебным крошкам и внутренним ссылкам
    nodes.articleWrap.addEventListener("click", async (e) => {
        const retryBtn = e.target.closest("[data-retry]");
        if (retryBtn) {
            await openArticle(retryBtn.dataset.retry);
            return;
        }

        const linkBtn = e.target.closest("[data-article]");
        if (!linkBtn) return;

        const targetId = linkBtn.dataset.article;
        if (!targetId) {
            resetInterface();
            return;
        }

        if (await openArticle(targetId)) {
            window.editorCommon.highlightTreeNode("article", targetId, { scroll: false });
        }
    });

    // =======================================================================
    // 4. Восстановление состояния из URL (?article=apps/main)
    // =======================================================================
    const startId = new URLSearchParams(window.location.search).get("article") || initial;
    if (startId) {
        (async () => {
            const ok = await openArticle(startId, { pushHistory: false });
            if (ok) {
                window.editorCommon.highlightTreeNode("article", startId);
            } else if (!nodes.articleWrap.innerHTML.trim()) {
                resetInterface();
            }
        })();
    }
});