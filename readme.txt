pip install django
pip install django-jsonform

Проект "appserver" содержит 3 приложения:
-main
-Device_manager
-Report_viewer
-Calculate_file
-file_browser

Device_manager

В левую панель ("devices-panel") транслируются заголовки из json-файла "data/devices.json", это сделано тегами {% for %} в templates/device_manager_home.html файле. В панель справа ("config-panel") транслируется содержимое данного заголовка, выполняется showDeviceData из static/device_manager/js/device_manager.js. Изначально поля недоступны для редактирования. Чтобы сделать элементы config-panel доступными для редактирования, надо нажать на кнопку "редактировать" у активного элемента в панели справа.

В views contents
title = название на вкладке (краткое)
header = название на заголовке в странице
version - подпишется внизу в footer