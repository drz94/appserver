document.addEventListener('DOMContentLoaded', function() {
    const deviceItems = document.querySelectorAll('.device-item');
    const welcomeMessage = document.getElementById('welcomeMessage');
    const deviceForm = document.getElementById('deviceForm');
    const formTitle = document.getElementById('device-config-form-title');
    const inputs = document.querySelectorAll('.device-input');
    const deviceActions = document.querySelector('.device-actions'); // Блок с кнопками
    const devicesData = JSON.parse(document.getElementById('devices-data').textContent);

    let currentDevice = null;
    deviceItems.forEach(item => {
        item.addEventListener('click', function() {
            if (this.classList.contains('active')) return;

            deviceItems.forEach(d => d.classList.remove('active'));
            this.classList.add('active');
            currentDevice = this.getAttribute('data-device-key');
            welcomeMessage.style.display = 'none';
            deviceForm.style.display = 'block';
            deviceActions.style.display = 'flex';
            formTitle.firstChild.textContent = "Прибор: " + currentDevice;
            lockInputs();
            showDeviceData(currentDevice);
        });
    });

    document.querySelector('.action-btn img[alt="И"]').parentElement.addEventListener('click', unlockInputs);
    document.querySelector('.action-btn img[alt="С"]').parentElement.addEventListener('click', function(e) {
        if (inputs[0].disabled) return; //Если не в режиме редактирования - выходим
        if (!currentDevice) return;
        const updatedData = {};
        inputs.forEach(input => {
            updatedData[input.getAttribute('data-field-key')] = input.value;
        });

        const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        fetch('edit-device/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken,
            },
            body: JSON.stringify({
                device_name: currentDevice,
                device_data: updatedData
            })
        })//fetch
        .then(response => {
            if (response.ok) {
                alert('Сохранено успешно!');
                devicesData[currentDevice] = updatedData;
                lockInputs();
            }
        });//response
    });//click
    document.querySelector('.action-btn img[alt="У"]').parentElement.addEventListener('click', function() {
        if (!currentDevice) return;
        if (!confirm(`Вы уверены, что хотите удалить ${currentDevice}?`)) return;
            const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        fetch('delete-device/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrftoken,
            },
            body: JSON.stringify({
                device_name: currentDevice
            })
        })
        .then(response => {
            if (response.ok) {
                const listItem = document.querySelector(`.device-item[data-device-key="${currentDevice}"]`);
                if (listItem) listItem.remove();
                delete devicesData[currentDevice];
                deviceForm.style.display = 'none';
                deviceActions.style.display = 'none';
                welcomeMessage.style.display = 'block';
                formTitle.firstChild.textContent = "Начало работы";
                currentDevice = null;
                alert('Удалено');
            } else {
                alert('Ошибка сервера при удалении');
            }
        });

    });
    function showDeviceData(deviceName) {
        const data = devicesData[deviceName];
        if (!data) return;
        inputs.forEach(input => {
            input.value = data[input.getAttribute('data-field-key')] || '';
        });
    }

    function unlockInputs() { inputs.forEach(i => i.disabled = false); }
    function lockInputs() { inputs.forEach(i => i.disabled = true); }
});