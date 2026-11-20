# configuration_manager

Редактор расчётных конфигураций приборов (`DeviceCalculationConfig`). Построен поверх общего ядра `core_editor` по паттерну **«дерево слева + форма справа»**.

## Зависимости

* **`core_editor`** — движок дерева, кэш справочников, парсинг JSON и обработка HTTP-ошибок.
* **`passport_manager`** — источник шаблонов приборов (`DeviceTemplate`), к которым привязываются конфигурации.

---

## Структура приложения

```text
configuration_manager/
├── models.py               # Модель DeviceCalculationConfig (FK на DeviceTemplate + JSONField settings)
├── json_utils.py           # Чтение JSON-схемы настроек с диска
├── views.py                # Тонкий HTTP-слой (рендер страницы и 3 POST-эндпоинта)
├── urls.py                 # Маршруты
├── services/
│   ├── profile.py          # CONFIG_PROFILE: схема, дефолтные значения, сериализация
│   ├── tree.py             # Сборка дерева Категория → Прибор → Конфигурация
│   ├── sources.py          # Кэшированный список приборов для модалки создания
│   ├── selectors.py        # Словарь всех конфигураций для мгновенного открытия в JS
│   └── config_service.py   # Бизнес-логика: create, update, delete и валидация settings
├── templates/configuration_manager/
│   └── configuration_manager_home.html
└── static/configuration_manager/
    ├── css/configuration_manager.css
    └── js/configuration_manager.js
```

---

## Как устроен поток данных

### 1. Первичная загрузка страницы (`GET`)
Вьюха `configuration_manager_home` собирает начальное состояние и передаёт его в шаблон через теги `json_script`:

| Ключ в шаблоне | Источник в Python | Назначение на фронте |
| :--- | :--- | :--- |
| `tree-root` | `services.tree.configs_tree()` | Дерево навигации (`branch` / `leaf`) для левой панели |
| `configs-data` | `services.selectors.configs_map()` | Словарь `{id: settings}` — позволяет переключаться между конфигурациями без лишних GET-запросов |
| `available-devices` | `services.sources.get_sources()` | Список приборов для выпадающего списка в модалке создания |
| `devices-schema` | `CONFIG_PROFILE.properties()` | JSON-схема полей для рендера формы |

### 2. Работа с JSON-схемой (`services/profile.py`)
Вся специфика хранения настроек инкапсулирована в `CONFIG_PROFILE`:
* **`ConfigName`** хранится в отдельном поле модели `cfg.name`, но при сериализации отдаётся на фронт внутри общего словаря настроек (а при сохранении — вырезается обратно в `cfg.name`).
* **`DevType`** жёстко берётся из `device_template.designation` — поменять тип прибора у существующей конфигурации через форму нельзя.
* Остальные ключи валидируются по схеме в `config_service._validate_settings()`: лишние поля отбрасываются, а вместо `None` подставляются значения по умолчанию из схемы (`default_for`).

### 3. Создание, изменение и удаление (`POST`)
Все мутирующие операции идут через обёртки `core_editor.http` (`@handle_errors`, `json_body`):

1. **`create_config`** → `config_service.create(body)`
   Проверяет уникальность пары `(device_template, name)`, создаёт запись с дефолтными настройками из `CONFIG_PROFILE.default_settings()` и возвращает `{object_id, config_data, trees}`.
2. **`edit_config`** → `config_service.update(body)`
   Обновляет `name` и `settings`, возвращает обновлённое дерево `{trees}`.
3. **`delete_config`** → `config_service.delete(body)`
   Удаляет конфигурацию (шаблон прибора в `passport_manager` не затрагивается) и возвращает `{trees}`.

---

## Интеграция с фронтендом (`create-tree.js`)

В `configuration_manager.js` дерево инициализируется и обновляется в едином формате `branch/leaf`:

```javascript
window.createTree.render(treeRoot, [
    { containerId: 'tab-devices', objType: 'device' },
]);
```

* При пустой базе `configs_tree()` передаёт `empty_message: "Конфигурации не найдены"`, и `create-tree.js` автоматически выводит заглушку `<div class="welcome-message">`.
* После любого `POST`-запроса (`create`, `edit`, `delete`) бэкенд возвращает актуальный `result.trees`, и фронтенд перерисовывает левую панель без перезагрузки страницы, сохраняя состояние открытых папок (`openState`).
