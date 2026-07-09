# -*- coding: utf-8 -*-
"""
실버 라이프 웰스 에이전트 (Silver Life Wealth Agent)
=====================================================
은퇴 준비/은퇴 후 시니어(50~70대)와 그 가족을 위한
금융 + 건강 + 가족 케어 통합 AI 관리 서비스 (데모/프로토타입)

- 모든 금융기관/의료기관 데이터는 실제 데이터가 아닌 시연용 가상(Mock) 데이터입니다.
- 정상 사례와 이상 사례(보이스피싱 의심 출금, 충동 투자, 건강 이상 징후 등)를
  함께 생성하여 AI 분석 및 알림 기능을 시연할 수 있도록 설계했습니다.
- AI 분석은 실제 LLM 호출 없이 규칙 기반(rule-based) 로직으로 시뮬레이션했습니다.
  (실서비스 전환 시 이 로직을 ML모델/LLM API 호출로 교체하는 구조를 권장합니다.)

실행 방법:
    streamlit run app.py
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import plotly.express as px

# =========================================================
# 0. 페이지 설정 & 스타일
# =========================================================
st.set_page_config(
    page_title="실버 라이프 웰스 에이전트",
    page_icon="\U0001F3E6",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .risk-high {background-color:#ffe3e3; padding:12px 16px; border-radius:10px;
                border-left:6px solid #e03131; margin-bottom:8px;}
    .risk-mid  {background-color:#fff3bf; padding:12px 16px; border-radius:10px;
                border-left:6px solid #f08c00; margin-bottom:8px;}
    .risk-low  {background-color:#e6fcf5; padding:12px 16px; border-radius:10px;
                border-left:6px solid #12b886; margin-bottom:8px;}
    .small-caption {color:#868e96; font-size:0.85em;}
    </style>
    """,
    unsafe_allow_html=True,
)

TODAY = datetime.now().date()
RNG_SEED = 42


def _rng():
    return np.random.default_rng(RNG_SEED)


# =========================================================
# 1. Mock 데이터 생성
# =========================================================

def generate_family():
    return {
        "user": {
            "name": "김철수",
            "age": 68,
            "gender": "남",
            "retirement_status": "은퇴 2년차 (2024년 퇴직)",
        },
        "members": [
            {"id": "M1", "name": "박영희", "relation": "배우자", "age": 65,
             "care_target": True, "role": "-"},
            {"id": "M2", "name": "김민지", "relation": "딸", "age": 38,
             "care_target": False, "role": "주 보호자"},
            {"id": "M3", "name": "김민수", "relation": "아들", "age": 35,
             "care_target": False, "role": "부 보호자"},
        ],
    }


def generate_accounts():
    bank_accounts = [
        {"account_id": "BK001", "bank": "KB국민은행", "type": "입출금통장", "balance": 32_450_000},
        {"account_id": "BK002", "bank": "신한은행", "type": "예금통장", "balance": 55_000_000},
    ]
    pension_accounts = [
        {"account_id": "PN001", "type": "국민연금", "balance": 0,
         "monthly_payout": 1_150_000, "payout_day": 25, "start_date": "2024-03-25"},
        {"account_id": "PN002", "type": "퇴직연금(DC형)", "balance": 185_000_000,
         "monthly_payout": 0, "payout_day": None, "start_date": None},
        {"account_id": "PN003", "type": "개인연금저축", "balance": 62_000_000,
         "monthly_payout": 400_000, "payout_day": 10, "start_date": "2025-01-10"},
    ]
    securities_accounts = [
        {"account_id": "SC001", "broker": "미래에셋증권", "balance": 98_500_000},
    ]
    return bank_accounts, pension_accounts, securities_accounts


def generate_transactions(bank_accounts):
    rng = _rng()
    records = []
    categories_expense = ["식비", "공과금", "통신비", "의료비", "여가/취미", "경조사비", "생활용품"]
    start = TODAY - timedelta(days=180)
    acc_id = bank_accounts[0]["account_id"]

    # 매달 정기 지출/수입
    for m in range(6):
        month_date = start + timedelta(days=30 * m)
        records.append({"date": month_date.replace(day=min(month_date.day, 28)),
                         "account_id": acc_id, "type": "지출", "category": "공과금(관리비)",
                         "amount": -int(rng.integers(280_000, 320_000)),
                         "counterparty": "OO아파트관리사무소", "flag": "정상"})
        records.append({"date": month_date, "account_id": acc_id, "type": "지출",
                         "category": "통신비", "amount": -int(rng.integers(70_000, 90_000)),
                         "counterparty": "SKT", "flag": "정상"})
        records.append({"date": month_date, "account_id": acc_id, "type": "지출",
                         "category": "보험료", "amount": -150_000,
                         "counterparty": "OO생명보험", "flag": "정상"})
        records.append({"date": month_date, "account_id": acc_id, "type": "입금",
                         "category": "연금수령", "amount": 1_150_000,
                         "counterparty": "국민연금공단", "flag": "정상"})

    # 일상 소액 지출 (180일)
    for d in range(180):
        day = start + timedelta(days=d)
        n_tx = int(rng.integers(0, 3))
        for _ in range(n_tx):
            cat = str(rng.choice(categories_expense))
            amt = -int(rng.integers(10_000, 150_000))
            records.append({"date": day, "account_id": acc_id, "type": "지출",
                             "category": cat, "amount": amt,
                             "counterparty": "가맹점", "flag": "정상"})

    # ===== 이상 거래 주입: 보이스피싱 의심 (심야 고액 이체 + 반복 송금) =====
    phishing_date = TODAY - timedelta(days=12)
    records.append({"date": phishing_date, "account_id": acc_id, "type": "이체",
                     "category": "이체", "amount": -15_000_000,
                     "counterparty": "신규계좌(김OO/우리은행)", "flag": "의심",
                     "time": "23:47",
                     "note": "평소 거래 없던 신규 수취인에게 심야 고액 이체"})
    for i in range(1, 4):
        d2 = phishing_date + timedelta(days=i)
        records.append({"date": d2, "account_id": acc_id, "type": "이체",
                         "category": "이체", "amount": -5_000_000,
                         "counterparty": "신규계좌(김OO/우리은행)", "flag": "의심",
                         "time": f"14:{10+i:02d}",
                         "note": "동일 수취인에게 반복적 고액 송금"})

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def generate_investment(securities_accounts):
    rng = _rng()
    acc_id = securities_accounts[0]["account_id"]
    holdings = pd.DataFrame([
        {"account_id": acc_id, "종목명": "삼성전자", "구분": "국내주식(안전)",
         "평가금액": 25_000_000, "수익률": 8.4},
        {"account_id": acc_id, "종목명": "KODEX 200 ETF", "구분": "국내주식(안전)",
         "평가금액": 18_000_000, "수익률": 11.2},
        {"account_id": acc_id, "종목명": "미국 국채 ETF", "구분": "채권(안전)",
         "평가금액": 20_000_000, "수익률": 4.1},
        {"account_id": acc_id, "종목명": "글로벌리츠펀드", "구분": "대체투자(중위험)",
         "평가금액": 10_500_000, "수익률": -2.3},
        {"account_id": acc_id, "종목명": "OO바이오(테마주)", "구분": "국내주식(고위험)",
         "평가금액": 15_000_000, "수익률": -18.7},
        {"account_id": acc_id, "종목명": "가상자산 연계 ETN", "구분": "고위험자산",
         "평가금액": 10_000_000, "수익률": -24.5},
    ])

    trades = []
    start = TODAY - timedelta(days=180)
    for m in range(6):
        d = start + timedelta(days=30 * m)
        trades.append({"date": d, "종목명": "KODEX 200 ETF", "구분": "매수",
                        "금액": 500_000, "flag": "정상", "note": "정기 적립식 매수"})

    # ===== 충동매매 이상 패턴 주입 (최근 5일 내 집중) =====
    impulse_date = TODAY - timedelta(days=5)
    trades.append({"date": impulse_date, "종목명": "글로벌리츠펀드", "구분": "매도",
                    "금액": 8_000_000, "flag": "의심",
                    "note": "시장 단기 하락 이후 패닉성 전량 매도"})
    trades.append({"date": impulse_date, "종목명": "OO바이오(테마주)", "구분": "매수",
                    "금액": 15_000_000, "flag": "의심",
                    "note": "지인 추천 종목 당일 즉시 매수 (사전 리서치 기록 없음)"})
    trades.append({"date": impulse_date + timedelta(days=1), "종목명": "가상자산 연계 ETN",
                    "구분": "매수", "금액": 10_000_000, "flag": "의심",
                    "note": "SNS 정보 기반 단기 추격 매수"})
    trades.append({"date": impulse_date + timedelta(days=3), "종목명": "OO바이오(테마주)",
                    "구분": "매도", "금액": 4_000_000, "flag": "의심",
                    "note": "급락 후 손절, 수일 내 반복 매매"})

    trades_df = pd.DataFrame(trades)
    trades_df["date"] = pd.to_datetime(trades_df["date"])
    trades_df = trades_df.sort_values("date").reset_index(drop=True)

    principles = {
        "고위험자산 비중 한도(%)": 25,
        "단일 종목 최대 비중(%)": 30,
        "월 매매 최대 횟수": 4,
    }
    return holdings, trades_df, principles


