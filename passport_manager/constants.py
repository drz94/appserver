
CATEGORY_CHOICES = [
    ('optics', 'Оптика'),
    ('units',  'Сборочные единицы'),
]

CATEGORY_OPTICS = 'optics'
CATEGORY_UNITS  = 'units'

#код - понятное имя
CATEGORY_LABELS = {
    CATEGORY_OPTICS: 'Оптика',
    CATEGORY_UNITS:  'Сборочные единицы',
}

#понятное имя-код
CATEGORY_FROM_JSON = {
    'Оптика':            CATEGORY_OPTICS,
    'Сборочные_единицы': CATEGORY_UNITS,
}