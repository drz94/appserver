document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pr-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:           'Начало работы',
        editTitlePrefix:        'Редактирование: ',
        alertErrorTitle:        'Ошибка',
        alertReadError:         'Ошибка чтения базы данных',
        relationsTitleFallback: 'Связи',
        parentsTitleFallback:   'Входит в состав',
        statusRemoved:          'Снят',
        statusInstalled:        'Установлен',
        duplicateTitle:         'Проверьте таблицу связей',
        duplicateMessage: (label, statusLabel) =>
            `Дублирование «${label}» со статусом «${statusLabel}»`,
        alertSaved:             'Сохранено успешно!',
        alertSavedTitle:        'Готово',
        deleteTitle:            'Удаление изделия',
        deleteBtn:              'Удалить',
        cancelBtn:              'Отмена',
        deleteMessage: (title) => `Удалить «${title}»? Это действие нельзя отменить.`,
        fileNotFoundTitle:      'Файл не найден',
        createTitleDevice:      'Новый прибор',
        createTitleComponent:   'Новый компонент',
        createBtn:              'Создать',
        completionTitle:        'Подтвердить выполнение',
        completionBtn:          'Подтвердить',
        rowHint:                'Нажмите, чтобы отметить выполнение',
        tickOneTitle:           'Выполнено: Исполнитель',
        tickDoubleTitle:        'Выполнено: Исполнитель и БТК',
        progressText: (execDone, btkDone, total) =>
            `Исполнитель: ${execDone}/${total} · БТК: ${btkDone}/${total}`,
    };

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:       document.querySelector('.sidebar-panel'),
        welcome:         document.getElementById('welcomeMessage'),
        form:            document.getElementById('deviceForm'),
        title:           document.getElementById('device-config-form-title'),
        metaFields:      document.getElementById('pr-meta-fields'),
        tablesContainer: document.getElementById('pr-tables-container'),
        relationsTitle:  document.getElementById('pr-relations-title'),
        relationsWrap:   document.getElementById('pr-relations-table-wrap'),
        parentsSection:  document.getElementById('pr-parents-section'),
        parentsTitle:    document.getElementById('pr-parents-title'),
        parentsWrap:     document.getElementById('pr-parents-table-wrap'),
        addDeviceBtn:    document.getElementById('addDeviceBtn'),
        addCompBtn:      document.getElementById('addCompBtn'),
    };

    const RELATION_SCHEMA_KEYS = new Set(['device_relations', 'component_relations', 'device_parent_relations']);

    const fileClickHandlers = {
        openAttachment: (row, ui) => openAttachment(row, ui),
    };

    // =======================================================================
    // 2. Состояние и локальный кеш
    // =======================================================================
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

    const devicesTree   = JSON.parse(document.getElementById('devices-tree').textContent);
    const componentTree = JSON.parse(document.getElementById('component-tree').textContent);

    // Настройки дерева: ленивая подгрузка листьев + прогресс года.
    // doneStatuses — какие статусы считаем «выполненными» в счётчике «2026 (0/1)»:
    // completed = «Изготовлен», stored = «Сдан» (см. production/constants.py)
    const treeOpts = {
        leavesUrl:    urls.tree_leaves,
        doneStatuses: ['stored'],
    };

    window.createTree.render(
        {
            devices_tree:   devicesTree,
            component_tree: componentTree,
        },
        ['devices', 'components'],
        treeOpts
    );

    nodes.treePanel.querySelectorAll('details').forEach((d) => {
        if (!d.parentElement.closest('details')) {
            d.open = true;
        }
    });

    // Прямая ссылка на прибор/компонент (/production/device/123/):
    // initial отдаёт view через json_script; async-обёртка, т.к. сам
    // обработчик DOMContentLoaded у нас не async
    const initialEl = document.getElementById('pr-initial');
    const initial   = initialEl ? JSON.parse(initialEl.textContent) : null;
    if (initial && initial.id) {
        (async () => {
            if (await ensureLoaded(initial.type, initial.id)) {
                selectItem(initial.type, initial.id);
            }
        })();
    }

    let currentType = null;
    let currentId   = null;
    let payload     = null;
    let baseTitle   = UI_STRINGS.initialTitle;
    let loadSeq     = 0;

    // -----------------------------------------------------------------------
    // 2a. Доступ к локальному кешу
    // -----------------------------------------------------------------------
    function bucket(type) {
        return type === 'device' ? pageData.devices : pageData.components;
    }

    function getEntry(type, id) {
        return bucket(type)?.[id] || null;
    }

    function cloneTables(tablesObj) {
        const copy = {};
        for (const [key, rows] of Object.entries(tablesObj || {})) {
            copy[key] = Array.isArray(rows) ? rows.map(r => ({ ...r })) : [];
        }
        return copy;
    }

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

    // =======================================================================
    // 3. Общие контролы UI (вкладки, поиск, кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll({
        search: {
            searchUrl: urls.tree_search,
            leavesUrl: urls.tree_leaves,
        }
    });

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            nodes.form.classList.toggle('edit-mode', editMode);

            if (currentId) {
                nodes.title.firstChild.textContent = editMode
                    ? `${UI_STRINGS.editTitlePrefix}${baseTitle}`
                    : baseTitle;
            }

            if (payload) {
                renderMetaFields();
                renderDynamicTables();
                renderRelationsTable();
                renderParentRelationsTable();
            }
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    window.createTree.bindSelection({
        panelSelector: '.sidebar-panel',
        canLeave: async () => {
            if (!actionsCtrl.isEditMode) return true;
            return await window.createModal.confirmUnsaved(handleSave);
        },
        onSelect: async (type, rawId) => {
            const id = Number(rawId);
            const ok = await ensureLoaded(type, id);
            if (!ok) return false;
            selectItem(type, id);
            return true;
        },
    });

    function resetInterface() {
        currentType = null;
        currentId   = null;
        payload     = null;
        baseTitle   = UI_STRINGS.initialTitle;

        nodes.title.firstChild.textContent = baseTitle;
        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        actionsCtrl.setSelection(false);
    }

    function highlightTreeNode(type, id) {
        const targetTab = type === 'component' ? 'components' : 'devices';

        window.createTree.highlight(type, id, {
            tabSelector:   `.tree-tab[data-tab="${targetTab}"]`,
            panelSelector: '.sidebar-panel',
            scroll:        true,
        });
    }

    // =======================================================================
    // 4. Загрузка и выбор элемента
    // =======================================================================
    async function ensureLoaded(type, id) {
        if (getEntry(type, id) && pageData.relations_loaded[type]) return true;

        const seq   = ++loadSeq;
        const param = type === 'device' ? `device_id=${id}` : `component_id=${id}`;

        const data = await window.apiHelper.get(`${urls.get_instance}?${param}`);
        if (!data || seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title:      data.panel_title,
            values:           data.values    || {},
            tables:           data.tables    || {},
            relations:        data.relations || [],
            parent_relations: data.parent_relations || [],
            available_parent_relations: data.available_parent_relations || [],
        };

        return true;
    }

    function selectItem(type, id, options = {}) {
        const entry = getEntry(type, id);
        if (!entry) {
            window.createModal.alert(UI_STRINGS.alertReadError, UI_STRINGS.alertErrorTitle);
            return;
        }

        currentType = type;
        currentId   = id;

        // Адресная строка отражает выбранное изделие: /production/device/123/
        // (перезагрузка или отправка ссылки коллеге откроет ту же карточку)
        const openUrlTpl = type === 'device' ? urls.open_device : urls.open_component;
        if (openUrlTpl) {
            history.replaceState(null, '', openUrlTpl.replace('/0/', `/${id}/`));
        }

        const relKey    = pageData.relations_schema_key[type]
            || (type === 'device' ? 'device_relations' : 'component_relations');
        const relSchema = pageData.table_schemas[relKey] || {};

        const parentSchema = pageData.table_schemas.device_parent_relations || {};

        payload = {
            table_schemas:        pageData.table_schemas,
            sources:              pageData.sources,
            fields:               pageData.schemas[type],
            relations_schema_key: relKey,
            available_relations:  pageData.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values || {}) },
            tables:               cloneTables(entry.tables),
            relations:            (entry.relations || []).map(r => ({ ...r })),
            parent_relations:     (entry.parent_relations || []).map(r => ({ ...r })),
            available_parent_relations: (entry.available_parent_relations || []).map(r => ({ ...r })),
        };

        baseTitle = entry.panel_title;

        if (nodes.relationsTitle) {
            nodes.relationsTitle.textContent = relSchema.title || UI_STRINGS.relationsTitleFallback;
        }

        // Секция «Входит в состав» — только у приборов
        if (nodes.parentsSection) {
            nodes.parentsSection.style.display = type === 'device' ? '' : 'none';
        }
        if (nodes.parentsTitle) {
            nodes.parentsTitle.textContent = parentSchema.title || UI_STRINGS.parentsTitleFallback;
        }

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = baseTitle;

        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(!!options.editMode);
    }

    // =======================================================================
    // 5. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentId) return false;

        // Предварительная проверка таблицы связей:
        // одно и то же изделие (компонент или прибор) не может встречаться
        // дважды с одинаковым статусом.
        // Дублирует серверную проверку в production_service.save_instance.
        const seenPairs = new Set();
        for (const r of (payload.relations || [])) {
            if (!r.id || !r.kind) continue;
            const status = r.status || 'installed';
            const key = `${r.kind}|${r.id}|${status}`;
            if (seenPairs.has(key)) {
                const statusLabel = status === 'removed' ? UI_STRINGS.statusRemoved : UI_STRINGS.statusInstalled;
                await window.createModal.alert(
                    UI_STRINGS.duplicateMessage(r.label || r.id, statusLabel),
                    UI_STRINGS.duplicateTitle
                );
                return false;
            }
            seenPairs.add(key);
        }

        // readonly-таблицы (рабочий паспорт) не отправляем: сервер не
        // пересоздаёт их строки, отметки о выполнении остаются на месте
        const schemas        = payload.table_schemas || {};
        const writableTables = {};
        for (const [key, rows] of Object.entries(payload.tables || {})) {
            if ((schemas[key]?.ui || {}).readonly) continue;
            writableTables[key] = rows;
        }

        const result = await window.apiHelper.post(urls.save_instance, {
            object_type: currentType,
            object_id:   currentId,
            values:      payload.values,
            tables:      writableTables,
            relations:   payload.relations,
            parent_relations: payload.parent_relations,
        });
        if (!result) return false;

        payload.relations = (payload.relations || []).filter(
            r => r && r.id && r.kind
        );
        payload.parent_relations = (payload.parent_relations || []).filter(
            r => r && r.id
        );

        if (result.tables) payload.tables = result.tables;

        baseTitle = result.panel_title || baseTitle;

        bucket(currentType)[currentId] = {
            panel_title: baseTitle,
            values:      { ...payload.values },
            tables:      cloneTables(payload.tables),
            relations:   (payload.relations || []).map(r => ({ ...r })),
            parent_relations: (payload.parent_relations || []).map(r => ({ ...r })),
        };

        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
            nodes.treePanel.querySelectorAll('details').forEach((d) => {
                if (!d.parentElement.closest('details')) {
                    d.open = true;
                }
            });
        }
        highlightTreeNode(currentType, currentId);

        actionsCtrl.setEditMode(false);
        await window.createModal.alert(UI_STRINGS.alertSaved, UI_STRINGS.alertSavedTitle);
        return true;
    }

    async function handleDelete() {
        if (!currentId) return;

        const confirmed = await window.createModal.confirm(
            UI_STRINGS.deleteMessage(baseTitle),
            UI_STRINGS.deleteTitle,
            UI_STRINGS.deleteBtn,
            UI_STRINGS.cancelBtn
        );
        if (!confirmed) return;

        const result = await window.apiHelper.post(urls.delete_instance, {
            object_type: currentType,
            object_id:   currentId,
        });
        if (!result) return;

        delete bucket(currentType)[currentId];
        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
            nodes.treePanel.querySelectorAll('details').forEach((d) => {
                if (!d.parentElement.closest('details')) {
                    d.open = true;
                }
            });
        }
        resetInterface();
    }

    // =======================================================================
    // 6. Рендер полей и таблиц
    // =======================================================================
    function renderMetaFields() {
        window.createForm.render({
            container:    nodes.metaFields,
            fields:       payload.fields || [],
            values:       payload.values,
            sources:      payload.sources,
            isEditMode:   actionsCtrl.isEditMode,
            pairedFields: { created_at: 'updated_at' },
        });
    }

    function resolveTableSection(key, title) {
        let section = nodes.form.querySelector(`[data-table-section="${key}"]`);

        if (!section && nodes.tablesContainer) {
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
            nodes.tablesContainer.appendChild(section);
        }
        if (!section) return null;

        const titleEl = section.querySelector('[data-table-title]');
        const wrapEl  = section.querySelector('[data-table-wrap]');
        if (titleEl) titleEl.textContent = title;
        return wrapEl;
    }

    function renderDynamicTables() {
        const schemas = payload.table_schemas || {};

        for (const [key, schema] of Object.entries(schemas)) {
            if (RELATION_SCHEMA_KEYS.has(key)) continue;

            const wrap = resolveTableSection(key, schema.title || key);
            if (!wrap) continue;

            if (!Array.isArray(payload.tables[key])) {
                payload.tables[key] = [];
            }

            const items = payload.tables[key];
            const ui    = schema.ui || {};

            // Справочники для каскадов в ячейках (requireParentKeys/source_map):
            // employees_by_role — ФИО по коду должности из role_<код> списков
            const src = payload.sources || {};
            const employeesByRole = {};
            for (const [k, v] of Object.entries(src)) {
                if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
            }
            const tableSources = { ...src, employees_by_role: employeesByRole };

            if (!actionsCtrl.isEditMode && ui.sortBy) {
                items.sort((a, b) =>
                    String(a[ui.sortBy] || '').localeCompare(String(b[ui.sortBy] || ''))
                );
            }

            window.createTable.render({
                ...ui,
                container:       wrap,
                columns:         schema.columns || [],
                items:           items,
                isEditMode:      actionsCtrl.isEditMode,
                sources:         tableSources,
                onSelectChange:  (row, idx, tr, changedColKey) => {
                    // Каскад «Должность → ФИО»: смена родителя сбрасывает
                    // потомка и пересобирает таблицы (список ФИО перефильтруется)
                    if (changedColKey === 'responsible_role') {
                        row.executor_id = null;
                        renderDynamicTables();
                    }
                },
                onFileLinkClick: ui.fileClickHandler
                    ? (row) => fileClickHandlers[ui.fileClickHandler](row, ui)
                    : null,
                browseUrl:       ui.browseUrlKey ? urls[ui.browseUrlKey] : null,
                completion:      ui.completion ? handleCompleteRow : null,
                completionTitle: UI_STRINGS.rowHint,
                completionMarks: {
                    singleIcon:   '/static/main/img/tick-one.svg',
                    doubleIcon:   '/static/main/img/tick-double.svg',
                    singleTitle:  UI_STRINGS.tickOneTitle,
                    doubleTitle:  UI_STRINGS.tickDoubleTitle,
                },
            });

            // Пустую секцию сворачиваем при открытии; в режиме правки
            // держим открытой — там кнопка добавления строки.
            const sectionEl = wrap.closest('details');
            if (sectionEl) sectionEl.open = items.length > 0 || actionsCtrl.isEditMode;
            if (ui.completion && sectionEl) updateCompletionCounter(key, sectionEl);
        }
    }

    // Счётчик «Исполнитель: x/y · БТК: x/y» на сворачиваемом заголовке секции
    function updateCompletionCounter(key, sectionEl) {
        const items    = payload.tables[key] || [];
        const total    = items.length;
        const execDone = items.filter(r => r.completion && r.completion.is_ok).length;
        const btkDone  = items.filter(r => r.completion && r.completion.btk_is_ok).length;

        // Единый title_note: span есть всегда, наполняет его любая фича
        const noteEl = sectionEl.querySelector('[data-table-note]');
        if (noteEl) noteEl.textContent = UI_STRINGS.progressText(execDone, btkDone, total);
    }

    // Плавающая галочка в паспорте → модалка отметки → POST complete-operation
    async function handleCompleteRow(row) {
        if (!row || !row.id) return;

        const src = payload.sources || {};
        // Списки ФИО по ролям: sources уже содержит role_<код> на каждую роль
        const employeesByRole = {};
        for (const [k, v] of Object.entries(src)) {
            if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
        }
        const values = await window.createModal.completion({
            title:              UI_STRINGS.completionTitle,
            operationLabel:     `${row.order || ''} — ${row.operation || ''}`,
            norm:               row.norm || '',
            values:             { ...(row.completion || {}) },
            roleOptions:        src.RESPONSIBLE_ROLE_CHOICES || [],
            employeeOptions:    src.employees_all || [],
            btkEmployeeOptions: src.btk_employees || [],
            employeesByRole:    employeesByRole,
            submitText:         UI_STRINGS.completionBtn,
            cancelText:         UI_STRINGS.cancelBtn,
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.complete_operation, {
            row_id:     row.id,
            completion: values,
        });
        if (!result) return;

        row.completion = result.completion;

        // Локальный кеш тоже обновляем — при возврате к изделию отметки на месте
        const cached = bucket(currentType)[currentId];
        if (cached) cached.tables = cloneTables(payload.tables);

        // Перерисовываем таблицы: обновятся и угловые отметки, и счётчик
        renderDynamicTables();
    }

    async function openLinkedItem(row, fallbackType) {
        // kind приходит с бэка: 'component' | 'device'
        const targetType = row.kind || fallbackType;
        const targetId   = Number(row.id);
        if (!targetType || !targetId) return;

        const ok = await ensureLoaded(targetType, targetId);
        if (!ok) return;

        highlightTreeNode(targetType, targetId);
        selectItem(targetType, targetId);
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        const schema    = payload.table_schemas[schemaKey] || {};
        const ui        = schema.ui || {};

        if (!actionsCtrl.isEditMode) {
            payload.relations = (payload.relations || []).filter(r => r && r.id);
            // По алфавиту: категория → подкатегория → наименование.
            // Дублирует сортировку на бэке — нужна, чтобы порядок
            // не «прыгал» после сохранения без перезагрузки страницы.
            payload.relations.sort((a, b) =>
                String(a.category_display || '').localeCompare(String(b.category_display || ''), 'ru')
                || String(a.subcategory_display || '').localeCompare(String(b.subcategory_display || ''), 'ru')
                || String(a.label || '').localeCompare(String(b.label || ''), 'ru')
            );
        }

        // Пустая таблица связей: «входимость» (readonly) не показываем вовсе,
        // редактируемый состав сворачиваем при открытии.
        const section  = nodes.relationsWrap.closest('details');
        const hasItems = (payload.relations || []).length > 0;
        if (section) {
            if (ui.readonly && !hasItems) {
                section.style.display = 'none';
            } else {
                section.style.display = '';
                section.open = hasItems || actionsCtrl.isEditMode;
            }
        }

        window.createRelationsTable.render({
            ...ui,
            container:        nodes.relationsWrap,
            columns:          schema.columns || [],
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            defaultNewRow:    { kind: '', id: '', category: '', subcategory: '', status: 'installed' },
            availableOptions: payload.available_relations || [],
            onItemLinkClick:  (row) => openLinkedItem(
                row, currentType === 'device' ? 'component' : 'device'
            ),
        });
    }

    function renderParentRelationsTable() {
        if (!nodes.parentsWrap || currentType !== 'device') return;

        const schema = payload.table_schemas.device_parent_relations || {};
        const ui     = schema.ui || {};
        const items  = payload.parent_relations || [];

        if (!actionsCtrl.isEditMode) {
            // По алфавиту: категория → подкатегория → наименование.
            // Объединение категорий (merge) работает по соседним строкам.
            items.sort((a, b) =>
                String(a.category_display || '').localeCompare(String(b.category_display || ''), 'ru')
                || String(a.subcategory_display || '').localeCompare(String(b.subcategory_display || ''), 'ru')
                || String(a.label || '').localeCompare(String(b.label || ''), 'ru')
            );
        }

        // Таблица редактируемая: пустую в просмотре не показываем,
        // в правке держим открытой — там кнопка добавления строки.
        if (nodes.parentsSection) {
            nodes.parentsSection.style.display = (items.length || actionsCtrl.isEditMode) ? '' : 'none';
            nodes.parentsSection.open = items.length > 0 || actionsCtrl.isEditMode;
        }

        window.createRelationsTable.render({
            ...ui,
            container:        nodes.parentsWrap,
            columns:          schema.columns || [],
            items:            items,
            isEditMode:       actionsCtrl.isEditMode,
            defaultNewRow:    { kind: 'device', id: '', category: '', subcategory: '', status: 'installed' },
            availableOptions: payload.available_parent_relations || [],
            onItemLinkClick:  (row) => openLinkedItem(row, 'device'),
        });
    }

    async function openAttachment(row, ui) {
        if (!row || !row.url) return;

        const result = await window.apiHelper.post(urls.check_attachment_url, { url: row.url });
        if (!result) return;

        if (!result.exists) {
            await window.createModal.alert(`${result.reason || ''}`, UI_STRINGS.fileNotFoundTitle);
            return;
        }

        // КД шаблона скачивается через passport_manager, доп. документы
        // прибора — через собственный endpoint production (ui.downloadUrlKey)
        const urlKey = (ui && ui.downloadUrlKey) || 'download_attachment';
        const downloadUrl = urls[urlKey].replace('/0/', `/${row.id}/`);
        // Непросматриваемые форматы — с предупреждением о скачивании
        await window.openFileGuard.open(downloadUrl, row.url);
    }

    // =======================================================================
    // 7. Создание нового объекта
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));

    // «100-102, 253» → ['100', '101', '102', '253']; null — если строка
    // некорректна. Допустимы только цифры, запятые, дефисы и пробелы.
    // Зеркало production_service.expand_serial_numbers (сервер перепроверяет).
    function expandSerialNumbers(value) {
        const raw = String(value ?? '').trim();
        if (!raw || !/^[\d\s,-]+$/.test(raw)) return null;

        const result = [];
        for (const part of raw.split(',')) {
            const p = part.trim();
            if (!p) continue;
            if (p.includes('-')) {
                const bounds = p.split('-').map((b) => b.trim());
                if (bounds.length !== 2 || !bounds.every((b) => /^\d+$/.test(b))) return null;
                const start = parseInt(bounds[0], 10);
                const end   = parseInt(bounds[1], 10);
                if (end < start || end - start + 1 > 500) return null;
                for (let n = start; n <= end; n++) result.push(String(n));
            } else if (/^\d+$/.test(p)) {
                result.push(p);
            } else {
                return null;
            }
        }
        if (!result.length || result.length > 500) return null;
        return [...new Set(result)];   // повторы в строке — одно изделие
    }

    // Сегодняшняя дата в формате YYYY-MM-DD (локальная дата браузера).
    function todayISODate() {
        const d  = new Date();
        const mm = String(d.getMonth() + 1).padStart(2, '0');
        const dd = String(d.getDate()).padStart(2, '0');
        return `${d.getFullYear()}-${mm}-${dd}`;
    }

    async function openCreateModal(type) {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirmUnsaved(handleSave);
            if (!ok) return;
            if (currentId) selectItem(currentType, currentId, { editMode: false });
        }

        const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
        if (!data) return;

        pageData.sources = data.sources || pageData.sources;

        const createFields = (data.fields || []).filter(
            (f) => !f.readonly && f.key !== 'status'
        );
        const tplField = createFields.find((f) => f.key === 'template_id');
        const noun = type === 'device' ? 'приборы' : 'компоненты';

        // POST создания с доступом к телу ошибки (список занятых зав. №).
        // Общий alert apiHelper'а здесь отключён (throwOnError) — разбор наш.
        async function createRequest(values) {
            try {
                const result = await window.apiHelper.request(urls.create_instance, {
                    method: 'POST',
                    body:   JSON.stringify({ object_type: type, values }),
                    throwOnError: true,
                });
                return { result };
            } catch (err) {
                const existing = err.data?.existing_serials;
                if (Array.isArray(existing) && existing.length) return { conflict: existing };
                return { error: err.message };
            }
        }

        // Цикл: при любой ошибке ввода модалка возвращается с введёнными
        // значениями (initialValues), а не сбрасывается на страницу
        let initialValues = { created_at: todayISODate() };
        let result = null;

        while (!result) {
            const values = await window.createModal.form({
                title:         type === 'device' ? UI_STRINGS.createTitleDevice : UI_STRINGS.createTitleComponent,
                fields:        createFields,
                sources:       pageData.sources,
                initialValues: initialValues,
                submitText:    UI_STRINGS.createBtn,
            });
            if (!values) return;   // «Отмена» — единственный выход на страницу

            // Групповое создание: «100-200, 253» в поле Зав. №
            const serials = expandSerialNumbers(values.serial_number);
            if (!serials) {
                await window.createModal.alert('Проверьте заводские номера', 'Внимание');
                initialValues = values;
                continue;
            }

            const tplOpt = (tplField?.options || []).find(
                (o) => String(o.value) === String(values.template_id)
            );
            const shortName = tplOpt?.label || 'выбранного шаблона';

            if (serials.length > 1) {
                const ok = await window.createModal.confirm(
                    `Будут созданы ${noun} ${shortName}:\n${serials.join(', ')}`,
                    'Создание изделий', 'Создать', 'Отмена'
                );
                if (!ok) {
                    initialValues = values;
                    continue;
                }
            }

            let attempt = await createRequest(values);

            // Часть номеров уже занята — предлагаем создать остальные
            if (attempt.conflict) {
                const existing = attempt.conflict;
                const rest = serials.filter((s) => !existing.includes(s));
                if (!rest.length) {
                    await window.createModal.alert(
                        `Заводские номера уже существуют: ${existing.join(', ')}`,
                        'Внимание'
                    );
                    initialValues = values;
                    continue;
                }
                const ok = await window.createModal.confirm(
                    `Заводские номера ${existing.join(', ')} уже существуют — `
                    + `будут созданы остальные:\n${rest.join(', ')}`,
                    'Создание изделий', 'Создать', 'Отмена'
                );
                if (!ok) {
                    initialValues = values;
                    continue;
                }
                values.serial_number = rest.join(', ');
                attempt = await createRequest(values);
            }

            if (attempt.error) {
                await window.createModal.alert(attempt.error, 'Ошибка');
                initialValues = values;
                continue;
            }
            if (!attempt.result) {
                initialValues = values;
                continue;
            }
            result = attempt.result;
        }

        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (result.trees) {
            window.createTree.render(result.trees, ['devices', 'components'], treeOpts);
            nodes.treePanel.querySelectorAll('details').forEach((d) => {
                if (!d.parentElement.closest('details')) {
                    d.open = true;
                }
            });
        }

        const createdCount = Array.isArray(result.object_ids) ? result.object_ids.length : 1;
        if (createdCount > 1) {
            await window.createModal.alert(`Создано изделий: ${createdCount}`, 'Готово');
        }

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        highlightTreeNode(type, result.object_id);
        // Прибор уже сохранён в базе — открываем первый в режиме просмотра
        selectItem(type, result.object_id);
    }
});