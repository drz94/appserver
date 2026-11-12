document.addEventListener('DOMContentLoaded', function() {

    const nodes = {
        list: document.querySelector('.devices-list'),
        welcome: document.getElementById('welcomeMessage'),
        form: document.getElementById('deviceForm'),
        title: document.getElementById('device-config-form-title'),
        inputs: document.querySelectorAll('.device-input'),
        csrf: document.querySelector('[name=csrfmiddlewaretoken]'),
        emptyMsg: document.getElementById('empty-list-msg'),
        actions: document.getElementById('dynamic-actions-container'),
        editBtn: document.getElementById('editBtn'),
        saveBtn: document.getElementById('saveBtn'),
        deleteBtn: document.getElementById('deleteBtn'),
    };

    let devicesData = JSON.parse(document.getElementById('devices-data').textContent);
    let currentDevice = null;
    let isEditMode = false; 

    async function apiRequest(url, data) {
        document.body.style.cursor = 'wait';
        nodes.form.classList.add('loading-state');
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': nodes.csrf.value,
                },
                body: JSON.stringify(data)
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

    function toggleInputs(disabled) {
        isEditMode = !disabled;
        nodes.form.classList.toggle('edit-mode', isEditMode);
        nodes.inputs.forEach(i => i.disabled = disabled);
        nodes.form.querySelectorAll('.axis-input-radio').forEach(i => i.disabled = disabled);
        nodes.form.querySelectorAll('.axis-dependent-input').forEach(i => i.disabled = disabled);
        
        nodes.editBtn.disabled = !disabled; 
        nodes.saveBtn.disabled = disabled;
    }
// -------------Helper
    function resetInterface() {
        currentDevice = null;
        nodes.form.style.display = 'none';
        nodes.actions.style.visibility = 'hidden';
        nodes.welcome.style.display = 'block';
        nodes.title.firstChild.textContent = "Начало работы";
        nodes.list.querySelectorAll('.device-item').forEach(d => d.classList.remove('active'));
    }
// -------------HELPER select device
    function selectDevice(item) {
        if (!item || item.classList.contains('active')) return;

        nodes.list.querySelectorAll('.device-item').forEach(d => d.classList.remove('active'));
        item.classList.add('active');

        currentDevice = item.getAttribute('data-device-key');
        nodes.welcome.style.display = 'none';
        nodes.form.style.display = 'block';
        nodes.actions.style.visibility = 'visible';
        nodes.title.firstChild.textContent = "Прибор: " + currentDevice;

        toggleInputs(true);

        const data = devicesData[currentDevice] || {};

        // 1. Обычные текстовые поля
        nodes.inputs.forEach(input => {
            const key = input.getAttribute('data-field-key');
            input.value = data[key] || '';
        });

        // 2. Радио-кнопки (контроллеры)
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key = group.getAttribute('data-field-key');
            const value = data[key] || 0;
            const radio = group.querySelector(`input[value="${value}"]`);
            if (radio) radio.checked = true;
        });

        // 3. УНИВЕРСАЛЬНАЯ ОТРИСОВКА МАССИВОВ
        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key = container.getAttribute('data-field-key');
            const controllerId = container.getAttribute('data-controlled-by');
            const controller = document.getElementById(controllerId);

            if (controller) {
                // Узнаем текущее число из радио-кнопок
                const count = parseInt(controller.querySelector('input:checked')?.value || 0);
                const savedValues = data[key] || [];
                
                // Вызываем вашу функцию отрисовки
                renderArrayInputs(container, count, savedValues);
            }
        });
    }
// -------------makes selected device in list active
    nodes.list.addEventListener('click', (e) => {
        const item = e.target.closest('.device-item');
        if (item) {
            // ДОБАВЛЯЕМ ПРОВЕРКУ:
            if (isEditMode && !item.classList.contains('active')) {
                if (!confirm("Изменения не сохранены. Продолжить?")) {
                    return;
                }
            }
            selectDevice(item);
        }
    });
// -------------EDIT DEVICE
    nodes.editBtn.addEventListener('click', () => toggleInputs(false));
// -------------SAVE DEVICE
    nodes.saveBtn.addEventListener('click', async (e) => {
        if (!isEditMode || !currentDevice) return;

        const updatedData = {};

        // 1. Собираем обычные текстовые поля (строки)
        // Фильтруем, чтобы не брать вложенные инпуты из динамических контейнеров
        nodes.inputs.forEach(input => {
            if (!input.classList.contains('axis-dependent-input')) {
                const key = input.getAttribute('data-field-key');
                updatedData[key] = input.value;
            }
        });

        // 2. Собираем радио-кнопки (Приводим к Integer для соответствия схеме)
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key = group.getAttribute('data-field-key');
            const selected = group.querySelector('input:checked');
            if (selected) {
                // Если ключ содержит "Count", сохраняем как число
                const isInteger = key.toLowerCase().includes('count');
                updatedData[key] = isInteger ? parseInt(selected.value, 10) : selected.value;
            }
        });

        // 3. Собираем динамические массивы (Scale)
        document.querySelectorAll('.dynamic-array-container').forEach(container => {
            const key = container.getAttribute('data-field-key');
            // Собираем значения всех вложенных инпутов в настоящий массив
            const values = Array.from(container.querySelectorAll('input')).map(i => i.value);
            updatedData[key] = values; 
        });

        // 4. Отправка на бэкенд
        const success = await apiRequest('edit-device/', {
            device_name: currentDevice,
            device_data: updatedData
        });

        if (success) {
            // Обновляем локальное хранилище данных
            devicesData[currentDevice] = JSON.parse(JSON.stringify(updatedData)); 
            alert('Сохранено успешно!');
            toggleInputs(true); // Блокируем поля после сохранения
        }
    });