def generate_health():
    rng = _rng()
    start = TODAY - timedelta(days=60)
    decline_start = TODAY - timedelta(days=10)  # 최근 10일 건강 이상 징후 구간

    exercise, meals, sleep, vitals = [], [], [], []
    for d in range(60):
        day = start + timedelta(days=d)
        in_decline = day >= decline_start

        if in_decline:
            ex_min = int(rng.integers(0, 10)) if rng.random() < 0.7 else 0
            sleep_h = round(float(rng.uniform(3.5, 5.0)), 1)
            sys_bp = int(rng.integers(148, 168))
            dia_bp = int(rng.integers(92, 102))
            sugar = int(rng.integers(150, 190))
        else:
            ex_min = int(rng.integers(25, 50))
            sleep_h = round(float(rng.uniform(6.0, 7.5)), 1)
            sys_bp = int(rng.integers(115, 135))
            dia_bp = int(rng.integers(72, 85))
            sugar = int(rng.integers(95, 120))

        exercise.append({"date": day, "운동종류": "걷기" if ex_min > 0 else "-",
                          "시간(분)": ex_min, "소모칼로리": ex_min * 4})
        meals.append({"date": day, "아침": "섭취" if rng.random() > 0.1 else "결식",
                       "점심": "섭취", "저녁": "섭취" if rng.random() > 0.05 else "결식"})
        sleep.append({"date": day, "수면시간": sleep_h,
                       "수면질": "나쁨" if sleep_h < 5 else ("보통" if sleep_h < 6.5 else "좋음")})
        vitals.append({"date": day, "수축기혈압": sys_bp, "이완기혈압": dia_bp,
                        "혈당": sugar, "체중": round(68 + float(rng.uniform(-1, 1)), 1)})

    exercise_df = pd.DataFrame(exercise)
    meals_df = pd.DataFrame(meals)
    sleep_df = pd.DataFrame(sleep)
    vitals_df = pd.DataFrame(vitals)
    for d_ in [exercise_df, meals_df, sleep_df, vitals_df]:
        d_["date"] = pd.to_datetime(d_["date"])

    medications = [
        {"약품명": "암로디핀(혈압약)", "복용시간": "아침, 저녁", "용법": "1정씩"},
        {"약품명": "메트포르민(당뇨약)", "복용시간": "아침, 저녁", "용법": "1정씩"},
    ]

    med_log = []
    for d in range(60):
        day = start + timedelta(days=d)
        in_decline = day >= decline_start
        taken_morning = rng.random() > (0.45 if in_decline else 0.05)
        taken_evening = rng.random() > (0.5 if in_decline else 0.08)
        med_log.append({"date": day, "아침복용": bool(taken_morning), "저녁복용": bool(taken_evening)})
    med_log_df = pd.DataFrame(med_log)
    med_log_df["date"] = pd.to_datetime(med_log_df["date"])

    return exercise_df, meals_df, sleep_df, vitals_df, medications, med_log_df


