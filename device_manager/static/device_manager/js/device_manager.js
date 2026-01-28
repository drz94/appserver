document.addEventListener('DOMContentLoaded', function() {
    let deviceItems = document.querySelectorAll('.device-item');
    const welcomeMessage = document.getElementById('welcomeMessage');
    const deviceForm = document.getElementById('deviceForm');
    const formTitle = document.getElementById('device-config-form-title');
    const inputs = document.querySelectorAll('.device-input');
    const deviceActions = document.querySelector('.device-actions');
    const devicesData = JSON.parse(document.getElementById('devices-data').textContent);

    let currentDevice = null;

    if (!window.deviceManagerLoaded) {
        window.deviceManagerLoaded = 1;
    } else {
        window.deviceManagerLoaded++;
        console.warn('Device manager script loaded multiple times:', window.deviceManagerLoaded);
    }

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

    document.getElementById('editDeviceBtn').addEventListener('click', unlockInputs);

    document.getElementById('saveDeviceBtn').addEventListener('click', function(e) {
        e.stopPropagation();
        if (inputs[0].disabled) return;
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
        })
        .then(response => {
            if (response.ok) {
                alert('Сохранено успешно!');
                let listItem = document.querySelector(`.device-item[data-device-key="${currentDevice}"]`);

                if (!listItem) {
                    listItem = addDeviceToList(currentDevice, true);
                } else {
                    deviceItems.forEach(d => d.classList.remove('active'));
                    listItem.classList.add('active');
                }
                devicesData[currentDevice] = updatedData;
                lockInputs();
            }
        });
    });

    document.getElementById('deleteDeviceBtn').addEventListener('click', function() {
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
                alert('Ошибка при удалении');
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

    // Use the ID instead of the complex selector
    const addDeviceBtn = document.getElementById('addDeviceBtn');

    addDeviceBtn.addEventListener('click', function() {
        const newName = prompt("Введите название нового прибора:");

        if (!newName || newName.trim() === "") {
            alert("Имя не может быть пустым");
            return;
        }

        if (devicesData[newName]) {
            alert("Прибор с таким именем уже существует!");
            return;
        }

        currentDevice = newName;
        deviceItems.forEach(d => d.classList.remove('active'));
        addDeviceToList(newName, true);
        devicesData[newName] = {};
        welcomeMessage.style.display = 'none';
        deviceForm.style.display = 'block';
        deviceActions.style.display = 'flex';
        formTitle.firstChild.textContent = "Новый прибор: " + newName;
        inputs.forEach(input => {
            input.value = "";
            input.disabled = false;
        });
    });

    function unlockInputs() {
        inputs.forEach(i => i.disabled = false);
    }

    function lockInputs() {
        inputs.forEach(i => i.disabled = true);
    }

    function selectDevice(item) {
        if (item.classList.contains('active')) return;
        deviceItems.forEach(d => d.classList.remove('active'));
        document.querySelectorAll('.device-item').forEach(d => d.classList.remove('active'));

        item.classList.add('active');
        currentDevice = item.getAttribute('data-device-key');

        welcomeMessage.style.display = 'none';
        deviceForm.style.display = 'block';
        deviceActions.style.display = 'flex';
        formTitle.firstChild.textContent = "Прибор: " + currentDevice;

        lockInputs();
        showDeviceData(currentDevice);
    }

    function addDeviceToList(deviceName, isActive = false) {
        const devicesList = document.querySelector('.devices-list');
        const listItem = document.createElement('li');
        listItem.className = 'device-item';
        listItem.setAttribute('data-device-key', deviceName);

        if (isActive) {
            listItem.classList.add('active');
        }

        const span = document.createElement('span');
        span.className = 'device-name';
        span.textContent = deviceName;

        listItem.appendChild(span);
        devicesList.appendChild(listItem);
        listItem.addEventListener('click', function() {
            selectDevice(this);
        });

        deviceItems = document.querySelectorAll('.device-item');
        return listItem;
    }

});