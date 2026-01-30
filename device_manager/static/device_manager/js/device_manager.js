document.addEventListener('DOMContentLoaded', function() {

    const nodes = {
        list: document.querySelector('.devices-list'),
        welcome: document.getElementById('welcomeMessage'),
        form: document.getElementById('deviceForm'),
        title: document.getElementById('device-config-form-title'),
        actions: document.querySelector('.device-actions'),
        inputs: document.querySelectorAll('.device-input'),
        csrf: document.querySelector('[name=csrfmiddlewaretoken]')
    };

    let devicesData = JSON.parse(document.getElementById('devices-data').textContent);
    let currentDevice = null;

    async function apiRequest(url, data) {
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
        }
    }

    function toggleInputs(disabled) {
        nodes.inputs.forEach(i => i.disabled = disabled);
    }

    function resetInterface() {
        currentDevice = null;
        nodes.form.style.display = 'none';
        nodes.actions.style.display = 'none';
        nodes.welcome.style.display = 'block';
        nodes.title.firstChild.textContent = "Начало работы";
        nodes.list.querySelectorAll('.device-item').forEach(d => d.classList.remove('active'));
    }

    function selectDevice(item) {
        if (!item || item.classList.contains('active')) return;

        nodes.list.querySelectorAll('.device-item').forEach(d => d.classList.remove('active'));
        item.classList.add('active');

        currentDevice = item.getAttribute('data-device-key');
        nodes.welcome.style.display = 'none';
        nodes.form.style.display = 'block';
        nodes.actions.style.display = 'flex';
        nodes.title.firstChild.textContent = "Прибор: " + currentDevice;

        toggleInputs(true);

        // Заполнение данных
        const data = devicesData[currentDevice] || {};
        nodes.inputs.forEach(input => {
            input.value = data[input.getAttribute('data-field-key')] || '';
        });
    }

    // --- ОБРАБОТЧИКИ СОБЫТИЙ ---

    // Делегирование клика (один обработчик на весь список)
    nodes.list.addEventListener('click', (e) => {
        const item = e.target.closest('.device-item');
        if (item) selectDevice(item);
    });

    document.getElementById('editDeviceBtn').addEventListener('click', () => toggleInputs(false));

    document.getElementById('saveDeviceBtn').addEventListener('click', async () => {
        if (nodes.inputs[0].disabled || !currentDevice) return;

        const updatedData = {};
        nodes.inputs.forEach(input => {
            updatedData[input.getAttribute('data-field-key')] = input.value;
        });

        const success = await apiRequest('edit-device/', {
            device_name: currentDevice,
            device_data: updatedData
        });

        if (success) {
            devicesData[currentDevice] = updatedData;
            alert('Сохранено успешно!');
            toggleInputs(true);
        }
    });

    document.getElementById('deleteDeviceBtn').addEventListener('click', async () => {
        if (!currentDevice || !confirm(`Удалить ${currentDevice}?`)) return;

        const success = await apiRequest('delete-device/', { device_name: currentDevice });

        if (success) {
            document.querySelector(`.device-item[data-device-key="${currentDevice}"]`)?.remove();
            delete devicesData[currentDevice];

            const nextDevice = nodes.list.querySelector('.device-item');
            nextDevice ? selectDevice(nextDevice) : resetInterface();
        }
    });

    document.getElementById('addDeviceBtn').addEventListener('click', () => {
        const name = prompt("Введите наименование нового прибора:", "ПНСК40-");
        if (!name || !name.trim() || devicesData[name]) {
            if (devicesData[name]) alert("Уже существует");
            return;
        }

        devicesData[name] = {};
        const listItem = document.createElement('li');
        listItem.className = 'device-item';
        listItem.setAttribute('data-device-key', name);
        listItem.innerHTML = `<span class="device-name">${name}</span>`;
        nodes.list.appendChild(listItem);

        selectDevice(listItem);
        nodes.title.firstChild.textContent = "Новый прибор: " + name;
        toggleInputs(false);
    });
});