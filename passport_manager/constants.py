# passport_manager/constants.py

# ============================================================
# Категории и подкатегории приборов
# ============================================================
DEVICE_CATEGORIES = {
    'devices': {
        'label': 'Приборы',
        'subcategories': {
            '1axis':  {'label': 'ОИУС',  'genitive': 'одноосного измерителя угловой скорости'},
            '3axis':  {'label': 'ТИУС',  'genitive': 'трёхосного измерителя угловой скорости'},
            'IMU':    {'label': 'БЧЭ',   'genitive': 'блока чувствительных элементов'},
            'VOBIS':  {'label': 'ВОБИС', 'genitive': 'волоконно-оптического блока измерителя скорости'},
            'INS':    {'label': 'БИНС',  'genitive': 'бесплатформенной инерциальной навигационной системы'},
        },
    },
    'other': {
        'label': 'Другое',
        'subcategories': {
            'interferometer': {'label': 'Интерферометр', 'genitive': 'интерферометра'},
        },
    },
}
OPERATION_NAMES_FOR_PASSPORT = ["Комплектование", "Размагничивание", "Промывка",
                   "Сборка", "Электромонтаж", "Сварка",
                   "Проверка", "Регулировка", "Вибрация", "Маркирование"
                   "Контроль БТК", "Герметизация", "Термоциклирование", "Гибка"]
# ============================================================
# Категории и подкатегории компонентов
# ============================================================
COMPONENT_CATEGORIES = {
    'optics': {
        'label':    'Оптика',
        'genitive': 'оптики',
        'subcategories': {
            'miom':  {'label': 'МИОМ',    'genitive': 'МИОМ'},
            'spool': {'label': 'Катушка', 'genitive': 'катушки'},
        },
    },
    'units': {
        'label':    'Сборочные единицы',
        'genitive': 'сборочных единиц',
        'subcategories': {
            'bco': {'label': 'БЦО', 'genitive': 'блока цифровой обработки'},
            'uft': {'label': 'УФТ', 'genitive': 'усилителя фототока'},
        },
    },
}

# ============================================================
# Производные (генерируются, не пишутся руками)
# ============================================================
def _choices(categories):
    """[(code, label), ...] — для выпадающего списка категорий."""
    return [(code, data['label']) for code, data in categories.items()]

def _sub_choices(categories):
    """Плоский список подкатегорий (для choices= в модели)."""
    out = {}
    for cat in categories.values():
        for code, data in cat['subcategories'].items():
            out[code] = data['label']
    return list(out.items())

def _subs_by_category(categories):
    """{category_code: [(sub_code, label), ...]} — для каскада в JS."""
    return {
        cat_code: [(sub_code, sub['label']) for sub_code, sub in cat['subcategories'].items()]
        for cat_code, cat in categories.items()
    }

DEVICE_CATEGORY_CHOICES              = _choices(DEVICE_CATEGORIES)
DEVICE_SUBCATEGORY_CHOICES           = _sub_choices(DEVICE_CATEGORIES)
DEVICE_SUBCATEGORIES_BY_CATEGORY     = _subs_by_category(DEVICE_CATEGORIES)

COMPONENT_CATEGORY_CHOICES           = _choices(COMPONENT_CATEGORIES)
COMPONENT_SUBCATEGORY_CHOICES        = _sub_choices(COMPONENT_CATEGORIES)
COMPONENT_SUBCATEGORIES_BY_CATEGORY  = _subs_by_category(COMPONENT_CATEGORIES)

# ============================================================
# Алиасы для обратной совместимости (удалить после переезда)
# ============================================================
CATEGORY_CHOICES               = COMPONENT_CATEGORY_CHOICES
CATEGORY_OPTICS                = 'optics'
CATEGORY_UNITS                 = 'units'
CATEGORY_LABELS                = {c: d['label'] for c, d in COMPONENT_CATEGORIES.items()}
COMPONENT_TYPE_CHOICES         = COMPONENT_SUBCATEGORY_CHOICES
COMPONENT_TYPE_CATEGORY        = {
    sub: cat
    for cat, data in COMPONENT_CATEGORIES.items()
    for sub in data['subcategories']
}
COMPONENT_TYPES_BY_CATEGORY    = COMPONENT_SUBCATEGORIES_BY_CATEGORY
DEVICE_TYPE_CHOICES            = DEVICE_SUBCATEGORY_CHOICES
DEVICE_TYPE_LABELS             = {c: d['label'] for c, d in DEVICE_CATEGORIES['devices']['subcategories'].items()}