// -------------DELETE DEVICE
    nodes.deleteBtn.addEventListener('click', async () => {
        if (!currentDevice || !confirm(`Удалить ${currentDevice}?`)) return;

        const success = await apiRequest('delete-device/', { device_name: currentDevice });

        if (success) {
            document.querySelector(`.device-item[data-device-key="${currentDevice}"]`)?.remove();
            delete devicesData[currentDevice];
            const remainingItems = nodes.list.querySelectorAll('.device-item');

            if (remainingItems.length === 0) {
                if (nodes.emptyMsg) nodes.emptyMsg.style.display = 'block';
                resetInterface();
            } else {
                const nextDevice = nodes.list.querySelector('.device-item');
                selectDevice(nextDevice);
            }
        }
    });
// -------------NEW DEVICE
    document.getElementById('addDeviceBtn').addEventListener('click', () => {
        if (isEditMode) {
            if (!confirm("Текущие изменения прибора не сохранены. Продолжить?")) {
                return; // Если отмена — прерываем создание нового прибора
            }
        }
        const name = prompt("Введите децимальный номер нового прибора:", "ПНСК.123456.123");
        const cleanName = name ? name.trim() : "";

        if (!cleanName || devicesData[cleanName]) {
            if (devicesData[cleanName]) alert("Уже существует");
            return;
        }

        // --- 1. Собираем структуру из формы ---
        const newDevice = {};
        nodes.form.querySelectorAll('[data-field-key]').forEach(el => {
            const key = el.getAttribute('data-field-key');
            if (el.classList.contains('radio-group')) {
                const firstRadio = el.querySelector('input[type="radio"]');
                const val = firstRadio ? firstRadio.value : 0;
                newDevice[key] = key.toLowerCase().includes('count') ? parseInt(val, 10) : val;
            } else if (el.classList.contains('dynamic-array-container')) {
                newDevice[key] = [];
            } else {
                newDevice[key] = "";
            }
        });

        // --- 2. Подставляем децимальный номер и сохраняем ---
        newDevice.DevType = cleanName;
        devicesData[cleanName] = newDevice;

        // --- 3. Создаем элемент списка ---
        const listItem = document.createElement('li');
        listItem.className = 'device-item';
        listItem.setAttribute('data-device-key', cleanName);
        listItem.innerHTML = `<span class="device-name">${cleanName}</span>`;
        nodes.list.appendChild(listItem);

        // Сортировка
        Array.from(nodes.list.querySelectorAll('.device-item'))
            .sort((a, b) => a.textContent.trim().localeCompare(b.textContent.trim()))
            .forEach(item => nodes.list.appendChild(item));

        // --- 4. Загружаем прибор в форму (самое важное) ---
        // selectDevice сама почистит поля и нарисует нужное кол-во осей (1, 3 или 0)
        selectDevice(listItem); 
        
        // Разблокируем поля для ввода данных
        toggleInputs(false);

        // Обновляем заголовок
        nodes.title.firstChild.textContent = "Новый прибор: " + name;
        if (nodes.emptyMsg) nodes.emptyMsg.style.display = 'none';
    });
     //--------------------отрисовка объектов зависящих от количества осей
    function renderArrayInputs(container, count, values = []) {
        if (!container) return;

        const fieldGroup = container.closest('.field-group');
        
        // Если осей 0 — скрываем всё поле целиком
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
            input.className = 'device-input axis-dependent-input';
            input.placeholder = `Ось ${i + 1}`;
            input.disabled = !isEditMode;
            input.value = values[i] || '';
            container.appendChild(input);
        }
    }
    // ищет зависимый контейнер по атрибуту data-controlled-by, что делает его независимым от имен
    nodes.form.addEventListener('change', (e) => {
        const radioGroup = e.target.closest('.radio-group');
        if (radioGroup) {
            const count = parseInt(e.target.value);
            const dependentContainer = document.querySelector(`[data-controlled-by="${radioGroup.id}"]`);
            if (dependentContainer) {
                // При ручном переключении осей передаем пустой массив (или текущие значения)
                const currentValues = Array.from(dependentContainer.querySelectorAll('input')).map(i => i.value);
                renderArrayInputs(dependentContainer, count, currentValues);
            }
        }
        // Предупреждение при попытке покинуть страницу или обновить её
    window.addEventListener('beforeunload', function (e) {
        if (isEditMode) {
            e.preventDefault();
            return 'У вас есть несохраненные изменения. Вы уверены, что хотите уйти?';
        }
    });
    });
});