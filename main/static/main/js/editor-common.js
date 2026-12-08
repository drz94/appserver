// =============================================================================
// editor-common.js — общий каркас страниц-редакторов
// (production, passport_manager, configuration_manager).
//
// Сюда вынесено то, что в приложениях было написано слово в слово одинаково:
//   1. Локальный кеш редактора          — createEditorStore()
//   2. Секции таблиц и открытие файлов  — resolveTableSection(), createOpenAttachment()
//   3. Навигация по прямой ссылке       — initDirectLink()
//   4. Обвязка дерева                   — highlightTreeNode(), bindTreeSelection()
//
// Специфика приложений (загрузка, рендер, сохранение) остаётся в их файлах.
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
    // 2. Секции таблиц и открытие вложений.
    // -----------------------------------------------------------------------

    // Находит секцию таблицы в DOM по [data-table-section="key"]
    // либо создаёт её внутри container. Возвращает обёртку таблицы.
    // span[data-table-note] есть всегда — его наполняют фичи вроде
    // счётчика выполнения («Исполнитель: x/y · БТК: x/y»).
    function resolveTableSection(form, container, key, title) {
        let section = form.querySelector(`[data-table-section="${key}"]`);

        if (!section && container) {
            section = document.createElement('details');
            section.open = true;
            section.className = 'form-section';
            section.dataset.tableSection = key;
            section.innerHTML = `
                <summary class="form-section-header">
                    <span data-table-title></span>
                    <span data-table-note class="table-progress"></span>
                </summary>
                <div class="form-section-body">
                    <div data-table-wrap></div>
                </div>
            `;
            container.appendChild(section);
        }
        if (!section) return null;

        const titleEl = section.querySelector('[data-table-title]');
        const wrapEl  = section.querySelector('[data-table-wrap]');
        if (titleEl) titleEl.textContent = title;
        return wrapEl;
    }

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
    function buildTableSources(rawSources) {
        const src = rawSources || {};
        const employeesByRole = {};
        for (const [k, v] of Object.entries(src)) {
            if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
        }
        return { ...src, employees_by_role: employeesByRole };
    }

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

            const wrap = resolveTableSection(form, tablesContainer, key, schema.title || key);
            if (!wrap) continue;

            if (!Array.isArray(payload.tables[key])) {
                payload.tables[key] = [];
            }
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
            window.createTable.render({
                ...ui,
                container:       wrap,
                columns:         schema.columns || [],
                items:           items,
                isEditMode:      isEditMode,
                sources:         tableSources,
                browseUrl:       ui.browseUrlKey ? urls[ui.browseUrlKey] : null,
                onFileLinkClick: ui.fileClickHandler && fileClickHandlers[ui.fileClickHandler]
                    ? (row) => fileClickHandlers[ui.fileClickHandler](row, ui)
                    : null,
                ...extra,
            });

            const sectionEl = wrap.closest('details');
            if (sectionEl) sectionEl.open = items.length > 0 || isEditMode;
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
    return {
        createEditorStore,
        resolveTableSection,
        createOpenAttachment,
        buildTableSources,
        renderDynamicTables,
        initDirectLink,
        highlightTreeNode,
        bindTreeSelection,
    };
})();
