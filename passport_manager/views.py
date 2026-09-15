from django.shortcuts import render
from passport_manager.models import DeviceTemplate
from passport_manager.constants import CATEGORY_FROM_JSON

def passport_manager_home(request):
    templates = DeviceTemplate.objects.all()

    devices_tree = {}
    component_tree = {"Оптика": {}, "Сборочные единицы": {}}

    for t in templates:
        dev_type = t.get_device_type_display()or "Приборы"
        devices_tree.setdefault(dev_type, {})

        categories = {}
        for raw_cat, code in CATEGORY_FROM_JSON.items():
            categories[raw_cat] = t.components_spec.get(raw_cat, {})

        devices_tree[dev_type][t.device_key] = {
            "name": t.name,
            "name_full": t.name_full,
            "categories": categories,
        }

        # Наполняем component_tree (режим «по узлам») — цикл по categories, а не grouped
        for cat_name, comps in categories.items():
            for comp_type, comp_info in comps.items():
                bucket = component_tree[cat_name].setdefault(comp_type, {})

                # имя компонента может быть в 'name' (строка) или 'name_full' (строка/список)
                names = []
                if 'name' in comp_info and comp_info['name']:
                    names = [comp_info['name']]
                elif 'name_full' in comp_info:
                    raw = comp_info['name_full']
                    names = raw if isinstance(raw, list) else [raw]

                for nm in names:
                    entry = bucket.setdefault(
                        nm,
                        {"name_full": comp_info.get("name_full", ""), "devices": []}
                    )
                    if t.device_key not in entry["devices"]:
                        entry["devices"].append(t.device_key)

    data = {
        'title': 'Паспорта',
        'devices_tree': devices_tree,
        'component_tree': component_tree,
        'version': '1.0',
    }
    return render(request, 'passport_manager/passport_manager_home.html', data)