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
            'pult': {'label': 'Пульт', 'genitive': 'пульта'},
        },
    },
}
OPERATION_NAMES_FOR_PASSPORT = ["Комплектование", "Размагничивание", "Промывка",
                   "Сборка", "Электромонтаж", "Сварка",
                   "Проверка", "Регулировка", "Вибрация", "Маркирование",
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

# Типы документов для вложений.
# Ключ — стабильное машинное значение: хранится в БД и используется в коде,
# label — что видит пользователь. Ключи пишем один раз, choices выводим из словаря.
DOC_TYPES = {
    "drawing":  "Сборочный чертёж",
    "scheme":   "Схема",
    "spec":     "Спецификация",
    "log":      "Формуляр",
    "passport": "Паспорт",
    "protocol": "Протокол",
    "letter":   "Письмо",
    "solution": "Техническое решение",
    "bom":      "Перечень элементов",
    "act":      "Акт",
    "program":  "Программа",
    "PO":       "Конфигурационные данные",
    "other":    "Другое",
}
DOC_TYPE_CHOICES = [(key, label) for key, label in DOC_TYPES.items()]