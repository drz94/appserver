document.addEventListener('DOMContentLoaded', function () {

    // =======================================================================
    // 1. DOM nodes
    // =======================================================================
    const nodes = {
        list:      document.querySelector('.devices-list'),
        welcome:   document.getElementById('welcomeMessage'),
        form:      document.getElementById('deviceForm'),
        title:     document.getElementById('device-config-form-title'),
        inputs:    document.querySelectorAll('.form-control'),
        csrf:      document.querySelector('[name=csrfmiddlewaretoken]'),
        emptyMsg:  document.getElementById('empty-list-msg'),
        actions:   document.getElementById('dynamic-actions-container'),
        editBtn:   document.getElementById('editBtn'),
        saveBtn:   document.getElementById('saveBtn'),
        deleteBtn: document.getElementById('deleteBtn'),
        addBtn:    document.getElementById('addDeviceBtn'),
    };

    // =======================================================================
    // 2. State
    // =======================================================================
    let devicesData   = JSON.parse(document.getElementById('devices-data').textContent);
    let currentDevice = null;
    let isEditMode    = false;
    let baseTitle = 'Начало работы';

    // =======================================================================
    // 3. API Helper
    // =======================================================================
    async function apiRequest(url, data) {
        document.body.style.cursor = 'wait';
        nodes.form.classList.add('loading-state');
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken':  nodes.csrf.value,
                },
                body: JSON.stringify(data),
            });
            if (!response.ok) throw new Error('Ошибка сервера');
            return true;
        } catch (err) {
            alert(err.message);
            return false;
        } finally {
            document.body.style.cursor = 'default';
            nodes.form.classList.remove('loading-state');
        }
    }
    // =======================================================================
    // 3.1 Единая синхронизация состояния кнопок действий
    // =======================================================================
    function updateActionsState() {
        const hasSelection = !!currentDevice;

        nodes.editBtn.disabled   = !hasSelection || isEditMode;
        nodes.saveBtn.disabled   = !hasSelection || !isEditMode;
        nodes.deleteBtn.disabled = !hasSelection || isEditMode;
    }
    // =======================================================================
    // 4. Edit-mode toggle
    // =======================================================================
    function toggleInputs(disabled) {
        isEditMode = !disabled;
        nodes.form.classList.toggle('edit-mode', isEditMode);

        nodes.inputs.forEach(i => i.disabled = disabled);
        nodes.form.querySelectorAll('.axis-input-radio')
            .forEach(i => i.disabled = disabled);
        nodes.form.querySelectorAll('.axis-dependent-input')
            .forEach(i => i.disabled = disabled);
        if (currentDevice && baseTitle) {
            nodes.title.firstChild.textContent = isEditMode
                ? 'Редактирование конфигурации: ' + currentDevice
                : baseTitle;
        }
        updateActionsState();
    }

    // =======================================================================
    // 5. Reset
    // =======================================================================
    function resetInterface() {
        currentDevice = null;
        baseTitle = 'Начало работы';
        nodes.form.style.display        = 'none';
        nodes.actions.style.visibility  = 'hidden';
        nodes.welcome.style.display     = 'block';
        nodes.title.firstChild.textContent = baseTitle;
        nodes.list.querySelectorAll('.list-item')
            .forEach(d => d.classList.remove('active'));

        isEditMode = false;          // сбрасываем режим
        updateActionsState();        // блокируем всё
    }

    // =======================================================================
    // 6. Select device
    // =======================================================================
    function selectDevice(item) {
        if (!item || item.classList.contains('active')) return;

        nodes.list.querySelectorAll('.list-item')
            .forEach(d => d.classList.remove('active'));
        item.classList.add('active');

        currentDevice = item.getAttribute('data-device-key');

        // вот здесь формируем базовый заголовок
        baseTitle = "Прибор: " + currentDevice;

        nodes.welcome.style.display        = 'none';
        nodes.form.style.display           = 'block';
        nodes.actions.style.visibility     = 'visible';
        nodes.title.firstChild.textContent = baseTitle;   // = "Прибор: ..."

        toggleInputs(true);   // внутри выставит заголовок по режиму (view)

        const data = devicesData[currentDevice] || {};

        // 1. Обычные текстовые поля и селекты
        nodes.inputs.forEach(input => {
            const key = input.getAttribute('data-field-key');
            input.value = data[key] || '';
        });

        // 2. Радио-кнопки (контроллеры)
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key   = group.getAttribute('data-field-key');
            const value = data[key] || 0;
            const radio = group.querySelector(`input[value="${value}"]`);
            if (radio) radio.checked = true;
        });

        // 3. Универсальная отрисовка массивов
        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key          = container.getAttribute('data-field-key');
            const controllerId = container.getAttribute('data-controlled-by');
            const controller   = document.getElementById(controllerId);

            if (controller) {
                const count = parseInt(
                    controller.querySelector('input:checked')?.value || 0,
                    10
                );
                const savedValues = data[key] || [];
                renderArrayInputs(container, count, savedValues);
            }
        });
    }

    // =======================================================================
    // 7. Выбор прибора из списка
    // =======================================================================
    nodes.list.addEventListener('click', (e) => {
        const item = e.target.closest('.list-item');
        if (item) {
            if (isEditMode && !item.classList.contains('active')) {
                if (!confirm("Изменения не сохранены. Продолжить?")) {
                    return;
                }
            }
            selectDevice(item);
        }
    });

    // =======================================================================
    // 8. EDIT DEVICE
    // =======================================================================
    nodes.editBtn.addEventListener('click', () => toggleInputs(false));

    // =======================================================================
    // 9. SAVE DEVICE
    // =======================================================================
    nodes.saveBtn.addEventListener('click', async () => {
        if (!isEditMode || !currentDevice) return;

        const updatedData = {};

        // 1. Собираем обычные текстовые поля и селекты
        nodes.inputs.forEach(input => {
            if (!input.classList.contains('axis-dependent-input')) {
                const key = input.getAttribute('data-field-key');
                updatedData[key] = input.value;
            }
        });

        // 2. Собираем радио-кнопки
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

        // 3. Собираем динамические массивы (Scale)
        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key    = container.getAttribute('data-field-key');
            const values = Array.from(container.querySelectorAll('input'))
                .map(i => i.value);
            updatedData[key] = values;
        });

        // 4. Отправка на бэкенд
        const success = await apiRequest('edit-device/', {
            device_name: currentDevice,
            device_data: updatedData,
        });

        if (success) {
            devicesData[currentDevice] = JSON.parse(JSON.stringify(updatedData));
            alert('Сохранено успешно!');
            toggleInputs(true);
        }
    });

    // =======================================================================
    // 10. DELETE DEVICE
    // =======================================================================
    nodes.deleteBtn.addEventListener('click', async () => {
        if (!currentDevice || !confirm(`Удалить ${currentDevice}?`)) return;

        const success = await apiRequest('delete-device/', {
            device_name: currentDevice,
        });

        if (success) {
            document
                .querySelector(`.list-item[data-device-key="${currentDevice}"]`)
                ?.remove();
            delete devicesData[currentDevice];

            const remainingItems = nodes.list.querySelectorAll('.list-item');

            if (remainingItems.length === 0) {
                if (nodes.emptyMsg) nodes.emptyMsg.style.display = 'block';
                resetInterface();
            } else {
                const nextDevice = nodes.list.querySelector('.list-item');
                selectDevice(nextDevice);
            }
        }
    });

    // =======================================================================
    // 11. NEW DEVICE
    // =======================================================================
    nodes.addBtn.addEventListener('click', () => {
        if (isEditMode) {
            if (!confirm("Текущие изменения прибора не сохранены. Продолжить?")) {
                return;
            }
            // сбрасываем режим редактирования, откатывая форму к сохранённым данным
            // (иначе введённые значения останутся в DOM)
            if (currentDevice) {
                // перезагружаем данные текущего прибора в форму, чтобы
                // откатить несохранённые правки
                const data = devicesData[currentDevice] || {};
                nodes.inputs.forEach(input => {
                    const key = input.getAttribute('data-field-key');
                    input.value = data[key] || '';
                });
                nodes.form.querySelectorAll('.radio-group').forEach(group => {
                    const key   = group.getAttribute('data-field-key');
                    const value = data[key] || 0;
                    const radio = group.querySelector(`input[value="${value}"]`);
                    if (radio) radio.checked = true;
                });
                document.querySelectorAll('.dynamic-array-container').forEach(container => {
                    const key          = container.getAttribute('data-field-key');
                    const controllerId = container.getAttribute('data-controlled-by');
                    const controller   = document.getElementById(controllerId);
                    if (controller) {
                        const count = parseInt(
                            controller.querySelector('input:checked')?.value || 0, 10
                        );
                        renderArrayInputs(container, count, data[key] || []);
                    }
                });
            }
            toggleInputs(true); // isEditMode = false
        }

        const name = prompt("Введите децимальный номер нового прибора:", "ПНСК.123456.123");
        const cleanName = name ? name.trim() : "";

        if (!cleanName || devicesData[cleanName]) {
            if (devicesData[cleanName]) alert("Уже существует");
            return;
        }

        // 1. Собираем структуру из формы
        const newDevice = {};
        nodes.form.querySelectorAll('[data-field-key]').forEach(el => {
            const key = el.getAttribute('data-field-key');
            if (el.classList.contains('radio-group')) {
                const firstRadio = el.querySelector('input[type="radio"]');
                const val = firstRadio ? firstRadio.value : 0;
                newDevice[key] = key.toLowerCase().includes('count')
                    ? parseInt(val, 10)
                    : val;
            } else if (el.classList.contains('dynamic-array-container')) {
                newDevice[key] = [];
            } else {
                newDevice[key] = "";
            }
        });

        // 2. Подставляем децимальный номер и сохраняем
        newDevice.DevType       = cleanName;
        devicesData[cleanName] = newDevice;

        // 3. Создаем элемент списка с новыми классами
        const listItem = document.createElement('li');
        listItem.className = 'list-item';
        listItem.setAttribute('data-device-key', cleanName);
        listItem.innerHTML = `<span class="list-item-title">${cleanName}</span>`;
        nodes.list.appendChild(listItem);

        // Сортировка
        Array.from(nodes.list.querySelectorAll('.list-item'))
            .sort((a, b) => a.textContent.trim().localeCompare(b.textContent.trim()))
            .forEach(item => nodes.list.appendChild(item));

        // 4. Загружаем прибор в форму и разблокируем поля
        selectDevice(listItem);
        toggleInputs(false);

        baseTitle = "Прибор: " + cleanName;              // ← чтобы после Save был нормальный заголовок
        nodes.title.firstChild.textContent = "Создание новой конфигурации: " + cleanName;
        if (nodes.emptyMsg) nodes.emptyMsg.style.display = 'none';
    });

    // =======================================================================
    // 12. Отрисовка полей осей
    // =======================================================================
    function renderArrayInputs(container, count, values = []) {
        if (!container) return;

        const fieldGroup = container.closest('.field-group');

        if (count === 0) {
            if (fieldGroup) fieldGroup.classList.add('hidden');
            container.innerHTML = '';
            return;
        } else {
            if (fieldGroup) fieldGroup.classList.remove('hidden');
        }

        container.innerHTML = '';
        for (let i = 0; i < count; i++) {
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'form-control axis-dependent-input';
            input.placeholder = `Ось ${i + 1}`;
            input.disabled = !isEditMode;
            input.value = values[i] || '';
            container.appendChild(input);
        }
    }

    // =======================================================================
    // 13. Переключение осей
    // =======================================================================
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

    // =======================================================================
    // 14. Предупреждение перед закрытием страницы
    // =======================================================================
    window.addEventListener('beforeunload', function (e) {
        if (isEditMode) {
            e.preventDefault();
            e.returnValue = '';
        }
    });
    // =======================================================================
    // 15. Инициализация состояния действий
    // =======================================================================
    updateActionsState();
});