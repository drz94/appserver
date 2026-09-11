from django.shortcuts import render
from production.models import DeviceTemplate  # Импортируем общую модель шаблонов

def passport_manager_home(request):
    templates = DeviceTemplate.objects.all()

    devices_tree = {}
    for t in templates:
        dev_type = t.device_type if t.device_type else "Приборы"
        if dev_type not in devices_tree:
            devices_tree[dev_type] = {} #формируем список по типам приборов
        devices_tree[dev_type][t.device_key] = {
            "name": t.name,
            "name_full": t.name_full,
            "Оптика": t.components_spec.get("Оптика", {}),
            "Сборочные_единицы": t.components_spec.get("Сборочные_единицы", {})
        }
    component_tree = { #список по платам или оптике
        "Оптика": {},
        "Сборочные единицы": {}
    }

    for t in templates:
        optics = t.components_spec.get("Оптика", {})
        for comp_type, comp_info in optics.items():
            if comp_type not in component_tree["Оптика"]:
                component_tree["Оптика"][comp_type] = {}
            
            # Особый случай для СЛД (где name_full - это список строк)
            if "name_full" in comp_info and "name" not in comp_info:
                names = comp_info["name_full"] if isinstance(comp_info["name_full"], list) else [comp_info["name_full"]]
                for name_str in names:
                    if name_str not in component_tree["Оптика"][comp_type]:
                        component_tree["Оптика"][comp_type][name_str] = {"devices": []}
                    if t.device_key not in component_tree["Оптика"][comp_type][name_str]["devices"]:
                        component_tree["Оптика"][comp_type][name_str]["devices"].append(t.device_key)
            
            #стандартные блоки с полем "name" (например, МИОМ-006)
            elif "name" in comp_info:
                c_name = comp_info["name"]
                if c_name not in component_tree["Оптика"][comp_type]:
                    component_tree["Оптика"][comp_type][c_name] = {
                        "name_full": comp_info.get("name_full", ""),
                        "devices": []
                    }
                if t.device_key not in component_tree["Оптика"][comp_type][c_name]["devices"]:
                    component_tree["Оптика"][comp_type][c_name]["devices"].append(t.device_key)

        #разбираем Сборочные единицы прибора
        units = t.components_spec.get("Сборочные_единицы", {})
        for comp_type, comp_info in units.items():
            if comp_type not in component_tree["Сборочные единицы"]:
                component_tree["Сборочные единицы"][comp_type] = {}
            
            c_name = comp_info.get("name")
            if c_name:
                if c_name not in component_tree["Сборочные единицы"][comp_type]:
                    component_tree["Сборочные единицы"][comp_type][c_name] = {
                        "name_full": comp_info.get("name_full", ""),
                        "devices": []
                    }
                if t.device_key not in component_tree["Сборочные единицы"][comp_type][c_name]["devices"]:
                    component_tree["Сборочные единицы"][comp_type][c_name]["devices"].append(t.device_key)

    data = {
        'title': 'Паспорта',
        'header': 'Редактор паспортов',
        'devices_tree': devices_tree,
        'component_tree': component_tree,
        'version': '1.0'
    }
    return render(request, 'passport_manager/passport_manager_home.html', data)