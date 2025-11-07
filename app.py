import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# --- 기본 설정 ---
st.set_page_config(layout="wide", page_title="QQQI vs JEPQ 포트폴리오 분석", page_icon="📊")

# --- 공통 함수 정의 ---
@st.cache_data
def get_historical_data(tickers, start_date, end_date):
    """yfinance를 통해 여러 티커의 과거 데이터를 다운로드합니다."""
    try:
        data = yf.download(tickers, start=start_date, end=end_date, progress=False)['Close']
        return data.dropna()
    except Exception as e:
        st.error(f"데이터를 다운로드하는 중 오류가 발생했습니다: {e}")
        return pd.DataFrame()

@st.cache_data
def calculate_max_drawdown(cumulative_returns):
    """누적 수익률 시리즈에서 최대 낙폭(MDD)을 계산합니다."""
    if cumulative_returns.empty:
        return 0.0
    peak = cumulative_returns.expanding(min_periods=1).max()
    drawdown = (cumulative_returns - peak) / peak
    return drawdown.min()

def plot_portfolio_performance(cumulative_returns, title, assets_to_plot=None):
    """포트폴리오 및 개별 자산의 누적 수익률을 차트로 그립니다."""
    fig = go.Figure()
    
    # 포트폴리오 전체 수익률
    if 'Portfolio' in cumulative_returns.columns:
        fig.add_trace(go.Scatter(
            x=cumulative_returns.index,
            y=cumulative_returns['Portfolio'],
            name="포트폴리오 총 수익률",
            line=dict(width=4, color='royalblue'),
            hovertemplate='<b>포트폴리오</b><br>날짜: %{{x|%Y-%m-%d}}<br>수익률: %{{y:.2f}}<extra></extra>'
        ))

    # 개별 자산 수익률 (선택적)
    if assets_to_plot:
        for asset in assets_to_plot:
            if asset in cumulative_returns.columns:
                fig.add_trace(go.Scatter(
                    x=cumulative_returns.index,
                    y=cumulative_returns[asset],
                    name=asset,
                    line=dict(width=1.5, dash='dot'),
                    opacity=0.8,
                    hovertemplate=f'<b>{{asset}}</b><br>날짜: %{{x|%Y-%m-%d}}<br>수익률: %{{y:.2f}}<extra></extra>'
                ))

    fig.update_layout(
        title=title,
        yaxis_title='누적 수익률 (초기 투자금 = 1)',
        template='plotly_dark',
        height=600,
        hovermode="x unified",
        legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
    )
    st.plotly_chart(fig, use_container_width=True)

# --- Streamlit 앱 UI ---
st.title("📊 QQQI vs JEPQ vs TSII 포트폴리오 전략 분석")
st.markdown(f"**분석 기준일:** {datetime.today().strftime('%Y년 %m월 %d일')}")

# --- 사용자 입력 (사이드바) ---
st.sidebar.header("분석 설정")
INITIAL_CAPITAL = st.sidebar.number_input("초기 투자금 (원):", value=100000000, step=10000000)

period_options = {"1년": 365, "3년": 3*365, "5년": 5*365, "최대": 20*365}
selected_period_label = st.sidebar.selectbox(
    "분석 기간을 선택하세요:",
    list(period_options.keys()),
    index=0 # 기본값 '1년'
)

st.sidebar.info("ℹ️ **수익률 계산 정보**\n\n본 분석은 배당금이 재투자된 것으로 가정한 **수정 종가(Adjusted Close Price)**를 기준으로 수익률을 계산합니다. 따라서 배당 수익이 총 수익률에 포함되어 있습니다.")

st.sidebar.markdown("""
---
### 💡 **미국 거주자 과세 이연 효과**

`JEPQ`, `QQQI`와 같은 인컴형 ETF는 미국 거주자의 경우 **IRA, 401(k)와 같은 은퇴 계좌**에서 투자할 경우 과세 이연 효과를 누릴 수 있습니다. 이는 매년 발생하는 배당 소득에 대한 세금을 즉시 납부하지 않고, 인출 시점까지 연기하여 복리 효과를 극대화할 수 있게 합니다.

**주의:** 본 정보는 일반적인 투자 정보이며, 세금 관련 조언이 아닙니다. 개인의 세금 상황은 전문가와 상담하시기 바랍니다.
""")

# 기간 계산
days = period_options[selected_period_label]
end_date = datetime.today()
start_date = end_date - timedelta(days=days)

# --- 탭 구성 ---
tab1, tab2, tab3, tab4 = st.tabs(["🚀 QQQI vs JEPQ 비교", "🛡️ 혼합 포트폴리오", "🎯 QQQ와 비교", "⚡️ TSII (TSLA Covered Call) 분석"])