def generate_family_care():
    rng = _rng()
    hospital_visits = pd.DataFrame([
        {"날짜": TODAY + timedelta(days=5), "병원": "OO내과", "목적": "정기 혈압/당뇨 검진",
         "동행자": "김민지", "상태": "예정"},
        {"날짜": TODAY - timedelta(days=25), "병원": "OO내과", "목적": "정기 검진",
         "동행자": "김민지", "상태": "완료"},
        {"날짜": TODAY + timedelta(days=20), "병원": "OO안과", "목적": "백내장 경과 관찰",
         "동행자": "김민수", "상태": "예정"},
    ])

    start = TODAY - timedelta(days=14)
    wellbeing, care_log = [], []
    for d in range(14):
        day = start + timedelta(days=d)
        recent_low_period = day >= TODAY - timedelta(days=10)
        checked = rng.random() > (0.5 if recent_low_period else 0.1)
        wellbeing.append({"date": day, "안부확인": bool(checked),
                           "확인자": "김민지" if d % 2 == 0 else "김민수", "방법": "전화"})
        if rng.random() > 0.6:
            care_log.append({"date": day,
                              "활동": str(rng.choice(["장보기 동행", "병원 동행", "약 챙겨드림", "말벗 방문"])),
                              "담당자": str(rng.choice(["김민지", "김민수"]))})

    wellbeing_df = pd.DataFrame(wellbeing)
    wellbeing_df["date"] = pd.to_datetime(wellbeing_df["date"])
    care_log_df = pd.DataFrame(care_log)
    if not care_log_df.empty:
        care_log_df["date"] = pd.to_datetime(care_log_df["date"])

    todos = pd.DataFrame([
        {"할일": "정기 건강검진 예약 확인", "담당": "김민지", "기한": TODAY + timedelta(days=3), "완료": False},
        {"할일": "연금 수령 계좌 확인", "담당": "김철수", "기한": TODAY + timedelta(days=1), "완료": False},
        {"할일": "혈압약 처방 리필", "담당": "김민수", "기한": TODAY + timedelta(days=7), "완료": False},
    ])
    return hospital_visits, wellbeing_df, care_log_df, todos


def generate_goals():
    return [
        {"목표": "은퇴자금 4억원 이상 유지", "종류": "자산", "목표값": 400_000_000,
         "현재값": None, "상태": "모니터링중"},
        {"목표": "주 3회 이상 운동", "종류": "건강", "목표값": 3,
         "현재값": None, "상태": "모니터링중"},
        {"목표": "혈압 140/90 이하 유지", "종류": "건강", "목표값": "140/90",
         "현재값": None, "상태": "모니터링중"},
        {"목표": "고위험 자산 비중 25% 이하 유지", "종류": "투자", "목표값": 25,
         "현재값": None, "상태": "모니터링중"},
    ]


def init_data():
    if st.session_state.get("initialized"):
        return
    family = generate_family()
    bank_accounts, pension_accounts, securities_accounts = generate_accounts()
    tx_df = generate_transactions(bank_accounts)
    holdings, trades_df, principles = generate_investment(securities_accounts)
    exercise_df, meals_df, sleep_df, vitals_df, medications, med_log_df = generate_health()
    hospital_visits, wellbeing_df, care_log_df, todos = generate_family_care()
    goals = generate_goals()

    st.session_state.family = family
    st.session_state.bank_accounts = bank_accounts
    st.session_state.pension_accounts = pension_accounts
    st.session_state.securities_accounts = securities_accounts
    st.session_state.tx_df = tx_df
    st.session_state.holdings = holdings
    st.session_state.trades_df = trades_df
    st.session_state.principles = principles
    st.session_state.exercise_df = exercise_df
    st.session_state.meals_df = meals_df
    st.session_state.sleep_df = sleep_df
    st.session_state.vitals_df = vitals_df
    st.session_state.medications = medications
    st.session_state.med_log_df = med_log_df
    st.session_state.hospital_visits = hospital_visits
    st.session_state.wellbeing_df = wellbeing_df
    st.session_state.care_log_df = care_log_df
    st.session_state.todos = todos
    st.session_state.goals = goals
    st.session_state.initialized = True


init_data()


# =========================================================
# 2. AI 분석 로직 (규칙 기반 시뮬레이션)
# =========================================================

def total_liquid_assets():
    bank_total = sum(a["balance"] for a in st.session_state.bank_accounts)
    pension_total = sum(a["balance"] for a in st.session_state.pension_accounts)
    sec_total = sum(a["balance"] for a in st.session_state.securities_accounts)
    invest_total = st.session_state.holdings["평가금액"].sum()
    return bank_total, pension_total, sec_total, invest_total


def monthly_spending_trend(tx_df):
    # 정상 소비만 반영 (이상 거래는 별도 이상탐지 영역에서 다룸)
    exp = tx_df[(tx_df["amount"] < 0) & (tx_df["flag"] != "의심")].copy()
    exp["month"] = exp["date"].dt.to_period("M").astype(str)
    trend = exp.groupby("month")["amount"].sum().abs().reset_index()
    return trend


def category_breakdown(tx_df):
    exp = tx_df[(tx_df["amount"] < 0) & (tx_df["flag"] == "정상")].copy()
    return exp.groupby("category")["amount"].sum().abs().reset_index().sort_values(
        "amount", ascending=False)


def detect_abnormal_spending(tx_df):
    normal = tx_df[tx_df["type"] != "입금"]
    mean = normal["amount"].mean()
    std = normal["amount"].std()
    flagged = tx_df[(tx_df["flag"] == "의심") | (tx_df["amount"] < mean - 3 * std)]
    return flagged


def detect_repeated_large_transfers(tx_df, threshold=3_000_000, min_count=2):
    transfers = tx_df[(tx_df["type"] == "이체") & (tx_df["amount"] < -threshold)]
    counts = transfers.groupby("counterparty").size()
    repeated = counts[counts >= min_count]
    return transfers[transfers["counterparty"].isin(repeated.index)]


def portfolio_risk_ratio(holdings):
    total = holdings["평가금액"].sum()
    high_risk = holdings[holdings["구분"].str.contains("고위험")]["평가금액"].sum()
    mid_risk = holdings[holdings["구분"].str.contains("중위험")]["평가금액"].sum()
    safe = total - high_risk - mid_risk
    return {
        "안전자산": safe, "중위험자산": mid_risk, "고위험자산": high_risk, "총자산": total,
        "고위험비중(%)": round(high_risk / total * 100, 1) if total else 0,
    }


def detect_impulsive_trades(trades_df, window_days=7, min_trades=3):
    flagged_by_rule = trades_df[trades_df["flag"] == "의심"]
    recent = trades_df[trades_df["date"] >= pd.Timestamp(TODAY - timedelta(days=window_days))]
    freq_warning = len(recent) >= min_trades
    return flagged_by_rule, freq_warning, len(recent)


