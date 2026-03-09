import streamlit as st

# 페이지 기본 설정
st.set_page_config(
    page_title="Electricity Bill Master",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS 적용
st.markdown("""
<style>
    /* Minimal White 톤앤매너 및 포인트 컬러 적용 */
    .stApp {
        background-color: #FFFFFF;
        color: #333333;
    }
    .css-1d391kg {  /* Sidebar */
        background-color: #F8F9FA;
    }
    h1, h2, h3 {
        color: #1F4E79; /* Professional Blue */
    }
    .stButton>button {
        background-color: #1F4E79;
        color: white;
        border-radius: 4px;
        border: none;
    }
    .stButton>button:hover {
        background-color: #153A5B;
        color: white;
    }
    /* 숫자를 위한 등폭 폰트 적용 */
    .metric-number {
        font-family: 'Courier New', Courier, monospace;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

from ui.tabs.dashboard import render_dashboard_tab
from ui.tabs.management import render_management_tab

def main():
    st.title("⚡ Electricity Bill Master (전력비 마스터) v1.1")
    st.markdown("---")
    
    # 탭 구성
    tab1, tab2 = st.tabs(["📊 데이터 조회", "⚙️ 데이터 관리/수집"])
    
    with tab1:
        render_dashboard_tab()
        
    with tab2:
        render_management_tab()

if __name__ == "__main__":
    main()
