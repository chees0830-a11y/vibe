"""
DB 마이그레이션: ElectricityBill 테이블에 새 컬럼 추가.
기존 테이블이 있으면 ALTER TABLE로 컬럼 추가, 없으면 CREATE TABLE.
"""
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from sqlalchemy import text
from database.db_manager import engine, init_db

NEW_COLUMNS = [
    ("usage_start_date", "DATE"),
    ("usage_end_date", "DATE"),
    ("light_load_peak_kw", "FLOAT"),
    ("mid_load_peak_kw", "FLOAT"),
    ("max_load_peak_kw", "FLOAT"),
    ("light_load_fee", "INTEGER DEFAULT 0"),
    ("mid_load_fee", "INTEGER DEFAULT 0"),
    ("max_load_fee", "INTEGER DEFAULT 0"),
    ("reserve_base_fee", "INTEGER DEFAULT 0"),
    ("electricity_subtotal", "INTEGER DEFAULT 0"),
    ("rounding_adj", "INTEGER DEFAULT 0"),
    ("monthly_total", "INTEGER DEFAULT 0"),
]


def migrate():
    if not engine:
        print("[FAIL] DB 엔진 초기화 실패. .env 파일을 확인하세요.")
        return

    with engine.connect() as conn:
        # 테이블 존재 여부 확인
        result = conn.execute(text(
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'electricity_bill')"
        ))
        table_exists = result.scalar()

        if not table_exists:
            print("electricity_bill 테이블이 없습니다. 전체 스키마를 생성합니다.")
            init_db()
            print("[OK] 스키마 생성 완료.")
            return

        # 기존 컬럼 목록 조회
        result = conn.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'electricity_bill'"
        ))
        existing_columns = {row[0] for row in result}

        added = 0
        for col_name, col_type in NEW_COLUMNS:
            if col_name not in existing_columns:
                stmt = f"ALTER TABLE electricity_bill ADD COLUMN {col_name} {col_type}"
                conn.execute(text(stmt))
                print(f"  [+] {col_name} ({col_type}) 추가됨")
                added += 1
            else:
                print(f"  [=] {col_name} 이미 존재")

        conn.commit()

        if added > 0:
            print(f"\n[OK] {added}개 컬럼 추가 완료.")
        else:
            print("\n[OK] 추가할 컬럼이 없습니다. 스키마가 최신 상태입니다.")


if __name__ == "__main__":
    migrate()
