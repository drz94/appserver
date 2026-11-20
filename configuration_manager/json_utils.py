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

