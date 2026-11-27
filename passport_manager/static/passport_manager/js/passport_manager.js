document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pm-urls').textContent);

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:       document.querySelector('.sidebar-panel'),
        welcome:         document.getElementById('welcomeMessage'),
        form:            document.getElementById('deviceForm'),
        title:           document.getElementById('device-config-form-title'),
        metaFields:      document.getElementById('pm-meta-fields'),
        tablesContainer: document.getElementById('pm-tables-container'),
        relationsTitle:  document.getElementById('pm-relations-title'),
        relationsWrap:   document.getElementById('pm-relations-table-wrap'),
        addDeviceBtn:    document.getElementById('addDevicePassportBtn'),
        addCompBtn:      document.getElementById('addCompPassportBtn'),
    };

    const RELATION_SCHEMA_KEYS = new Set(['device_relations', 'component_relations']);

    // Обработчики кликов по ссылкам файлов (ссылаются по имени из schema.ui.fileClickHandler)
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
        if (!d.parentElement.closest('details')) {
            d.open = true;
        }
    });
    let currentType    = null;
    let currentId      = null;
    let payload        = null;
    let baseTitle      = 'Начало работы';
    let baseEntityName = '';
    let loadSeq        = 0;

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

    function formatEntityTitle(values, fallbackTitle = 'Без названия') {
        const shortName   = (values?.short_name  || '').trim();
        const designation = (values?.designation || '').trim();

        if (shortName && designation) return `${shortName} [${designation}]`;
        return shortName || designation || fallbackTitle;
    }

    // =======================================================================
    // 3. Общие контролы UI (вкладки, поиск, кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll();

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            nodes.form.classList.toggle('edit-mode', editMode);

            if (currentId && baseEntityName) {
                nodes.title.firstChild.textContent = editMode
                    ? 'Редактирование паспорта: ' + baseEntityName
                    : baseTitle;
            }

            if (payload) {
                renderMetaFields();
                renderDynamicTables();
                renderRelationsTable();
            }
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    window.createTree.bindSelection({
        panelSelector: '.sidebar-panel',
        canLeave: async () => {
            if (!actionsCtrl.isEditMode) return true;
            return await window.createModal.confirm('Изменения не сохранены. Продолжить?');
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
        currentType    = null;
        currentId      = null;
        payload        = null;
        baseEntityName = '';
        baseTitle      = 'Начало работы';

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
        const param = type === 'device'
            ? `device_template_id=${id}`
            : `component_template_id=${id}`;

        const data = await window.apiHelper.get(`${urls.get_template}?${param}`);
        if (!data || seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title: data.panel_title,
            values:      data.values    || {},
            tables:      data.tables    || {},
            relations:   data.relations || [],
        };

        return true;
    }

    function selectItem(type, id, options = {}) {
        const entry = getEntry(type, id);
        if (!entry) {
            window.createModal.alert('Ошибка чтения базы данных', 'Ошибка');
            return;
        }

        currentType = type;
        currentId   = id;

        const relKey    = pageData.relations_schema_key[type]
            || (type === 'device' ? 'device_relations' : 'component_relations');
        const relSchema = pageData.table_schemas[relKey] || {};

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
        };

        baseEntityName = formatEntityTitle(entry.values, entry.panel_title);
        const typeStr  = type === 'device' ? 'прибора' : 'компонента';
        baseTitle      = `Паспорт ${typeStr}: ${baseEntityName}`;

        if (nodes.relationsTitle) {
            nodes.relationsTitle.textContent = relSchema.title || 'Связи';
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

        const relationIds = (payload.relations || [])
            .map(r => Number(r.id))
            .filter(id => Number.isInteger(id) && id > 0);

        const result = await window.apiHelper.post(urls.save_template, {
            object_type:  currentType,
            object_id:    currentId,
            values:       payload.values,
            tables:       payload.tables,
            relation_ids: relationIds,
        });
        if (!result) return;

        payload.relations = (payload.relations || []).filter(r => r && r.id);
        if (result.tables) {
            payload.tables = cloneTables(result.tables);
        }

        const newTitle = formatEntityTitle(
            payload.values,
            result.panel_title || baseEntityName
        );

        bucket(currentType)[currentId] = {
            panel_title: newTitle,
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

        if (result.trees) window.createTree.render(result.trees);
        highlightTreeNode(currentType, currentId);

        baseEntityName = newTitle;
        const typeStr  = currentType === 'device' ? 'прибора' : 'компонента';
        baseTitle      = `Паспорт ${typeStr}: ${baseEntityName}`;

        actionsCtrl.setEditMode(false);
        await window.createModal.alert('Сохранено успешно!', 'Готово');
    }

    async function handleDelete() {
        if (!currentId) return;

        const titleText = nodes.title.firstChild.textContent.trim();
        const confirmed = await window.createModal.confirm(
            `Удалить «${titleText}»? Это действие нельзя отменить.`,
            'Удаление паспорта',
            'Удалить',
            'Отмена'
        );
        if (!confirmed) return;

        const result = await window.apiHelper.post(urls.delete_template, {
            object_type: currentType,
            object_id:   currentId,
        });
        if (!result) return;

        delete bucket(currentType)[currentId];
        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

        if (result.trees) window.createTree.render(result.trees);
        resetInterface();
    }

    // =======================================================================
    // 6. Рендер полей и таблиц
    // =======================================================================
    function renderMetaFields() {
        window.createForm.render({
            container:         nodes.metaFields,
            fields:            payload.fields || [],
            values:            payload.values,
            sources:           payload.sources,
            isEditMode:        actionsCtrl.isEditMode,
            pairedFields:      { created_by_id: 'created_at', updated_by_id: 'updated_at' },
            dividerBeforeKeys: ['created_by_id', 'updated_by_id'],
        });
    }

    /**
     * Находит секцию таблицы в DOM по [data-table-section="key"]
     * либо автоматически создаёт её внутри #pm-tables-container.
     */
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
                browseUrl:       ui.browseUrlKey ? urls[ui.browseUrlKey] : null,
                onFileLinkClick: ui.fileClickHandler
                    ? fileClickHandlers[ui.fileClickHandler]
                    : null,
            });
        }
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        const schema    = payload.table_schemas[schemaKey] || {};
        const cols      = schema.columns || [];
        const ui        = schema.ui || {};

        if (!actionsCtrl.isEditMode) {
            payload.relations = (payload.relations || []).filter(r => r && r.id);
        }

        window.createTable.render({
            ...ui,
            container:        nodes.relationsWrap,
            columns:          cols,
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            defaultNewRow:    { id: '' },
            availableOptions: payload.available_relations || [],
            onSelectChange:   (chosen, idx, tr) => {
                const catColIdx = cols.findIndex(c => c.key === 'category_display');
                if (tr && catColIdx !== -1) {
                    tr.children[catColIdx].textContent = chosen?.category_display || '—';
                }
            },
            onItemLinkClick:  async (row) => {
                const targetType = currentType === 'device' ? 'component' : 'device';
                const targetId   = Number(row.id);
                if (!targetId) return;

                const ok = await ensureLoaded(targetType, targetId);
                if (!ok) return;

                highlightTreeNode(targetType, targetId);
                selectItem(targetType, targetId);
            },
        });
    }

    async function openAttachment(row) {
        if (!row || !row.url) return;

        if (!row.id) {
            await window.createModal.alert(
                'Сначала сохраните паспорт, чтобы открыть новое вложение.',
                'Внимание'
            );
            return;
        }

        const result = await window.apiHelper.post(urls.check_attachment_url, { url: row.url });
        if (!result) return;

        if (!result.exists) {
            await window.createModal.alert(`${result.reason || ''}`, 'Файл не найден');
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

    async function openCreateModal(type) {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm('Текущие изменения не сохранены. Продолжить?');
            if (!ok) return;
            if (currentId) selectItem(currentType, currentId, { editMode: false });
        }
        const sourceKey = type === 'device' ? 'existing_devices' : 'existing_components';

        if (!pageData.schemas[type]?.length || !pageData.sources?.[sourceKey]) {
            const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
            if (!data) return;

            pageData.schemas[type] = data.fields  || [];
            pageData.sources       = data.sources || pageData.sources;
        }

        const baseFields = (pageData.schemas[type] || []).filter(
            (f) => f.target !== 'PassportTemplate'
        );

        const createFields = [
            {
                key:     'copy_from_id',
                title:   'Скопировать из',
                type:    'fk',
                source:  sourceKey,
                options: pageData.sources[sourceKey] || [],
            },
            ...baseFields,
        ];

        const values = await window.createModal.form({
            title:      type === 'device' ? 'Создание прибора' : 'Создание компонента',
            fields:     createFields,
            sources:    pageData.sources,
            submitText: 'Создать',
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.create_object, {
            object_type: type,
            values:      values,
        });
        if (!result) return;

        pageData.available_relations = { device: [], component: [] };
        pageData.relations_loaded    = { device: false, component: false };

        if (result.trees) window.createTree.render(result.trees);

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        highlightTreeNode(type, result.object_id);
        selectItem(type, result.object_id, { editMode: true });
    }
});