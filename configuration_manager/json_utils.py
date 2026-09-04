import json
import os
from django.conf import settings
#путь к json файлу
JSON_DEVICES_FILE_PATH = os.path.join(os.path.dirname(__file__), 'data', 'devices.json')
JSON_SCHEMA_FILE_PATH = os.path.join(os.path.dirname(__file__), 'data', 'schema.json')

def read_from_url(body):
    return json.loads(body)
def read_schema():
    """считываем содержимое файла data/schema.json как json string"""
    try:
        with open(JSON_SCHEMA_FILE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        # Не нашли файл - возвращаем пустой словарь
        return {}

def read_devices():
    """считываем содержимое файла data/devices.json как словарь"""
    try:
        with open(JSON_DEVICES_FILE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        #Не нашли файл - возвращаем пустой словарь
        return {}

def write_devices(devices):
    """Создание новой конфигурации прибора"""
    with open(JSON_DEVICES_FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump(devices, f, ensure_ascii=False, indent=4, sort_keys=True)

def get_device(device_name):
    """Забрать конфигурацтю по имени"""
    devices = read_devices()
    return devices.get(device_name)

def save_device(device_name, device_data):
    """Сохранить или изменить конфигурацию"""
    devices = read_devices()
    devices[device_name] = device_data
    write_devices(devices)

def delete_device(device_name):
    """Удалить кофигурацию"""
    devices = read_devices()
    if device_name in devices:
        del devices[device_name]
        write_devices(devices)
        return True
    return False