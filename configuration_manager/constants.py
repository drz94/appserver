"""Справочники configuration_manager: типы данных, названия выходов, каналы.

Ключи хранятся в БД (settings / DeviceSspConfig.packet) — менять их нельзя.
*_TYPES   — список пар (key, label) для Django choices, как DOC_TYPE_CHOICES
            в passport_manager.
*_OPTIONS — [{"value", "label"}] для фронта: createTable/createForm читают
            opt.value и opt.label, список пар даёт undefined в каждом пункте.
"""

# ============================================================
# Типы данных
# ============================================================
DATA_TYPES = {
    "uint":   "Беззнаковый, 4 байта",
    "int":    "Знаковый, 4 байта",
    "short":  "Знаковый, 2 байта",
    "ushort": "Беззнаковый, 2 байта",
    "char":   "Знаковый, 1 байт",
    "uchar":  "Беззнаковый, 1 байт",
    "float":  "С плавающей точкой, 4 байта",
}
DATA_TYPES = [(key, label) for key, label in DATA_TYPES.items()]

# ============================================================
# Названия выходов
# ============================================================
OUTPUT_TYPES = {
    "header":  "Заголовок",
    "rate":    "Угловая скорость",
    "angle":   "Угол",
    "temp":    "Температура",
    "counter": "Счётчик",
    "crc":     "Контрольная сумма",
    "status":  "Статус-слово",
}
OUTPUT_TYPES = [(key, label) for key, label in OUTPUT_TYPES.items()]

# ============================================================
# Каналы
# ============================================================
CHANNELS_TYPES = {
    "X":    "X",
    "Y":    "Y",
    "Z":    "Z",
    "none": "Неопределено",
}
CHANNELS_TYPES = [(key, label) for key, label in CHANNELS_TYPES.items()]


# ============================================================
# Формат для фронта (общий с sources.build_sources)
# ============================================================
def _options(choices):
    """[(key, label), ...] → [{"value": key, "label": label}, ...]."""
    return [{"value": key, "label": label} for key, label in choices]


DATA_TYPE_OPTIONS   = _options(DATA_TYPES)
OUTPUT_TYPE_OPTIONS = _options(OUTPUT_TYPES)
CHANNEL_OPTIONS     = _options(CHANNELS_TYPES)