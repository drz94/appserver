"""
Декларативное описание полей форм паспортов.

Единственный источник истины для:
  - какие поля показывать в шапке
  - их типов (string / enum / integer / date / fk)
  - источников данных для enum/fk
"""


def common_passport_fields(target):
    """
    Поля, общие для прибора и компонента.
    target: 'DeviceTemplate' | 'ComponentTemplate' —
    куда сохранять designation / short_name.
    """
    return [
        {
            "key": "designation",
            "type": "string",
            "required": True,
            "unique": True,
            "target": target,
            "placeholder": "ПНСК.402137.014-02",
        },
        {
            "key": "short_name",
            "type": "string",
            "target": target,
            "placeholder": "ПНСК40-014-02" if target == "DeviceTemplate" else "БЦО-123",
        },
        {
            "key": "version",
            "type": "integer",
            "min": 1,
            "target": "PassportTemplate",
        },
        {
            "key": "created_by_id",
            "type": "fk",
            "source": "employees_technologist",
            "target": "PassportTemplate",
        },
        {
            "key": "created_at",
            "type": "date",
            "target": "PassportTemplate",
        },
        {
            "key": "updated_by_id",
            "type": "fk",
            "source": "employees_all",
            "target": "PassportTemplate",
        },
        {
            "key": "updated_at",
            "type": "date",
            "target": "PassportTemplate",
        },
    ]


def device_meta_fields():
    return [
        {
            "key": "category",
            "type": "enum",
            "source": "DEVICE_CATEGORY_CHOICES",
            "target": "DeviceTemplate",
            "affects": {
                "field": "subcategory",
                "source_map": "DEVICE_SUBCATEGORIES_BY_CATEGORY",
            },
        },
        {
            "key": "subcategory",
            "type": "enum",
            "source": "DEVICE_SUBCATEGORY_CHOICES",
            "target": "DeviceTemplate",
            "depends_on": "category",
        },
        {
            "key": "denotation",
            "type": "string",
            "target": "DeviceTemplate",
            "placeholder": "ОИУС501",
        },
        *common_passport_fields(target="DeviceTemplate"),
    ]


def component_meta_fields():
    return [
        {
            "key": "category",
            "type": "enum",
            "source": "COMPONENT_CATEGORY_CHOICES",
            "target": "ComponentTemplate",
            "affects": {
                "field": "subcategory",
                "source_map": "COMPONENT_SUBCATEGORIES_BY_CATEGORY",
            },
        },
        {
            "key": "subcategory",
            "type": "enum",
            "source": "COMPONENT_SUBCATEGORY_CHOICES",
            "target": "ComponentTemplate",
            "depends_on": "category",
        },
        *common_passport_fields(target="ComponentTemplate"),
    ]
    
    
"""
key	    Имя поля в JSON, который ходит между фронтом и бэком. По нему JS находит input (data-key), а Python — значение в meta.	"designation"
title	Подпись в форме (label над input).	"Децимальный номер"
type	Тип поля — определяет, какой HTML-элемент рендерить и как приводить значение.	"string", "enum", "integer", "date", "fk"
target	В какую модель писать значение. У нас две: DeviceTemplate/ComponentTemplate (поля объекта) и PassportTemplate (поля паспорта).	"PassportTemplate"

required	Поле обязательное. В UI — звёздочка, в JS — валидация перед сохранением.	"required": True у designation
unique	    Значение должно быть уникальным. В UI — подсказка, на бэке — IntegrityError от БД.	"unique": True у designation
placeholder	Подсказка в пустом input.	"ПНСК.402137.014-02"
min	        Минимальное значение (для integer).	"min": 1 у version
source	    Имя источника данных для enum/fk. Резолвится в views.py через SOURCES.	"DEVICE_CATEGORY_CHOICES"
affects	    Каскад: изменение этого поля фильтрует options другого поля.	у category компонента
depends_on	Обратная сторона каскада: options этого поля зависят от другого.	у subcategory

_by_id добавляется из-за foregn_key в бд

affects нужен JS, чтобы при change на category перерисовать subcategory. depends_on нужен Python, чтобы при сохранении/валидации знать порядок применения (сначала category, потом subcategory). Можно было бы обойтись одним, но два явных ключа читаются лучше, чем магия «найди поле, у которого affects.field == мой key».
Подпись (title) НЕ дублируется: берётся из verbose_name модели
через views.enrich_fields(). Если нужна другая подпись в форме —
можно задать "title" явно (override).
"""