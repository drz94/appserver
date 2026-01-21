DEVICE_FIELDS = {
    'DevType': {
        'label': 'Тип устройства',
        'field_type': 'CharField',
        'initial': '000',
        'required': True,
    },
    'GyroScale': {
        'label': 'Gyro Scale',
        'field_type': 'CharField',
        'initial': '0.0',
        'required': True,
    },
    'AccScale': {
        'label': 'Acc Scale',
        'field_type': 'CharField',
        'initial': '0.0',
        'required': True,
    },
    'TemperatureScale': {  # Add new field here
        'label': 'Temperature Scale',
        'field_type': 'CharField',
        'initial': '0.0',
        'required': False,
    },
}

FIELD_GROUPS = {
    'Основные параметры': ['dev_type', 'serial_number'],
    'Коэффициенты датчиков': ['gyro_scale', 'acc_scale', 'temperature_scale'],
    'Дополнительно': ['description'],
}