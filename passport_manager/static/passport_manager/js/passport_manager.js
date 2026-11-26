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
        extraTitle:     document.getElementById('pm-extra-title'),
        passportTitle:  document.getElementById('pm-passport-title'),
        relationsTitle: document.getElementById('pm-relations-title'),
        attachmentsTitle: document.getElementById('pm-attachments-title'),
        metaFields:     document.getElementById('pm-meta-fields'),
        passportWrap:   document.getElementById('pm-passport-table-wrap'),
        relationsWrap:  document.getElementById('pm-relations-table-wrap'),
        extraWrap:      document.getElementById('pm-extra-table-wrap'),
        addDeviceBtn:   document.getElementById('addDevicePassportBtn'),
        addCompBtn:     document.getElementById('addCompPassportBtn'),
        attachmentsWrap:  document.getElementById('pm-attachments-wrap'),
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
    const devicesTree   = JSON.parse(document.getElementById('devices-tree').textContent);
    const componentTree = JSON.parse(document.getElementById('component-tree').textContent);

    window.createTree.render({
        devices_tree:   devicesTree,
        component_tree: componentTree,
    });
    let currentType    = null;
    let currentId      = null;
    let payload        = null;
    let baseTitle      = 'Начало работы';
    let baseEntityName = '';
    let loadSeq        = 0;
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
                renderPassportTable();
                renderRelationsTable();
                renderExtraTable();
                renderAttachmentsTable();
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
        const hasRelations = (pageData.available_relations[type] || []).length > 0;
        if (getEntry(type, id) && hasRelations) return true;

        const seq   = ++loadSeq;
        const param = type === 'device'
            ? `device_template_id=${id}`
            : `component_template_id=${id}`;

        const data = await window.apiHelper.get(`${urls.get_template}?${param}`);
        if (!data || seq !== loadSeq) return false;

        absorbMeta(data);

        bucket(type)[id] = {
            panel_title: data.panel_title,
            values:      data.values     || {},
            rows:        data.rows       || [],
            relations:   data.relations  || [],
            extra_rows:  data.extra_rows || [],
            extra_section_title:  data.extra_section_title || 'Дополнительные поля', 
            attachments:               data.attachments               || [],
            attachments_section_title: data.attachments_section_title || 'Вложения',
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

        payload = {
            table_schemas:        pageData.table_schemas,
            sources:              pageData.sources,
            fields:               pageData.schemas[type],
            relations_schema_key: pageData.relations_schema_key[type]
                || (type === 'device' ? 'device_relations' : 'component_relations'),
            available_relations:  pageData.available_relations[type] || [],
            panel_title:          entry.panel_title,
            values:               { ...(entry.values    || {}) },
            rows:       (entry.rows       || []).map(r => ({ ...r })),
            relations:  (entry.relations  || []).map(r => ({ ...r })),
            extra_rows: (entry.extra_rows || []).map(r => ({ ...r })), 
            extra_section_title: entry.extra_section_title || 'Дополнительные поля', 
            attachments:               (entry.attachments || []).map(r => ({ ...r })),
            attachments_section_title: entry.attachments_section_title || 'Вложения',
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
        nodes.extraTitle.textContent     = payload.extra_section_title; 
        nodes.attachmentsTitle.textContent = payload.attachments_section_title;
        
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
            rows:         payload.rows,
            extra_rows:   payload.extra_rows || [],
            attachments:  payload.attachments || [],  
            relation_ids: relationIds,
        });
        if (!result) return;

        // Убираем незаполненные строки связей из локального состояния после успешного сохранения
        payload.relations = (payload.relations || []).filter(r => r && r.id);
        payload.attachments = result.attachments;
        const newTitle = formatEntityTitle(
            payload.values,
            result.panel_title || baseEntityName
        );

        bucket(currentType)[currentId] = {
            panel_title: newTitle,
            values:      JSON.parse(JSON.stringify(payload.values)),
            rows:        JSON.parse(JSON.stringify(payload.rows)),
            relations:   JSON.parse(JSON.stringify(payload.relations)),
            extra_rows:  JSON.parse(JSON.stringify(payload.extra_rows || [])),   
            extra_section_title: payload.extra_section_title,
            attachments: JSON.parse(JSON.stringify(payload.attachments || [])),
            attachments_section_title: payload.attachments_section_title,
        };

        pageData.available_relations = { device: [], component: [] };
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

    function renderPassportTable() {
        window.createTable.render({
            container:    nodes.passportWrap,
            columns:      payload.table_schemas.passport,
            items:        payload.rows,
            isEditMode:   actionsCtrl.isEditMode,
            emptyText:    'Операций в паспорте пока нет.',
            mergeByKey:   'order',
            mergeColumns: ['order', 'operation'],
        });
    }

    function renderRelationsTable() {
        const schemaKey = payload.relations_schema_key;
        if (!actionsCtrl.isEditMode) {
            payload.relations = (payload.relations || []).filter(r => r && r.id);
        }
        window.createTable.render({
            container:        nodes.relationsWrap,
            columns:          payload.table_schemas[schemaKey],
            items:            payload.relations,
            isEditMode:       actionsCtrl.isEditMode,
            mergeByKey:       'category_display',   // ← группируем по 2-му столбцу (Категория)
            mergeColumns:     ['category_display'],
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
    function renderExtraTable() {
        window.createTable.render({
            container:  nodes.extraWrap,
            columns:    payload.table_schemas.extra,
            items:      payload.extra_rows,
            isEditMode: actionsCtrl.isEditMode,
            emptyText:  'Дополнительных полей нет',
        });
    }

    function renderAttachmentsTable() {
        if (!actionsCtrl.isEditMode) {
            payload.attachments.sort((a, b) =>
                (a.attach_type || '').localeCompare(b.attach_type || '')
            );
        }

        window.createTable.render({
            container:       nodes.attachmentsWrap,
            columns:         payload.table_schemas.attachments,
            items:           payload.attachments,
            isEditMode:      actionsCtrl.isEditMode,
            mergeByKey:      'attach_type',
            mergeColumns:    ['attach_type'],
            emptyText:       'Вложений нет',
            browseUrl:       urls.browse_attachments,
            onFileLinkClick: (row) => openAttachment(row),
        });
}

    async function openAttachment(row) {
        if (!row || !row.url) return;

        // Если строку только что добавили и еще не нажали "Сохранить", у нее нет row.id
        if (!row.id) {
            await window.createModal.alert(
                'Сначала сохраните паспорт, чтобы открыть новое вложение.',
                'Внимание'
            );
            return;
        }

        // Проверяем доступность файла на сервере (ваша текущая логика — она удобна, чтобы не открывать пустую вкладку с 404)
        const result = await window.apiHelper.post(urls.check_attachment_url, { url: row.url });
        if (!result) return;

        if (!result.exists) {
            await window.createModal.alert(
                `${result.reason || ''}`,
                'Файл не найден'
            );
            return;
        }

        // Открываем через Django-вьюху, а не по прямому сетевому пути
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

        if (!pageData.schemas[type] || !pageData.schemas[type].length) {
            const data = await window.apiHelper.get(`${urls.get_schema}?type=${type}`);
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

        const result = await window.apiHelper.post(urls.create_object, {
            object_type: type,
            values:      values,
        });
        if (!result) return;

        pageData.available_relations = { device: [], component: [] };

        if (result.trees) window.createTree.render(result.trees);

        const ok = await ensureLoaded(type, result.object_id);
        if (!ok) return;

        highlightTreeNode(type, result.object_id);
        selectItem(type, result.object_id, { editMode: true });
    }
});


