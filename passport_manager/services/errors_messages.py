"""Единый словарь пользовательских текстов ошибок passport_manager."""

BAD_REQUEST         = "Некорректные параметры запроса"
BAD_OBJECT_TYPE     = "Неверный тип объекта"
NO_OBJECT           = "Не указан объект"
DESIGNATION_EXISTS  = "Такой децимальный номер уже существует"

COMPONENT_NOT_IN_DB = "В составе есть компонент, которого нет в базе"
DEVICE_NOT_IN_DB    = "В составе есть прибор, которого нет в базе"
MEMBERSHIP_NOT_IN_DB = "Во входимости есть прибор, которого нет в базе"
SELF_COMPOSITION    = "Прибор не может входить в состав самого себя"


def object_not_found(obj_id):
    return f"Объект с ID {obj_id} не найден"


def duplicate_pair(label):
    return f"«{label}» добавлен в состав дважды"


def cycle(sub_name, parent_name):
    return (f"Нельзя добавить «{sub_name}»: получится циклический состав "
            f"(«{parent_name}» уже входит в его состав)")