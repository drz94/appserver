DEVICE_FIELDS = {
    'DevType': {
        'label': 'Тип устройства',
        'field_type': 'CharField',
        'max_length': 50,
        'required': True,
    },
    'GyroScale': {
        'label': 'МК ВОГ',
        'field_type': 'CharField',
        'initial': '0.0',
        'required': True,
    },
    'AccScale': {
        'label': 'МК Акс',
        'field_type': 'CharField',
        'initial': '0.0',
        'required': True,
    },
    'Description': {
        'label': 'Описание',
        'field_type': 'TextArea',
        'initial': '0.0',
        'required': False,
    },
}