document.addEventListener('DOMContentLoaded', function() {
    const deviceItems = document.querySelectorAll('.device-item'); //собираем device itemы
    const welcomeMessage = document.getElementById('welcomeMessage');
    const deviceForm = document.getElementById('deviceForm');
    const formTitle = document.getElementById('device-config-form-title');

    const devicesData = JSON.parse(document.getElementById('devices-data').textContent);
    const schemaData = JSON.parse(document.getElementById('devices-schema').textContent);

    deviceItems.forEach(item => {
        item.addEventListener('click', function() {
            if (this.classList.contains('active')) {
                return;
            }
            deviceItems.forEach(device => {
                device.classList.remove('active');
            });
            this.classList.add('active');
            const deviceName = this.getAttribute('data-device-key');
            welcomeMessage.style.display = 'none';
            deviceForm.style.display = 'block';
            formTitle.textContent = "Конфигурация прибора " + deviceName;
            showDeviceData(deviceName);
        });
    });
    function showDeviceData(deviceName) {
        const data = devicesData[deviceName];
        const inputs = document.querySelectorAll('.device-input');
        console.log(inputs)

        if (!data) {
            console.error("Данные для прибора не найдены:", deviceName);
            return;
        }

        inputs.forEach(input => {
            const key = input.getAttribute('data-field-key');
            input.value = data[key] !== undefined ? data[key] : '';
        });
    }

});