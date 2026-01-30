document.addEventListener('DOMContentLoaded', function() {

    const nodes = {
        list: document.querySelector('.devices-list'),
        welcome: document.getElementById('welcomeMessage'),
        form: document.getElementById('deviceForm'),
        title: document.getElementById('device-config-form-title'),
        actions: document.querySelector('.device-actions'),
        inputs: document.querySelectorAll('.device-input'),
        csrf: document.querySelector('[name=csrfmiddlewaretoken]'),
        emptyMsg: document.getElementById('empty-list-msg')
    };

    let devicesData = JSON.parse(document.getElementById('devices-data').textContent);
    let currentDevice = null;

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
        nodes.inputs.forEach(i => i.disabled = disabled);
        nodes.form.querySelectorAll('.device-input-radio').forEach(r => r.disabled = disabled);
    }
// -------------Helper
    function resetInterface() {
        currentDevice = null;
        nodes.form.style.display = 'none';
        nodes.actions.style.display = 'none';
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
        nodes.actions.style.display = 'flex';
        nodes.title.firstChild.textContent = "Прибор: " + currentDevice;

        toggleInputs(true);

        const data = devicesData[currentDevice] || {};

        nodes.inputs.forEach(input => {
            input.value = data[input.getAttribute('data-field-key')] || '';
        });

        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key = group.getAttribute('data-field-key');
            const value = data[key];
            const radio = group.querySelector(`input[value="${value}"]`);
            if (radio) radio.checked = true;
            else {
                group.querySelectorAll('input').forEach(r => r.checked = false);
            }
        });
    }
// -------------makes selected device in list active
    nodes.list.addEventListener('click', (e) => {
        const item = e.target.closest('.device-item');
        if (item) selectDevice(item);
    });
// -------------EDIT DEVICE
    document.getElementById('editDeviceBtn').addEventListener('click', () => toggleInputs(false));
// -------------SAVE DEVICE
    document.getElementById('saveDeviceBtn').addEventListener('click', async (e) => {
        if (nodes.inputs[0].disabled || !currentDevice) return;

        const updatedData = {};
        nodes.inputs.forEach(input => {
            updatedData[input.getAttribute('data-field-key')] = input.value;
        });
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const key = group.getAttribute('data-field-key');
            const selected = group.querySelector('input:checked');
            if (selected) {
                updatedData[key] = selected.value;
            }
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
// -------------DELETE DEVICE
    document.getElementById('deleteDeviceBtn').addEventListener('click', async () => {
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
        //sorting on the go
        Array.from(nodes.list.querySelectorAll('.device-item'))
        .sort((a, b) => a.textContent.trim().localeCompare(b.textContent.trim()))
        .forEach(item => nodes.list.appendChild(item));
        selectDevice(listItem);
        nodes.title.firstChild.textContent = "Новый прибор: " + name;
        toggleInputs(false);
        nodes.inputs.forEach(input => input.value = "");
        nodes.form.querySelectorAll('.radio-group').forEach(group => {
            const firstRadio = group.querySelector('input[type="radio"]');
            if (firstRadio) {
                firstRadio.checked = true;
            }
        });
        if (nodes.emptyMsg) nodes.emptyMsg.style.display = 'none';
    });
});