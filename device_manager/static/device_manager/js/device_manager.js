document.addEventListener('DOMContentLoaded', function() {
    const deviceItems = document.querySelectorAll('.device-item'); //собираем device itemы
    const welcomeMessage = document.getElementById('welcomeMessage');
    const deviceForm = document.getElementById('deviceForm');
    const formTitle = document.getElementById('device-config-form-title');

    deviceItems.forEach(item => { // для каждого
        item.addEventListener('click', function() {
            deviceItems.forEach(device => {
                device.classList.remove('active'); // очищаем свойство элемента
            });
            this.classList.add('active'); // делаем выбранный элемент active
            const deviceName = this.getAttribute('data-device-key');
            console.log('Selected device:', deviceName);
            welcomeMessage.style.display = 'none';//скрыть приветствие
            deviceForm.style.display = 'block';
            formTitle.textContent = "Конфигурация прибора " + deviceName;

        });
    });
});