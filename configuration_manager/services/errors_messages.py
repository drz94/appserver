"""Единый словарь пользовательских текстов ошибок configuration_manager."""

BAD_REQUEST     = "Некорректные параметры запроса"
BAD_OBJECT_TYPE = "Неверный тип объекта"
NO_OBJECT       = "Не указан объект"
NAME_REQUIRED   = "Укажите название конфигурации"
CREATE_REQUIRED = "Выберите прибор и укажите название"


def config_not_found(config_id):
    return f"Конфигурация с ID {config_id} не найдена"


def device_not_found(device_id):
    return f"Прибор с ID {device_id} не найден"


def name_exists(name):
    return f"Конфигурация {name} у этого прибора уже есть"


def required_cell(table, column, row):
    return f"{table}: строка {row} — заполните {column}"


def bad_int(table, column, row):
    return f"{table}: строка {row} — {column} должно быть целым числом"


def bad_number(table, column, row):
    return f"{table}: строка {row} — {column} должно быть числом (например, 1E-4)"


def bad_number_item(title, index, value):
    return f"{title}, элемент {index}: {value} не является числом (например, 1E-4)"


def bad_option(table, column, row, value):
    return f"{table}: строка {row} — недопустимое значение {value} в {column}"


def bad_option_value(title, value):
    return f"«{title}»: недопустимое значение {value}"