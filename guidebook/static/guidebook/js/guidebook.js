document.addEventListener("DOMContentLoaded", function () {
    // =======================================================================
    // 0. Все видимые строки страницы — здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:    "Начало работы",
        alertErrorTitle: "Ошибка",
        prevLabel:       "Назад",
        nextLabel:       "Далее",
    };

    const panelTitle = new PanelTitleManager(
        "main-panel-dynamic",
        "device-config-form-title"
    );

    // =======================================================================
    // 1. DOM и данные страницы
    // =======================================================================
    const nodes = {
        treePanel:   document.querySelector(".sidebar-panel"),
        welcome:     document.getElementById("welcomeMessage"),
        articleWrap: document.getElementById("guidebook-article"),
    };

    const urls     = JSON.parse(document.getElementById("guidebook-urls").textContent);
    const treeData = JSON.parse(document.getElementById("guidebook-tree").textContent);
    const initial  = JSON.parse(document.getElementById("guidebook-initial")?.textContent || '""');

    const articleCache = {};
    let loadSeq = 0;

    // =======================================================================
    // 2. Дерево и поиск
    // =======================================================================
    window.createTree.render(
        { guidebook_tree: treeData },
        [{ containerId: "tab-guidebook", key: "guidebook_tree", objType: "article" }]
    );

    nodes.treePanel.querySelectorAll("details").forEach((d) => {
        if (!d.parentElement.closest("details")) d.open = true;
    });

    window.createTree.initAll();

    window.createTree.bindSelection({
        panelSelector: ".sidebar-panel",
        onSelect: async (type, articleId) => {
            return await openArticle(articleId);
        },
    });

    // =======================================================================
    // 3. Загрузка и отображение статьи
    // =======================================================================
    function renderPagerHtml(prev, next) {
        if (!prev && !next) return "";
        const esc = window.createTree.escapeHtml;
        const prevBtn = prev
            ? `<button type="button" class="gb-pager-btn prev" data-article-id="${esc(prev.id)}">
                   <small>${UI_STRINGS.prevLabel}</small>
                   <span>← ${esc(prev.title)}</span>
               </button>`
            : `<div></div>`;
        const nextBtn = next
            ? `<button type="button" class="gb-pager-btn next" data-article-id="${esc(next.id)}">
                   <small>${UI_STRINGS.nextLabel}</small>
                   <span>${esc(next.title)} →</span>
               </button>`
            : `<div></div>`;
        return `<div class="gb-pager">${prevBtn}${nextBtn}</div>`;
    }

    async function openArticle(articleId, { pushHistory = true } = {}) {
        if (!articleId) return false;

        let article = articleCache[articleId];
        if (!article) {
            const seq = ++loadSeq;
            const data = await window.apiHelper.get(
                `${urls.article}?id=${encodeURIComponent(articleId)}`
            );
            if (!data || !data.article || seq !== loadSeq) return false;

            article = data.article;
            articleCache[articleId] = article;
        }

        panelTitle.setTitle(article.title);
        nodes.welcome.style.display     = "none";
        nodes.articleWrap.innerHTML     = `<div class="gb-article">${article.html}${renderPagerHtml(article.prev, article.next)}</div>`;
        nodes.articleWrap.style.display = "block";
        nodes.articleWrap.scrollTop     = 0;

        if (pushHistory) {
            const targetUrl = `?article=${encodeURIComponent(articleId)}`;
            if (window.location.search !== targetUrl) {
                history.replaceState({ articleId }, "", targetUrl);
            }
        }

        return true;
    }

    // Клики по кнопкам prev/next и внутренним ссылкам внутри статьи ([data-article-id])
    nodes.articleWrap.addEventListener("click", async (e) => {
        const linkBtn = e.target.closest("[data-article-id]");
        if (!linkBtn) return;
        const targetId = linkBtn.dataset.articleId;
        if (await openArticle(targetId)) {
            window.createTree.highlight("article", targetId, {
                panelSelector: ".sidebar-panel",
            });
        }
    });

    // =======================================================================
    // 4. Восстановление состояния по прямой ссылке (?article=apps/main)
    // =======================================================================
    if (initial) {
        nodes.welcome.style.display = "none";
        (async () => {
            const ok = await openArticle(initial, { pushHistory: false });
            if (ok) {
                window.createTree.highlight("article", initial, {
                    panelSelector: ".sidebar-panel",
                });
            } else {
                nodes.welcome.style.display = "";
                panelTitle.setTitle(UI_STRINGS.initialTitle);
                history.replaceState(null, "", window.location.pathname);
            }
        })();
    }
});