def check_principle_deviation(holdings, trades_df, principles):
    risk = portfolio_risk_ratio(holdings)
    issues = []
    if risk["고위험비중(%)"] > principles["고위험자산 비중 한도(%)"]:
        issues.append(
            f"고위험자산 비중이 {risk['고위험비중(%)']}%로 원칙 한도"
            f"({principles['고위험자산 비중 한도(%)']}%)를 초과했습니다.")

    total = holdings["평가금액"].sum()
    for _, row in holdings.iterrows():
        weight = row["평가금액"] / total * 100
        if weight > principles["단일 종목 최대 비중(%)"]:
            issues.append(
                f"'{row['종목명']}' 비중이 {weight:.1f}%로 단일 종목 한도"
                f"({principles['단일 종목 최대 비중(%)']}%)를 초과했습니다.")

    current_month = pd.Timestamp(TODAY).to_period("M")
    trades_this_month = trades_df[trades_df["date"].dt.to_period("M") == current_month]
    if len(trades_this_month) > principles["월 매매 최대 횟수"]:
        issues.append(
            f"이번 달 매매 횟수가 {len(trades_this_month)}회로 원칙 한도"
            f"({principles['월 매매 최대 횟수']}회)를 초과했습니다.")

    return issues


def cash_flow_analysis(tx_df):
    monthly = tx_df.copy()
    monthly["month"] = monthly["date"].dt.to_period("M").astype(str)
    income = monthly[monthly["amount"] > 0].groupby("month")["amount"].sum()
    expense = monthly[monthly["amount"] < 0].groupby("month")["amount"].sum().abs()
    cf = pd.DataFrame({"수입": income, "지출": expense}).fillna(0)
    cf["순현금흐름"] = cf["수입"] - cf["지출"]
    return cf.reset_index()


def simulate_asset_depletion(current_assets, monthly_expense, monthly_income,
                              annual_return=0.02, years=30):
    balance = current_assets
    trajectory = []
    depletion_year = None
    for y in range(years):
        annual_net = (monthly_income - monthly_expense) * 12
        balance = balance * (1 + annual_return) + annual_net
        trajectory.append({"연차": y + 1, "예상잔액": max(balance, 0)})
        if balance <= 0 and depletion_year is None:
            depletion_year = y + 1
    return pd.DataFrame(trajectory), depletion_year


def retirement_shortfall_risk(monthly_expense, monthly_income):
    gap = monthly_expense - monthly_income
    if gap <= 0:
        return "낮음", gap
    elif gap < monthly_expense * 0.2:
        return "중간", gap
    else:
        return "높음", gap


def calc_health_score(vitals_df, exercise_df, sleep_df, days=7):
    recent_v = vitals_df.tail(days)
    recent_e = exercise_df.tail(days)
    recent_s = sleep_df.tail(days)
    score = 100
    avg_sys = recent_v["수축기혈압"].mean()
    avg_sleep = recent_s["수면시간"].mean()
    avg_ex = recent_e["시간(분)"].mean()
    if avg_sys > 140:
        score -= 25
    elif avg_sys > 130:
        score -= 10
    if avg_sleep < 5:
        score -= 20
    elif avg_sleep < 6:
        score -= 10
    if avg_ex < 15:
        score -= 25
    elif avg_ex < 25:
        score -= 10
    return max(score, 0), avg_sys, avg_sleep, avg_ex


def detect_health_decline(exercise_df, sleep_df, vitals_df, recent=10, baseline=30):
    recent_ex = exercise_df.tail(recent)["시간(분)"].mean()
    base_ex = exercise_df.iloc[-(recent + baseline):-recent]["시간(분)"].mean()
    recent_bp = vitals_df.tail(recent)["수축기혈압"].mean()
    base_bp = vitals_df.iloc[-(recent + baseline):-recent]["수축기혈압"].mean()

    issues = []
    if base_ex > 0 and recent_ex < base_ex * 0.4:
        issues.append(
            f"최근 {recent}일간 평균 운동시간이 {recent_ex:.0f}분으로 이전 대비 크게 감소했습니다 "
            f"(이전 평균 {base_ex:.0f}분).")
    if recent_bp > base_bp + 10:
        issues.append(
            f"최근 {recent}일간 평균 수축기 혈압이 {recent_bp:.0f}로 상승 추세입니다 "
            f"(이전 평균 {base_bp:.0f}).")
    return issues


def detect_account_inactivity(tx_df, days=90):
    last_tx = tx_df["date"].max()
    inactive_days = (pd.Timestamp(TODAY) - last_tx).days
    return inactive_days >= days, inactive_days


def overall_anomaly_report():
    tx_df = st.session_state.tx_df
    trades_df = st.session_state.trades_df

    report = []
    abn_spend = detect_abnormal_spending(tx_df)
    if len(abn_spend) > 0:
        report.append({"위험도": "높음", "분류": "이상 출금/송금",
                        "내용": f"최근 내역 중 {len(abn_spend)}건의 비정상적 고액 출금/이체가 감지되었습니다. "
                                 "보이스피싱 가능성이 있습니다."})

    repeated = detect_repeated_large_transfers(tx_df)
    if len(repeated) > 0:
        report.append({"위험도": "높음", "분류": "반복 고액 송금",
                        "내용": f"동일 수취인에게 반복적인 고액 송금 {len(repeated)}건이 발생했습니다."})

    flagged_trades, freq_warning, recent_count = detect_impulsive_trades(trades_df)
    if len(flagged_trades) > 0 or freq_warning:
        report.append({"위험도": "중간", "분류": "투자 패턴 급변",
                        "내용": f"최근 7일간 매매 횟수 {recent_count}건으로 평소보다 급증했으며 "
                                 "충동매매 의심 거래가 감지되었습니다."})

    inactive, inactive_days = detect_account_inactivity(tx_df)
    if inactive:
        report.append({"위험도": "중간", "분류": "계좌 장기 미사용",
                        "내용": f"주계좌 최근 거래일로부터 {inactive_days}일간 사용 내역이 없습니다."})

    health_issues = detect_health_decline(
        st.session_state.exercise_df, st.session_state.sleep_df, st.session_state.vitals_df)
    for h in health_issues:
        report.append({"위험도": "높음", "분류": "건강 이상 징후", "내용": h})

    return report


def ai_recommendations():
    recs = []
    risk = portfolio_risk_ratio(st.session_state.holdings)
    if risk["고위험비중(%)"] > st.session_state.principles["고위험자산 비중 한도(%)"]:
        recs.append("고위험자산 비중이 원칙보다 높습니다. 일부 고위험 자산을 축소하고 "
                     "안전자산 비중을 늘리는 것을 권장합니다.")

    bank_total, pension_total, sec_total, _ = total_liquid_assets()
    monthly_income = sum(a["monthly_payout"] for a in st.session_state.pension_accounts)
    trend = monthly_spending_trend(st.session_state.tx_df)
    monthly_expense = trend["amount"].mean() if len(trend) else 0
    level, gap = retirement_shortfall_risk(monthly_expense, monthly_income)
    if level != "낮음":
        recs.append(f"월 생활비 대비 연금 수입이 약 {gap:,.0f}원 부족할 것으로 예상됩니다. "
                     "지출 조정 또는 추가 인출 계획을 검토하세요.")

    if not recs:
        recs.append("현재 자산 및 건강 지표가 안정적으로 관리되고 있습니다. 지금의 습관을 유지하세요.")
    return recs


