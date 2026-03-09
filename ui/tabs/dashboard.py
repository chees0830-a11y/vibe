import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(os.path.dirname(current_dir))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from database.db_manager import Session
from database.models import ElectricityBill
from ai.chatbot import get_solar_pro2_response
from utils.pdf_generator import generate_report_pdf

def fetch_bill_data():
    """DB에서 모든 전력비 데이터 로드"""
    session = Session()
    try:
        # 성능을 위해 전체를 가져와서 Pandas에서 필터링 하거나 대량인 경우 쿼리 조건으로 필터링
        # 데이터가 많지 않으므로 전체 로드 후 df로 처리 (약 15건 * 36개월 = 540건)
        query = session.query(ElectricityBill)
        df = pd.read_sql(query.statement, session.bind)
        return df
    except Exception as e:
        st.error(f"데이터베이스 로드 중 오류 발생: {e}")
        return pd.DataFrame()
    finally:
        session.close()


def render_dashboard_tab():
    df = fetch_bill_data()
    
    if df.empty:
        st.info("데이터베이스에 전력비 데이터가 없습니다. [⚙️ 데이터 관리/수집] 탭에서 수집을 먼저 진행해주세요.")
        return

    # 좌측 AI 사이드바와 메인 대시보드 영역 분리
    main_col, ai_col = st.columns([3, 1])
    
    with main_col:
        # 1) 상단 필터
        st.subheader("조회 조건 필터")
        filter_col1, filter_col2, filter_col3 = st.columns(3)
        
        buildings = sorted(df['building_name'].unique().tolist())
        months = sorted(df['billing_month'].unique().tolist(), reverse=True)
        
        if "select_all_buildings" not in st.session_state:
            st.session_state.select_all_buildings = False

        with filter_col3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("목록 전체 선택", width='stretch'):
                st.session_state.select_all_buildings = True
                st.rerun()

        initial_defaults = ['강남', '목동1', '목동2', '용산', '천안', '분당']
        default_buildings = buildings if st.session_state.select_all_buildings else [b for b in initial_defaults if b in buildings]
        if st.session_state.select_all_buildings:
            st.session_state.select_all_buildings = False

        with filter_col1:
            selected_buildings = st.multiselect("건물 선택 (복수)", buildings, default=default_buildings)
        with filter_col2:
            selected_months = st.multiselect("최근 청구월 선택", months, default=months[:1] if len(months) >= 1 else [])
                
        # 데이터 필터링 적용
        filtered_df = df.copy()
        if selected_buildings:
            filtered_df = filtered_df[filtered_df['building_name'].isin(selected_buildings)]
        if selected_months:
            filtered_df = filtered_df[filtered_df['billing_month'].isin(selected_months)]
            
        st.markdown("---")

        if filtered_df.empty:
            st.warning("선택한 조건에 맞는 데이터가 없습니다.")
            return

        # 2) KPI 영역
        total_amt = filtered_df['total_amount'].sum()
        total_usage = filtered_df['total_usage'].sum()
        
        kpi1, kpi2, kpi3, kpi4 = st.columns(4)
        kpi1.metric("📊 총 청구 금액", f"₩ {total_amt:,.0f}")
        kpi2.metric("⚡ 총 전력 사용량", f"{total_usage:,.0f} kWh")

        # 전월 대비 증감 계산
        if selected_months and len(selected_months) == 1:
            cur_month = selected_months[0]
            from dateutil.relativedelta import relativedelta
            cur_date = datetime.strptime(cur_month, "%Y-%m")
            prev_date = cur_date - relativedelta(months=1)
            prev_month = prev_date.strftime("%Y-%m")

            cur_buildings = filtered_df['building_id'].unique().tolist()
            prev_df = df[(df['billing_month'] == prev_month) & (df['building_id'].isin(cur_buildings))]
            prev_amt = prev_df['total_amount'].sum()
            prev_usage = prev_df['total_usage'].sum()

            if prev_amt > 0:
                diff_amt = total_amt - prev_amt
                diff_amt_pct = (diff_amt / prev_amt) * 100
                kpi3.metric(
                    f"📈 요금 전월대비 ({prev_month})",
                    f"₩ {diff_amt:+,.0f}",
                    f"{diff_amt_pct:+.1f}%",
                    delta_color="inverse",
                )
            else:
                kpi3.metric("📈 요금 전월대비", "-", f"{prev_month} 데이터 없음")

            if prev_usage > 0:
                diff_usage = total_usage - prev_usage
                diff_usage_pct = (diff_usage / prev_usage) * 100
                kpi4.metric(
                    f"⚡ 사용량 전월대비 ({prev_month})",
                    f"{diff_usage:+,.0f} kWh",
                    f"{diff_usage_pct:+.1f}%",
                    delta_color="inverse",
                )
            else:
                kpi4.metric("⚡ 사용량 전월대비", "-", f"{prev_month} 데이터 없음")
        else:
            kpi3.metric("📈 요금 전월대비", "-", "청구월 1개 선택 시 표시")
            kpi4.metric("⚡ 사용량 전월대비", "-", "청구월 1개 선택 시 표시")
        
        # PDF 다운로드 영역
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("📄 결산 보고서(PDF) 생성 및 다운로드", width='content', type="secondary"):
            with st.spinner("보고서 생성 중..."):
                try:
                    file_path = generate_report_pdf(filtered_df)
                    st.success(f"보고서 생성 완료! 위치: `{file_path}`")
                    # (선택) st.download_button 으로 파일 다운로드 제공 로직 추가 가능
                except Exception as e:
                    st.error(f"보고서 생성 실패: {e}")

        st.markdown("---")

        # 3) 시각화 차트
        st.subheader("비용 분석")

        # 3-1) 건물별 부하 사용량 비교 (가로 스택 바 — 건물 세로 나열)
        load_data = filtered_df.groupby('building_name')[
            ['light_load_usage', 'mid_load_usage', 'max_load_usage']
        ].sum().reset_index()
        load_melted = load_data.melt(
            id_vars='building_name',
            value_vars=['light_load_usage', 'mid_load_usage', 'max_load_usage'],
            var_name='부하구분', value_name='사용량(kWh)'
        )
        load_labels = {
            'light_load_usage': '심야(경부하)',
            'mid_load_usage': '주간(중간부하)',
            'max_load_usage': '저녁(최대부하)',
        }
        load_melted['부하구분'] = load_melted['부하구분'].map(load_labels)
        fig_load = px.bar(load_melted, y='building_name', x='사용량(kWh)', color='부하구분',
                          orientation='h',
                          title="건물별 부하 사용량 비교",
                          labels={'building_name': '건물명'},
                          color_discrete_sequence=['#4A90E2', '#1F4E79', '#D9534F'])
        fig_load.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig_load, width='stretch')

        # 3-2) 건물별 청구금액 & 실효단가
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            # 건물별 청구금액
            building_amt = filtered_df.groupby('building_name')['total_amount'].sum().reset_index()
            building_amt = building_amt.sort_values('total_amount', ascending=True)
            fig_amt = px.bar(building_amt, y='building_name', x='total_amount',
                             orientation='h',
                             title="건물별 청구금액",
                             labels={'building_name': '건물명', 'total_amount': '청구금액(원)'},
                             color_discrete_sequence=['#1F4E79'])
            fig_amt.update_traces(texttemplate='%{x:,.0f}', textposition='outside')
            fig_amt.update_layout(xaxis_range=[0, building_amt['total_amount'].max() * 1.3])
            st.plotly_chart(fig_amt, width='stretch')

        with chart_col2:
            # 건물별 실효단가
            unit_cost = filtered_df.groupby('building_name').agg(
                총청구금액=('total_amount', 'sum'),
                총사용량=('total_usage', 'sum')
            ).reset_index()
            unit_cost['실효단가(원/kWh)'] = (unit_cost['총청구금액'] / unit_cost['총사용량']).round(1)
            unit_cost = unit_cost.sort_values('실효단가(원/kWh)', ascending=False)

            avg_rate = unit_cost['실효단가(원/kWh)'].mean()

            fig_unit = go.Figure()

            above = unit_cost[unit_cost['실효단가(원/kWh)'] >= avg_rate]
            below = unit_cost[unit_cost['실효단가(원/kWh)'] < avg_rate]

            fig_unit.add_trace(go.Bar(
                x=above['building_name'], y=above['실효단가(원/kWh)'],
                marker_color='#D9534F', name='평균 이상',
                text=above['실효단가(원/kWh)'].apply(lambda x: f"{x:.1f}"),
                textposition='outside',
            ))
            fig_unit.add_trace(go.Bar(
                x=below['building_name'], y=below['실효단가(원/kWh)'],
                marker_color='#1F4E79', name='평균 이하',
                text=below['실효단가(원/kWh)'].apply(lambda x: f"{x:.1f}"),
                textposition='outside',
            ))

            max_val = unit_cost['실효단가(원/kWh)'].max()
            fig_unit.add_hline(
                y=avg_rate, line_dash="dash", line_color="#FF3300", line_width=3,
                annotation_text=f"⬤ 평균 {avg_rate:.1f}원/kWh",
                annotation_font=dict(size=14, color="#FF3300", family="Arial Black"),
                annotation_position="top right",
                annotation_yshift=15,
            )
            fig_unit.update_layout(
                title="건물별 실효단가 (청구금액÷사용량)",
                xaxis_title="건물명",
                yaxis_title="실효단가(원/kWh)",
                yaxis_range=[0, max_val * 1.25],
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            )
            st.plotly_chart(fig_unit, width='stretch')

        st.markdown("---")
        
        # 4) 상세 테이블
        st.subheader("상세 조회 그리드")
        display_columns = ['building_name', 'billing_month',
                           'light_load_usage', 'mid_load_usage', 'max_load_usage', 'total_usage',
                           'light_load_rate', 'mid_load_rate', 'max_load_rate',
                           'base_fee', 'usage_fee', 'fund', 'vat', 'total_amount']
        multi_columns = pd.MultiIndex.from_tuples([
            ('기본정보', '건물명'),
            ('기본정보', '청구년월'),
            ('사용량', '심야/경부하(kWh)'),
            ('사용량', '주간/중간부하(kWh)'),
            ('사용량', '저녁/최대부하(kWh)'),
            ('사용량', '총사용량(kWh)'),
            ('단가', '경부하(원/kWh)'),
            ('단가', '중간부하(원/kWh)'),
            ('단가', '최대부하(원/kWh)'),
            ('요금', '기본요금(원)'),
            ('요금', '전력량요금(원)'),
            ('요금', '전력기금(원)'),
            ('요금', '부가세(원)'),
            ('요금', '청구금액(원)'),
        ])
        flat_labels = {
            'building_name': '건물명', 'billing_month': '청구년월',
            'total_amount': '청구금액(원)', 'total_usage': '총사용량(kWh)',
            'light_load_usage': '심야/경부하(kWh)', 'mid_load_usage': '주간/중간부하(kWh)',
            'max_load_usage': '저녁/최대부하(kWh)', 'base_fee': '기본요금(원)',
            'usage_fee': '전력량요금(원)', 'vat': '부가세(원)', 'fund': '전력기금(원)',
            'light_load_rate': '경부하(원/kWh)', 'mid_load_rate': '중간부하(원/kWh)',
            'max_load_rate': '최대부하(원/kWh)',
        }
        grid_df = filtered_df[display_columns].copy()
        fmt_comma = ['total_usage', 'light_load_usage', 'mid_load_usage', 'max_load_usage', 'base_fee', 'usage_fee', 'fund', 'vat', 'total_amount']
        # flat_labels for excel download
        flat_labels = {
            'building_name': '건물명', 'billing_month': '청구년월',
            'total_usage': '총사용량(kWh)',
            'light_load_usage': '심야/경부하(kWh)', 'mid_load_usage': '주간/중간부하(kWh)',
            'max_load_usage': '저녁/최대부하(kWh)',
            'light_load_rate': '경부하(원/kWh)', 'mid_load_rate': '중간부하(원/kWh)',
            'max_load_rate': '최대부하(원/kWh)',
            'base_fee': '기본요금(원)', 'usage_fee': '전력량요금(원)',
            'fund': '전력기금(원)', 'vat': '부가세(원)', 'total_amount': '청구금액(원)',
        }
        display_df = grid_df.copy()
        for col in fmt_comma:
            display_df[col] = display_df[col].apply(lambda x: f"{x:,.0f}")
        for col in ['light_load_rate', 'mid_load_rate', 'max_load_rate']:
            display_df[col] = display_df[col].apply(lambda x: f"{x:.1f}")
        display_df.columns = multi_columns
        highlight_cols = [('사용량', '총사용량(kWh)'), ('요금', '청구금액(원)')]
        styled_df = display_df.style.apply(
            lambda _: ['background-color: #FFFDE7' if col in highlight_cols else '' for col in display_df.columns],
            axis=1,
        )
        st.dataframe(styled_df, width='stretch', hide_index=True)

        # 엑셀 다운로드
        import io
        excel_buf = io.BytesIO()
        excel_df = grid_df.rename(columns=flat_labels)
        excel_df.to_excel(excel_buf, index=False, engine='openpyxl')
        st.download_button(
            label="📥 엑셀 다운로드",
            data=excel_buf.getvalue(),
            file_name=f"전력비_조회_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.document",
        )


    with ai_col:
        # AI 어시스턴트 사이드바
        st.markdown(
            """
            <div style="background-color: #F8F9FA; padding: 20px; border-radius: 10px; border: 1px solid #ddd; margin-bottom: 20px;">
                <h3 style="color: #1F4E79; margin-top: 0;">✨ AI 분석 어시스턴트</h3>
                <p style="font-size: 0.9em; color: #666;">현재 필터링 된 데이터들을 바탕으로 분석 결과를 질문해보세요. (SOLAR Pro2 연동)</p>
            </div>
            """, unsafe_allow_html=True
        )
        
        # Session State for Chat History
        if "messages" not in st.session_state:
            st.session_state.messages = []
            
        # Display chat messages
        chat_container = st.container(height=500)
        with chat_container:
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])

        # Chat Input
        if prompt := st.chat_input("질문 입력 (예: 전력 사용량이 급증한 이유 설명해줘)"):
            # Add user message to state
            st.session_state.messages.append({"role": "user", "content": prompt})
            
            # Display user message
            with chat_container:
                with st.chat_message("user"):
                    st.markdown(prompt)
                
            # Generate AI Response
            with chat_container:
                with st.chat_message("assistant"):
                    with st.spinner("분석 중..."):
                        # Convert current filtered data to minimal string context
                        context_summary = filtered_df[['building_name', 'billing_month', 'total_amount', 'total_usage']].to_dict('records')
                        context_str = str(context_summary)[:2000] # Token Limit 방어를 위해 자름
                        
                        response = get_solar_pro2_response(st.session_state.messages, context_data=context_str)
                        st.markdown(response)
                        
            # Save assistant message
            st.session_state.messages.append({"role": "assistant", "content": response})