# --- 데이터 로딩 ---
all_tickers = ['QQQI', 'JEPQ', 'QQQ', 'TSII', 'TSLA']
data = get_historical_data(all_tickers, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))

if data.empty:
    st.warning("데이터를 가져올 수 없습니다. yfinance API 제한일 수 있으니 잠시 후 다시 시도해주세요.")
else:
    returns = data.pct_change().dropna()

    # --- 탭 1: QQQI vs JEPQ 비교 ---
    with tab1:
        st.header("🚀 QQQI, JEPQ, TSII 직접 비교")
        st.markdown("""
        `QQQI` (Global X NASDAQ 100 Covered Call & Growth ETF)와 `JEPQ` (JPMorgan Nasdaq Equity Premium Income ETF), 그리고 `TSII` (REX TSLA Growth & Income ETF)의 성과를 비교합니다.
        - **QQQI:** 성장 잠재력을 일부 유지하며 중간 수준의 인컴을 추구합니다.
        - **JEPQ:** 높은 인컴을 우선으로 하는 안정적인 전략을 구사합니다.
        - **TSII:** Tesla 주식에 대한 합성 커버드콜 전략을 사용하여 주간 분배금을 지급하고 TSLA 주가 상승분을 추종합니다.
        """)

        cumulative_returns_compare = (1 + returns[['QQQI', 'JEPQ', 'TSII']]).cumprod()

        # 성과 지표 계산
        final_value_qqqi = INITIAL_CAPITAL * cumulative_returns_compare['QQQI'][-1]
        final_value_jepq = INITIAL_CAPITAL * cumulative_returns_compare['JEPQ'][-1]
        final_value_tsii = INITIAL_CAPITAL * cumulative_returns_compare['TSII'][-1]
        mdd_qqqi = calculate_max_drawdown(cumulative_returns_compare['QQQI'])
        mdd_jepq = calculate_max_drawdown(cumulative_returns_compare['JEPQ'])
        mdd_tsii = calculate_max_drawdown(cumulative_returns_compare['TSII'])

        col1, col2, col3 = st.columns(3)
        col1.metric("QQQI 최종 자산 가치", f"{final_value_qqqi:,.0f} 원")
        col1.metric("QQQI 최대 낙폭 (MDD)", f"{mdd_qqqi:.2%}")
        col2.metric("JEPQ 최종 자산 가치", f"{final_value_jepq:,.0f} 원")
        col2.metric("JEPQ 최대 낙폭 (MDD)", f"{mdd_jepq:.2%}")
        col3.metric("TSII 최종 자산 가치", f"{final_value_tsii:,.0f} 원")
        col3.metric("TSII 최대 낙폭 (MDD)", f"{mdd_tsii:.2%}")

        plot_portfolio_performance(cumulative_returns_compare, f"QQQI vs JEPQ vs TSII 누적 수익률 ({selected_period_label})", assets_to_plot=['QQQI', 'JEPQ', 'TSII'])

    # --- 탭 2: 혼합 포트폴리오 ---
    with tab2:
        st.header("🛡️ QQQI와 JEPQ 혼합 포트폴리오")
        st.markdown("""
        `QQQI`와 `JEPQ`를 50:50으로 혼합하여, 성장과 인컴의 균형을 맞춘 포트폴리오를 분석합니다.
        """)

        weights_mixed = {'QQQI': 0.5, 'JEPQ': 0.5}
        portfolio_returns_mixed = (returns[weights_mixed.keys()] * pd.Series(weights_mixed)).sum(axis=1)
        
        cumulative_returns_mixed = (1 + portfolio_returns_mixed).cumprod().to_frame('Portfolio')
        individual_cumulative_returns_mixed = (1 + returns[weights_mixed.keys()]).cumprod()
        cumulative_returns_mixed = pd.concat([cumulative_returns_mixed, individual_cumulative_returns_mixed], axis=1)

        # 성과 지표 계산
        final_value_mixed = INITIAL_CAPITAL * cumulative_returns_mixed['Portfolio'][-1]
        mdd_mixed = calculate_max_drawdown(cumulative_returns_mixed['Portfolio'])

        col1, col2 = st.columns(2)
        col1.metric("혼합 포트폴리오 최종 자산 가치", f"{final_value_mixed:,.0f} 원")
        col2.metric("혼합 포트폴리오 최대 낙폭 (MDD)", f"{mdd_mixed:.2%}")

        plot_portfolio_performance(cumulative_returns_mixed, f"혼합 포트폴리오 누적 수익률 ({selected_period_label})", assets_to_plot=weights_mixed.keys())

    # --- 탭 3: QQQ와 비교 ---
    with tab3:
        st.header("🎯 QQQ와 성과 비교")
        st.markdown("""
        혼합 포트폴리오와 Nasdaq-100 지수를 추종하는 `QQQ`의 성과를 비교하여 커버드콜 전략의 효과를 확인합니다.
        """)
        
        weights_mixed = {'QQQI': 0.5, 'JEPQ': 0.5}
        portfolio_returns_mixed = (returns[weights_mixed.keys()] * pd.Series(weights_mixed)).sum(axis=1)
        
        # Create a dataframe for comparison
        comparison_df = pd.DataFrame({
            '혼합 포트폴리오': (1 + portfolio_returns_mixed).cumprod(),
            'QQQ': (1 + returns['QQQ']).cumprod()
        })

        # 성과 지표 계산
        final_value_portfolio = INITIAL_CAPITAL * comparison_df['혼합 포트폴리오'][-1]
        final_value_qqq = INITIAL_CAPITAL * comparison_df['QQQ'][-1]
        mdd_portfolio = calculate_max_drawdown(comparison_df['혼합 포트폴리오'])
        mdd_qqq = calculate_max_drawdown(comparison_df['QQQ'])

        col1, col2 = st.columns(2)
        col1.metric("혼합 포트폴리오 최종 자산 가치", f"{final_value_portfolio:,.0f} 원")
        col1.metric("혼합 포트폴리오 최대 낙폭 (MDD)", f"{mdd_portfolio:.2%}")
        col2.metric("QQQ 최종 자산 가치", f"{final_value_qqq:,.0f} 원")
        col2.metric("QQQ 최대 낙폭 (MDD)", f"{mdd_qqq:.2%}")

        # Plotting
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=comparison_df.index,
            y=comparison_df['혼합 포트폴리오'],
            name="혼합 포트폴리오 (QQQI+JEPQ)",
            line=dict(width=4, color='orange'),
            hovertemplate='<b>혼합 포트폴리오</b><br>날짜: %{{x|%Y-%m-%d}}<br>수익률: %{{y:.2f}}<extra></extra>'
        ))
        fig.add_trace(go.Scatter(
            x=comparison_df.index,
            y=comparison_df['QQQ'],
            name="QQQ",
            line=dict(width=2, color='lightblue', dash='dash'),
            hovertemplate='<b>QQQ</b><br>날짜: %{{x|%Y-%m-%d}}<br>수익률: %{{y:.2f}}<extra></extra>'
        ))
        fig.update_layout(
            title=f"혼합 포트폴리오 vs QQQ 누적 수익률 ({selected_period_label})",
            yaxis_title='누적 수익률 (초기 투자금 = 1)',
            template='plotly_dark',
            height=600,
            hovermode="x unified",
            legend=dict(yanchor="top", y=0.99, xanchor="left", x=0.01)
        )
        st.plotly_chart(fig, use_container_width=True)

    # --- 탭 4: TSII 분석 ---
    with tab4:
        st.header("⚡️ TSII (TSLA Covered Call) 분석")
        st.markdown("""
        `TSII` (REX TSLA Growth & Income ETF)는 Tesla (TSLA) 주식에 대한 합성 커버드콜 전략을 사용하는 ETF입니다. 
        이 전략은 TSLA 주가 상승분의 105%~150%를 추종하면서 주간 분배금을 지급하는 것을 목표로 합니다. 
        TSLA와 직접 비교하여 성과를 분석합니다.
        """)

        # Check if TSII and TSLA data is available
        if 'TSII' in returns.columns and 'TSLA' in returns.columns:
            cumulative_returns_tsii = (1 + returns[['TSII', 'TSLA']]).cumprod()

            # 성과 지표 계산
            final_value_tsii = INITIAL_CAPITAL * cumulative_returns_tsii['TSII'][-1]
            final_value_tsla = INITIAL_CAPITAL * cumulative_returns_tsii['TSLA'][-1]
            mdd_tsii = calculate_max_drawdown(cumulative_returns_tsii['TSII'])
            mdd_tsla = calculate_max_drawdown(cumulative_returns_tsii['TSLA'])

            col1, col2 = st.columns(2)
            col1.metric("TSII 최종 자산 가치", f"{final_value_tsii:,.0f} 원")
            col1.metric("TSII 최대 낙폭 (MDD)", f"{mdd_tsii:.2%}")
            col2.metric("TSLA 최종 자산 가치", f"{final_value_tsla:,.0f} 원")
            col2.metric("TSLA 최대 낙폭 (MDD)", f"{mdd_tsla:.2%}")

            plot_portfolio_performance(cumulative_returns_tsii, f"TSII vs TSLA 누적 수익률 ({selected_period_label})", assets_to_plot=['TSII', 'TSLA'])
        else:
            st.warning("TSII 또는 TSLA에 대한 데이터를 불러올 수 없어 해당 분석을 건너뜁니다.")
