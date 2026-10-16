pip install django
pip install django-jsonform

sqlite https://www.sqlite.org/download.html

Проект "appserver" содержит 3 приложения:
-main
-Device_manager
-Report_viewer
-Calculate_file
-file_browser

Device_manager

В левую панель ("devices-panel") транслируются заголовки из json-файла "data/devices.json", это сделано тегами {% for %} в templates/device_manager_home.html файле. В панель справа ("config-panel") транслируется содержимое данного заголовка, выполняется showDeviceData из static/device_manager/js/device_manager.js. Изначально поля недоступны для редактирования. Чтобы сделать элементы config-panel доступными для редактирования, надо нажать на кнопку "редактировать" у активного элемента в панели справа.

HTML
title - название вкладки

operations — список операций с галочками (done).

parameters — таблица параметров с headers + rows (там «Фактич.» пустая, технолог заполнит).

inner_components — номера ИОЭ и ПР (можно заполнять вручную, или автоматически, когда появятся отдельные экземпляры).

production — «что есть и что сделано» (цех)

ComponentInstance         — реальная железка-компонент
DeviceInstance            — реальный прибор
Passport                  — заполненный паспорт железки
PassportRow               — строка паспорта с фактом и подписью

passport_manager — «что бывает» (технолог)
text

DeviceTemplate            — чертёж прибора: из чего состоит
ComponentTemplate         — справочник типов компонентов
PassportTemplate          — скелет паспорта: какие операции делать
PassportTemplateRow       — строка скелета: одна операция