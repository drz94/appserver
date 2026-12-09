"""Единый словарь пользовательских текстов ошибок приложения production.

Формулировки правятся только здесь. Сервисы импортируют модуль как MSG
и не хранят строки у себя.
"""

# --- Параметры запроса / поиск объектов ---
BAD_SERIALS         = "Проверьте заводские номера"
BAD_REQUEST         = "Некорректные параметры запроса"
BAD_OBJECT_TYPE     = "Неверный тип объекта"
NO_OBJECT           = "Не указано изделие"
ROW_NOT_FOUND       = "Строка операции не найдена"
TEMPLATE_NOT_CHOSEN = "Выбран несуществующий шаблон изделия"

_SERIAL_ERROR_TEXTS = {
    "empty": "Укажите заводские номера",
    "chars": "Заводские номера: допустимы только цифры, запятые, дефисы и пробелы",
    "range": "Заводские номера: диапазон вида «100-102», начало не больше конца",
    "limit": "Заводские номера: слишком много изделий за один раз",
}

def serial_error(code: str) -> str:
    return _SERIAL_ERROR_TEXTS.get(code, BAD_SERIALS)

def instance_not_found(obj_id):
    return f"Изделие с ID {obj_id} не найдено"


def device_not_found(dev_id):
    return f"Прибор с ID {dev_id} не найден"


def item_not_in_db(kind, item_id):
    noun = "компонент" if kind == "component" else "прибор"
    return f"В составе есть {noun} с ID {item_id}, которого нет в базе"


# --- Заводские номера ---
BAD_SERIALS   = "Проверьте заводские номера"
SERIAL_EXISTS = "Изделие с таким заводским номером уже существует"


def serials_exist(serials):
    return ("Изделия с такими заводскими номерами уже существуют: "
            + ", ".join(serials))


# --- Состав / входимость ---
SELF_INSTALL         = "Прибор не может быть установлен сам в себя"
MULTI_INSTALL        = "Компонент не может быть одновременно установлен в несколько приборов"
MEMBERSHIP_DUPLICATE = "Дублирование прибора с одинаковым статусом в таблице входимости"
NOT_IN_TEMPLATE      = "Этот компонент не входит в состав выбранного прибора по шаблону"
INTEGRITY_CONFLICT   = "Проверьте входимость"


def duplicate_pair(label, status_label):
    return (f"{label} добавлен в таблицу дважды со статусом {status_label}. "
            "Измените статус одной из строк или удалите дубль.")


def not_in_composition(tpl_name, serial):
    return f"{tpl_name} зав. №{serial} не входит в состав этого прибора по шаблону"


def qty_exceeded(limit, tpl_name, count):
    return (f"{tpl_name} не может быть установлен более {limit}"
            f"установлено {count}")


def already_installed(kind, serial, device_name, device_serial):
    noun = "Компонент" if kind == "component" else "Прибор"
    return f"{noun} №{serial} уже установлен в {device_name} №{device_serial}"


def slot_busy(device, tpl_name, busy, limit):
    return (f"В приборе {device} уже установлено {busy} шт. {tpl_name}, ")


# --- Отметки о выполнении ---
def bad_employee(label):
    return f"Выбран несуществующий сотрудник ({label})"


def bad_date(label):
    return f"Некорректная дата ({label})"


def future_date(label):
    return f"Дата ({label}) из будущего"