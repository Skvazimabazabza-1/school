import requests
import os

# Токен Яндекс.Диска
YANDEX_DISK_TOKEN = os.environ.get("YANDEX_DISK_TOKEN", "y0__xDo1ejABhjblgMgr8ek6xT0N1yRgkT9l_OLaTYIDPPD5wSscA")
BASE_PATH = "/TelegramBotData"

def upload_file(local_path, remote_name):
    """Загрузка файла на Яндекс.Диск"""
    url = "https://cloud-api.yandex.net/v1/disk/resources/upload"
    headers = {"Authorization": f"OAuth {YANDEX_DISK_TOKEN}"}
    params = {"path": f"{BASE_PATH}/{remote_name}", "overwrite": "true"}
    
    try:
        resp = requests.get(url, headers=headers, params=params)
        resp.raise_for_status()
        href = resp.json()["href"]
        with open(local_path, "rb") as f:
            upload_resp = requests.put(href, files={"file": f})
            upload_resp.raise_for_status()
        print(f"✅ Загружено на Яндекс.Диск: {remote_name}")
    except Exception as e:
        print(f"❌ Ошибка загрузки {remote_name}: {e}")
