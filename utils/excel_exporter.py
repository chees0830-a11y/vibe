"""
수집된 전력비 데이터를 엑셀 파일로 내보내기.
기존 수작업 엑셀과 동일한 22개 항목 포맷.
"""
import os
import sys
from datetime import datetime
from io import BytesIO

import pandas as pd

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# 엑셀 컬럼 순서 및 한글 헤더 매핑
EXCEL_COLUMNS = [
    ("building_name", "건물명"),
    ("customer_number", "고객번호"),
    ("billing_month", "청구년월"),
    ("usage_start_date", "사용기간(시작)"),
    ("usage_end_date", "사용기간(종료)"),
    ("total_usage", "당월사용량(kWh)"),
    ("light_load_peak_kw", "심야(경부하) Peak(kW)"),
    ("mid_load_peak_kw", "주간(중간부하) Peak(kW)"),
    ("max_load_peak_kw", "저녁(최대부하) Peak(kW)"),
    ("base_fee", "기본요금"),
    ("reserve_base_fee", "예비기본요금"),
    ("light_load_fee", "심야(경부하) 요금"),
    ("mid_load_fee", "주간(중간부하) 요금"),
    ("max_load_fee", "저녁(최대부하) 요금"),
    ("usage_fee", "전력량요금"),
    ("climate_env_fee", "기후환경요금"),
    ("fuel_adj_fee", "연료비조정액"),
    ("power_factor_fee", "역률요금"),
    ("electricity_subtotal", "전기요금계"),
    ("vat", "부가가치세"),
    ("fund", "전력기금"),
    ("rounding_adj", "원단위절사"),
    ("monthly_total", "당월요금계"),
    ("total_amount", "청구금액"),
]


def export_to_excel_bytes(df: pd.DataFrame) -> BytesIO:
    """
    DataFrame을 엑셀 바이트 스트림으로 변환.
    Streamlit의 st.download_button에서 직접 사용 가능.
    """
    col_keys = [c[0] for c in EXCEL_COLUMNS]
    col_names = {c[0]: c[1] for c in EXCEL_COLUMNS}

    # 존재하는 컬럼만 선택
    available = [k for k in col_keys if k in df.columns]
    export_df = df[available].copy()
    export_df.rename(columns=col_names, inplace=True)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        export_df.to_excel(writer, index=False, sheet_name='전력비 데이터')

        # 컬럼 너비 자동 조정
        ws = writer.sheets['전력비 데이터']
        for i, col in enumerate(export_df.columns, 1):
            max_len = max(
                len(str(col)),
                export_df[col].astype(str).str.len().max() if len(export_df) > 0 else 0
            )
            ws.column_dimensions[chr(64 + i) if i <= 26 else 'A'].width = min(max_len + 4, 30)

    buffer.seek(0)
    return buffer


def export_to_excel_file(df: pd.DataFrame, output_dir: str = "data") -> str:
    """
    DataFrame을 엑셀 파일로 저장하고 파일 경로 반환.
    """
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"electricity_data_{timestamp}.xlsx"
    filepath = os.path.join(output_dir, filename)

    buffer = export_to_excel_bytes(df)
    with open(filepath, "wb") as f:
        f.write(buffer.getvalue())

    return filepath
