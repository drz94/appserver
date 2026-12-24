document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pm-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    //    База (общая с производством) — в editor-common.js.
    // =======================================================================
    const UI_STRINGS = {
        ...window.editorCommon.BASE_UI_STRINGS,
        editTitlePrefix:      'Редактирование паспорта: ',
        typeDevice:           'прибора',
        typeComponent:        'компонента',
        passportTitle: (typeStr, entityName) => `Паспорт ${typeStr}: ${entityName}`,
        deleteTitle:          'Удаление паспорта',
        deleteMessage: (title) => `Удалить «${title}»? Это действие нельзя отменить.`,
        // У несохранённого паспорта вложение ещё не в базе — не открываем
        saveFirstAttachment:  'Сначала сохраните паспорт, чтобы открыть новое вложение.',
        copyFromTitle:        'Скопировать из',
        createTitleDevice:    'Создание прибора',
        createTitleComponent: 'Создание компонента',
    };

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

    const RELATION_SCHEMA_KEYS = window.editorCommon.RELATION_SCHEMA_KEYS;

    // =======================================================================
    // 2. Состояние и локальный кеш (общий каркас — main/js/editor-common.js)
    // =======================================================================
    const store = window.editorCommon.createEditorStore();
    const { pageData, bucket, cloneTables, resetRelationsCache } = store;

    const openAttachment = window.editorCommon.createOpenAttachment({
        urls,
        strings: {
            fileNotFoundTitle:   UI_STRINGS.fileNotFoundTitle,
            saveFirstAttachment: UI_STRINGS.saveFirstAttachment,
            warningTitle:        UI_STRINGS.warningTitle,
        },
    });
    // Обработчики кликов по ссылкам файлов (ссылаются по имени из schema.ui.fileClickHandler)
    const fileClickHandlers = {
        openAttachment: (row, ui) => openAttachment(row, ui),
    };

    const devicesTree   = JSON.parse(document.getElementById('devices-tree').textContent);
    const componentTree = JSON.parse(document.getElementById('component-tree').textContent);

    window.createTree.render({
        devices_tree:   devicesTree,
        component_tree: componentTree,
    });
    // Только после первого render: дальше openState восстанавливается сам
    window.editorCommon.expandRootBranches(nodes.treePanel);

    let currentType    = null;
    let currentId      = null;
    let payload        = null;
    let baseTitle      = UI_STRINGS.initialTitle;
    let baseEntityName = '';

    // =======================================================================
    // 3. Общие контролы UI (вкладки, поиск, кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll();

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            window.editorCommon.keepScroll(nodes.form.parentElement, () => {
                nodes.form.classList.toggle('edit-mode', editMode);
                if (currentId && baseEntityName) {
                    nodes.title.firstChild.textContent = editMode
                        ? UI_STRINGS.editTitlePrefix + baseEntityName
                        : baseTitle;
                }
                if (payload) {
                    renderMetaFields();
                    renderDynamicTables();
                    renderRelationsTable();
                }
            });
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
        currentType    = null;
        currentId      = null;
        payload        = null;
        baseEntityName = '';
        baseTitle      = UI_STRINGS.initialTitle;
        // homeUrl: после удаления в адресной строке не остаётся URL удалённого шаблона
        window.editorCommon.showWelcome({ nodes, actionsCtrl, homeUrl: '/passports/' });
    }

    const highlightTreeNode = window.editorCommon.highlightTreeNode;

    // =======================================================================
    // 4. Загрузка и выбор элемента
    // =======================================================================
    const ensureLoaded = window.editorCommon.createLoader({
        store,
        url:       urls.get_template,
        paramName: (t) => (t === 'device' ? 'device_template_id' : 'component_template_id'),
    });

    function selectItem(type, id, options = {}) {
        return window.editorCommon.selectCard({
            nodes, actionsCtrl, store, urls, type, id,
            editMode: options.editMode,
            formatTitle: (entry, t) => UI_STRINGS.passportTitle(
                t === 'device' ? UI_STRINGS.typeDevice : UI_STRINGS.typeComponent,
                entry.panel_title),
            onSelected: (sel) => {
                currentType = sel.type; currentId = sel.id;
                payload = sel.payload;
                baseEntityName = sel.entry.panel_title;
                baseTitle = sel.title;
            },
        });
    }

    // =======================================================================
    // 5. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentId) return false;

        const result = await window.apiHelper.post(urls.save_template, {
            object_type: currentType,
            object_id:   currentId,
            values:      payload.values,
            tables:      payload.tables,
            relations:   payload.relations,
        });
        if (!result) return false;

        payload.relations = (payload.relations || []).filter(
            r => r && r.id && r.kind
        );
        // Сервер — источник истины: черновые строки (skip_if_empty) он
        // отбрасывает, порядок и ID проставляет — берём его таблицы.
        if (result.tables) payload.tables = result.tables;

        const newTitle = result.panel_title || baseEntityName;
        bucket(currentType)[currentId] = {
            panel_title: newTitle,
            values:      { ...payload.values },
            tables:      cloneTables(payload.tables),
            relations:   (payload.relations || []).map(r => ({ ...r })),
        };

        // Списки связей + кеш противоположного типа (составы могли измениться)
        window.editorCommon.invalidateCaches(store, currentType);

        if (result.trees) window.createTree.render(result.trees);
        highlightTreeNode(currentType, currentId);

        baseEntityName = newTitle;
        const typeStr  = currentType === 'device' ? UI_STRINGS.typeDevice : UI_STRINGS.typeComponent;
        baseTitle      = UI_STRINGS.passportTitle(typeStr, baseEntityName);

        actionsCtrl.setEditMode(false);
        await window.createModal.alert(UI_STRINGS.alertSaved, UI_STRINGS.alertSavedTitle);
        return true;
    }

    async function handleDelete() {
        if (!currentId) return;
        const titleText = nodes.title.firstChild.textContent.trim();
        const confirmed = await window.createModal.confirm(
            UI_STRINGS.deleteMessage(titleText),
            UI_STRINGS.deleteTitle,
            UI_STRINGS.deleteBtn,
            UI_STRINGS.cancelBtn
        );
        if (!confirmed) return;

        const result = await window.apiHelper.post(urls.delete_template, {
            object_type: currentType,
            object_id:   currentId,
        });
        if (!result) return;

        delete bucket(currentType)[currentId];
        window.editorCommon.invalidateCaches(store, currentType);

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

    function renderDynamicTables() {
        window.editorCommon.renderDynamicTables({
            form:               nodes.form,
            tablesContainer:    nodes.tablesContainer,
            payload:            payload,
            relationSchemaKeys: RELATION_SCHEMA_KEYS,
            isEditMode:         actionsCtrl.isEditMode,
            urls:               urls,
            fileClickHandlers:  fileClickHandlers,
        });
    }

    const openLinkedItem = window.editorCommon.createLinkedItemOpener({
        ensureLoaded,
        revealNode: async (t, id) => highlightTreeNode(t, id),
        selectItem: (t, id) => selectItem(t, id),
        getFallbackType: () => (currentType === 'device' ? 'component' : 'device'),
    });

    function renderRelationsTable() {
        payload.relations = window.editorCommon.renderRelations({
            wrap:             nodes.relationsWrap,
            titleEl:          nodes.relationsTitle,
            schema:           payload.table_schemas[payload.relations_schema_key] || {},
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            availableOptions: payload.available_relations || [],
            defaultNewRow:    { kind: '', id: '', category: '', subcategory: '' },
            onItemLinkClick:  openLinkedItem,
        });
    }

    // =======================================================================
    // 7. Создание нового объекта
    // =======================================================================
    nodes.addDeviceBtn.addEventListener('click', () => openCreateModal('device'));
    nodes.addCompBtn.addEventListener('click', () => openCreateModal('component'));

    // Загружает схему полей и справочники для модалки создания (кэшируется).
    async function loadCreateSchema(type) {
        const sourceKey = type === 'device' ? 'existing_devices' : 'existing_components';
        if (!pageData.schemas[type]?.length || !pageData.sources?.[sourceKey]) {
            const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
            if (!data) return null;
            pageData.schemas[type] = data.fields  || [];
            pageData.sources       = data.sources || pageData.sources;
        }
        const baseFields = (pageData.schemas[type] || []).filter(
            (f) => f.target !== 'PassportTemplate'
        );
        // «Скопировать из» — последним: сначала заполняем карточку, потом (по желанию) источник копии
        return [
            ...baseFields,
            {
                key:     'copy_from_id',
                title:   UI_STRINGS.copyFromTitle,
                type:    'fk',
                source:  sourceKey,
                options: pageData.sources[sourceKey] || [],
            },
        ];
    }

    // Полный сценарий: создать объект и перейти на его карточку.
    async function openCreateModal(type) {
        const canProceed = await window.editorCommon.guardUnsaved({
            actionsCtrl, onSave: handleSave, currentType, currentId, selectItem,
        });
        if (!canProceed) return;

        const createFields = await loadCreateSchema(type);
        if (!createFields) return;

        const values = await window.createModal.form({
            title:      type === 'device' ? UI_STRINGS.createTitleDevice : UI_STRINGS.createTitleComponent,
            fields:     createFields,
            sources:    pageData.sources,
            submitText: UI_STRINGS.createBtn,
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.create_object, {
            object_type: type,
            values:      values,
        });
        if (!result) return;

        resetRelationsCache();
        if (result.trees) window.createTree.render(result.trees);

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;
        highlightTreeNode(type, result.object_id);
        selectItem(type, result.object_id, { editMode: true });
    }

    // Прямая ссылка на шаблон (/passports/device/12/):
    // initial отдаёт view через json_script. Вызывать последним —
    // см. комментарий в editor-common.js.
    window.editorCommon.initDirectLink({
        elementId: 'pm-initial',
        welcomeEl: nodes.welcome,
        open: async (type, id) => {
            if (!await ensureLoaded(type, id)) return false;
            highlightTreeNode(type, id);
            selectItem(type, id);
            return true;
        },
    });
});