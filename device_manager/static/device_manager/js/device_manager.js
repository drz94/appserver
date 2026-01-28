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
        console.log("Нажали сохранить")
        const updatedData = {};
        inputs.forEach(input => {
            updatedData[input.getAttribute('data-field-key')] = input.value;
        });

        const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]').value;

        fetch('update-device/', {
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
                devicesData[currentDevice] = updatedData;
                lockInputs();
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