document.addEventListener('DOMContentLoaded', function () {
    const readJson = (id) => JSON.parse(document.getElementById(id).textContent);

    const urls             = readJson('cm-urls');
    const configsData      = readJson('configs-data');
    const availableDevices = readJson('available-devices');
    const treeRoot         = readJson('tree-root');
    const formFields       = readJson('form-fields');

    const nodes = {
        treePanel:  document.querySelector('.sidebar-panel'),
        welcome:    document.getElementById('welcomeMessage'),
        form:       document.getElementById('deviceForm'),
        formFields: document.getElementById('cm-form-fields'),
        title:      document.getElementById('device-config-form-title'),
        addBtn:     document.getElementById('addDeviceBtn'),
    };

    let currentConfigId = null;
    let draftValues     = null;

    function renderTree(data) {
        if (!data) return;
        window.createTree.render(data, [
            { containerId: 'tab-devices', objType: 'device' },
        ]);
    }

    function renderForm(editMode) {
        if (!draftValues) return;
        window.createForm.render({
            container:  nodes.formFields,
            fields:     formFields,
            values:     draftValues,
            isEditMode: editMode,
        });
    }

    function updateHeader(editMode) {
        if (!currentConfigId || !draftValues) {
            nodes.title.firstChild.textContent = 'Начало работы';
            return;
        }
        const cfgName = draftValues.ConfigName || 'Основная';
        const devType = draftValues.DevType    || '';
        const base    = `Конфигурация ${cfgName} [${devType}]`;
        nodes.title.firstChild.textContent = editMode ? `Редактирование: ${base}` : base;
    }

    // =======================================================================
    // 1. Инициализация дерева и кнопок
    // =======================================================================
    renderTree(treeRoot);
    window.createTree.initAll();

    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            nodes.form.classList.toggle('edit-mode', editMode);
            renderForm(editMode);
            updateHeader(editMode);
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    // Стандартная обвязка дерева (main/js/editor-common.js); данные
    // конфигураций уже на странице — ensureLoaded не нужен, а при
    // несохранённых правках достаточно простого confirm (без сохранения).
    window.editorCommon.bindTreeSelection({
        actionsCtrl,
        ensureLoaded: async () => true,
        selectItem:   (type, id) => selectConfig(id, false),
        canLeave: async () => {
            if (!actionsCtrl.isEditMode) return true;
            return await window.createModal.confirm('Изменения не сохранены. Продолжить?');
        },
    });

    // =======================================================================
    // 2. Выбор и сброс состояния
    // =======================================================================
    function selectConfig(configId, editMode = false) {
        const idStr = String(configId);
        const data  = configsData[idStr];
        if (!data) return;

        currentConfigId = idStr;
        draftValues     = JSON.parse(JSON.stringify(data));

        window.editorCommon.highlightTreeNode('device', idStr);

        nodes.welcome.style.display = 'none';
        nodes.form.style.display    = 'block';

        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(editMode);
    }

    function resetInterface() {
        currentConfigId = null;
        draftValues     = null;

        nodes.form.style.display    = 'none';
        nodes.welcome.style.display = 'flex';
        nodes.treePanel.querySelectorAll('.tree-leaf').forEach(d => d.classList.remove('active'));

        updateHeader(false);
        actionsCtrl.setSelection(false);
    }

    // =======================================================================
    // 3. Создание, сохранение, удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentConfigId || !draftValues) return;

        const result = await window.apiHelper.post(urls.edit_config, {
            config_id:   Number(currentConfigId),
            device_data: draftValues,
        });
        if (!result) return;

        const oldName = configsData[currentConfigId]?.ConfigName || 'Основная';
        draftValues.ConfigName = (draftValues.ConfigName || '').trim() || oldName;
        configsData[currentConfigId] = JSON.parse(JSON.stringify(draftValues));

        renderTree(result.trees);
        window.editorCommon.highlightTreeNode('device', currentConfigId, { scroll: false });

        actionsCtrl.setEditMode(false);
        await window.createModal.alert('Сохранено успешно!', 'Готово');
    }

    async function handleDelete() {
        if (!currentConfigId) return;

        const confirmed = await window.createModal.confirm(
            `Удалить «${nodes.title.firstChild.textContent.trim()}»? Это действие нельзя отменить.`,
            'Удаление конфигурации',
            'Удалить',
            'Отмена'
        );
        if (!confirmed) return;

        const result = await window.apiHelper.post(urls.delete_config, {
            config_id: Number(currentConfigId),
        });
        if (!result) return;

        delete configsData[currentConfigId];
        renderTree(result.trees);
        resetInterface();
    }

    nodes.addBtn.addEventListener('click', async () => {
        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm('Текущие изменения не сохранены. Продолжить?');
            if (!ok) return;
        }

        if (!availableDevices.length) {
            await window.createModal.alert(
                'В базе шаблонов пока нет ни одного прибора. Сначала создайте прибор в редакторе паспортов.',
                'Нет приборов'
            );
            return;
        }

        const values = await window.createModal.form({
            title:      'Создание конфигурации',
            submitText: 'Создать',
            fields: [
                {
                    key:      'device_template_id',
                    title:    'Прибор',
                    type:     'fk',
                    required: true,
                    options:  availableDevices,
                },
                {
                    key:         'name',
                    title:       'Название конфигурации',
                    type:        'text',
                    required:    true,
                    placeholder: 'Угол',
                },
            ],
        });
        if (!values) return;

        const result = await window.apiHelper.post(urls.create_config, { values });
        if (!result) return;

        const newId = String(result.object_id);
        configsData[newId] = result.config_data;

        renderTree(result.trees);
        selectConfig(newId, true);
    });
});