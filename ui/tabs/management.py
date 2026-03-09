import streamlit as st
import pandas as pd
from datetime import datetime

import os
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(os.path.dirname(current_dir))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from database.db_manager import Session
from database.models import CrawlLog
from scraper.crawl_engine import CrawlEngine

def fetch_crawl_logs():
    """DB에서 수집 이력 로드"""
    session = Session()
    try:
        logs = session.query(CrawlLog).order_by(CrawlLog.created_at.desc()).limit(50).all()
        data = []
        for log in logs:
            data.append({
                "수집일시": log.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "대상월": log.target_month,
                "상태": log.status,
                "대상건물수": log.total_buildings,
                "성공": log.success_count,
                "실패": log.fail_count,
                "비고": log.error_message if log.error_message else "-"
            })
        return pd.DataFrame(data)
    except Exception as e:
        st.error(f"이력 로딩 실패: {e}")
        return pd.DataFrame()
    finally:
        session.close()

def render_management_tab():
    st.header("⚙️ 데이터 수집 및 관리")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("새로운 데이터 수집")

        # STEP 1: Chrome 실행 안내
        st.markdown("#### STEP 1: Chrome 실행 (최초 1회)")
        st.info(
            "아래 버튼을 눌러 Chrome을 실행한 후, **한전:ON 로그인(통신사 인증 포함)** 을 완료해 주세요.\n\n"
            "로그인 완료 후 Chrome 창을 **닫지 말고** 바로 STEP 2를 진행하세요."
        )
        if st.button("🌐 Chrome 실행 (디버그 모드)", width='stretch'):
            import subprocess, shutil
            chrome_path = shutil.which("chrome") or shutil.which("google-chrome")
            if not chrome_path:
                # 일반 Windows 설치 경로 탐색
                candidates = [
                    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                ]
                for c in candidates:
                    if os.path.exists(c):
                        chrome_path = c
                        break
            if chrome_path:
                subprocess.Popen([chrome_path, "--remote-debugging-port=9222"])
                st.success(f"Chrome이 실행되었습니다! 한전:ON에 로그인 후 창을 닫지 마세요.")
            else:
                st.error("Chrome 실행 파일을 찾지 못했습니다. 직접 Chrome을 실행하고 --remote-debugging-port=9222 옵션을 추가해 주세요.")

        st.markdown("---")
        st.markdown("#### STEP 2: 수집 실행")

        # 기본값: 이전 달
        now = datetime.now()
        default_month = now.month - 1 if now.month > 1 else 12
        default_year = now.year if now.month > 1 else now.year - 1

        selected_date = st.date_input(
            "수집 대상 청구년월 선택 (해당 월의 아무 날짜나 선택하셔도 연/월 기준으로 수집됩니다.)",
            value=datetime(default_year, default_month, 1)
        )
        target_month_str = selected_date.strftime("%Y-%m")
        st.write(f"👉 **수집 대상**: `{target_month_str}`")
        
        overwrite = st.checkbox("동일 청구년월 데이터 존재 시 덮어쓰기 여부", value=False)
        
        if st.button("🚀 데이터 수집 실행", type="primary", width='stretch'):
            with st.status(f"🛠️ {target_month_str} 데이터 수집 중...", expanded=True) as status:
                st.write("크롤링 파이프라인을 시작합니다.")
                
                engine = CrawlEngine()
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                try:
                    # Generator를 순회하며 실시간 UI 갱신
                    for update in engine.start_crawling(target_month_str, overwrite=overwrite):
                        if update["type"] == "status":
                            status_text.write(update["message"])
                        elif update["type"] == "progress":
                            pct = int((update["current"] / update["total"]) * 100)
                            progress_bar.progress(pct, text=f"[{pct}%] {update['building']} 처리 중... (상태: {update['status']})")
                        elif update["type"] == "done":
                            status.update(label="✅ 수집 완료!", state="complete", expanded=False)
                            st.success(update["message"])
                            st.balloons()
                        elif update["type"] == "error":
                            status.update(label="❌ 수집 실패", state="error", expanded=True)
                            st.error(update["message"])
                            st.stop()
                except Exception as e:
                    status.update(label="❌ 치명적 오류 발생", state="error", expanded=True)
                    st.error(f"예기치 못한 오류로 중단되었습니다: {e}")
            
            # 수집 종료 후 이력 로그 갱신을 위해 rerun 유도
            st.rerun()

    with col2:
        st.subheader("최근 수집 이력")
        df_logs = fetch_crawl_logs()
        if not df_logs.empty:
            # 상태에 따라 색상 표시(HTML) - Pandas 스타일링 사용
            def color_status(val):
                color = 'green' if val == 'SUCCESS' else 'red' if val == 'FAILED' else 'orange'
                return f'color: {color}; font-weight: bold;'
                
            styled_df = df_logs.style.map(color_status, subset=['상태'])
            st.dataframe(styled_df, width='stretch', hide_index=True)
        else:
            st.info("아직 수집 이력이 없습니다.")
            
        st.markdown("---")
        st.subheader("🛠️ 고급 기능")
        with st.expander("과거 엑셀 데이터 마이그레이션"):
            st.warning("경고: 초기 1회 구축용 엑셀 업로드 메뉴입니다. DB에 중복 저장될 수 있으니 주의 바랍니다.")
            uploaded_file = st.file_uploader("엑셀 파일 선택", type=["xlsx", "xls"])
            if uploaded_file and st.button("마이그레이션 실행"):
                st.info("마이그레이션 스크립트를 연결해주십시오. (현재 버전에선 미구현)")
