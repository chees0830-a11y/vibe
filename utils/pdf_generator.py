import os
import pdfkit
from datetime import datetime
import pandas as pd

def generate_report_pdf(filtered_df: pd.DataFrame, output_dir: str = "data") -> str:
    """
    전력비 DataFrame을 심플한 HTML 기반 보고서로 변환하여 PDF로 저장
    """
    if filtered_df.empty:
        raise ValueError("출력할 데이터가 없습니다.")

    # wkhtmltopdf 경로 설정 (Windows 환경 권장, 설치 필요)
    # config = pdfkit.configuration(wkhtmltopdf='C:\\Program Files\\wkhtmltopdf\\bin\\wkhtmltopdf.exe')
    # 아래는 기본 설정(path 에 wkhtmltopdf가 등록되어 있을 경우)
    
    out_dir_path = os.path.abspath(output_dir)
    os.makedirs(out_dir_path, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_name = f"Electricity_Report_{timestamp}.pdf"
    file_path = os.path.join(out_dir_path, file_name)
    
    # HTML Template 구성
    total_amt = filtered_df['total_amount'].sum()
    total_usage = filtered_df['total_usage'].sum()
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="ko">
    <head>
        <meta charset="UTF-8">
        <title>전력비 결산 보고서</title>
        <style>
            body {{ font-family: 'Malgun Gothic', sans-serif; margin: 40px; color: #333; }}
            h1 {{ color: #1F4E79; border-bottom: 2px solid #1F4E79; padding-bottom: 10px; }}
            h2 {{ color: #153A5B; margin-top: 30px; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 20px; font-size: 12px; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: right; }}
            th {{ background-color: #f2f2f2; text-align: center; color: #333; }}
            .kpi-container {{ display: flex; justify-content: space-between; margin-bottom: 30px; }}
            .kpi-box {{ background: #f8f9fa; padding: 20px; border-radius: 5px; width: 45%; text-align: center; }}
            .kpi-value {{ font-size: 24px; font-weight: bold; color: #1F4E79; }}
        </style>
    </head>
    <body>
        <h1>전력비 결산 보고서</h1>
        <p>생성일시: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        
        <div class="kpi-container">
            <div class="kpi-box">
                <div>총 청구 금액</div>
                <div class="kpi-value">₩ {total_amt:,.0f}</div>
            </div>
            <div class="kpi-box">
                <div>총 전력 사용량</div>
                <div class="kpi-value">{total_usage:,.0f} kWh</div>
            </div>
        </div>
        
        <h2>상세 내역</h2>
        {filtered_df[['building_name', 'billing_month', 'total_amount', 'total_usage', 'base_fee', 'usage_fee']].to_html(index=False, border=0)}
        
        <div style="margin-top: 50px; font-size: 10px; color: #999; text-align: center;">
            본 보고서는 Electricity Bill Master 시스템에 의해 자동 생성되었습니다.
        </div>
    </body>
    </html>
    """;
    
    try:
        # pdfkit.from_string(html_content, file_path, configuration=config)
        pdfkit.from_string(html_content, file_path)
        return file_path
    except Exception as e:
        print(f"PDF 생성 실패: wkhtmltopdf가 설치되어 있는지 확인하세요. 에러: {e}")
        # PDF 생성이 실패하더라도 HTML 형태로 임시 저장해줄 수 있음
        html_path = file_path.replace(".pdf", ".html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_content)
        return html_path
