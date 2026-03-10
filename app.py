import streamlit as st
import pandas as pd
import yfinance as yf
import requests
from bs4 import BeautifulSoup
import plotly.express as px

# 1. 웹페이지 기본 설정
st.set_page_config(page_title="현준's Stock Portfolio", layout="wide")
st.title("📈 현준님의 실시간 주식 대시보드 (예수금 포함 완결판!)")

# 2. 보유 종목 데이터 (한국 주식은 네이버 검색용 6자리 코드)
portfolio_data = [
    {"종목명": "SGC에너지", "티커": "005090", "매수가": 21575, "수량": 36, "통화": "KRW"},
    {"종목명": "광주신세계", "티커": "037710", "매수가": 30058, "수량": 8, "통화": "KRW"},
    {"종목명": "SNT모티브", "티커": "064960", "매수가": 25931, "수량": 10, "통화": "KRW"},
    {"종목명": "국보디자인", "티커": "066620", "매수가": 17061, "수량": 97, "통화": "KRW"},
    {"종목명": "GST", "티커": "083450", "매수가": 21707, "수량": 200, "통화": "KRW"},
    {"종목명": "한중엔시에스", "티커": "107640", "매수가": 44897, "수량": 49, "통화": "KRW"},
    {"종목명": "서진시스템", "티커": "178320", "매수가": 23556, "수량": 81, "통화": "KRW"},
    {"종목명": "골프존", "티커": "215000", "매수가": 61959, "수량": 17, "통화": "KRW"},
    {"종목명": "월트 디즈니", "티커": "DIS", "매수가": 186, "수량": 2, "통화": "USD"},
    {"종목명": "퀄컴", "티커": "QCOM", "매수가": 151, "수량": 17, "통화": "USD"}
]

# ★ 엑셀에 있던 예수금(현금) 데이터 추가
krw_cash = 1568932
usd_cash = 37.87

df = pd.DataFrame(portfolio_data)

# 네이버 증권에서 한국 주식 현재가 긁어오기
def get_naver_price(code):
    url = f"https://finance.naver.com/item/main.naver?code={code}"
    headers = {'User-Agent': 'Mozilla/5.0'} 
    res = requests.get(url, headers=headers)
    soup = BeautifulSoup(res.text, 'html.parser')
    
    try:
        price_tag = soup.select_one('.no_today .blind')
        price = int(price_tag.text.replace(',', ''))
        return price
    except:
        return 0

# 3. 실시간 환율 및 주가 가져오기
@st.cache_data(ttl=60) # 60초마다 갱신
def get_live_data():
    # 실시간 원/달러 환율 (야후 파이낸스)
    exchange_rate_data = yf.download("KRW=X", period="1d", progress=False)
    usd_krw = float(exchange_rate_data['Close'].iloc[-1])
    
    current_prices = {}
    for ticker in df['티커']:
        if ticker.isdigit(): # 한국 주식
            current_prices[ticker] = get_naver_price(ticker)
        else: # 미국 주식
            try:
                stock = yf.Ticker(ticker)
                current_prices[ticker] = stock.history(period="1d")['Close'].iloc[-1]
            except:
                current_prices[ticker] = 0
            
    return usd_krw, current_prices

with st.spinner('네이버 증권에서 실시간 시세를 긁어오는 중입니다...'):
    usd_krw, current_prices = get_live_data()

# 4. 데이터 계산
df['현재가'] = df['티커'].map(current_prices)
df['수익률(%)'] = ((df['현재가'] - df['매수가']) / df['매수가']) * 100

def calculate_krw_value(row):
    if row['통화'] == 'USD':
        return row['현재가'] * row['수량'] * usd_krw
    return row['현재가'] * row['수량']

df['평가액(KRW)'] = df.apply(calculate_krw_value, axis=1)

# ★ 총 자산 계산 (주식 + 예수금 합산)
total_stock_value = df['평가액(KRW)'].sum()
total_usd_cash_in_krw = usd_cash * usd_krw
total_cash_value = krw_cash + total_usd_cash_in_krw
total_assets = total_stock_value + total_cash_value # 진짜 총 자산

df['비중(%)'] = (df['평가액(KRW)'] / total_assets) * 100

# 5. 화면에 보여주기
st.header(f"💵 실시간 환율: {usd_krw:,.2f} 원/달러")

# 보기 좋게 3칸으로 나누어서 자산 표시
col_a, col_b, col_c = st.columns(3)
col_a.metric("💰 총 자산 평가액 (주식+현금)", f"{total_assets:,.0f} 원")
col_b.metric("📈 주식 평가액", f"{total_stock_value:,.0f} 원")
col_c.metric("💸 보유 예수금 (원화+외화)", f"{total_cash_value:,.0f} 원")

st.markdown(f"*(세부 내역: 원화 예수금 {krw_cash:,.0f}원 / 외화 예수금 {usd_cash:,.2f}달러)*")
st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("📊 포트폴리오 비중 (현금 포함)")
    # ★ 파이 차트에 '현금' 비중 조각 추가
    pie_data = pd.concat([
        df[['종목명', '평가액(KRW)']],
        pd.DataFrame([{'종목명': '현금(예수금)', '평가액(KRW)': total_cash_value}])
    ])
    fig = px.pie(pie_data, values='평가액(KRW)', names='종목명', hole=0.3)
    st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("📈 종목별 수익률 (%)")
    
    # 1. 범례에 예쁘게 띄우기 위해 '등락'이라는 데이터를 새로 만듭니다.
    df['등락'] = df['수익률(%)'].apply(lambda x: '상승' if x > 0 else '하락')
    
    # 2. color 기준을 '등락'으로 잡고, 글자에 맞춰서 색상을 지정합니다.
    fig2 = px.bar(df, x='종목명', y='수익률(%)', 
                  color='등락', 
                  color_discrete_map={'상승': 'red', '하락': 'blue'})
                  
    # 3. 이 부분은 스위치니까 다시 True(켜기)로 돌려놓습니다.
    st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")
st.subheader("📋 상세 보유 종목 현황")
display_df = df[['종목명', '통화', '매수가', '현재가', '수량', '수익률(%)', '평가액(KRW)', '비중(%)']].copy()
st.dataframe(display_df.style.format({
    '매수가': '{:,.2f}',
    '현재가': '{:,.2f}',
    '수익률(%)': '{:,.2f}%',
    '평가액(KRW)': '{:,.0f} 원',
    '비중(%)': '{:,.1f}%'
}))