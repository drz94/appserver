document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pr-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:           'Начало работы',
        editTitlePrefix:        'Редактирование: ',
        confirmUnsaved:         'Изменения не сохранены. Продолжить?',
        alertErrorTitle:        'Ошибка',
        alertReadError:         'Ошибка чтения базы данных',
        relationsTitleFallback: 'Связи',
        parentsTitleFallback:   'Входит в состав',
        statusRemoved:          'Снят',
        statusInstalled:        'Установлен',
        duplicateTitle:         'Проверьте таблицу связей',
        duplicateMessage: (label, statusLabel) =>
            `«${label}» добавлен в таблицу дважды ` +
            `со статусом «${statusLabel}». Измените статус одной из строк или удалите дубль.`,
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
        openAttachment: (row) => openAttachment(row),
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

    window.createTree.render({
        devices_tree:   devicesTree,
        component_tree: componentTree,
    });

    nodes.treePanel.querySelectorAll('details').forEach((d) => {
        d.open = true;
    });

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
    window.createTree.initAll();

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
            return await window.createModal.confirm(UI_STRINGS.confirmUnsaved);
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
        if (!actionsCtrl.isEditMode || !currentId) return;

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
                return;
            }
            seenPairs.add(key);
        }

        const result = await window.apiHelper.post(urls.save_instance, {
            object_type: currentType,
            object_id:   currentId,
            values:      payload.values,
            tables:      payload.tables,
            relations:   payload.relations,
        });
        if (!result) return;

        payload.relations = (payload.relations || []).filter(
            r => r && r.id && r.kind
        );

        baseTitle = result.panel_title || baseTitle;

        bucket(currentType)[currentId] = {
            panel_title: baseTitle,
            values:      { ...payload.values },
            tables:      cloneTables(payload.tables),
            relations:   (payload.relations || []).map(r => ({ ...r })),
        };

        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

        if (result.trees) {
            window.createTree.render(result.trees);
            nodes.treePanel.querySelectorAll('details').forEach((d) => { d.open = true; });
        }
        highlightTreeNode(currentType, currentId);

        actionsCtrl.setEditMode(false);
        await window.createModal.alert(UI_STRINGS.alertSaved, UI_STRINGS.alertSavedTitle);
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
            window.createTree.render(result.trees);
            nodes.treePanel.querySelectorAll('details').forEach((d) => { d.open = true; });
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
                onFileLinkClick: ui.fileClickHandler
                    ? fileClickHandlers[ui.fileClickHandler]
                    : null,
            });
        }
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

        window.createRelationsTable.render({
            ...ui,
            container:       nodes.parentsWrap,
            columns:         schema.columns || [],
            items:           payload.parent_relations || [],
            isEditMode:      false,
            onItemLinkClick: (row) => openLinkedItem(row, 'device'),
        });
    }

    async function openAttachment(row) {
        if (!row || !row.url) return;

        const result = await window.apiHelper.post(urls.check_attachment_url, { url: row.url });
        if (!result) return;

        if (!result.exists) {
            await window.createModal.alert(`${result.reason || ''}`, UI_STRINGS.fileNotFoundTitle);
            return;
        }

        const downloadUrl = urls.download_attachment.replace('/0/', `/${row.id}/`);
        window.open(downloadUrl, '_blank', 'noopener');
    }

    // =======================================================================
    // 7. Создание нового объекта
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));

    // Сегодняшняя дата в формате YYYY-MM-DD (локальная дата браузера).
    function todayISODate() {
        const d  = new Date();
        const mm = String(d.getMonth() + 1).padStart(2, '0');
        const dd = String(d.getDate()).padStart(2, '0');
        return `${d.getFullYear()}-${mm}-${dd}`;
    }

    async function openCreateModal(type) {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm(UI_STRINGS.confirmUnsaved);
            if (!ok) return;
            if (currentId) selectItem(currentType, currentId, { editMode: false });
        }

        const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
        if (!data) return;

        pageData.sources = data.sources || pageData.sources;

        const createFields = (data.fields || []).filter(
            (f) => !f.readonly && f.key !== 'status'
        );

        const values = await window.createModal.form({
            title:         type === 'device' ? UI_STRINGS.createTitleDevice : UI_STRINGS.createTitleComponent,
            fields:        createFields,
            sources:       pageData.sources,
            initialValues: { created_at: todayISODate() },
            submitText:    UI_STRINGS.createBtn,
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.create_instance, {
            object_type: type,
            values:      values,
        });
        if (!result) return;

        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (result.trees) {
            window.createTree.render(result.trees);
            nodes.treePanel.querySelectorAll('details').forEach((d) => { d.open = true; });
        }

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        highlightTreeNode(type, result.object_id);
        selectItem(type, result.object_id, { editMode: true });
    }
});