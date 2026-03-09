import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent  # config.py는 프로젝트 루트에 위치
CONFIG_DIR = BASE_DIR / 'config'
DATA_DIR = BASE_DIR / 'data'
DATA_DIR.mkdir(exist_ok=True)

# Database Config
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_NAME = os.getenv('DB_NAME', 'electricity_bill')

# Construct Database URL
DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# AI Config
SOLAR_PRO2_API_KEY = os.getenv('SOLAR_PRO2_API_KEY', '')

# Chrome Config
CHROME_USER_DATA_DIR = os.getenv('CHROME_USER_DATA_DIR', '')
CHROME_PROFILE_NAME = os.getenv('CHROME_PROFILE_NAME', 'Default')

# Load target buildings list
def get_target_buildings() -> list[dict]:
    buildings_path = CONFIG_DIR / 'buildings.json'
    if buildings_path.exists():
        with open(buildings_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # buildings.json이 배열([...])인 경우와 객체({"buildings":[...]}) 형태 모두 지원
        raw_list = data if isinstance(data, list) else data.get('buildings', [])

        # JSON의 한국어 키를 내부 영문 필드명으로 정규화
        normalized = []
        for b in raw_list:
            normalized.append({
                "building_id": f"B{str(b.get('순번', 0)).zfill(3)}",
                "name": b.get('건물명') or b.get('name', ''),
                "customer_number": b.get('고객번호') or b.get('customer_number', ''),
                "contract_type": b.get('계약종별') or b.get('contract_type', ''),
                "address": b.get('주소', ''),
            })
        return normalized
    return []

TARGET_BUILDINGS = get_target_buildings()
