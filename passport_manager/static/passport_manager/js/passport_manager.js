document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pm-urls').textContent);

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:      document.querySelector('.sidebar-panel'),
        welcome:        document.getElementById('welcomeMessage'),
        form:           document.getElementById('deviceForm'),
        title:          document.getElementById('device-config-form-title'),
        passportTitle:  document.getElementById('pm-passport-title'),
        relationsTitle: document.getElementById('pm-relations-title'),
        metaFields:     document.getElementById('pm-meta-fields'),
        passportWrap:   document.getElementById('pm-passport-table-wrap'),
        relationsWrap:  document.getElementById('pm-relations-table-wrap'),
        addDeviceBtn:   document.getElementById('addDevicePassportBtn'),
        addCompBtn:     document.getElementById('addCompPassportBtn'),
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
        devices:              {},
        components:           {},
    };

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

    function absorbMeta(data) {
        if (data.table_schemas) pageData.table_schemas = data.table_schemas;
        if (data.sources)       pageData.sources       = data.sources;

        if (data.available_relations && data.object_type) {
            pageData.available_relations[data.object_type] = data.available_relations;
        }
        if (data.relations_schema_key && data.object_type) {
            pageData.relations_schema_key[data.object_type] = data.relations_schema_key;
        }
        if (data.fields && (data.object_type === 'device' || data.object_type === 'component')) {
            pageData.schemas[data.object_type] = data.fields;
        }
    }

    // =======================================================================
    // 3. Панель кнопок действий (Edit / Save / Delete)
    // =======================================================================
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
                renderPassportTable();
                renderRelationsTable();
            }
        },
        onSave:   handleSave,
        onDelete: handleDelete,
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

    // =======================================================================
    // 4. Дерево и вкладки
    // =======================================================================
    function renderTrees(trees) {
        if (trees) window.createTree.render(trees);
    }

    function highlightTreeNode(type, id) {
        const targetTab = type === 'component' ? 'components' : 'devices';

        window.createTree.highlight(type, id, {
            tabSelector:   `.tree-tab[data-tab="${targetTab}"]`,
            panelSelector: '.sidebar-panel',
            scroll:        true,
        });
    }

    document.querySelectorAll('.tree-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.tree-tab, .tree-panel')
                .forEach(el => el.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
        });
    });

    nodes.treePanel.addEventListener('click', async (e) => {
        const item = e.target.closest('.tree-leaf');
        if (!item || item.classList.contains('active')) return;

        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm('Изменения не сохранены. Продолжить?');
            if (!ok) return;
        }

        const type = item.dataset.type;
        const id   = Number(item.dataset.id);

        const ok = await ensureLoaded(type, id);
        if (!ok) return;

        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));
        item.classList.add('active');

        selectItem(type, id);
    });

    // =======================================================================
    // 5. Загрузка и выбор элемента
    // =======================================================================
    async function ensureLoaded(type, id) {
        const hasRelations = (pageData.available_relations[type] || []).length > 0;
        if (getEntry(type, id) && hasRelations) return true;

        const seq   = ++loadSeq;
        const param = type === 'device'
            ? `device_template_id=${id}`
            : `component_template_id=${id}`;

        const data = await window.actionButtons.apiRequest(`${urls.get_template}?${param}`);
        if (!data || seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title: data.panel_title,
            values:      data.values      || {},
            rows:        data.rows        || [],
            relations:   data.relations   || [],
        };
        return true;
    }
    function formatEntityTitle(values, fallbackTitle = 'Без названия') {
        const shortName   = (values?.short_name || '').trim();
        const designation = (values?.designation || '').trim();

        if (shortName && designation) return `${shortName} [${designation}]`;
        return shortName || designation || fallbackTitle;
    }
    function selectItem(type, id, options = {}) {
        const entry = getEntry(type, id);
        if (!entry) {
            window.createModal.alert('Ошибка чтения базы данных', 'Ошибка');
            return;
        }

        currentType = type;
        currentId   = id;

        payload = {
            table_schemas:        pageData.table_schemas,
            sources:              pageData.sources,
            fields:               pageData.schemas[type],
            relations_schema_key: pageData.relations_schema_key[type]
                || (type === 'device' ? 'device_relations' : 'component_relations'),
            available_relations:  pageData.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values    || {}) },
            rows:                 (entry.rows           || []).map(r => ({ ...r })),
            relations:            (entry.relations      || []).map(r => ({ ...r })),
        };

        baseEntityName = formatEntityTitle(entry.values, entry.panel_title);
        const typeStr  = type === 'device' ? 'прибора' : 'компонента';
        baseTitle      = `Паспорт ${typeStr}: ${baseEntityName}`;

        const sectionTitles = {
            passport:            'Паспорт',
            device_relations:    'Состав прибора',
            component_relations: 'Входимость',
        };

        nodes.passportTitle.textContent  = sectionTitles.passport;
        nodes.relationsTitle.textContent = sectionTitles[payload.relations_schema_key] || 'Связи';

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = baseTitle;

        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(!!options.editMode);
    }

    // =======================================================================
    // 6. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentId) return;

        for (const field of payload.fields || []) {
            if (field.required && !String(payload.values[field.key] ?? '').trim()) {
                await window.createModal.alert(
                    `Заполните обязательное поле: «${field.title}»`,
                    'Внимание'
                );
                nodes.metaFields
                    .querySelector(`[data-field-key="${field.key}"]`)
                    ?.focus();
                return;
            }
        }

        const relationIds = payload.relations
            .map(r => Number(r.id))
            .filter(id => Number.isInteger(id) && id > 0);

        const result = await window.actionButtons.apiRequest(urls.save_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type:  currentType,
                object_id:    currentId,
                values:       payload.values,
                rows:         payload.rows,
                relation_ids: relationIds,
            }),
        });
        if (!result) return;

        const newTitle = formatEntityTitle(payload.values, result.panel_title || baseEntityName);

        bucket(currentType)[currentId] = {
            panel_title: newTitle,
            values:      JSON.parse(JSON.stringify(payload.values)),
            rows:        JSON.parse(JSON.stringify(payload.rows)),
            relations:   JSON.parse(JSON.stringify(payload.relations)),
        };

        // Сбрасываем кеш связей, если поменялось название или категория объекта
        pageData.available_relations = { device: [], component: [] };

        if (result.trees) renderTrees(result.trees);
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

        const result = await window.actionButtons.apiRequest(urls.delete_template, {
            method: 'POST',
            body: JSON.stringify({
                object_type: currentType,
                object_id:   currentId,
            }),
        });
        if (!result) return;

        delete bucket(currentType)[currentId];
        pageData.available_relations = { device: [], component: [] };

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

        if (result.trees) {
            renderTrees(result.trees);
        }
        resetInterface();
    }

    // =======================================================================
    // 7. Рендер полей и таблиц (делегируется общим модулям)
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

    function renderPassportTable() {
        window.createTable.render({
            container:     nodes.passportWrap,
            columns:       payload.table_schemas.passport,
            items:         payload.rows,
            isEditMode:    actionsCtrl.isEditMode,
            emptyText:     'Операций в паспорте пока нет.',
            defaultNewRow: { operation: '', content: '', norm: 'Соотв' },
        });
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;

        window.createTable.render({
            container:        nodes.relationsWrap,
            columns:          payload.table_schemas[schemaKey],
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            emptyText:        currentType === 'device'
                ? 'В состав прибора пока не добавлены компоненты.'
                : 'Компонент пока не входит ни в один прибор.',
            defaultNewRow:    { id: '' },
            availableOptions: payload.available_relations || [],
            onSelectChange:   (chosen, idx, tr) => {
                const catColIdx = payload.table_schemas[schemaKey]
                    .findIndex(c => c.key === 'category_display');

                if (tr && catColIdx !== -1) {
                    tr.children[catColIdx].textContent = chosen?.category_display || '—';
                }
            },
        });
    }
    // =======================================================================
    // Живой поиск по дереву
    // =======================================================================
    const searchInput = document.getElementById('treeSearchInput');
    const searchClear = document.getElementById('treeSearchClear');

    if (searchInput) {
        const applySearch = () => {
            const val = searchInput.value;
            if (searchClear) searchClear.hidden = !val;
            window.createTree.filter(val, '.sidebar-panel');
        };

        searchInput.addEventListener('input', applySearch);

        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                searchInput.value = '';
                applySearch();
            }
        });

        if (searchClear) {
            searchClear.addEventListener('click', () => {
                searchInput.value = '';
                applySearch();
                searchInput.focus();
            });
        }
    }
    // =======================================================================
    // 8. Создание нового объекта
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));

    async function openCreateModal(type) {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm('Текущие изменения не сохранены. Продолжить?');
            if (!ok) return;
        }

        if (actionsCtrl.isEditMode && currentId) {
            selectItem(currentType, currentId, { editMode: false });
        }

        if (!pageData.schemas[type] || !pageData.schemas[type].length) {
            const data = await window.actionButtons.apiRequest(`${urls.get_schema}?type=${type}`);
            if (!data) return;

            pageData.schemas[type] = data.fields  || [];
            pageData.sources       = data.sources || pageData.sources;
        }

        const values = await window.createModal.form({
            title:       type === 'device' ? 'Создание прибора' : 'Создание компонента',
            fields:      pageData.schemas[type],
            sources:     pageData.sources,
            filterField: (f) => f.target !== 'PassportTemplate',
            submitText:  'Создать',
        });
        if (!values) return;

        const result = await window.actionButtons.apiRequest(urls.create_object, {
            method: 'POST',
            body: JSON.stringify({
                object_type: type,
                values:      values,
            }),
        });
        if (!result) return;

        pageData.available_relations = { device: [], component: [] };

        if (result.trees) renderTrees(result.trees);

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        highlightTreeNode(type, result.object_id);
        selectItem(type, result.object_id, { editMode: true });
    }
});