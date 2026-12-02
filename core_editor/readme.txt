# core_editor

Общее ядро (движок) для страниц-редакторов с архитектурой **«дерево слева + форма справа»** (используется в `passport_manager`, `configuration_manager` и др.).

## Зачем нужен этот слой

`core_editor` ничего не знает о конкретных моделях Django (`DeviceTemplate`, `PassportTemplate`, `DeviceCalculationConfig`). Он берёт на себя типовую механику, чтобы в приложениях не дублировался код:

* парсинг JSON-запросов и маппинг исключений в HTTP-коды;
* сборка дерева навигации произвольной вложенности;
* ленивая загрузка и кэширование справочников для выпадающих списков;
* приведение типов и валидация полей по декларативной схеме;
* атомарная перезапись дочерних строк-таблиц.

**Правило зависимости:** `core_editor` не должен импортировать ничего из конкретных приложений (`passport_manager`, `configuration_manager`). Только приложения импортируют `core_editor`.

---

## Состав модулей

### 1. `exceptions.py` и `http.py` — HTTP-слой и доменные ошибки
Сервисы приложения не возвращают `JsonResponse`, а кидают исключения из `core_editor.exceptions`. Декоратор `@handle_errors` во `views.py` сам превращает их в JSON-ответ нужного статуса, а неизвестные ошибки логирует и отдаёт как `500` без утечки трейсбека клиенту.

* `ValidationError` → HTTP `400`
* `NotFoundError` → HTTP `404`
* `ConflictError` → HTTP `409`

**Пример во `views.py`:**
```python
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from core_editor.http import handle_errors, json_body
from my_app.services import my_service

@handle_errors
@require_POST
def save_item(request):
    body = json_body(request)  # вернёт dict или кинет ValidationError
    result = my_service.update(body)
    return JsonResponse({"success": True, **result})
```

---

### 2. `tree.py` — Сборка дерева навигации
Превращает любой плоский список или `QuerySet` в структуру узлов для фронтенда (`create-tree.js`). Сортировку нужно делать до вызова `build_tree`.

**Контракт узла:**
* Ветка: `{"type": "branch", "title": "...", "children": [...]}`
* Лист: `{"type": "leaf", "id": 42, "title": "..."}`
* Корень дополнительно содержит `"empty_message"` для пустого состояния.

**Пример:**
```python
from core_editor.tree import build_tree

tree = build_tree(
    items,
    key_fn=lambda obj: (obj.category, obj.device_name),  # уровни вложенности
    title_fn=lambda obj: obj.name,                       # название листа
    empty_message="Записи не найдены",
)
```

---

### 3. `sources.py` — Кэшируемые справочники (FK / Enum)
Лениво собирает списки формата `[{"value": id, "label": "Название"}, ...]` для селектов на фронте. Кэширует результат на `ttl` секунд (по умолчанию 60).

**Пример:**
```python
from core_editor.sources import build_sources, clear_cache

REGISTRY = {
    "devices": lambda: [{"value": d.id, "label": d.name} for d in Device.objects.all()],
}

def get_sources():
    return build_sources(REGISTRY, ttl=60)

# В сигналах post_save / post_delete можно сбросить кэш:
# clear_cache()
```

---

### 4. `schema.py` — Работа со схемой полей
Приводит сырые значения с фронтенда к типам Python (`integer`, `fk`, `date`, `text`), проверяет обязательность и `maxLength`, записывает атрибуты в модель.

* `extract_values(fields, obj, related_obj=None)` — читает поля из модели в `dict` для фронта.
* `validate_required(fields, values)` — проверяет `required: True`.
* `apply_fields(target, values, fields)` — приводит типы и делает `setattr` для полей с `target in (None, "self")` (не вызывает `.save()`).

---

### 5. `rows.py` — Перезапись строк-таблиц
Универсальная замена дочерних строк при сохранении документа (например, строк операций паспорта). Вызывать строго внутри `transaction.atomic()`.

```python
from django.db import transaction
from core_editor.rows import replace_rows

with transaction.atomic():
    replace_rows(
        parent=template_obj,
        rows_data=body.get("rows", []),
        row_model=TemplateRow,
        row_fields=["order", "operation", "norm"],
        template_fk="template",
        require_keys=("operation",),
    )
```

### 6. `relations.py` — Таблицы связей «Состав»/«Входимость»
Построители схем и сериализаторы для смешанных таблиц связей, которые на фронтенде
рендерит `window.createRelationsTable.render()` (`main/static/main/js/create-relations-table.js`).
Строка связи хранит составное значение `"<kind>:<id>"` (kind — `'component'` | `'device'`),
поэтому одна таблица может смешивать разные типы объектов (например, приборы и компоненты).

* `composition_relation_schema(title, empty_text, cat_options, subcat_options, extra_columns=None, **ui)`
  — схема таблицы: каскад «Категория → Подкатегория → Наименование» + опциональные
  доп. столбцы (кол-во, статус). Остальные `ui`-параметры (`readonly`, `allowDuplicates`, ...)
  прокидываются в схему как есть.
* `serialize_composition_item(kind, obj, qty=None)` — строка состава из шаблона/экземпляра.
* `attach_parent_category(subcat_choices, by_category_map)` — добавляет ключ `category`
  в опции подкатегорий для каскадной фильтрации.

---

## Чек-лист: как подключить новое приложение

1. Создайте в приложении папку `services/` с файлами:
   * `sources.py` — опишите словарь `REGISTRY` и вызовите `build_sources()`.
   * `tree.py` — отсортируйте `QuerySet` и вызовите `build_tree()`.
   * `_service.py` — бизнес-логика (`create`, `update`, `delete`), кидающая `ValidationError` / `NotFoundError`.
2. В `views.py` оставьте только маршрутизацию: `@handle_errors`, `@require_POST`, `json_body(request)` и вызов функций из `services/`.
3. В шаблоне передайте дерево через `{{ tree_root|json_script:"tree-root" }}` и отрисуйте через `window.createTree.render()`.
