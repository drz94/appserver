document.addEventListener('DOMContentLoaded', function () {
    const readJson = (id) => {
        const el = document.getElementById(id);
        return el ? JSON.parse(el.textContent) : null;
    };
    const urls = readJson('cm-urls') || {};

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:    'Начало работы',
        configTitle:     (entityName) => `Конфигурация ${entityName}`,
        editTitlePrefix: 'Редактирование: ',
        alertErrorTitle: 'Ошибка',
        alertReadError:  'Ошибка чтения базы данных',
        alertSaved:      'Сохранено успешно!',
        alertSavedTitle: 'Готово',
        deleteTitle:     'Удаление конфигурации',
        deleteBtn:       'Удалить',
        cancelBtn:       'Отмена',
        deleteMessage:   (title) => `Удалить «${title}»? Это действие нельзя отменить.`,
        createTitle:     'Создание конфигурации',
        createBtn:       'Создать',
        noDevicesTitle:  'Нет приборов',
        noDevices:       'В базе шаблонов пока нет ни одного прибора. Сначала создайте прибор в редакторе паспортов.',
    };

    const OBJ_TYPE = 'config';
    // Тип узлов, под которым services/tree.py отдаёт дерево конфигураций.
    const TREE_TYPE = 'device';
    const RELATION_SCHEMA_KEYS = new Set();   // связей у конфигураций нет

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        treePanel:       document.querySelector('.sidebar-panel'),
        welcome:         document.getElementById('welcomeMessage'),
        form:            document.getElementById('deviceForm'),
        title:           document.getElementById('device-config-form-title'),
        metaFields:      document.getElementById('cm-form-fields'),
        tablesContainer: document.getElementById('cm-tables-container'),
        addBtn:          document.getElementById('addDeviceBtn'),
    };

    // =======================================================================
    // 2. Состояние и локальный кеш: карточка грузится лениво, как в паспортах
    // =======================================================================
    const pageData     = { fields: [], table_schemas: {}, sources: {} };
    const configsCache = {};          // id -> {panel_title, device_id, values, tables}
    let currentId      = null;
    let payload        = null;
    let baseEntityName = '';
    let baseTitle      = UI_STRINGS.initialTitle;
    let loadSeq        = 0;
    let createSchema   = null;

    const cloneTables = (tables) => JSON.parse(JSON.stringify(tables || {}));
    const highlightTreeNode = (id, opts) =>
        window.editorCommon.highlightTreeNode(TREE_TYPE, String(id), opts);

    function renderTree(data) {
        if (!data) return;
        window.createTree.render(data, [
            { containerId: 'tab-devices', objType: TREE_TYPE },
        ]);
    }
    renderTree(readJson('tree-root'));
    nodes.treePanel.querySelectorAll('details').forEach((d) => {
        if (!d.parentElement.closest('details')) d.open = true;
    });

    // =======================================================================
    // 3. Общие контролы UI (кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll();

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            nodes.form.classList.toggle('edit-mode', editMode);
            if (currentId && baseEntityName) {
                nodes.title.firstChild.textContent = editMode
                    ? UI_STRINGS.editTitlePrefix + baseTitle
                    : baseTitle;
            }
            if (payload) {
                renderMetaFields();
                renderDynamicTables();
            }
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    window.editorCommon.bindTreeSelection({
        actionsCtrl,
        onSave:       handleSave,
        ensureLoaded: ensureLoaded,
        selectItem:   selectItem,
    });

    function resetInterface() {
        currentId      = null;
        payload        = null;
        baseEntityName = '';
        baseTitle      = UI_STRINGS.initialTitle;
        nodes.title.firstChild.textContent = baseTitle;
        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));
        actionsCtrl.setSelection(false);
    }

    // =======================================================================
    // 4. Загрузка и выбор конфигурации
    // =======================================================================
    async function ensureLoaded(type, id) {
        const key = String(id);
        if (configsCache[key]) return true;
        const seq  = ++loadSeq;
        const data = await window.apiHelper.get(`${urls.get_config}?config_id=${key}`);
        if (!data || seq !== loadSeq) return false;
        pageData.fields        = data.fields        || pageData.fields;
        pageData.table_schemas = data.table_schemas || pageData.table_schemas;
        pageData.sources       = data.sources       || pageData.sources;
        configsCache[key] = {
            panel_title: data.panel_title,
            device_id:   data.device_id,
            values:      data.values || {},
            tables:      data.tables || {},
        };
        return true;
    }

    function selectItem(type, id, options = {}) {
        const key   = String(id);
        const entry = configsCache[key];
        if (!entry) {
            window.createModal.alert(UI_STRINGS.alertReadError, UI_STRINGS.alertErrorTitle);
            return;
        }
        currentId = key;

        // Адресная строка отражает выбранную конфигурацию: /configs/config/12/
        // (replaceState — не плодим историю браузера на каждый клик по дереву)
        if (urls.open_config) {
            history.replaceState({ type: OBJ_TYPE, id: currentId }, '',
                urls.open_config.replace('/0/', `/${currentId}/`));
        }

        payload = {
            fields:        pageData.fields,
            table_schemas: pageData.table_schemas,
            sources:       pageData.sources,
            panel_title:   entry.panel_title,
            values:        { ...(entry.values || {}) },
            tables:        cloneTables(entry.tables),
        };
        baseEntityName = entry.panel_title;
        baseTitle      = UI_STRINGS.configTitle(baseEntityName);

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = baseTitle;
        highlightTreeNode(currentId);
        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(!!options.editMode);
    }

    // =======================================================================
    // 5. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentId || !payload) return false;
        const result = await window.apiHelper.post(urls.save_config, {
            object_id: Number(currentId),
            values:    payload.values,
            tables:    payload.tables,
        });
        if (!result) return false;

        // Сервер — источник истины: пустые строки отброшены, ID проставлены,
        // длины массивов МК выровнены по числу осей.
        if (result.tables) payload.tables = result.tables;
        if (result.values) payload.values = result.values;

        const deviceId = configsCache[currentId]?.device_id;
        const newTitle = result.panel_title || baseEntityName;
        configsCache[currentId] = {
            panel_title: newTitle,
            device_id:   deviceId,
            values:      { ...payload.values },
            tables:      cloneTables(payload.tables),
        };
        // SSP общий для прибора — кеши соседних конфигураций этого прибора устарели
        if (deviceId != null) {
            Object.keys(configsCache).forEach((key) => {
                if (key !== currentId && configsCache[key].device_id === deviceId) {
                    delete configsCache[key];
                }
            });
        }

        if (result.trees) renderTree(result.trees);
        highlightTreeNode(currentId, { scroll: false });
        baseEntityName = newTitle;
        baseTitle      = UI_STRINGS.configTitle(baseEntityName);
        actionsCtrl.setEditMode(false);
        await window.createModal.alert(UI_STRINGS.alertSaved, UI_STRINGS.alertSavedTitle);
        return true;
    }

    async function handleDelete() {
        if (!currentId) return;
        const confirmed = await window.createModal.confirm(
            UI_STRINGS.deleteMessage(nodes.title.firstChild.textContent.trim()),
            UI_STRINGS.deleteTitle,
            UI_STRINGS.deleteBtn,
            UI_STRINGS.cancelBtn
        );
        if (!confirmed) return;
        const result = await window.apiHelper.post(urls.delete_config, {
            object_id: Number(currentId),
        });
        if (!result) return;
        delete configsCache[currentId];
        if (result.trees) renderTree(result.trees);
        resetInterface();
    }

    // =======================================================================
    // 6. Рендер полей и таблиц
    // =======================================================================
    function renderMetaFields() {
        window.createForm.render({
            container:  nodes.metaFields,
            fields:     payload.fields || [],
            values:     payload.values,
            sources:    payload.sources,
            isEditMode: actionsCtrl.isEditMode,
        });
    }

    function renderDynamicTables() {
        const isEditMode = actionsCtrl.isEditMode;
        if (typeof window.editorCommon.renderDynamicTables === 'function') {
            window.editorCommon.renderDynamicTables({
                form:               nodes.form,
                tablesContainer:    nodes.tablesContainer,
                payload:            payload,
                relationSchemaKeys: RELATION_SCHEMA_KEYS,
                isEditMode:         isEditMode,
                urls:               urls,
                fileClickHandlers:  {},
            });
            return;
        }
        // Совместимость со старым editor-common: секции собираем сами.
        Object.entries(payload.table_schemas || {}).forEach(([key, schema]) => {
            const wrap = window.editorCommon.resolveTableSection(
                nodes.form, nodes.tablesContainer, key, schema.title
            );
            if (!wrap) return;
            if (!Array.isArray(payload.tables[key])) payload.tables[key] = [];
            window.createTable.render({
                ...(schema.ui || {}),
                container:  wrap,
                columns:    schema.columns || [],
                items:      payload.tables[key],
                isEditMode: isEditMode,
            });
            const section = wrap.closest('details');
            if (section) section.open = payload.tables[key].length > 0 || isEditMode;
        });
    }

    // =======================================================================
    // 7. Создание новой конфигурации
    // =======================================================================
    async function loadCreateSchema() {
        if (createSchema) return createSchema;
        const data = await window.apiHelper.get(urls.get_schema);
        if (!data) return null;
        pageData.sources = data.sources || pageData.sources;
        createSchema     = data.fields || [];
        return createSchema;
    }

    nodes.addBtn.addEventListener('click', async () => {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirmUnsaved(handleSave);
            if (!ok) return;
            if (currentId) selectItem(OBJ_TYPE, currentId, { editMode: false });
        }
        const createFields = await loadCreateSchema();
        if (!createFields) return;
        if (!(pageData.sources.available_devices || []).length) {
            await window.createModal.alert(UI_STRINGS.noDevices, UI_STRINGS.noDevicesTitle);
            return;
        }
        const values = await window.createModal.form({
            title:      UI_STRINGS.createTitle,
            submitText: UI_STRINGS.createBtn,
            fields:     createFields,
            sources:    pageData.sources,
        });
        if (!values) return;
        const result = await window.apiHelper.post(urls.create_config, { values });
        if (!result) return;
        if (result.trees) renderTree(result.trees);
        const ok = await ensureLoaded(OBJ_TYPE, result.object_id);
        if (!ok) return;
        highlightTreeNode(result.object_id);
        selectItem(OBJ_TYPE, result.object_id, { editMode: true });
    });

    // Прямая ссылка на конфигурацию (/configs/config/12/):
    // initial отдаёт view через json_script. Вызывать последним —
    // см. комментарий в editor-common.js.
    window.editorCommon.initDirectLink({
        elementId: 'cm-initial',
        welcomeEl: nodes.welcome,
        open: async (type, id) => {
            if (!await ensureLoaded(type, id)) return false;
            highlightTreeNode(id);
            selectItem(type, id);
            return true;
        },
    });
});