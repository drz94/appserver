document.addEventListener('DOMContentLoaded', function () {
    const urls = JSON.parse(document.getElementById('cm-urls').textContent);

    // =======================================================================
    // 1. DOM nodes & State
    // =======================================================================
    const nodes = {
        treePanel: document.querySelector('.sidebar-panel'),
        welcome:   document.getElementById('welcomeMessage'),
        form:      document.getElementById('deviceForm'),
        title:     document.getElementById('device-config-form-title'),
        inputs:    document.querySelectorAll('.form-control'),
        addBtn:    document.getElementById('addDeviceBtn'),
    };

    let configsData      = JSON.parse(document.getElementById('configs-data').textContent);
    let availableDevices = JSON.parse(document.getElementById('available-devices').textContent);
    let currentConfigId  = null;
    let baseTitle        = 'Начало работы';

    // =======================================================================
    // 2. Панель кнопок действий (Edit / Save / Delete)
    // =======================================================================
    const actionsCtrl = window.actionButtons.init({
        onEdit: (editMode) => {
            const disabled = !editMode;
            nodes.form.classList.toggle('edit-mode', editMode);

            nodes.inputs.forEach(input => {
                // Децимальный номер (DevType) привязан к шаблону прибора — его не редактируем
                if (input.getAttribute('data-field-key') === 'DevType') {
                    input.disabled = true;
                } else {
                    input.disabled = disabled;
                }
            });

            nodes.form.querySelectorAll('.axis-input-radio')
                .forEach(i => i.disabled = disabled);
            nodes.form.querySelectorAll('.axis-dependent-input')
                .forEach(i => i.disabled = disabled);

            if (currentConfigId && baseTitle) {
                nodes.title.firstChild.textContent = editMode
                    ? 'Редактирование: ' + baseTitle
                    : baseTitle;
            }
        },
        onSave:   handleSave,
        onDelete: handleDelete,
    });

    function resetInterface() {
        currentConfigId = null;
        baseTitle       = 'Начало работы';

        nodes.form.style.display           = 'none';
        nodes.welcome.style.display        = 'flex';
        nodes.title.firstChild.textContent = baseTitle;
        nodes.treePanel.querySelectorAll('.tree-leaf')
            .forEach(d => d.classList.remove('active'));

        actionsCtrl.setSelection(false);
    }

    // =======================================================================
    // 3. Выбор конфигурации в дереве
    // =======================================================================
    function selectConfig(configId, editMode = false) {
        const idStr = String(configId);
        const data  = configsData[idStr];
        if (!data) return;

        currentConfigId = idStr;
        const cfgName   = data.ConfigName || 'Основная';
        const devType   = data.DevType    || '';
        baseTitle       = `Конфигурация ${cfgName} [${devType}]`;

        window.createTree.highlight('device', idStr, {
            panelSelector: '.sidebar-panel',
            scroll:        true,
        });

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.title.firstChild.textContent = baseTitle;

        // 1. Заполняем обычные поля
        nodes.inputs.forEach(input => {
            const key = input.getAttribute('data-field-key');
            input.value = data[key] ?? '';
        });

        // 2. Выставляем радио-кнопки осей
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key   = group.getAttribute('data-field-key');
            const value = data[key] ?? 0;
            const radio = group.querySelector(`input[value="${value}"]`);
            if (radio) radio.checked = true;
        });

        // 3. Отрисовываем текстовые поля осей
        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key          = container.getAttribute('data-field-key');
            const controllerId = container.getAttribute('data-controlled-by');
            const controller   = document.getElementById(controllerId);

            if (controller) {
                const count = parseInt(
                    controller.querySelector('input:checked')?.value || 0,
                    10
                );
                renderArrayInputs(container, count, data[key] || [], editMode);
            }
        });

        actionsCtrl.setSelection(true);
        actionsCtrl.setEditMode(editMode);
    }

    nodes.treePanel.addEventListener('click', async (e) => {
        const item = e.target.closest('.tree-leaf');
        if (!item || item.classList.contains('active')) return;

        if (actionsCtrl.isEditMode) {
            const ok = await window.createModal.confirm('Изменения не сохранены. Продолжить?');
            if (!ok) return;
        }
        selectConfig(item.dataset.id, false);
    });

    // =======================================================================
    // 4. Сохранение и удаление
    // =======================================================================
    async function handleSave() {
        if (!actionsCtrl.isEditMode || !currentConfigId) return;

        const updatedData = {};

        nodes.inputs.forEach(input => {
            if (!input.classList.contains('axis-dependent-input')) {
                const key = input.getAttribute('data-field-key');
                updatedData[key] = input.value;
            }
        });

        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key      = group.getAttribute('data-field-key');
            const selected = group.querySelector('input:checked');
            if (selected) {
                const isInteger = key.toLowerCase().includes('cnt');
                updatedData[key] = isInteger
                    ? parseInt(selected.value, 10)
                    : selected.value;
            }
        });

        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key = container.getAttribute('data-field-key');
            updatedData[key] = Array.from(container.querySelectorAll('input'))
                .map(i => i.value);
        });

        const result = await window.actionButtons.apiRequest(urls.edit_config, {
            method: 'POST',
            body: JSON.stringify({
                config_id:   Number(currentConfigId),
                device_data: updatedData,
            }),
        });
        if (!result) return;

        // Обновляем локальный кеш (сохраняя имя конфигурации)
        const existingName     = configsData[currentConfigId]?.ConfigName || 'Основная';
        updatedData.ConfigName = updatedData.ConfigName || existingName;
        configsData[currentConfigId] = JSON.parse(JSON.stringify(updatedData));

        if (result.trees) {
            window.createTree.render(result.trees, ['devices']);
            window.createTree.highlight('device', currentConfigId, {
                panelSelector: '.sidebar-panel',
                scroll:        false,
            });
        }

        actionsCtrl.setEditMode(false);
        await window.createModal.alert('Сохранено успешно!', 'Готово');
    }

    async function handleDelete() {
        if (!currentConfigId) return;

        const confirmed = await window.createModal.confirm(
            `Удалить ${baseTitle}?`,
            'Удаление конфигурации',
            'Удалить',
            'Отмена'
        );
        if (!confirmed) return;

        const result = await window.actionButtons.apiRequest(urls.delete_config, {
            method: 'POST',
            body: JSON.stringify({
                config_id: Number(currentConfigId),
            }),
        });
        if (!result) return;

        delete configsData[currentConfigId];

        if (result.trees) {
            window.createTree.render(result.trees, ['devices']);
        }
        resetInterface();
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
    // 5. Создание новой конфигурации через модалку
    // =======================================================================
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
                    placeholder: 'Например: Основная',
                },
            ],
        });
        if (!values) return;

        const result = await window.actionButtons.apiRequest(urls.create_config, {
            method: 'POST',
            body: JSON.stringify({ values }),
        });
        if (!result) return;

        const newId        = String(result.object_id);
        configsData[newId] = result.config_data;

        if (result.trees) {
            window.createTree.render(result.trees, ['devices']);
        }
        selectConfig(newId, true);
    });

    // =======================================================================
    // 6. Отрисовка и переключение полей осей
    // =======================================================================
    function renderArrayInputs(container, count, values = [], forceEditMode = null) {
        if (!container) return;

        const fieldGroup = container.closest('.field-group');

        if (count === 0) {
            if (fieldGroup) fieldGroup.classList.add('hidden');
            container.innerHTML = '';
            return;
        }

        if (fieldGroup) fieldGroup.classList.remove('hidden');

        const disabled = forceEditMode !== null
            ? !forceEditMode
            : !actionsCtrl.isEditMode;

        container.innerHTML = '';
        for (let i = 0; i < count; i++) {
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'form-control axis-dependent-input';
            input.placeholder = `Ось ${i + 1}`;
            input.disabled = disabled;
            input.value = values[i] || '';
            container.appendChild(input);
        }
    }

    nodes.form.addEventListener('change', (e) => {
        const radioGroup = e.target.closest('.radio-group');
        if (radioGroup) {
            const count = parseInt(e.target.value, 10);
            const dependentContainer = document.querySelector(
                `[data-controlled-by="${radioGroup.id}"]`
            );

            if (dependentContainer) {
                const currentValues = Array.from(
                    dependentContainer.querySelectorAll('input')
                ).map(i => i.value);
                renderArrayInputs(dependentContainer, count, currentValues);
            }
        }
    });
});