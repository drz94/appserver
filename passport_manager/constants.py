CATEGORY_CHOICES = [
    ('optics', 'Оптика'),
    ('units',  'Сборочные единицы'),
]

CATEGORY_OPTICS = 'optics'
CATEGORY_UNITS  = 'units'

CATEGORY_LABELS = {
    CATEGORY_OPTICS: 'Оптика',
    CATEGORY_UNITS:  'Сборочные единицы',
}


COMPONENT_TYPE_CHOICES = [
    # Оптика
    ('miom',  'МИОМ'),
    ('spool', 'Катушка'),
    # Сборочные единицы
    ('bco',   'БЦО'),
    ('uft',   'УФТ'),
]

COMPONENT_TYPE_CATEGORY = {
    'miom':  CATEGORY_OPTICS,
    'spool': CATEGORY_OPTICS,
    'bco':   CATEGORY_UNITS,
    'uft':   CATEGORY_UNITS,
}


COMPONENT_TYPES_BY_CATEGORY = {
    CATEGORY_OPTICS: [
        ('miom',  'МИОМ'),
        ('spool', 'Катушка'),
    ],
    CATEGORY_UNITS: [
        ('bco',   'БЦО'),
        ('uft',   'УФТ'),
    ],
}


DEVICE_TYPE_CHOICES = [
    ('1axis', 'Одноосники'),
    ('3axis', 'Трёхосники'),
    ('IMU',   'БЧЭ'),
    ('VOBIS', 'ВОБИС'),
    ('INS',   'БИНС'),
]

DEVICE_TYPE_LABELS = dict(DEVICE_TYPE_CHOICES)