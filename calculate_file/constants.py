# calculate_file/constants.py

# ============================================================
# Категории испытаний
# ============================================================
CALCULATION_CATEGORIES = {
    'stationary': {
        'label': 'На неподвижном основании',
        'subcategories': {
            'random_component_one_file':  {
                'label': 'Случайная составляющая нулевого сигнала в запуске',
                'script_name': 'test'
            },
            'random_component_multiple_files':  {
                'label': 'Случайная составляющая нулевого сигнала от запуска к запуску',
                'script_name': 'test'
            },
            'random_component_in_temp_range':  {
                'label': 'Случайная составляющая нулевого сигнала в диапазоне температур',
                'script_name': 'test'},
            'systematic_component':  {
                'label': 'Систематическая составляющая нулевого сигнала',
                'script_name': 'test'},
            'allan_variation': {
                'label': 'Вариация Аллана',
                'script_name': 'test'
            },
        },
    },
    'dynamic': {
        'label': 'На поворотном стенде',
        'subcategories': {
            'rate_full_scale': {
                'label': 'Диапазон измеряемой угловой скорости',
                'script_name': 'test'
            },
            'relative_scale_error': {
                'label': 'Cтаблильность масштабного коэффициента в диапазоне температур',
                'script_name': 'test'
            },
            'absolute_scale_error': {
                'label': 'Отклонение масштабного коэффициента от номинального значения',
                'script_name': 'test'
            },
            'noise': {
                'label': 'Спектральная плотность мощность шума',
                'script_name': 'test'
            },
            'bandwidth': {
                'label': 'Полоса пропускания по уровню 3 дБ',
                'script_name': 'test'
            },
            'absolute_misalingment': {
                'label': 'Отклонение осей чувтсвительности от посадочной плоскости прибора',
                'script_name': 'test'
            },
            'relative_misalingment': {
                'label': 'Стабильность осей чувтсвительности относительно плоскости посадочных мест',
                'script_name': 'test'
            },
        },
    },
    'other': {
        'label': 'Другое',
        'subcategories': {
            'power_consumption': {
                'label': 'Мощность. выделяемая прибором в установившемся режиме',
                'script_name': 'test'
            },
        },
    },
}