# =========================================================
# 3. 페이지 렌더링
# =========================================================

def page_dashboard():
    st.title("\U0001F3E0 오늘의 대시보드")
    fam = st.session_state.family
    st.caption(f"{fam['user']['name']}님 ({fam['user']['age']}세) · {fam['user']['retirement_status']}")

    bank_total, pension_total, sec_total, invest_total = total_liquid_assets()
    total_assets = bank_total + pension_total + sec_total
    health_score, *_ = calc_health_score(
        st.session_state.vitals_df, st.session_state.exercise_df, st.session_state.sleep_df)
    anomalies = overall_anomaly_report()
    high_risk_count = len([a for a in anomalies if a["위험도"] == "높음"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 자산", f"{total_assets:,.0f}원")
    c2.metric("건강 점수", f"{health_score}/100")
    c3.metric("투자 자산", f"{invest_total:,.0f}원")
    c4.metric("위험 알림", f"{high_risk_count}건")

    st.divider()
    left, right = st.columns([1.3, 1])

    with left:
        st.subheader("\U0001F4CB 오늘의 할 일")
        todos = st.session_state.todos
        for i, row in todos.iterrows():
            st.checkbox(f"{row['할일']} (담당: {row['담당']}, 기한: {row['기한']})",
                        value=bool(row["완료"]), key=f"dash_todo_{i}")

        st.subheader("\U0001F6A8 위험 알림")
        if anomalies:
            for a in anomalies:
                cls = "risk-high" if a["위험도"] == "높음" else "risk-mid"
                st.markdown(
                    f"<div class='{cls}'><b>[{a['위험도']}] {a['분류']}</b><br>{a['내용']}</div>",
                    unsafe_allow_html=True)
        else:
            st.success("현재 특이사항이 없습니다.")

    with right:
        st.subheader("\U0001F4A1 AI 추천 사항")
        for r in ai_recommendations():
            st.info(r)

        st.subheader("\U0001F46A 가족 케어 현황")
        wb = st.session_state.wellbeing_df.tail(5)[["date", "안부확인", "확인자"]]
        st.dataframe(wb, width='stretch', hide_index=True)

    st.divider()
    st.subheader("자산 및 투자 현황 요약")
    cc1, cc2 = st.columns(2)
    with cc1:
        fig = px.pie(names=["은행", "연금", "증권"], values=[bank_total, pension_total, sec_total],
                     hole=0.4, title="자산 구성")
        st.plotly_chart(fig, width='stretch')
    with cc2:
        risk = portfolio_risk_ratio(st.session_state.holdings)
        fig2 = px.bar(x=["안전자산", "중위험자산", "고위험자산"],
                       y=[risk["안전자산"], risk["중위험자산"], risk["고위험자산"]],
                       title="투자자산 위험도 구성")
        st.plotly_chart(fig2, width='stretch')


def page_assets():
    st.title("\U0001F4B0 자산·계좌 관리")
    tabs = st.tabs(["계좌 현황", "입출금 내역", "소비 패턴 분석", "연금 관리", "투자 현황", "투자 경고 (AI)"])

    with tabs[0]:
        st.subheader("은행 계좌")
        st.dataframe(pd.DataFrame(st.session_state.bank_accounts), width='stretch', hide_index=True)
        st.subheader("연금 계좌")
        st.dataframe(pd.DataFrame(st.session_state.pension_accounts), width='stretch', hide_index=True)
        st.subheader("증권 계좌")
        st.dataframe(pd.DataFrame(st.session_state.securities_accounts), width='stretch', hide_index=True)
        bank_total, pension_total, sec_total, _ = total_liquid_assets()
        st.metric("총 자산 합계", f"{bank_total + pension_total + sec_total:,.0f}원")

    with tabs[1]:
        st.subheader("입출금 내역")
        tx_df = st.session_state.tx_df.sort_values("date", ascending=False)
        st.dataframe(tx_df[["date", "type", "category", "amount", "counterparty", "flag"]],
                     width='stretch', hide_index=True)

    with tabs[2]:
        st.subheader("월별 소비 패턴")
        trend = monthly_spending_trend(st.session_state.tx_df)
        st.plotly_chart(px.bar(trend, x="month", y="amount",
                                labels={"amount": "지출액", "month": "월"}),
                         width='stretch')
        st.subheader("카테고리별 지출 비중")
        cat = category_breakdown(st.session_state.tx_df)
        st.plotly_chart(px.pie(cat, names="category", values="amount", hole=0.3),
                         width='stretch')
        st.subheader("\U0001F50D 이상 지출 탐지")
        abn = detect_abnormal_spending(st.session_state.tx_df)
        if len(abn) > 0:
            st.warning(f"{len(abn)}건의 비정상적 출금/이체가 감지되었습니다.")
            cols = [c for c in ["date", "type", "amount", "counterparty", "note"] if c in abn.columns]
            st.dataframe(abn[cols], width='stretch', hide_index=True)
        else:
            st.success("특이 지출이 발견되지 않았습니다.")

    with tabs[3]:
        st.subheader("연금 수령 일정 및 예상 잔액")
        for p in st.session_state.pension_accounts:
            if p["monthly_payout"] > 0:
                st.write(f"**{p['type']}**: 매월 {p['payout_day']}일 {p['monthly_payout']:,}원 수령 예정 "
                         f"(현재 잔액 {p['balance']:,}원)")
            else:
                st.write(f"**{p['type']}**: 현재 잔액 {p['balance']:,}원 (아직 수령 개시 전)")

    with tabs[4]:
        st.subheader("투자 자산 비중 및 수익률")
        holdings = st.session_state.holdings
        st.dataframe(holdings, width='stretch', hide_index=True)
        st.plotly_chart(px.pie(holdings, names="종목명", values="평가금액", hole=0.3, title="종목별 비중"),
                         width='stretch')
        st.plotly_chart(px.bar(holdings, x="종목명", y="수익률", title="종목별 수익률(%)",
                                color="수익률", color_continuous_scale="RdYlGn"),
                         width='stretch')

    with tabs[5]:
        st.subheader("\U0001F916 AI 충동매매 경고")
        flagged_trades, freq_warning, recent_count = detect_impulsive_trades(st.session_state.trades_df)
        if len(flagged_trades) > 0:
            st.error(f"\u26A0\uFE0F 최근 충동매매 의심 거래 {len(flagged_trades)}건이 감지되었습니다.")
            st.dataframe(flagged_trades[["date", "종목명", "구분", "금액", "note"]],
                         width='stretch', hide_index=True)
        if freq_warning:
            st.warning(f"최근 7일간 매매 횟수가 {recent_count}건으로 평소보다 잦습니다. "
                       "감정적 매매가 아닌지 점검해보세요.")
        if len(flagged_trades) == 0 and not freq_warning:
            st.success("최근 충동매매 패턴이 감지되지 않았습니다.")

        st.subheader("투자 원칙 이탈 여부")
        st.json(st.session_state.principles)
        issues = check_principle_deviation(st.session_state.holdings, st.session_state.trades_df,
                                            st.session_state.principles)
        if issues:
            for i in issues:
                st.warning(i)
        else:
            st.success("현재 포트폴리오는 설정한 투자 원칙을 준수하고 있습니다.")


def page_ai_financial():
    st.title("\U0001F4CA AI 금융 분석")
    tabs = st.tabs(["소비 습관", "위험자산 비중", "현금흐름", "은퇴 자산 소진 예측", "생활비 부족 가능성", "AI 개선 제안"])

    with tabs[0]:
        cat = category_breakdown(st.session_state.tx_df)
        st.plotly_chart(px.bar(cat, x="category", y="amount", title="카테고리별 누적 지출"),
                         width='stretch')
        if len(cat) > 0:
            top_cat = cat.iloc[0]
            st.info(f"가장 큰 지출 항목은 '{top_cat['category']}'이며, 누적 {top_cat['amount']:,.0f}원을 지출했습니다.")

    with tabs[1]:
        risk = portfolio_risk_ratio(st.session_state.holdings)
        st.plotly_chart(px.pie(names=["안전자산", "중위험자산", "고위험자산"],
                                values=[risk["안전자산"], risk["중위험자산"], risk["고위험자산"]], hole=0.4),
                         width='stretch')
        st.metric("고위험 자산 비중", f"{risk['고위험비중(%)']}%")
        if risk["고위험비중(%)"] > 25:
            st.error("고위험 자산 비중이 시니어 권장 수준(25%)을 초과했습니다.")
        else:
            st.success("고위험 자산 비중이 적정 수준입니다.")

    with tabs[2]:
        cf = cash_flow_analysis(st.session_state.tx_df)
        st.plotly_chart(px.bar(cf, x="month", y=["수입", "지출"], barmode="group"),
                         width='stretch')
        st.plotly_chart(px.line(cf, x="month", y="순현금흐름", markers=True),
                         width='stretch')

    bank_total, pension_total, sec_total, _ = total_liquid_assets()
    total_assets = bank_total + pension_total + sec_total
    monthly_income = sum(a["monthly_payout"] for a in st.session_state.pension_accounts)
    trend = monthly_spending_trend(st.session_state.tx_df)
    raw_default = int(trend["amount"].mean()) if len(trend) else 1_500_000
    default_expense = min(max(raw_default, 1_000_000), 5_000_000)

    with tabs[3]:
        monthly_expense = st.slider("예상 월 생활비", 1_000_000, 5_000_000, default_expense, step=100_000)
        annual_return = st.slider("연 기대수익률(%)", 0.0, 6.0, 2.0, step=0.5) / 100
        traj, depletion_year = simulate_asset_depletion(total_assets, monthly_expense, monthly_income, annual_return)
        st.plotly_chart(px.line(traj, x="연차", y="예상잔액", markers=True), width='stretch')
        if depletion_year:
            st.warning(f"현재 소비/수입 패턴 유지 시 약 {depletion_year}년차에 자산이 소진될 것으로 예측됩니다.")
        else:
            st.success(f"향후 {len(traj)}년간 자산이 유지될 것으로 예측됩니다.")

    with tabs[4]:
        level, gap = retirement_shortfall_risk(monthly_expense, monthly_income)
        msg = f"노후 생활비 부족 위험도: {level} (월 {abs(gap):,.0f}원 {'부족' if gap > 0 else '여유'})"
        if level == "낮음":
            st.success(msg)
        elif level == "중간":
            st.warning(msg)
        else:
            st.error(msg)

    with tabs[5]:
        st.subheader("AI 개선 방안 제안")
        for r in ai_recommendations():
            st.write(f"- {r}")


def page_health():
    st.title("\u2764\uFE0F 건강 관리")
    tabs = st.tabs(["오늘 기록 입력", "운동 기록", "식사 기록", "수면 기록", "건강 지표", "복약 관리", "건강 변화 추이"])

    with tabs[0]:
        st.subheader("오늘의 건강 기록 입력")
        with st.form("health_form"):
            c1, c2, c3 = st.columns(3)
            ex_min = c1.number_input("오늘 운동 시간(분)", 0, 180, 30)
            sleep_h = c2.number_input("어제 수면 시간(시간)", 0.0, 12.0, 6.5, step=0.5)
            sys_bp = c3.number_input("수축기 혈압", 80, 220, 125)
            dia_bp = c1.number_input("이완기 혈압", 50, 140, 80)
            sugar = c2.number_input("혈당", 60, 300, 105)
            weight = c3.number_input("체중(kg)", 30.0, 150.0, 68.0)
            submitted = st.form_submit_button("저장")
            if submitted:
                today_ts = pd.Timestamp(TODAY)
                st.session_state.exercise_df = pd.concat([
                    st.session_state.exercise_df,
                    pd.DataFrame([{"date": today_ts, "운동종류": "걷기", "시간(분)": ex_min,
                                    "소모칼로리": ex_min * 4}])], ignore_index=True)
                st.session_state.sleep_df = pd.concat([
                    st.session_state.sleep_df,
                    pd.DataFrame([{"date": today_ts, "수면시간": sleep_h, "수면질": "보통"}])],
                    ignore_index=True)
                st.session_state.vitals_df = pd.concat([
                    st.session_state.vitals_df,
                    pd.DataFrame([{"date": today_ts, "수축기혈압": sys_bp, "이완기혈압": dia_bp,
                                    "혈당": sugar, "체중": weight}])], ignore_index=True)
                st.success("오늘의 건강 기록이 저장되었습니다.")
                st.rerun()

    with tabs[1]:
        st.plotly_chart(px.line(st.session_state.exercise_df.tail(30), x="date", y="시간(분)",
                                 markers=True, title="최근 30일 운동 시간"), width='stretch')

    with tabs[2]:
        st.dataframe(st.session_state.meals_df.tail(14), width='stretch', hide_index=True)

    with tabs[3]:
        st.plotly_chart(px.bar(st.session_state.sleep_df.tail(30), x="date", y="수면시간",
                                title="최근 30일 수면 시간"), width='stretch')

    with tabs[4]:
        v = st.session_state.vitals_df.tail(30)
        st.plotly_chart(px.line(v, x="date", y=["수축기혈압", "이완기혈압"], title="혈압 추이"),
                         width='stretch')
        st.plotly_chart(px.line(v, x="date", y="혈당", title="혈당 추이"), width='stretch')

    with tabs[5]:
        st.subheader("복약 알림")
        for m in st.session_state.medications:
            st.write(f"\U0001F48A **{m['약품명']}** - {m['복용시간']} {m['용법']}")
        st.subheader("최근 복약 이행률")
        recent_log = st.session_state.med_log_df.tail(14)
        adherence = (recent_log["아침복용"].mean() + recent_log["저녁복용"].mean()) / 2 * 100
        st.metric("최근 14일 복약 이행률", f"{adherence:.0f}%")
        if adherence < 70:
            st.error("복약 이행률이 저조합니다. 보호자 확인이 필요합니다.")

    with tabs[6]:
        score, avg_sys, avg_sleep, avg_ex = calc_health_score(
            st.session_state.vitals_df, st.session_state.exercise_df, st.session_state.sleep_df)
        st.metric("건강 점수", f"{score}/100")
        st.caption(f"최근 7일 평균 - 수축기혈압 {avg_sys:.0f}, 수면 {avg_sleep:.1f}시간, 운동 {avg_ex:.0f}분")
        issues = detect_health_decline(
            st.session_state.exercise_df, st.session_state.sleep_df, st.session_state.vitals_df)
        if issues:
            for i in issues:
                st.error(i)
            st.warning("\U0001F6A8 건강 이상 징후가 감지되어 보호자에게 알림이 전송되었습니다. (모의)")
        else:
            st.success("건강 지표가 안정적으로 유지되고 있습니다.")


def page_family_care():
    st.title("\U0001F46A 가족 케어")
    tabs = st.tabs(["케어 대상 등록", "병원 일정", "복약 확인", "안부 확인", "돌봄 활동 기록", "할 일 / 일정"])

    with tabs[0]:
        st.dataframe(pd.DataFrame(st.session_state.family["members"]), width='stretch', hide_index=True)
        with st.expander("케어 대상 추가"):
            with st.form("add_member"):
                name = st.text_input("이름")
                relation = st.text_input("관계")
                age = st.number_input("나이", 0, 120, 60)
                if st.form_submit_button("추가") and name:
                    st.session_state.family["members"].append(
                        {"id": f"M{len(st.session_state.family['members']) + 1}",
                         "name": name, "relation": relation, "age": age,
                         "care_target": True, "role": "-"})
                    st.success(f"{name}님이 추가되었습니다.")
                    st.rerun()

    with tabs[1]:
        st.dataframe(st.session_state.hospital_visits, width='stretch', hide_index=True)

    with tabs[2]:
        st.subheader("복약 확인 현황")
        st.dataframe(st.session_state.med_log_df.tail(10), width='stretch', hide_index=True)

    with tabs[3]:
        st.subheader("안부 확인 체크")
        st.checkbox("오늘 안부 확인 완료", value=False, key="today_wellbeing")
        st.dataframe(st.session_state.wellbeing_df.tail(14), width='stretch', hide_index=True)

    with tabs[4]:
        st.subheader("돌봄 활동 기록")
        if not st.session_state.care_log_df.empty:
            st.dataframe(st.session_state.care_log_df.sort_values("date", ascending=False),
                         width='stretch', hide_index=True)
        with st.form("add_care_log"):
            activity = st.selectbox("활동 종류", ["장보기 동행", "병원 동행", "약 챙겨드림", "말벗 방문", "기타"])
            person = st.text_input("담당자", "김민지")
            if st.form_submit_button("기록 추가"):
                new_row = pd.DataFrame([{"date": pd.Timestamp(TODAY), "활동": activity, "담당자": person}])
                st.session_state.care_log_df = pd.concat([st.session_state.care_log_df, new_row],
                                                           ignore_index=True)
                st.success("돌봄 활동이 기록되었습니다.")
                st.rerun()

    with tabs[5]:
        st.subheader("가족 할 일 / 일정")
        todos = st.session_state.todos
        for i, row in todos.iterrows():
            done = st.checkbox(f"{row['할일']} - 담당:{row['담당']}, 기한:{row['기한']}",
                                value=bool(row["완료"]), key=f"fc_todo_{i}")
            st.session_state.todos.at[i, "완료"] = done


def page_anomaly():
    st.title("\U0001F6A8 이상 행동 감지")
    report = overall_anomaly_report()

    if not report:
        st.success("현재 감지된 이상 행동이 없습니다.")
    else:
        st.error(f"총 {len(report)}건의 이상 징후가 감지되었습니다. 보호자에게 즉시 알림이 전송되었습니다. (모의 알림)")
        for a in report:
            cls = "risk-high" if a["위험도"] == "높음" else "risk-mid"
            st.markdown(f"<div class='{cls}'><b>[{a['위험도']}] {a['분류']}</b><br>{a['내용']}</div>",
                        unsafe_allow_html=True)

    st.divider()
    st.subheader("세부 탐지 항목")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**\u2460 평소와 다른 큰 금액 출금**")
        st.dataframe(detect_abnormal_spending(st.session_state.tx_df)[["date", "amount", "counterparty"]],
                     width='stretch', hide_index=True)
        st.markdown("**\u2461 반복적인 고액 송금**")
        st.dataframe(detect_repeated_large_transfers(st.session_state.tx_df)[["date", "amount", "counterparty"]],
                     width='stretch', hide_index=True)
        st.markdown("**\u2462 투자 패턴 급변**")
        flagged_trades, freq_warning, recent_count = detect_impulsive_trades(st.session_state.trades_df)
        st.write(f"최근 7일 매매 횟수: {recent_count}건")
        st.dataframe(flagged_trades[["date", "종목명", "구분", "금액"]], width='stretch', hide_index=True)
    with c2:
        st.markdown("**\u2463 장기간 계좌 미사용**")
        inactive, days_ = detect_account_inactivity(st.session_state.tx_df)
        st.write(f"마지막 거래로부터 {days_}일 경과" + (" \u26A0\uFE0F" if inactive else " (정상)"))
        st.markdown("**\u2464 건강 기록/활동량 급감**")
        h_issues = detect_health_decline(
            st.session_state.exercise_df, st.session_state.sleep_df, st.session_state.vitals_df)
        if h_issues:
            for i in h_issues:
                st.write(f"- {i}")
        else:
            st.write("특이사항 없음")


def page_ai_agent():
    st.title("\U0001F916 AI 에이전트")
    tabs = st.tabs(["목표 관리", "행동 기록", "일정 리마인드", "전문가 의견 요약", "맞춤 행동 제안"])

    bank_total, pension_total, sec_total, _ = total_liquid_assets()
    total_assets = bank_total + pension_total + sec_total
    risk = portfolio_risk_ratio(st.session_state.holdings)
    recent_ex = st.session_state.exercise_df.tail(7)
    weekly_exercise_days = int((recent_ex["시간(분)"] > 0).sum())
    avg_bp = st.session_state.vitals_df.tail(7)[["수축기혈압", "이완기혈압"]].mean()

    with tabs[0]:
        st.subheader("설정된 목표")
        goals = st.session_state.goals
        for g in goals:
            if g["종류"] == "자산":
                g["현재값"] = total_assets
                g["상태"] = "달성" if total_assets >= g["목표값"] else "미달성"
            elif g["종류"] == "투자":
                g["현재값"] = risk["고위험비중(%)"]
                g["상태"] = "달성" if risk["고위험비중(%)"] <= g["목표값"] else "주의"
            elif "운동" in g["목표"]:
                g["현재값"] = weekly_exercise_days
                g["상태"] = "달성" if weekly_exercise_days >= g["목표값"] else "미달성"
            elif "혈압" in g["목표"]:
                g["현재값"] = f"{avg_bp['수축기혈압']:.0f}/{avg_bp['이완기혈압']:.0f}"
                g["상태"] = "달성" if avg_bp["수축기혈압"] <= 140 and avg_bp["이완기혈압"] <= 90 else "주의"

        goals_display = pd.DataFrame(goals).copy()
        goals_display["목표값"] = goals_display["목표값"].astype(str)
        goals_display["현재값"] = goals_display["현재값"].astype(str)
        st.dataframe(goals_display, width='stretch', hide_index=True)

        with st.form("new_goal"):
            new_goal = st.text_input("새 목표 추가")
            if st.form_submit_button("추가") and new_goal:
                st.session_state.goals.append(
                    {"목표": new_goal, "종류": "기타", "목표값": None, "현재값": None, "상태": "모니터링중"})
                st.success("새 목표가 추가되었습니다.")
                st.rerun()

    with tabs[1]:
        st.subheader("최근 행동 기록")
        combined = []
        for _, r in st.session_state.trades_df.tail(5).iterrows():
            combined.append({"date": r["date"], "영역": "투자", "내용": f"{r['종목명']} {r['구분']} {r['금액']:,}원"})
        for _, r in st.session_state.tx_df.tail(5).iterrows():
            combined.append({"date": r["date"], "영역": "금융", "내용": f"{r['category']} {r['amount']:,}원"})
        st.dataframe(pd.DataFrame(combined).sort_values("date", ascending=False),
                     width='stretch', hide_index=True)

    with tabs[2]:
        st.subheader("다가오는 일정")
        upcoming = st.session_state.hospital_visits[st.session_state.hospital_visits["상태"] == "예정"]
        for _, r in upcoming.iterrows():
            st.info(f"\U0001F4C5 {r['날짜']} - {r['병원']} ({r['목적']}), 동행: {r['동행자']}")
        pending_todos = st.session_state.todos[st.session_state.todos["완료"] == False]  # noqa: E712
        for _, r in pending_todos.iterrows():
            st.warning(f"\u23F0 {r['할일']} - 기한: {r['기한']}")

    with tabs[3]:
        st.subheader("전문가 의견 요약 (AI 종합)")
        issues = check_principle_deviation(st.session_state.holdings, st.session_state.trades_df,
                                            st.session_state.principles)
        st.write("**투자 전문가 관점:**")
        if issues:
            for i in issues:
                st.write(f"- {i}")
        else:
            st.write("- 현재 포트폴리오는 시니어 투자자에게 적합한 안전자산 중심 구성을 유지하고 있습니다.")

        st.write("**건강 전문가 관점:**")
        health_issues = detect_health_decline(
            st.session_state.exercise_df, st.session_state.sleep_df, st.session_state.vitals_df)
        if health_issues:
            for i in health_issues:
                st.write(f"- {i}")
        else:
            st.write("- 현재 활동량과 혈압 관리가 양호한 편입니다.")

    with tabs[4]:
        st.subheader("장기 생활 습관 코칭")
        for r in ai_recommendations():
            st.write(f"\u2705 {r}")
        st.write("\u2705 매일 최소 20~30분 걷기 운동을 꾸준히 유지하는 것을 권장합니다.")
        st.write("\u2705 투자 결정 전 24시간 숙려 기간을 갖는 습관을 들이는 것을 권장합니다.")


# =========================================================
# 4. 메인 / 사이드바 네비게이션
# =========================================================

def main():
    st.sidebar.title("\U0001F3E6 실버 라이프\n웰스 에이전트")
    fam = st.session_state.family
    st.sidebar.write(f"\U0001F464 {fam['user']['name']} ({fam['user']['age']}세)")
    st.sidebar.caption(fam["user"]["retirement_status"])
    st.sidebar.divider()

    menu = st.sidebar.radio("메뉴", [
        "\U0001F3E0 대시보드",
        "\U0001F4B0 자산·계좌 관리",
        "\U0001F4CA AI 금융 분석",
        "\u2764\uFE0F 건강 관리",
        "\U0001F46A 가족 케어",
        "\U0001F6A8 이상 행동 감지",
        "\U0001F916 AI 에이전트",
    ])

    st.sidebar.divider()
    st.sidebar.markdown(
        "<span class='small-caption'>\u26A0\uFE0F 본 서비스의 모든 금융/건강 데이터는 "
        "시연을 위한 가상(Mock) 데이터입니다.</span>", unsafe_allow_html=True)

    if menu == "\U0001F3E0 대시보드":
        page_dashboard()
    elif menu == "\U0001F4B0 자산·계좌 관리":
        page_assets()
    elif menu == "\U0001F4CA AI 금융 분석":
        page_ai_financial()
    elif menu == "\u2764\uFE0F 건강 관리":
        page_health()
    elif menu == "\U0001F46A 가족 케어":
        page_family_care()
    elif menu == "\U0001F6A8 이상 행동 감지":
        page_anomaly()
    elif menu == "\U0001F916 AI 에이전트":
        page_ai_agent()


if __name__ == "__main__":
    main()
