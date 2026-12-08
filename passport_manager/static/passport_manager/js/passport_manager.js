document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('pm-urls').textContent);

    // =======================================================================
    // 0. Все видимые пользователю строки страницы — править только здесь.
    // =======================================================================
    const UI_STRINGS = {
        initialTitle:           'Начало работы',
        editTitlePrefix:        'Редактирование паспорта: ',
        alertErrorTitle:        'Ошибка',
        alertReadError:         'Ошибка чтения базы данных',
        typeDevice:             'прибора',
        passportTitle: (typeStr, entityName) => `Паспорт ${typeStr}: ${entityName}`,
        typeComponent:          'компонента',
        relationsTitleFallback: 'Связи',
        alertSaved:             'Сохранено успешно!',
        alertSavedTitle:        'Готово',
        deleteTitle:            'Удаление паспорта',
        deleteBtn:              'Удалить',
        cancelBtn:              'Отмена',
        deleteMessage: (title) => `Удалить «${title}»? Это действие нельзя отменить.`,
        saveFirstAttachment:    'Сначала сохраните паспорт, чтобы открыть новое вложение.',
        warningTitle:           'Внимание',
        fileNotFoundTitle:      'Файл не найден',
        copyFromTitle:          'Скопировать из',
        createTitleDevice:      'Создание прибора',
        createTitleComponent:   'Создание компонента',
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
        metaFields:      document.getElementById('pm-meta-fields'),
        tablesContainer: document.getElementById('pm-tables-container'),
        relationsTitle:  document.getElementById('pm-relations-title'),
        relationsWrap:   document.getElementById('pm-relations-table-wrap'),
        addDeviceBtn:    document.getElementById('addDevicePassportBtn'),
        addCompBtn:      document.getElementById('addCompPassportBtn'),
    };

    const RELATION_SCHEMA_KEYS = new Set(['device_relations', 'component_relations']);

    // =======================================================================
    // 2. Состояние и локальный кеш (общий каркас — main/js/editor-common.js)
    // =======================================================================
    const store = window.editorCommon.createEditorStore();
    const { pageData, bucket, getEntry, cloneTables, absorbMeta, resetRelationsCache } = store;

    const openAttachment = window.editorCommon.createOpenAttachment({
        urls,
        strings: {
            fileNotFoundTitle:   UI_STRINGS.fileNotFoundTitle,
            // У несохранённого паспорта вложение ещё не в базе — не открываем
            saveFirstAttachment: UI_STRINGS.saveFirstAttachment,
            warningTitle:        UI_STRINGS.warningTitle,
        },
    });
    // Обработчики кликов по ссылкам файлов (ссылаются по имени из schema.ui.fileClickHandler)
    const fileClickHandlers = {
        openAttachment: (row) => openAttachment(row),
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
    let baseTitle      = UI_STRINGS.initialTitle;
    let baseEntityName = '';
    let loadSeq        = 0;

    // =======================================================================
    // 3. Общие контролы UI (вкладки, поиск, кнопки действий и клик по дереву)
    // =======================================================================
    window.createTree.initAll();

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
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

        nodes.title.firstChild.textContent = baseTitle;
        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        actionsCtrl.setSelection(false);
    }

    const highlightTreeNode = window.editorCommon.highlightTreeNode;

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
            window.createModal.alert(UI_STRINGS.alertReadError, UI_STRINGS.alertErrorTitle);
            return;
        }

        currentType = type;
        currentId   = id;

        // Адресная строка отражает выбранный шаблон: /passports/device/12/
        // (replaceState — не плодим историю браузера на каждый клик по дереву)
        const openUrlTpl = type === 'device' ? urls.open_device : urls.open_component;
        if (openUrlTpl) {
            history.replaceState({ type, id }, '', openUrlTpl.replace('/0/', `/${id}/`));
        }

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

        baseEntityName = entry.panel_title;
        const typeStr  = type === 'device' ? UI_STRINGS.typeDevice : UI_STRINGS.typeComponent;
        baseTitle      = UI_STRINGS.passportTitle(typeStr, baseEntityName);

        if (nodes.relationsTitle) {
            nodes.relationsTitle.textContent = relSchema.title || UI_STRINGS.relationsTitleFallback;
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

        resetRelationsCache();

        if (currentType === 'device') {
            pageData.components = {};
        } else {
            pageData.devices = {};
        }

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
        resetRelationsCache();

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

    function renderDynamicTables() {
        const schemas = payload.table_schemas || {};
        console.group('renderDynamicTables');
        console.log('tablesContainer:', nodes.tablesContainer);
        console.log('isEditMode:', actionsCtrl.isEditMode);

        // Справочники для каскадов (как в production.js)
        const src = payload.sources || {};
        const employeesByRole = {};
        for (const [k, v] of Object.entries(src)) {
            if (k.startsWith('role_')) employeesByRole[k.slice(5)] = v;
        }
        const tableSources = { ...src, employees_by_role: employeesByRole };

        for (const [key, schema] of Object.entries(schemas)) {
            if (RELATION_SCHEMA_KEYS.has(key)) continue;

            console.groupCollapsed(`📋 key="${key}", title="${schema.title}"`);
            console.log('schema:', schema);
            console.log('items до:', payload.tables[key]);

            const wrap = window.editorCommon.resolveTableSection(
                nodes.form, nodes.tablesContainer, key, schema.title || key
            );
            console.log('wrap (контейнер):', wrap);

            if (!wrap) {
                console.warn('⚠️ resolveTableSection вернул null');
                console.groupEnd();
                continue;
            }

            if (!Array.isArray(payload.tables[key])) {
                payload.tables[key] = [];
            }
            const items = payload.tables[key];
            const ui    = schema.ui || {};

            console.log('items после инициализации:', items);

            if (!actionsCtrl.isEditMode && ui.sortBy) {
                items.sort((a, b) =>
                    String(a[ui.sortBy] || '').localeCompare(String(b[ui.sortBy] || ''))
                );
            }

            try {
                window.createTable.render({
                    ...ui,
                    container:       wrap,
                    columns:         schema.columns || [],
                    items:           items,
                    isEditMode:      actionsCtrl.isEditMode,
                    sources:         tableSources,  // ← ДОБАВЛЕНО!
                    browseUrl:       ui.browseUrlKey ? urls[ui.browseUrlKey] : null,
                    onFileLinkClick: ui.fileClickHandler
                        ? (row) => fileClickHandlers[ui.fileClickHandler](row, ui)
                        : null,
                });
                console.log('✅ createTable.render отработал');
            } catch (e) {
                console.error('❌ createTable.render упал:', e);
            }

            const sectionEl = wrap.closest('details');
            console.log('sectionEl:', sectionEl, 'open:', sectionEl?.open);
            if (sectionEl) sectionEl.open = items.length > 0 || actionsCtrl.isEditMode;
            console.groupEnd();
        }
        console.groupEnd();
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        const schema    = payload.table_schemas[schemaKey] || {};
        const ui        = schema.ui || {};

        if (!actionsCtrl.isEditMode) {
            payload.relations = (payload.relations || []).filter(r => r && r.id);
        }

        // Пустую таблицу связей сворачиваем при открытии.
        const section = nodes.relationsWrap.closest('details');
        if (section) {
            section.open = (payload.relations || []).length > 0 || actionsCtrl.isEditMode;
        }

        window.createRelationsTable.render({
            ...ui,
            container:        nodes.relationsWrap,
            columns:          schema.columns || [],
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            defaultNewRow:    { kind: '', id: '', category: '', subcategory: '' },
            availableOptions: payload.available_relations || [],
            onItemLinkClick:  async (row) => {
                // kind приходит с бэка: 'component' | 'device'
                const targetType = row.kind
                    || (currentType === 'device' ? 'component' : 'device');
                const targetId   = Number(row.id);
                if (!targetId) return;

                const ok = await ensureLoaded(targetType, targetId);
                if (!ok) return;

                highlightTreeNode(targetType, targetId);
                selectItem(targetType, targetId);
            },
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
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirmUnsaved(handleSave);
            if (!ok) return;
            if (currentId) selectItem(currentType, currentId, { editMode: false });
        }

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
