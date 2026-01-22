document.addEventListener('DOMContentLoaded', function() {
    const deviceItems = document.querySelectorAll('.device-item'); //собираем device itemы

    deviceItems.forEach(item => { // для каждого
        item.addEventListener('click', function() {
            deviceItems.forEach(device => {
                device.classList.remove('active'); // очищаем свойство элемента
            });
            this.classList.add('active'); // делаем выбранный элемент active
            const deviceName = this.getAttribute('data-device-key');
            console.log('Selected device:', deviceName);
        });
    });
});