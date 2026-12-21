"""Декларативное описание полей формы конфигурации прибора."""


def config_meta_fields():
    return [
        {
            "key": "DevType",
            "title": "Децимальный номер",
            "type": "string",
            "readonly": True,
        },
        {
            "key": "ConfigName",
            "title": "Название конфигурации",
            "type": "string",
            "required": True,
            "placeholder": "Угол",
        },
        {
            "key": "GyroAxesCount",
            "title": "Количество осей ВОГ",
            "type": "radio",
            "valueType": "integer",
            "id": "gyro_axes_cnt",
            "default": 1,
            "options": [1, 3, 4],
        },
        {
            "key": "AccAxesCount",
            "title": "Количество осей Акс",
            "type": "radio",
            "valueType": "integer",
            "id": "acc_axes_cnt",
            "default": 0,
            "options": [0, 1, 3],
        },
        {
            "key": "GyroScale",
            "title": "МК угловой скорости",
            "type": "dynamic_array",
            "valueType": "number",
            "controlled_by": "gyro_axes_cnt",
            "itemPlaceholder": "1E-4",
        },
        {
            "key": "AccScale",
            "title": "МК ускорения",
            "type": "dynamic_array",
            "valueType": "number",
            "controlled_by": "acc_axes_cnt",
            "itemPlaceholder": "1E-4",
        },
        {
            "key": "Description",
            "title": "Описание",
            "type": "string",
            "placeholder": "Описание конфигурации",
        },
    ]