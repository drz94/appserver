// =============================================================================
// editor-common.js — общий каркас страниц-редакторов
// (production, passport_manager, configuration_manager).
//
// Сюда вынесено то, что в приложениях было написано слово в слово одинаково:
//   1. Локальный кеш редактора        — createEditorStore()
//   2. Вложения и таблицы карточки    — createOpenAttachment(), renderDynamicTables()
//   3. Навигация по прямой ссылке     — initDirectLink()
//   4. Обвязка дерева                 — highlightTreeNode(), bindTreeSelection()
// =============================================================================
window.editorCommon = (function () {
    'use strict';

    // -----------------------------------------------------------------------
    // 1. Локальный кеш редактора.
    //
    // pageData хранит метаданные схем/справочников и карточки изделий,
    // уже загруженные с сервера. Карточки лежат в двух «ведрах»:
    // pageData.devices[id] и pageData.components[id].
    // -----------------------------------------------------------------------
    function createEditorStore() {
        const pageData = {
            table_schemas:        {},
            sources:              {},
            schemas:              { device: [], component: [] },
            relations_schema_key: { device: 'device_relations', component: 'component_relations' },
            available_relations:  { device: [], component: [] },
            relations_loaded:     { device: false, component: false },
            devices:              {},
            components:           {},
        };

        function bucket(type) {
            return type === 'device' ? pageData.devices : pageData.components;
        }

        function getEntry(type, id) {
            return bucket(type)?.[id] || null;
        }

        // Глубокая (на один уровень строк) копия таблиц карточки:
        // правки в payload не должны трогать кеш до сохранения.
        function cloneTables(tablesObj) {
            const copy = {};
            for (const [key, rows] of Object.entries(tablesObj || {})) {
                copy[key] = Array.isArray(rows) ? rows.map(r => ({ ...r })) : [];
            }
            return copy;
        }

        // Вбирает из ответа сервера метаданные: схемы таблиц, справочники,
        // схемы полей и списки доступных связей.
        function absorbMeta(data) {
            if (data.table_schemas) pageData.table_schemas = data.table_schemas;
            if (data.sources)       pageData.sources       = data.sources;

            if (data.available_relations && data.object_type) {
                pageData.available_relations[data.object_type] = data.available_relations;
                pageData.relations_loaded[data.object_type]    = true;
            }
            if (data.relations_schema_key && data.object_type) {
                pageData.relations_schema_key[data.object_type] = data.relations_schema_key;
            }
            if (data.fields && (data.object_type === 'device' || data.object_type === 'component')) {
                pageData.schemas[data.object_type] = data.fields;
            }
        }

        // Составы изделий могли измениться (сохранение/удаление/создание) —
        // списки доступных связей перезагрузим при следующем обращении.
        function resetRelationsCache() {
            pageData.available_relations = { device: [], component: [] };
            pageData.relations_loaded    = { device: false, component: false };
        }

        return { pageData, bucket, getEntry, cloneTables, absorbMeta, resetRelationsCache };
    }

    // -----------------------------------------------------------------------
    // 2. Открытие вложений и таблицы карточки.
    //    Сами секции — в create-foldable-section.js.
    // -----------------------------------------------------------------------

    // Открытие вложения: проверка файла на сервере → открытие/скачивание
    // через openFileGuard. Различие приложений — в strings:
    //   fileNotFoundTitle   — заголовок алерта «файл не найден» (обязателен);
    //   saveFirstAttachment — если задан, строка без id (ещё не сохранена)
    //                         не открывается, показывается этот текст
    //                         (так делают паспорта);
    //   warningTitle        — заголовок алерта saveFirstAttachment.
    // ui.downloadUrlKey позволяет таблице выбрать свой endpoint скачивания
    // (по умолчанию urls.download_attachment).
    function createOpenAttachment({ urls, strings }) {
        return async function openAttachment(row, ui) {
            if (!row || !row.url) return;

            if (strings.saveFirstAttachment && !row.id) {
                await window.createModal.alert(
                    strings.saveFirstAttachment,
                    strings.warningTitle || 'Внимание'
                );
                return;
            }

            const result = await window.apiHelper.post(urls.check_attachment_url, { url: row.url });
            if (!result) return;

            if (!result.exists) {
                await window.createModal.alert(`${result.reason || ''}`, strings.fileNotFoundTitle);
                return;
            }

            const urlKey = (ui && ui.downloadUrlKey) || 'download_attachment';
            const downloadUrl = urls[urlKey].replace('/0/', `/${row.id}/`);
            // Непросматриваемые форматы — с предупреждением о скачивании
            await window.openFileGuard.open(downloadUrl, row.url);
        };
    }

    // Справочники для таблиц: + employees_by_role (каскад «Должность → ФИО»).
    function buildTableSources(rawSources) {
        const src = rawSources || {};
        const employeesByRole = {};
        for (const [k, v] of Object.entries(src)) {
            if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
        }
        return { ...src, employees_by_role: employeesByRole };
    }

    // Таблицы карточки: одна таблица = секция с одним табличным блоком.
    // Сигнатура прежняя — приложениям менять вызовы не нужно.
    function renderDynamicTables({
        form,
        tablesContainer,
        payload,
        relationSchemaKeys,
        isEditMode,
        urls,
        fileClickHandlers = {},
        extraRenderOptions = {},
        afterRenderSection = null,
    }) {
        const schemas = payload.table_schemas || {};
        const tableSources = buildTableSources(payload.sources);

        for (const [key, schema] of Object.entries(schemas)) {
            if (relationSchemaKeys.has(key)) continue;
            if (!Array.isArray(payload.tables[key])) payload.tables[key] = [];

            const items = payload.tables[key];
            const ui    = schema.ui || {};

            if (!isEditMode && ui.sortBy) {
                items.sort((a, b) =>
                    String(a[ui.sortBy] || '').localeCompare(String(b[ui.sortBy] || ''))
                );
            }
            const extra = typeof extraRenderOptions === 'function'
                ? (extraRenderOptions(key, ui) || {})
                : (extraRenderOptions || {});

            const sectionEl = window.createFoldableSection.render({
                form,
                container: tablesContainer,
                key,
                title:     schema.title || key,
                open:      items.length > 0 || isEditMode,
                blocks: [{
                    kind:    'table',
                    ...ui,
                    columns: schema.columns || [],
                    items,
                    isEditMode,
                    sources: tableSources,
                    browseUrl: ui.browseUrlKey ? urls[ui.browseUrlKey] : null,
                    onFileLinkClick: ui.fileClickHandler && fileClickHandlers[ui.fileClickHandler]
                        ? (row) => fileClickHandlers[ui.fileClickHandler](row, ui)
                        : null,
                    ...extra,
                }],
            });
            if (afterRenderSection) afterRenderSection(key, ui, sectionEl);
        }
    }

    // -----------------------------------------------------------------------
    // 3. Навигация по прямой ссылке.
    //
    // View отдаёт {type, id} через json_script (<script id="...-initial">),
    // шаблон при этом сразу скрывает приветствие — мелькания нет.
    // open(type, id) — колбэк приложения: загрузить карточку и выбрать её
    // (selectItem сам отражает выбор в адресной строке через replaceState).
    // При несуществующем id возвращаем приветствие и откатываем URL к списку.
    //
    // ВАЖНО: вызывать в самом конце обработчика DOMContentLoaded — open
    // синхронно трогает состояние страницы (let-переменные приложения),
    // оно должно быть уже объявлено.
    // -----------------------------------------------------------------------
    function initDirectLink({ elementId, welcomeEl, open }) {
        const initialEl = document.getElementById(elementId);
        const initial   = initialEl ? JSON.parse(initialEl.textContent) : null;
        if (!initial || !initial.id) return;

        (async () => {
            const ok = await open(initial.type, initial.id);
            if (!ok) {
                if (welcomeEl) welcomeEl.style.display = '';
                const baseUrl = window.location.pathname.replace(/(device|component)\/\d+\/$/, '');
                history.replaceState(null, '', baseUrl);
            }
        })();
    }

    // -----------------------------------------------------------------------
    // 4. Обвязка дерева.
    // -----------------------------------------------------------------------

    // Подсветить узел дерева, переключив вкладку «Приборы»/«Компоненты».
    // Если вкладки на странице нет (configuration_manager) — просто подсветка.
    function highlightTreeNode(type, id, opts) {
        const targetTab = type === 'component' ? 'components' : 'devices';

        window.createTree.highlight(type, id, {
            tabSelector:   `.tree-tab[data-tab="${targetTab}"]`,
            panelSelector: '.sidebar-panel',
            scroll:        true,
            ...(opts || {}),
        });
    }

    // Стандартная обвязка клика по дереву:
    //   canLeave — при несохранённых правках предлагает сохранить
    //              (confirmUnsaved); можно подменить своей функцией;
    //   onSelect — ensureLoaded(type, id) → selectItem(type, id).
    function bindTreeSelection({ actionsCtrl, onSave, ensureLoaded, selectItem, panelSelector = '.sidebar-panel', canLeave }) {
        window.createTree.bindSelection({
            panelSelector,
            canLeave: canLeave || (async () => {
                if (!actionsCtrl.isEditMode) return true;
                return await window.createModal.confirmUnsaved(onSave);
            }),
            onSelect: async (type, rawId) => {
                const id = Number(rawId);
                const ok = await ensureLoaded(type, id);
                if (!ok) return false;
                selectItem(type, id);
                return true;
            },
        });
    }
    // -----------------------------------------------------------------------
    // 5. Базовые строки UI. Страницы расширяют: { ...BASE_UI_STRINGS, ...свои }.
    // -----------------------------------------------------------------------
    const BASE_UI_STRINGS = {
        initialTitle:           'Начало работы',
        alertErrorTitle:        'Ошибка',
        alertReadError:         'Ошибка чтения базы данных',
        warningTitle:           'Внимание',
        relationsTitleFallback: 'Связи',
        alertSaved:             'Сохранено успешно!',
        alertSavedTitle:        'Готово',
        deleteBtn:              'Удалить',
        cancelBtn:              'Отмена',
        fileNotFoundTitle:      'Файл не найден',
        createBtn:              'Создать',
    };

    // -----------------------------------------------------------------------
    // 6. Загрузка карточки: loadSeq + absorbMeta + запись в кеш.
    //    Различия страниц — url, имя GET-параметра и normalize(data) → values.
    // -----------------------------------------------------------------------
    function createLoader({ store, url, paramName, normalize }) {
        let seq = 0;
        return async function ensureLoaded(type, id) {
            if (store.getEntry(type, id) && store.pageData.relations_loaded[type]) return true;
            const mySeq = ++seq;
            const data = await window.apiHelper.get(`${url}?${paramName(type)}=${id}`);
            if (!data || mySeq !== seq) return false;
            store.absorbMeta(data);
            store.bucket(type)[id] = {
                panel_title: data.panel_title,
                values:      normalize ? normalize(data) : { ...(data.values || {}) },
                tables:      data.tables    || {},
                relations:   data.relations || [],
            };
            return true;
        };
    }

    // -----------------------------------------------------------------------
    // 7. Выбор карточки: payload, адресная строка, welcome/form, заголовок.
    //    formatTitle(entry, type) — единственное различие страниц.
    //    ВАЖНО: onSelected вызывается ДО setEditMode — тот синхронно зовёт
    //    onEdit → render*, а рендер читает payload из состояния страницы.
    // -----------------------------------------------------------------------
    function selectCard({ nodes, actionsCtrl, store, urls, type, id,
                          formatTitle, editMode, onSelected }) {
        const entry = store.getEntry(type, id);
        if (!entry) {
            window.createModal.alert(BASE_UI_STRINGS.alertReadError, BASE_UI_STRINGS.alertErrorTitle);
            return false;
        }
        const openUrlTpl = type === 'device' ? urls.open_device : urls.open_component;
        if (openUrlTpl) {
            history.replaceState({ type, id }, '', openUrlTpl.replace('/0/', `/${id}/`));
        }
        const pd = store.pageData;
        const payload = {
            table_schemas:        pd.table_schemas,
            sources:              pd.sources,
            fields:               pd.schemas[type],
            relations_schema_key: pd.relations_schema_key[type]
                || (type === 'device' ? 'device_relations' : 'component_relations'),
            available_relations:  pd.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values || {}) },
            tables:               store.cloneTables(entry.tables),
            relations:            (entry.relations || []).map(r => ({ ...r })),
        };
        const title = formatTitle(entry, type);
        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = title;
        actionsCtrl.setSelection(true);
        if (onSelected) onSelected({ type, id, entry, payload, title });
        actionsCtrl.setEditMode(!!editMode);
        return true;
    }

    // Сброс страницы к приветствию. resetUrl — только production ('/production/').
    function showWelcome({ nodes, actionsCtrl, title = BASE_UI_STRINGS.initialTitle, homeUrl  }) {
        nodes.title.firstChild.textContent = title;
        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));
        actionsCtrl.setSelection(false);
        if (homeUrl  && window.location.pathname !== homeUrl ) {
            history.replaceState(null, '', homeUrl );
        }
    }

    // -----------------------------------------------------------------------
    // 8. Секция связей: заголовок, фильтр/сортировка ТОЛЬКО в просмотре
    //    (в редактировании строки не прыгают под курсором), сворачивание.
    //    Возвращает подготовленный items — страница пишет его в payload.
    // -----------------------------------------------------------------------
    function renderRelations({ wrap, titleEl, schema, items, isEditMode,
                               availableOptions, defaultNewRow, onItemLinkClick }) {
        const ui = schema.ui || {};
        if (titleEl) titleEl.textContent = schema.title || BASE_UI_STRINGS.relationsTitleFallback;
        if (!isEditMode) {
            items = (items || []).filter(r => r && r.id);
            items.sort((a, b) =>
                String(a.category_display || '').localeCompare(String(b.category_display || ''), 'ru')
                || String(a.subcategory_display || '').localeCompare(String(b.subcategory_display || ''), 'ru')
                || String(a.label || '').localeCompare(String(b.label || ''), 'ru'));
        }
        const section  = wrap.closest('details');
        const hasItems = (items || []).length > 0;
        if (section) {
            section.style.display = (ui.readonly && !hasItems) ? 'none' : '';
            section.open = hasItems || isEditMode;
        }
        window.createRelationsTable.render({
            ...ui,
            container: wrap,
            columns:   schema.columns || [],
            items,
            isEditMode,
            defaultNewRow,
            availableOptions,
            onItemLinkClick,
        });
        return items;
    }

    // Переход по клику на связь. revealNode: revealInTree (production,
    // ленивое дерево) или highlightTreeNode (паспорта, статическое).
    function createLinkedItemOpener({ ensureLoaded, revealNode, selectItem, getFallbackType }) {
        return async function openLinkedItem(row) {
            const targetType = row.kind || (getFallbackType && getFallbackType());
            const targetId   = Number(row.id);
            if (!targetType || !targetId) return;
            if (!await ensureLoaded(targetType, targetId)) return;
            await revealNode(targetType, targetId);
            selectItem(targetType, targetId);
        };
    }

    // -----------------------------------------------------------------------
    // 9. Мелкие общие куски.
    // -----------------------------------------------------------------------

    // Сохранить позицию скролла window и панели вокруг перерисовки DOM.
    function keepScroll(panelBody, renderFn) {
        const winY = window.scrollY;
        const boxY = panelBody ? panelBody.scrollTop : 0;
        renderFn();
        requestAnimationFrame(() => {
            window.scrollTo(0, winY);
            if (panelBody) panelBody.scrollTop = boxY;
        });
    }

    // После save/delete: списки связей + кеш противоположного типа.
    function invalidateCaches(store, type) {
        store.resetRelationsCache();
        store.pageData[type === 'device' ? 'components' : 'devices'] = {};
    }

    // Начало openCreateModal: предложить сохранить несохранённые правки.
    async function guardUnsaved({ actionsCtrl, onSave, currentType, currentId, selectItem }) {
        if (!actionsCtrl.isEditMode) return true;
        if (!await window.createModal.confirmUnsaved(onSave)) return false;
        if (currentId) selectItem(currentType, currentId, { editMode: false });
        return true;
    }

    // Раскрыть корневые ветки дерева после первого render.
    function expandRootBranches(treePanel) {
        treePanel.querySelectorAll('details').forEach((d) => {
            if (!d.parentElement.closest('details')) d.open = true;
        });
    }
    const RELATION_SCHEMA_KEYS = new Set(['device_relations', 'component_relations']);

    // ... перед return:
    return {
        RELATION_SCHEMA_KEYS,
        BASE_UI_STRINGS,
        createEditorStore,
        createOpenAttachment,
        buildTableSources,
        renderDynamicTables,
        initDirectLink,
        highlightTreeNode,
        bindTreeSelection,
        createLoader,
        selectCard,
        showWelcome,
        renderRelations,
        createLinkedItemOpener,
        keepScroll,
        invalidateCaches,
        guardUnsaved,
        expandRootBranches,
    };
})();