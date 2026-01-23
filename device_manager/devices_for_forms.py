from django import forms

DEVICE_FIELDS = {
    'DevType': {
        'label': 'Тип устройства',
        'field_type': 'CharField',
        'initial': '000',
        'max_length': 50,
        'required': True,
    },
    'GyroScale': {
        'label': 'МК ВОГ',
        'field_type': 'CharField',
        'initial': '0.0',
        'max_length': 50,
        'required': True,
    },
    'AccScale': {
        'label': 'МК Акс',
        'field_type': 'CharField',
        'initial': '0.0',
        'max_length': 50,
        'required': True,
    },
    'Description': {
        'label': 'Описание',
        'field_type': forms.Textarea,
        'initial': '0.0',
        'max_length': 1000,
        'required': False,
    },
}