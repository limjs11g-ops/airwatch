"""정보관 401호 공기 현황 - 실시간 웹 화면 (Streamlit)
라즈베리파이 → Supabase → 이 화면 (1분마다 저절로 새로 불러옴)
바깥 공기: 에어코리아(미세먼지) + 기상청 초단기실황(기온·습도) - 공공데이터포털
"""
import math
import os
from datetime import datetime, timedelta, timezone

import altair as alt
import pandas as pd
import requests
import streamlit as st

import streamlit.components.v1 as components

URL = "https://tprfmmompqsjzphfvfyw.supabase.co/rest/v1"
KEY = "sb_publishable_Uzj5v0HgZ7Fke9J8jVA5FQ_h25mN-Hm"   # 읽기 전용 공개 열쇠
KST = timezone(timedelta(hours=9))
ROOM = "정보관 401호"

STATION = "옥천읍"      # 에어코리아 측정소
NX, NY = 71, 99         # 기상청 격자 — 정보관 좌표로 계산한 칸 (충북 옥천읍)

LAW_AT = 1000    # 학교보건법 기준 (넘으면 안 되는 선)
OPEN_AT = 800    # 이 이상이면 환기 (학교 기준 1,000보다 미리)
WARN_AT = 600    # 이 이상이면 곧 환기 (599까지 좋음)
CLOSE_AT = 500   # 연 뒤 이 아래로 내려오면 닫기 (바깥 공기 약 420ppm)
GAS_ALARM = 400  # MQ-2 가스센서 경보 기준 (0~1023 센서 지수, 아두이노와 같은 값)

st.set_page_config(page_title=f"{ROOM} 공기 현황", page_icon="🪟", layout="centered")
st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 760px;}
.big {font-size: 64px; font-weight: 900; line-height: 1; margin: 0;}
.unit {font-size: 22px; font-weight: 700; color: #6B7280;}
.lamp {border-radius: 24px; padding: 28px 30px; color: #fff; margin: 8px 0 18px;}
.lamp h2 {color: #fff; margin: 0 0 6px; font-size: 34px;}
.lamp p {margin: 0; font-size: 18px; opacity: .95;}
.card {border: 1px solid #E5E7EB; border-radius: 18px; padding: 18px 20px; height: 100%;}
.label {font-size: 15px; color: #6B7280; margin-bottom: 6px;}
.mid {font-size: 36px; font-weight: 800;}
.small {font-size: 26px; font-weight: 800;}
.note {font-size: 13px; color: #6B7280; margin-top: 4px;}
.bn {display: grid; grid-template-columns: 1.35fr 1fr 1fr; gap: 10px; margin: 0 0 18px;}
.bn .t {border: 1px solid rgba(128,128,128,.3); border-radius: 16px; padding: 12px 14px;}
.bn .t1 {grid-row: span 2; display: flex; flex-direction: column; justify-content: center;}
.bn .lb {font-size: 13px; color: #6B7280; font-weight: 700;}
.bn .n1 {font-size: 68px; font-weight: 900; line-height: 1; margin: 6px 0 2px;}
.bn .n {font-size: 32px; font-weight: 900; line-height: 1.15; margin-top: 2px;}
.bn .u {font-size: 15px; font-weight: 700; color: #6B7280; margin-left: 3px;}
.bn .s {font-size: 12px; margin-top: 3px; color: #6B7280; line-height: 1.4;}
@media (max-width: 640px) {.bn {grid-template-columns: 1fr 1fr;} .bn .t1 {grid-column: span 2; grid-row: auto;}}
.strip {margin: 0 0 18px;}
.strip .bn {margin: 0;}
.vtg {display: flex; justify-content: flex-end; margin: 0 0 8px;}
.vtg .aw-vb {font-size: 13px; padding: 4px 12px; border: 1px solid rgba(128,128,128,.4); background: transparent;
  color: #6B7280; cursor: pointer;}
.vtg .aw-vb:first-child {border-radius: 8px 0 0 8px;} .vtg .aw-vb:last-child {border-radius: 0 8px 8px 0; border-left: 0;}
.strip[data-view="h"] .aw-vb[data-v="h"], .strip[data-view="v"] .aw-vb[data-v="v"] {background: rgba(139,92,246,.15);
  color: #8B5CF6; font-weight: 700;}
.strip[data-view="h"] .bv, .strip[data-view="v"] .bn {display: none;}
.bv {display: flex; flex-direction: column; gap: 8px;}
.bv .r {display: grid; grid-template-columns: minmax(150px, 1.2fr) 150px 1.6fr; align-items: center; gap: 16px;
  border: 1px solid rgba(128,128,128,.3); border-radius: 14px; padding: 10px 16px;}
.bv .n {font-size: 30px; font-weight: 900; line-height: 1.1;}
.bv .r {padding-right: 46px;}
.bv .lb {font-size: 14px; color: #6B7280; font-weight: 700;}
.bv .s {font-size: 12px; margin-top: 2px; color: #6B7280; line-height: 1.4;}
.bv .u {font-size: 15px; font-weight: 700; color: #6B7280; margin-left: 3px;}
.mb {position: relative; height: 9px; background: rgba(128,128,128,.18); border-radius: 5px; margin-top: 9px;}
.bv .mb {margin-top: 0;}
.mb .bd {position: absolute; top: 0; bottom: 0; background: rgba(34,197,94,.35); border-radius: 5px;}
.mb .lm {position: absolute; top: -4px; bottom: -4px; border-left: 2px dashed #DC2626;}
.mb .dt {position: absolute; top: 50%; width: 13px; height: 13px; border-radius: 50%; transform: translate(-50%, -50%);
  border: 2px solid #fff;}
@media (max-width: 640px) {.bv .r {grid-template-columns: 1fr auto; gap: 6px 12px;} .bv .r .mb {grid-column: span 2;}}
.cg {display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px;}
.cg > div > .card.cc {height: calc(100% - 12px);}
@media (max-width: 640px) {.cg {grid-template-columns: 1fr;}}
.gram {font-size: 13px; font-weight: 700; color: #6B7280;}
.gauge {position: relative; height: 9px; border-radius: 6px; background: rgba(128,128,128,.22); margin-top: 14px;}
.gauge .fill {position: absolute; left: 0; top: 0; bottom: 0; border-radius: 6px; opacity: .85;}
.gauge .band {position: absolute; top: -3px; bottom: -3px; border-radius: 3px; background: rgba(42,157,143,.35);}
.gauge .zone {position: absolute; top: 0; bottom: 0;}
.gauge .mark {position: absolute; top: -5px; bottom: -5px; width: 2px;}
.gauge .tk {position: absolute; bottom: -6px; width: 1px; height: 5px; background: rgba(128,128,128,.7);}
.gauge .dot {position: absolute; top: 50%; width: 12px; height: 12px; border-radius: 50%; background: #fff;
             border: 3px solid; transform: translate(-50%, -50%);}
.ticks {position: relative; height: 14px; margin-top: 7px; font-size: 10px; color: #6B7280;}
.ticks span {position: absolute; transform: translateX(-50%); white-space: nowrap;}
.rng {position: relative; height: 13px; border-radius: 7px; background: rgba(128,128,128,.22); margin-top: 6px;}
.rng .band {position: absolute; top: -3px; bottom: -3px; border-radius: 3px; background: rgba(42,157,143,.3);}
.rng .mark {position: absolute; top: -5px; bottom: -5px; width: 2px;}
.rng .tk {position: absolute; bottom: -6px; width: 1px; height: 5px; background: rgba(128,128,128,.7);}
.rng .span {position: absolute; top: 1px; bottom: 1px; border-radius: 6px;}
.rng .span.out {top: 3px; bottom: 3px; opacity: .75;
  background-image: repeating-linear-gradient(90deg, transparent 0 5px, rgba(0,0,0,.35) 5px 8px);}
.rng .end {position: absolute; top: 50%; width: 10px; height: 10px; border-radius: 50%; background: #fff;
           border: 3px solid; transform: translate(-50%, -50%);}
.lrow {display: flex; font-size: 11px; white-space: nowrap; margin-top: 4px; min-height: 16px;}
.lrow.o {color: #6B7280;} .lrow b {font-size: 12px;}
.lrow .l {text-align: right; min-width: max-content;} .lrow .r {min-width: max-content;}
.lrow .gap {min-width: 8px;}
.ai {border: 2px solid #8B5CF6; border-radius: 18px; padding: 16px 20px; margin: -4px 0 18px;
     background: linear-gradient(135deg, rgba(139,92,246,.14), rgba(139,92,246,.03));}
.aitop {display: flex; justify-content: space-between; align-items: center; color: #8B5CF6; font-size: 17px;}
.tag {font-size: 11px; background: rgba(139,92,246,.18); border-radius: 999px; padding: 3px 10px; margin-left: 6px;}
.aibody {font-size: 17px; line-height: 1.75; margin: 8px 0 4px;}
.aioff {border: 1px dashed #9CA3AF; border-radius: 14px; padding: 10px 16px; margin: -4px 0 18px;
        font-size: 13px; color: #6B7280;}
.key {font-size: 13px; margin: 2px 0 10px;} .key i {display: inline-block; width: 11px; height: 11px;
     border-radius: 50%; margin: 0 5px -1px 12px;}
.sub2 {font-size: 13px; color: #6B7280;}
.card.cc {padding: 14px 18px 8px; margin-bottom: 12px; height: auto;}
.ct {font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;}
.vd {font-size: 11.5px; font-weight: 700; border: 1.5px solid; border-radius: 999px; padding: 0 8px;}
.cs {font-size: 12px; color: #6B7280; margin: 2px 0 4px; min-height: 34px;}
.tr {position: relative; padding-top: 22px; margin-left: 40px;}
.tr .ok {position: absolute; top: 18px; bottom: 0; background: rgba(34,197,94,.13);
         border-left: 2px solid rgba(34,197,94,.7); border-right: 2px solid rgba(34,197,94,.7);}
.tr .oklab {position: absolute; top: 0; transform: translateX(-50%); font-size: 11px; color: #16A34A; white-space: nowrap;}
.tr-r {position: relative; height: 40px;}
.tr-r .nm {position: absolute; left: -40px; top: 9px; font-size: 12.5px;}
.tr-r .ln {position: absolute; left: 0; right: 0; top: 15px; height: 6px; border-radius: 3px; background: rgba(128,128,128,.22);}
.tr-r .pt {position: absolute; top: 50%; width: 14px; height: 14px; border-radius: 50%;
           transform: translate(-50%, -50%); box-shadow: 0 0 0 3px rgba(128,128,128,.25);}
.tr-r .pill {position: absolute; top: -3px; height: 12px; border-radius: 6px;}
.tr-r .vl {position: absolute; top: -21px; transform: translateX(-50%); font-size: 13px; font-weight: 800; white-space: nowrap;}
.tr-r .vl.none {top: -7px; color: #6B7280; font-weight: 500; font-size: 12px;}
.ax {position: relative; height: 16px; margin: 2px 0 4px 40px; font-size: 10px; color: #6B7280;}
.ax span {position: absolute; transform: translateX(-50%); white-space: nowrap;}
.lgbox {border: 1px dashed rgba(128,128,128,.5); border-radius: 12px; padding: 10px 14px; margin: 6px 0 8px;}
.lgt {font-size: 13px; font-weight: 700; margin-bottom: 4px;}
.lgg {display: grid; grid-template-columns: 1fr 1fr; gap: 4px 16px;}
.lgi {display: flex; align-items: center; gap: 8px; font-size: 12.5px;}
.tr .conn {position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; opacity: 0; transition: opacity .15s;}
.tr .conn line {stroke: #E5E7EB; stroke-width: 2.5; stroke-dasharray: 5 4;}
.tr .dlab {position: absolute; top: 51px; font-size: 11.5px; font-weight: 700; line-height: 1.5;
           white-space: nowrap; padding: 0 8px; border-radius: 999px; background: rgba(17,24,39,.92); color: #F9FAFB;
           border: 1px solid #9CA3AF; pointer-events: none; opacity: 0; transition: opacity .15s; z-index: 3;}
.tr:has(.pt:hover) .conn, .tr:has(.pt.i:hover) .dlab.i, .tr:has(.pt.o:hover) .dlab.o,
.tr.force .conn, .tr.force .dlab.i {opacity: 1;}
.tr-r .pt {cursor: pointer; z-index: 2;} .tr-r .pt:hover {transform: translate(-50%, -50%) scale(1.25);}
</style>
""", unsafe_allow_html=True)


def secret(name):
    try:
        return st.secrets.get(name, "")
    except Exception:
        return os.environ.get(name, "")


# ───────── 실내 (Supabase) ─────────
def get(path):
    r = requests.get(f"{URL}/{path}", headers={"apikey": KEY}, timeout=10)
    r.raise_for_status()
    return r.json()


# ───────── 바깥 (공공데이터포털) ─────────
@st.cache_data(ttl=600, show_spinner=False)
def air_korea(key):
    """에어코리아 측정소별 실시간 측정정보"""
    r = requests.get(
        "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMsrstnAcctoRltmMesureDnsty",
        params={"serviceKey": key, "returnType": "json", "numOfRows": 24, "pageNo": 1,
                "stationName": STATION, "dataTerm": "DAILY", "ver": "1.0"}, timeout=10)
    items = r.json()["response"]["body"]["items"]
    num = lambda v: int(v) if str(v).isdigit() else None
    # 측정소가 점검·통신장애로 "-" 를 보내면, 숫자가 있는 가장 최근 시각 값을 대신 씀
    item = next((i for i in items if num(i.get("pm25Value")) is not None), items[0])
    return {"time": item.get("dataTime"), "pm10": num(item.get("pm10Value")),
            "pm25": num(item.get("pm25Value")), "old": item is not items[0]}


@st.cache_data(ttl=600, show_spinner=False)
def kma_now(key):
    """기상청 초단기실황 (매시 정각 자료, 40분쯤 올라옴)"""
    t = datetime.now(KST) - timedelta(minutes=45)
    r = requests.get(
        "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getUltraSrtNcst",
        params={"serviceKey": key, "pageNo": 1, "numOfRows": 10, "dataType": "JSON",
                "base_date": f"{t:%Y%m%d}", "base_time": f"{t:%H}00", "nx": NX, "ny": NY},
        timeout=10)
    items = r.json()["response"]["body"]["items"]["item"]
    v = {i["category"]: float(i["obsrValue"]) for i in items}
    return {"time": f"{t:%H}:00", "temp": v.get("T1H"), "hum": v.get("REH"), "rain": v.get("PTY", 0)}


def outdoor():
    key = secret("DATA_GO_KR_KEY")
    if not key:
        return None, None
    a = w = None
    try:
        a = air_korea(key)
    except Exception:
        pass
    try:
        w = kma_now(key)
    except Exception:
        pass
    return a, w


def pm25_grade(v):
    if v is None:
        return "정보 없음", "#6B7280"
    if v <= 15:
        return "좋음", "#2A9D8F"
    if v <= 35:
        return "보통", "#2F6FB0"
    if v <= 75:
        return "나쁨", "#E08A00"
    return "매우 나쁨", "#D64545"


def judge(co2, air, wx, was_open=False):
    """논문 2.3.3 판단 규칙과 같은 순서 · 같은 문구"""
    bad_air = air and air["pm25"] is not None and air["pm25"] > 35   # 초미세먼지 36 이상 = 나쁨
    rain = wx and (wx.get("rain") or 0) > 0                           # 기상청 강수형태 0 = 비 안 옴
    cold = wx and wx["temp"] is not None and wx["temp"] < 5
    if co2 >= OPEN_AT:
        if bad_air or rain:
            why = f"바깥 초미세먼지가 나빠요({air['pm25']}㎍/㎥)" if bad_air else "바깥에 비나 눈이 와요"
            return ("#D97706", "🟠 복도 문만 짧게",
                    f"이산화탄소가 {co2:,}ppm이에요({OPEN_AT:,}부터 환기 권고). {why}. "
                    "창문 대신 복도 쪽 문을 잠깐 열어 주세요.")
        tip = " 바깥이 추우니 크게 열고 5분 안에 닫아요." if cold else ""
        return ("#D64545", "🔴 창문 5분 열기",
                (f"이산화탄소가 학교 기준 {LAW_AT:,}ppm을 넘었어요." if co2 >= LAW_AT else
                 f"이산화탄소가 {co2:,}ppm이에요. 학교 기준 {LAW_AT:,}이 되기 전에 미리 바꿔 주세요.")
                + f" 바깥 공기는 괜찮아요.{tip}")
    if was_open and co2 < CLOSE_AT:
        return ("#2F6FB0", "🔵 이제 닫기",
                f"환기 뒤 {CLOSE_AT:,}ppm 아래로 내려왔어요. 닫아서 냉난방 열을 아껴요.")
    if was_open:
        return ("#5B8DB8", "🪟 환기 중 · 조금 더 열어 두세요",
                f"공기가 바뀌고 있어요. {CLOSE_AT:,}ppm 아래로 내려가면 닫으라고 알려 드릴게요.")
    if co2 >= WARN_AT:
        return "#E08A00", "🟡 곧 환기가 필요해요", f"{OPEN_AT:,}ppm(환기 권고)에 가까워지고 있어요. 쉬는 시간에 열어 주세요."
    return "#2A9D8F", "🟢 공기 좋음 · 닫아 두세요", f"{WARN_AT:,}ppm 아래예요. 닫아 두면 냉난방 열을 아낄 수 있어요."


# ───────── 가연성 가스 → ppm 추정 (LPG · 라이터 가스 기준) ─────────
# MQ-2 데이터시트의 LPG 곡선을 두 점(200ppm, 10,000ppm)으로 근사한 널리 쓰이는 식.
# 깨끗한 공기에서 Rs/R0 = 9.83. 모듈의 부하저항(RL)은 나눗셈에서 지워져서 몰라도 된다.
LPG_CURVE = (2.3, 0.21, -0.47)   # (log10 200ppm, 그때의 log10 Rs/R0, 기울기)
CLEAN_RATIO = 9.83


def gas_ppm(raw, base):
    """센서 값(0~1023)과 깨끗한 공기 값으로 LPG 기준 ppm 추정. 계산할 수 없으면 None"""
    if raw is None or base is None or not (0 < raw < 1023) or not (0 < base < 1023):
        return None
    ratio = ((1023 - raw) / raw) / ((1023 - base) / base) * CLEAN_RATIO
    x, y, m = LPG_CURVE
    return 10 ** ((math.log10(ratio) - y) / m + x)


def gas_pct(raw, base):
    """영점 맞춘 가스 %: 깨끗한 공기 값 = 0%, 경보 기준(GAS_ALARM) = 100%.
    MQ-2는 깨끗한 공기에서도 바닥값(약 120)이 있어서 그대로 나누면 깨끗해도 30%처럼 보인다.
    깨끗한 공기 값을 아직 모르면 바닥값 포함 비율로 (영점 전)"""
    if raw is None:
        return None, False
    if base is not None and base < GAS_ALARM:
        return max(0.0, (raw - base) / (GAS_ALARM - base) * 100), True
    return raw / GAS_ALARM * 100, False


def ppm_text(p):
    if p is None:
        return None
    if p < 200:
        return "200ppm 미만"
    if p > 10000:
        return "10,000ppm 넘음"
    return f"약 {p:,.0f}ppm"


def mini_bar(v, lo, hi, band, color, lim=None):
    """숫자 밑 작은 막대: 초록 띠 = 괜찮은 범위, 빨간 점선 = 경보 기준, 점 = 지금 값"""
    if v is None:
        return ""
    p = lambda x: max(0.0, min(100.0, (x - lo) / (hi - lo) * 100))
    h = f'<div class="mb"><div class="bd" style="left:{p(band[0]):.1f}%;width:{p(band[1]) - p(band[0]):.1f}%"></div>'
    if lim is not None:
        h += f'<div class="lm" style="left:{p(lim):.1f}%"></div>'
    return h + f'<div class="dt" style="left:{p(v):.1f}%;background:{color}"></div></div>'


def number_strip(s):
    """판단 칸 아래 큰 숫자 구간. 가로보기(이산화탄소 크게) / 세로보기(같은 크기 한 줄씩, 작은 것 → 큰 것).
    숫자 색 = 상태 (초록 좋음 / 주황 주의 / 빨강 위험), 막대 = 기준 안에 있는지 한눈에"""
    G, W, B, N = "#16A34A", "#D97706", "#DC2626", "#9CA3AF"
    r, air, wx, gas, gp = s["r"], s["air"], s["wx"], s["gas"], s["gas_ppm"]
    co2, temp, hum = r["co2"], r["temp"], r["hum"]
    t = {}   # 이름, 숫자, 단위, 색, 설명, 막대

    ot = wx["temp"] if wx and wx.get("temp") is not None else None
    t_col = G if 18 <= temp <= 20 else W
    t_sub = ("난방 기준 18~20℃ 안" if 18 <= temp <= 20 else
             f"기준보다 {temp - 20:.1f}℃ 높음" if temp > 20 else f"기준보다 {18 - temp:.1f}℃ 낮음")
    t["temp"] = ("실내 온도", f"{temp:.1f}", "℃", t_col, t_sub + (f" · 바깥 {ot:.1f}℃" if ot is not None else ""),
                 mini_bar(temp, 10, 30, (18, 20), t_col))

    h_col = G if 30 <= hum <= 80 else W
    h_sub = "적당 · 기준 30~80%" if 30 <= hum <= 80 else ("건조" if hum < 30 else "습함") + " · 기준 30~80%"
    t["hum"] = ("실내 습도", f"{hum:.0f}", "%", h_col, h_sub, mini_bar(hum, 0, 100, (30, 80), h_col))

    c_col = G if co2 < WARN_AT else W if co2 < OPEN_AT else B
    c_sub = (f"학교 기준 {LAW_AT:,} 넘음" if co2 >= LAW_AT else f"환기 권고 ({OPEN_AT}↑)" if co2 >= OPEN_AT else f"곧 환기 ({WARN_AT}↑)" if co2 >= WARN_AT
             else f"좋음 · {OPEN_AT:,} 넘으면 창문 열기")
    t["co2"] = ("이산화탄소", f"{co2:,}", "ppm", c_col, f"{c_sub} · 바깥(약 420)의 {co2 / 420:.1f}배",
                mini_bar(co2, 400, 1600, (400, OPEN_AT), c_col, lim=OPEN_AT))

    if gas is None:
        t["gas"] = ("가연성 가스", "-", "", N, "센서 값 없음", "")
    else:
        pct, zeroed = gas_pct(gas, s["gas_base"])   # 깨끗한 공기 0% → 경보 기준 100%
        g_col = G if pct < 50 else W if gas < GAS_ALARM else B
        extra = ""
        if gp is not None and gp >= 200:
            extra = " · LPG 기준 " + ("1만 ppm 넘음" if gp > 10000 else f"약 {gp:,.0f}ppm") + " (추정)"
        g_sub = (("경보! " if gas >= GAS_ALARM else "")
                 + (f"깨끗한 공기 0% → 경보 100% · 센서 {gas}" if zeroed
                    else f"영점 맞추는 중 (깨끗한 공기 기록 모으는 중) · 센서 {gas}") + extra)
        t["gas"] = ("가연성 가스", f"{pct:.0f}", "%", g_col, g_sub,
                    mini_bar(pct, 0, 150, (0, 100), g_col, lim=100))

    pv = air["pm25"] if air and air.get("pm25") is not None else None
    if pv is None:
        t["pm"] = ("바깥 초미세먼지", "-", "", N, "정보 없음", "")
    else:
        g, _ = pm25_grade(pv)
        p_col = G if pv <= 15 else W if pv <= 35 else B
        t["pm"] = ("바깥 초미세먼지", f"{pv}", "㎍/㎥", p_col,
                   f"{g} · " + ("창문 열어도 됨" if pv <= 35 else "창문 대신 복도 문"),
                   mini_bar(pv, 0, 80, (0, 35), p_col, lim=35))

    hz = ""
    for i, k in enumerate(TILES_H):
        lb, num, unit, color, sub, bar = t[k]
        cls, ncls = ("t t1", "n1") if i == 0 else ("t", "n")
        hz += (f'<div class="{cls}" data-k="{k}"><div class="lb">{lb}</div>'
               f'<div class="{ncls}" style="color:{color}">{num}<span class="u">{unit}</span></div>'
               f'{bar}<div class="s">{sub}</div></div>')
    vt = ""
    for k in TILES_V:
        lb, num, unit, color, sub, bar = t[k]
        vt += (f'<div class="r" data-k="{k}"><div><div class="lb">{lb}</div><div class="s">{sub}</div></div>'
               f'<div class="n" style="color:{color}">{num}<span class="u">{unit}</span></div>{bar}</div>')
    return (f'<div class="strip" data-view="h"><div class="vtg">'
            f'<button class="aw-vb" data-v="h">가로보기</button><button class="aw-vb" data-v="v">세로보기</button></div>'
            f'<div class="bn" data-g="bn">{hz}</div><div class="bv" data-g="bv">{vt}</div></div>')


def was_high(minutes=60):
    """최근 {minutes}분 안에 환기 권고(OPEN_AT) 이상이었던 기록이 있으면 True (= 환기 중이었음)"""
    since = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        rows = get(f"indoor?select=co2&room_id=eq.1&measured_at=gte.{since}&co2=gte.{OPEN_AT}&limit=1")
        return bool(rows)
    except Exception:
        return False


# 시연 모드: 주소 뒤에 ?test=1 ~ 8 을 붙이면 논문 시험 상황을 그대로 보여 줌
TESTS = {
    "1": {"co2": 1150, "pm25": 12, "pm10": 25, "was_open": False, "name": "① 창문 5분 열기 (실내 1,150ppm · 바깥 초미세먼지 좋음 12)"},
    "2": {"co2": 1150, "pm25": 48, "pm10": 80, "was_open": False, "name": "② 복도 문만 짧게 (실내 1,150ppm · 바깥 초미세먼지 나쁨 48)"},
    "3": {"co2": 480, "pm25": 12, "pm10": 25, "was_open": True, "name": "③ 이제 닫기 (1,150ppm에서 환기 → 480ppm으로 내려옴)"},
    "4": {"co2": 600, "pm25": 12, "pm10": 25, "was_open": False, "gas": 620, "gas_base": 180, "name": "④ 가스 감지 (가스센서 620 · 기준 400)"},
    "5": {"co2": 450, "pm25": 12, "pm10": 25, "was_open": False, "name": "⑤ 공기 좋음 (실내 450ppm)"},
    "6": {"co2": 700, "pm25": 12, "pm10": 25, "was_open": False, "name": "⑥ 곧 환기 (실내 700ppm)"},
    "7": {"co2": 650, "pm25": 12, "pm10": 25, "was_open": True, "name": "⑦ 환기 중 (1,150ppm에서 환기 → 650ppm까지 내려옴)"},
    "8": {"co2": 900, "pm25": 12, "pm10": 25, "was_open": False, "name": "⑧ 창문 5분 열기 (실내 900ppm · 학교 기준 전)"},
}


def temp_note(t):
    if t < 18:
        return "난방 기준(18~20℃)보다 낮아요"
    if t > 20:
        return "난방 기준(18~20℃)보다 높아요"
    return "난방 기준 안이에요"


def abs_hum(t, rh):
    """절대습도(g/㎥) = 공기 1㎥ 안에 실제로 든 물의 양. 온도·상대습도로 계산 (Magnus 공식)"""
    if t is None or rh is None:
        return None
    es = 6.112 * math.exp(17.67 * t / (t + 243.5))      # 그 온도의 포화 수증기압(hPa)
    return es * rh * 2.1674 / (273.15 + t)


def gauge(v, lo, hi, step, color, band=None, marks=(), zones=(), label_step=None, fmt=lambda x: f"{x:g}"):
    """숫자 밑 가로 막대 (눈금 step마다, 숫자는 label_step마다)"""
    pct = lambda x: (min(max(x, lo), hi) - lo) / (hi - lo) * 100
    h = '<div class="gauge">'
    for a, b, c in zones:
        h += f'<div class="zone" style="left:{pct(a)}%;width:{pct(b) - pct(a)}%;background:{c}"></div>'
    if band:
        h += f'<div class="band" style="left:{pct(band[0])}%;width:{pct(band[1]) - pct(band[0])}%"></div>'
    if v is not None:
        h += f'<div class="fill" style="width:{pct(v)}%;background:{color}"></div>'
    for x, c in marks:
        if x is not None:
            h += f'<div class="mark" style="left:{pct(x)}%;background:{c}"></div>'
    n = round((hi - lo) / step)
    h += "".join(f'<i class="tk" style="left:{i / n * 100}%"></i>' for i in range(n + 1))
    if v is not None:
        h += f'<div class="dot" style="left:{pct(v)}%;border-color:{color}"></div>'
    h += '</div><div class="ticks">'
    m = round((hi - lo) / (label_step or step))
    h += "".join(f'<span style="left:{i / m * 100}%">{fmt(lo + i * (label_step or step))}</span>'
                 for i in range(m + 1))
    return h + "</div>"


def range_bar(lo, hi, step, color, inner, outer=None, band=None, marks=(), label_step=None,
              fmt=lambda x: f"{x:g}", tag=lambda x: f"{x:g}"):
    """하루 동안 오르내린 폭 막대: 실내(굵게, 양 끝 동그라미) + 외부(얇은 줄무늬), 위에 최저·최고 숫자"""
    pct = lambda x: (min(max(x, lo), hi) - lo) / (hi - lo) * 100

    def row(a, b, lo_t, hi_t, cls, style=""):
        # 최저는 막대 왼쪽 끝 쪽, 최고는 오른쪽 끝 쪽 · 글자가 칸 밖으로 안 나가게 flex로 자리 잡음
        return (f'<div class="lrow {cls}" style="{style}"><span class="l" style="flex:0 1 {a}%">{lo_t}</span>'
                f'<span class="gap" style="flex:1 1 {max(b - a, 0)}%"></span><span class="r">{hi_t}</span>'
                f'<span style="flex:0 1 {100 - b}%"></span></div>')

    has_out = bool(outer) and None not in outer
    h = (row(pct(outer[0]), pct(outer[1]), f"외부 최저 <b>{tag(outer[0])}</b>", f"외부 최고 <b>{tag(outer[1])}</b>", "o")
         if has_out else '<div class="lrow o">&nbsp;</div>')          # 외부 없으면 빈 줄로 높이 맞춤
    h += row(pct(inner[0]), pct(inner[1]), f"최저 <b>{tag(inner[0])}</b>", f"최고 <b>{tag(inner[1])}</b>",
             "i", f"color:{color}")
    h += '<div class="rng">'
    if band:
        h += f'<div class="band" style="left:{pct(band[0])}%;width:{pct(band[1]) - pct(band[0])}%"></div>'
    for x, c in marks:
        h += f'<div class="mark" style="left:{pct(x)}%;background:{c}"></div>'
    n = round((hi - lo) / step)
    h += "".join(f'<i class="tk" style="left:{i / n * 100}%"></i>' for i in range(n + 1))
    if has_out:
        a, b = pct(outer[0]), pct(outer[1])
        h += f'<div class="span out" style="left:{a}%;width:{max(b - a, 1)}%;background-color:{color}"></div>'
    a, b = pct(inner[0]), pct(inner[1])
    h += (f'<div class="span" style="left:{a}%;width:{max(b - a, 0.5)}%;background:{color}"></div>'
          f'<div class="end" style="left:{a}%;border-color:{color}"></div>'
          f'<div class="end" style="left:{b}%;border-color:{color}"></div>')
    h += '</div><div class="ticks">'
    m = round((hi - lo) / (label_step or step))
    h += "".join(f'<span style="left:{i / m * 100}%">{fmt(lo + i * (label_step or step))}</span>'
                 for i in range(m + 1))
    return h + "</div>"



# ───────── 외부·실내 나란히 비교 카드 (위 = 외부, 아래 = 실내 · 같은 눈금) ─────────
IN_C, OUT_C = "#F97316", "#3B82F6"
GOOD, WARN, BAD = "#16A34A", "#D97706", "#DC2626"
LEGEND = (f'<div class="key"><i style="background:{OUT_C};margin-left:0"></i>외부 (옥천 공공데이터)'
       f'<i style="background:{IN_C}"></i>실내 (강의실 센서)'
       f'<i style="background:rgba(34,197,94,.45);border-radius:2px"></i>초록 칸 = 적정 범위</div>')


def track(lo, hi, step, ok, okname, rows, fmt=lambda x: f"{x:g}", diff=None):
    """rows: (이름, 'pt'=점 / 'rg'=최저~최고 막대 / 'none'=비움, 값, 글자, 흐리게)"""
    p = lambda x: (min(max(x, lo), hi) - lo) / (hi - lo) * 100
    h = '<div class="tr">'
    if ok:
        a, b = p(ok[0]), p(ok[1])
        h += (f'<div class="ok" style="left:{a}%;width:{b - a}%"></div>'
              f'<div class="oklab" style="left:{(a + b) / 2}%">{okname}</div>')
    for name, kind, v, lab, dim in rows:
        c = OUT_C if name == "외부" else IN_C
        h += f'<div class="tr-r"{" style=opacity:.45" if dim else ""}><b class="nm" style="color:{c}">{name}</b><div class="ln">'
        if kind == "pt" and v is not None:
            edge = ";transform:translateX(-6px)" if p(v) < 10 else ";transform:translateX(calc(-100% + 6px))" if p(v) > 90 else ""
            h += f'<div class="pt {"o" if name == "외부" else "i"}" style="left:{p(v)}%;background:{c}"></div><div class="vl" style="left:{p(v)}%;color:{c}{edge}">{lab}</div>'
        elif kind == "rg" and v is not None:
            a, b = p(v[0]), p(v[1])
            h += (f'<div class="pill" style="left:{a}%;width:{max(b - a, 1.2)}%;background:{c}"></div>'
                  f'<div class="vl" style="left:{(a + b) / 2}%;color:{c}">{lab}</div>')
        else:
            h += f'<div class="vl none" style="left:76%">{lab}</div>'
        h += '</div></div>'
    pts = [p(v) for _, kind, v, _, _ in rows if kind == "pt" and v is not None]
    if diff and len(pts) == 2:   # 점에 마우스를 올리면: 외부·실내 두 점을 잇는 점선 + 가운데에 차이
        a, b = pts
        m = (a + b) / 2
        sh = "-12%" if m < 22 else "-88%" if m > 78 else "-50%"      # 가장자리에서 글자가 칸 밖으로 안 나가게
        h += (f'<svg class="conn" width="100%" height="100%"><line x1="{a}%" y1="40" x2="{b}%" y2="80"/></svg>'
              f'<div class="dlab i" style="left:{m}%;transform:translateX({sh})">{diff[0]}</div>'
              f'<div class="dlab o" style="left:{m}%;transform:translateX({sh})">{diff[1]}</div>')
    n = round((hi - lo) / step)
    h += '</div><div class="ax">' + "".join(
        f'<span style="left:{i / n * 100}%">{fmt(lo + i * step)}</span>' for i in range(n + 1)) + '</div>'
    return h


def gap_text(d, unit, pre="", digits=0):
    """d = 실내 - 외부. 실내 점에 올리면 '외부 -5.7℃', 외부 점에 올리면 '실내 +5.7℃' (반대편이 얼마나 다른지)"""
    n = lambda x: f"{'+' if x > 0 else '-' if x < 0 else '±'}{abs(x):,.{digits}f}{unit}"
    return f"외부 {pre}{n(-d)}", f"실내 {pre}{n(d)}"


def cmp_card(title, verdict, sub, body):
    v, vc = verdict
    return (f'<div class="card cc"><div class="ct">{title}<span class="vd" style="color:{vc};border-color:{vc}">{v}</span>'
            f'</div><div class="cs">{sub}</div>{body}</div>')


def _lg(svg, text):
    return (f'<div class="lgi"><svg width="44" height="18" viewBox="0 0 44 18">{svg}</svg>'
            f'<span>{text}</span></div>')


CHART_LEGEND = ('<div class="lgbox"><div class="lgt">📖 그래프 읽는 법</div><div class="lgg">'
                + _lg('<line x1="2" y1="9" x2="42" y2="9" stroke="#E08A00" stroke-width="3"/>',
                      '<b>실선</b> = 실내 (강의실 센서)')
                + _lg('<line x1="2" y1="9" x2="42" y2="9" stroke="#E08A00" stroke-width="3" stroke-dasharray="6 5"/>',
                      '<b>점선</b> = 외부 (옥천 공공데이터)')
                + _lg('<rect x="2" y="3" width="40" height="12" rx="2" fill="rgba(42,157,143,.35)"/>',
                      '<b>초록 띠</b> = 학교 기준 (초미세먼지는 15 이하)')
                + _lg('<line x1="2" y1="9" x2="42" y2="9" stroke="#D64545" stroke-width="2" stroke-dasharray="4 4"/>',
                      f'<b>빨간 점선</b> = 경보 기준 (이산화탄소 환기 권고 {OPEN_AT:,}ppm · 가스 400)')
                + '</div></div>')

SAT20 = 17.3   # 20℃ 공기가 품을 수 있는 최대 물의 양 (g/㎥)


def hum20(t, rh):
    """습도를 20℃ 기준으로 맞춘 % = 절대습도 ÷ 17.3 (실내·외부를 같은 잣대로 비교)"""
    a = abs_hum(t, rh)
    return None if a is None else a / SAT20 * 100


T_RANGE = dict(lo=-10, hi=30, step=2, label_step=10)   # 실내·외부 온도 막대는 같은 잣대
PCT = lambda x: f"{int(x)}%"


def hum_note(h):
    if h < 30:
        return "건조해요 (기준 30~80%)"
    if h > 80:
        return "습해요 (기준 30~80%)"
    return "기준(30~80%) 안이에요"


st.title(f"🪟 {ROOM} 공기 현황")
st.caption("이산화탄소 센서(SCD41) + 라즈베리파이로 재고, 1분마다 저절로 새로 불러와요.")


# ───────── AI 한 줄 브리핑 (내 컴퓨터의 Ollama · 폐쇄형) ─────────
# 숫자는 코드가 넣고, 문장만 내 컴퓨터 안의 AI가 만든다. 질문·데이터가 바깥 AI 서버로 나가지 않는다.
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
AI_MODEL = os.environ.get("AI_MODEL", "qwen3.5:4b")


@st.cache_data(ttl=600, show_spinner=False)
def ai_brief(facts):
    """facts(글) → 2문장 안내. Ollama가 없으면 오류 (스트림릿 클라우드에서는 늘 오류 → 안내 문구)"""
    prompt = ("너는 강의실 공기 안내판이야. 아래 '주어진 값'만 써서 학생에게 2문장으로 쉽게 알려 줘. "
              "숫자는 바꾸거나 새로 만들지 말고 그대로 써. 창문을 열지 닫을지는 '판단'을 따라. "
              "존댓말(~요)로, 영어 쓰지 말고.\n\n주어진 값:\n" + facts)
    try:
        r = requests.post(f"{OLLAMA}/api/chat", timeout=(2, 90), json={
            "model": AI_MODEL, "stream": False, "think": False,
            "options": {"temperature": 0.2},
            "messages": [{"role": "user", "content": prompt}]})
    except requests.RequestException:
        raise RuntimeError("Ollama 꺼짐")      # 실패는 캐시하지 않음 → Ollama를 켜면 바로 다시 시도
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def ai_panel(co2, temp, hum, air, wx, head):
    facts = [f"판단: {head}", f"실내 이산화탄소 {co2:,}ppm ({OPEN_AT:,} 넘으면 환기 권고, {WARN_AT} 넘으면 곧 환기, 학교 기준 {LAW_AT:,})",
             f"실내 온도 {temp:.1f}℃ (난방 기준 18~20℃)", f"실내 상대습도 {hum:.0f}% (기준 30~80%)"]
    if wx and wx.get("temp") is not None:
        facts.append(f"바깥 온도 {wx['temp']:.1f}℃")
    if air and air.get("pm25") is not None:
        facts.append(f"바깥 초미세먼지 {air['pm25']}㎍/㎥ ({pm25_grade(air['pm25'])[0]})")
    facts.append("가장 답답해지기 쉬운 때: 목요일 11시")
    where, model, when = "내 PC 안에서 실행", AI_MODEL, ""
    try:   # ① 이 웹을 내 컴퓨터에서 켰고 Ollama도 켜져 있으면 → 바로 만듦
        with st.spinner("내 컴퓨터의 AI가 문장을 만드는 중…"):
            text = ai_brief("\n".join(facts))
    except Exception:
        text = None
    last = None
    if text is None:   # ② 아니면 → 라즈베리파이 안의 AI가 10분마다 만들어 올린 문장
        try:
            b = get(f"briefing?select=*&room_id=eq.1&order=made_at.desc&limit=1")[0]
            t = datetime.fromisoformat(b["made_at"]).astimezone(KST)
            last = t
            if datetime.now(KST) - t < timedelta(minutes=40):
                text, model, when = b["text"], b.get("model") or "", f" · {t:%H:%M} 기준"
                where = "라즈베리파이 안에서 실행"
        except Exception:
            pass
    if text is None:
        why = (f"마지막 문장이 {last:%m월 %d일 %H:%M}에 올라온 뒤 멈췄어요" if last
               else "라즈베리파이의 Ollama가 아직 문장을 한 번도 올리지 않았어요")
        st.markdown(f'<div class="aioff">🤖 <b>AI 한 줄 브리핑 · Ollama</b> — {why}.<br>'
                    '라즈베리파이 안의 Ollama(내 기기 안에서 도는 AI)가 10분마다 문장을 만들어 올려요. '
                    '질문과 데이터가 바깥 AI 서버로 나가지 않아요.</div>', unsafe_allow_html=True)
        return
    text = text.replace("<", "&lt;")
    st.markdown(f'<div class="ai"><div class="aitop"><b>🤖 AI 한 줄 브리핑</b>'
                f'<span><span class="tag">{where}</span><span class="tag">Ollama · {model}</span></span></div>'
                f'<div class="aibody">{text}</div>'
                f'<div class="note">Ollama({model}) · 숫자는 센서·공공데이터 값 그대로 넣고, 문장만 AI가 만들어요 · '
                f'외부 AI 서버로 나가지 않아요{when}</div>'
                f'</div>', unsafe_allow_html=True)


# ───────── 화면 배치: 칸·구간·그래프를 바로 잡고 끌어서 순서 바꾸기 ─────────
# 스트림릿에는 끌어 옮기기가 없어서, 화면에 작은 스크립트를 심어 CSS order로 보이는 순서만 바꾼다.
# 바꾼 순서는 그 브라우저(localStorage)에 저장된다. 기본 순서는 아래 목록 순서.
SECTIONS = ["judge", "ai", "now", "day", "map", "pattern"]
TILES_H = ["co2", "temp", "hum", "gas", "pm"]   # 가로보기: 이산화탄소 크게, 나머지는 작은 것 → 큰 것
TILES_V = ["temp", "hum", "co2", "gas", "pm"]   # 세로보기: 온도(움직임) → 물(18) → CO₂(44) → 부탄(58) → 먼지 알갱이

DRAG_JS = r"""
<script>
(function () {
  const P = window.parent, D = P.document;
  // 이미 살아 있는 스크립트가 있으면 그대로 두고, 죽은 것(지워진 칸의 것)이면 정리하고 새로 시작
  if (P.__awWin && P.__awWin !== window && !P.__awWin.closed) return;
  try { P.__awOff && P.__awOff(); } catch (e) {}
  P.__awWin = window;
  let LS = null;
  try { LS = P.localStorage; LS.getItem("x"); } catch (e) { LS = null; }
  const css = D.createElement("style");
  css.textContent = `
    .aw-grip {position:absolute; top:6px; right:8px; z-index:5; width:26px; height:26px; border-radius:8px;
      display:flex; align-items:center; justify-content:center; font-size:16px; line-height:1;
      color:#9CA3AF; background:rgba(128,128,128,.12); cursor:grab; opacity:.35; touch-action:none;
      user-select:none; transition:opacity .15s;}
    .aw-item:hover > .aw-grip, .aw-grip:hover {opacity:1;}
    @media (hover:none) {.aw-grip {opacity:.8;}}
    .aw-item {position:relative;}
    [data-g] > [data-k] {cursor:grab;}
    .aw-drag {outline:2px dashed #8B5CF6; outline-offset:3px; opacity:.75;}
    body.aw-dragging, body.aw-dragging * {cursor:grabbing !important; user-select:none !important;}`;
  css.id = "aw-drag-css";
  const old = D.getElementById("aw-drag-css");
  if (old) old.remove();
  D.head.appendChild(css);

  const KEYED = [["sec", "aw_g_sec", "aw_sec_"], ["ch", "aw_g_ch", "aw_ch_"]];
  function groups() {
    const out = [];
    D.querySelectorAll("[data-g]").forEach(g => out.push({
      id: g.dataset.g, items: [...g.children].filter(c => c.dataset.k)
        .map(c => ({k: c.dataset.k, el: c, inner: c}))}));
    KEYED.forEach(([id, gk, pre]) => {
      const g = D.querySelector(".st-key-" + gk);
      if (!g) return;
      const items = [];
      g.querySelectorAll('[class*="st-key-' + pre + '"]').forEach(el => {
        const c = [...el.classList].find(x => x.startsWith("st-key-" + pre));
        if (!c) return;
        let w = el;
        while (w.parentElement && w.parentElement !== g) w = w.parentElement;
        if (w.parentElement === g) items.push({k: c.slice(("st-key-" + pre).length), el: w, inner: el});
      });
      out.push({id, items});
    });
    return out;
  }
  function load(id, keys) {
    let saved = [];
    try { saved = JSON.parse((LS && LS.getItem("aw_" + id)) || "[]"); } catch (e) {}
    const o = saved.filter(k => keys.includes(k));
    keys.forEach(k => { if (!o.includes(k)) o.push(k); });
    return o;
  }
  function apply() {
    try { tagColors(); } catch (e) {}
    let view = "h";
    try { view = (LS && LS.getItem("aw_view")) || "h"; } catch (e) {}
    D.querySelectorAll(".strip").forEach(el => { if (el.dataset.view !== view) el.dataset.view = view; });
    groups().forEach(g => {
      const order = load(g.id, g.items.map(i => i.k));
      g.items.forEach(it => {
        it.el.style.order = order.indexOf(it.k);
        it.inner.classList.add("aw-item");
        if (!it.inner.querySelector(":scope > .aw-grip")) {
          const h = D.createElement("div");
          h.className = "aw-grip"; h.textContent = "⠿"; h.title = "끌어서 자리 옮기기";
          it.inner.appendChild(h);
        }
      });
      if (g.id === "bn") g.items.forEach(it => {      // 맨 앞 칸을 크게
        const first = order[0] === it.k;
        it.el.classList.toggle("t1", first);
        const n = it.el.querySelector(".n, .n1");
        if (n) { n.classList.toggle("n1", first); n.classList.toggle("n", !first); }
      });
    });
  }
  let drag = null;
  const onClick = e => {
    const b = e.target.closest(".aw-vb");
    if (!b) return;
    try { LS && LS.setItem("aw_view", b.dataset.v); } catch (e2) {}
    apply();
  };
  const onDown = e => {
    const grip = e.target.closest(".aw-grip");
    const tile = e.target.closest("[data-g] > [data-k]");
    if (!grip && !(tile && e.pointerType === "mouse")) return;   // 터치는 손잡이로만 (화면 넘기기와 안 겹치게)
    const host = grip ? grip.parentElement : tile;
    for (const g of groups()) {
      const it = g.items.find(i => i.inner === host || i.el === host);
      if (it) {
        drag = {g: g.id, k: it.k, el: it.el, x: e.clientX, y: e.clientY, on: false, last: null};
        if (grip) e.preventDefault();
        return;
      }
    }
  };
  const onMove = e => {
    if (!drag) return;
    if (!drag.on) {
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
      drag.on = true; drag.el.classList.add("aw-drag"); D.body.classList.add("aw-dragging");
    }
    e.preventDefault();
    const g = groups().find(x => x.id === drag.g);
    if (!g) return;
    for (const it of g.items) {
      if (it.k === drag.k) continue;
      const r = it.el.getBoundingClientRect();
      if (e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom) {
        if (drag.last === it.k) return;
        drag.last = it.k;
        const order = load(g.id, g.items.map(i => i.k)).filter(k => k !== drag.k);
        order.splice(order.indexOf(it.k) + (load(g.id, g.items.map(i => i.k)).indexOf(drag.k) < load(g.id, g.items.map(i => i.k)).indexOf(it.k) ? 1 : 0), 0, drag.k);
        try { LS && LS.setItem("aw_" + g.id, JSON.stringify(order)); } catch (e2) {}
        apply();
        return;
      }
    }
    drag.last = null;
  };
  const end = () => {
    if (drag) { drag.el.classList.remove("aw-drag"); D.body.classList.remove("aw-dragging"); }
    if (drag && drag.on) D.addEventListener("click", ev => { ev.stopPropagation(); ev.preventDefault(); },
                                            {capture: true, once: true});
    drag = null;
  };
  D.addEventListener("click", onClick, true);
  D.addEventListener("pointerdown", onDown, true);
  D.addEventListener("pointermove", onMove, {passive: false});
  D.addEventListener("pointerup", end, true);
  D.addEventListener("pointercancel", end, true);
  P.__awReset = () => {
    try { Object.keys(LS).filter(k => k.startsWith("aw_")).forEach(k => LS.removeItem(k)); } catch (e) {}
    apply();
  };
  // ───── 색 설정: 우클릭(또는 왼쪽 아래 🎨) → 같은 종류를 한 번에 바꾸기. 바꾼 것만 덮어쓰고 브라우저에 저장 ─────
  const COLOR_GROUPS = [
    ["good", "좋음 (초록)", "#16A34A"], ["warn", "주의 (주황)", "#D97706"], ["bad", "위험 (빨강)", "#DC2626"],
    ["in", "실내 (점·막대·글씨)", "#F97316"], ["out", "외부 (점·막대·글씨)", "#3B82F6"],
    ["num", "큰 숫자 (상태색 대신 한 색으로)", "#16A34A"], ["label", "칸 이름 글씨", "#6B7280"],
    ["desc", "설명 글씨", "#6B7280"], ["barbg", "막대 바탕", "#D1D5DB"], ["band", "괜찮은 범위 띠", "#22C55E"],
    ["limit", "경보 점선", "#DC2626"], ["cardline", "카드 테두리", "#E5E7EB"], ["cardbg", "카드 바탕", "#FFFFFF"],
    ["btn", "버튼·손잡이", "#8B5CF6"]];
  // 화면의 색은 스트림릿이 rgb(...)로 바꿔 그리므로, 색으로 역할 이름표(aw-fg-good 등)를 붙인 뒤 그 이름표로 바꾼다
  const ROLE_HEX = {good: ["#16A34A"], warn: ["#D97706"], bad: ["#DC2626"], in: ["#F97316"], out: ["#3B82F6"]};
  const LAMP_HEX = {good: ["#2A9D8F"], warn: ["#E08A00", "#D97706"], bad: ["#D64545", "#B91C1C"]};
  const rgb = h => "rgb(" + [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16)).join(", ") + ")";
  const ROLE_RGB = {}, LAMP_RGB = {};
  Object.entries(ROLE_HEX).forEach(([k, hs]) => hs.forEach(h => { ROLE_RGB[rgb(h)] = k; }));
  Object.entries(LAMP_HEX).forEach(([k, hs]) => hs.forEach(h => { LAMP_RGB[rgb(h)] = k; }));
  function tagColors() {
    D.querySelectorAll(".stMain [style]").forEach(el => {
      const st = el.style;
      if (el.classList.contains("lamp")) {
        const k = LAMP_RGB[st.backgroundColor];
        if (k) el.classList.add("aw-lamp-" + k);
        return;
      }
      const f = ROLE_RGB[st.color], b = ROLE_RGB[st.backgroundColor], d = ROLE_RGB[st.borderColor];
      if (f) el.classList.add("aw-fg-" + f);
      if (b) el.classList.add("aw-bg-" + b);
      if (d) el.classList.add("aw-bd-" + d);
    });
  }
  const stat = (c, r) => `.aw-fg-${r}{color:${c}!important}.aw-bd-${r}{border-color:${c}!important}` +
    `.aw-bg-${r}{background:${c}!important}.lamp.aw-lamp-${r}{background:${c}!important}`;
  const tone = (c, r) => `.aw-fg-${r}{color:${c}!important}.aw-bg-${r}{background:${c}!important}`;
  const COLOR_CSS = {
    good: c => stat(c, "good"),
    warn: c => stat(c, "warn"),
    bad: c => stat(c, "bad"),
    in: c => tone(c, "in"),
    out: c => tone(c, "out"),
    num: c => `.bn .n,.bn .n1,.bv .n{color:${c}!important}`,
    label: c => `.bn .lb,.bv .lb,.card .ct{color:${c}!important}`,
    desc: c => `.bn .s,.bv .s,.card .cs,.sub2{color:${c}!important}`,
    barbg: c => `.mb,.tr-r .ln{background:${c}!important}`,
    band: c => `.mb .bd{background:${c}!important}.tr .ok{background:${c}33!important;border-color:${c}!important}` +
      `.tr .oklab{color:${c}!important}`,
    limit: c => `.mb .lm{border-color:${c}!important}`,
    cardline: c => `.card,.bn .t,.bv .r{border-color:${c}!important}`,
    cardbg: c => `.card,.bn .t,.bv .r{background:${c}!important}`,
    btn: c => `.aw-vb{border-color:${c}!important}.strip[data-view="h"] .aw-vb[data-v="h"],` +
      `.strip[data-view="v"] .aw-vb[data-v="v"]{color:${c}!important;background:${c}26!important}.aw-grip{color:${c}!important}`};
  const loadColors = () => { try { return JSON.parse((LS && LS.getItem("aw_colors")) || "{}"); } catch (e) { return {}; } };
  const saveColors = o => { try { LS && LS.setItem("aw_colors", JSON.stringify(o)); } catch (e) {} };
  function applyColors() {
    let el = D.getElementById("aw-color-css");
    if (!el) { el = D.createElement("style"); el.id = "aw-color-css"; D.head.appendChild(el); }
    const o = loadColors();
    el.textContent = Object.entries(o).map(([k, v]) => COLOR_CSS[k] ? COLOR_CSS[k](v) : "").join("");
  }
  function closePanel() { const p = D.getElementById("aw-color-panel"); if (p) p.remove(); }
  function openPanel() {
    closePanel();
    const o = loadColors();
    const box = D.createElement("div");
    box.id = "aw-color-panel";
    box.style.cssText = "position:fixed;right:16px;top:70px;z-index:100000;width:300px;max-height:80vh;overflow:auto;" +
      "background:#1F2937;color:#F9FAFB;border:1px solid #4B5563;border-radius:14px;padding:12px 14px;" +
      "font-size:13px;box-shadow:0 10px 30px rgba(0,0,0,.35);font-family:inherit";
    box.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">' +
      '<b style="font-size:15px">🎨 색 설정</b><button data-act="close" style="background:none;border:0;color:#9CA3AF;' +
      'font-size:18px;cursor:pointer">✕</button></div><div style="color:#9CA3AF;font-size:11.5px;margin-bottom:8px">' +
      '같은 종류는 한 번에 바뀌어요 · 이 브라우저에 저장돼요</div>' +
      COLOR_GROUPS.map(([id, name, def]) => '<div style="display:flex;align-items:center;gap:8px;padding:4px 0;' +
        'border-top:1px solid #374151"><input type="color" data-id="' + id + '" value="' + (o[id] || def) + '" ' +
        'style="width:34px;height:26px;border:0;background:none;padding:0;cursor:pointer">' +
        '<span style="flex:1;' + (o[id] ? 'color:#FFF;font-weight:700' : 'color:#D1D5DB') + '">' + name + '</span>' +
        (o[id] ? '<button data-reset="' + id + '" title="이 줄만 처음으로" style="background:none;border:0;color:#9CA3AF;' +
          'cursor:pointer;font-size:14px">↺</button>' : '') + '</div>').join("") +
      '<button data-act="all" style="margin-top:10px;width:100%;padding:7px;border-radius:8px;border:1px solid #6B7280;' +
      'background:#374151;color:#F9FAFB;cursor:pointer">↺ 색 전부 처음으로</button>';
    D.body.appendChild(box);
    box.addEventListener("input", e => {
      const id = e.target.dataset && e.target.dataset.id;
      if (!id) return;
      const c = loadColors(); c[id] = e.target.value; saveColors(c); applyColors();
    });
    box.addEventListener("change", () => openPanel());
    box.addEventListener("click", e => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.act === "close") return closePanel();
      if (b.dataset.act === "all") { saveColors({}); applyColors(); return openPanel(); }
      if (b.dataset.reset) { const c = loadColors(); delete c[b.dataset.reset]; saveColors(c); applyColors(); openPanel(); }
    });
  }
  const onCtx = e => {
    if (e.shiftKey) return;                      // Shift + 우클릭 = 원래 메뉴
    if (e.target.closest("#aw-color-panel")) return;
    e.preventDefault();
    openPanel();
  };
  D.addEventListener("contextmenu", onCtx);
  const oldBtn = D.getElementById("aw-color-btn");
  if (oldBtn) oldBtn.remove();
  const cbtn = D.createElement("button");
  cbtn.id = "aw-color-btn"; cbtn.textContent = "🎨"; cbtn.title = "색 설정 (우클릭해도 열려요)";
  cbtn.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:99999;width:38px;height:38px;border-radius:50%;" +
    "border:1px solid rgba(128,128,128,.4);background:rgba(128,128,128,.15);font-size:18px;cursor:pointer;opacity:.7";
  cbtn.addEventListener("click", () => (D.getElementById("aw-color-panel") ? closePanel() : openPanel()));
  D.body.appendChild(cbtn);
  applyColors();

  let t = null;
  const mo = new P.MutationObserver(() => { clearTimeout(t); t = setTimeout(apply, 120); });
  mo.observe(D.body, {childList: true, subtree: true});
  P.__awOff = () => {
    D.removeEventListener("click", onClick, true);
    D.removeEventListener("contextmenu", onCtx);
    D.removeEventListener("pointerdown", onDown, true);
    D.removeEventListener("pointermove", onMove, {passive: false});
    D.removeEventListener("pointerup", end, true);
    D.removeEventListener("pointercancel", end, true);
    mo.disconnect();
  };
  apply();
})();
</script>
"""


def card_grid(gid, cards):
    """비교 카드 여러 장을 한 덩어리 격자로 (끌어서 순서 바꾸기용)"""
    return (f'<div class="cg" data-g="{gid}">'
            + "".join(f'<div data-k="{k}">{html}</div>' for k, html in cards.items()) + "</div>")


# ───────── 지금 값: 세 구간이 같이 쓰는 자료 (1분마다 새로) ─────────
@st.cache_data(ttl=5, show_spinner=False)
def latest_rows():
    return get("latest?select=*&room_id=eq.1")


HIGH_MEMORY_MIN = 20   # 800을 넘었다가 이 시간 안에 내려오면 "환기 중"으로 봄


@st.cache_resource
def high_memory():
    """웹 서버가 켜져 있는 동안 '800을 넘은 마지막 때'를 기억하는 칸 (모든 화면이 같이 씀)"""
    return {"at": None}


@st.cache_data(ttl=50, show_spinner=False)
def was_high_cached():
    return was_high()


GAS_DEFAULT_CLEAN = 120   # 12/7까지 실측한 깨끗한 공기 값 (약 120)
GAS_MIN_VALID = 50   # MQ-2가 전기를 받으면 깨끗한 공기에서도 약 100 안팎. 이보다 낮으면 선 빠짐으로 보고 영점에서 뺌


@st.cache_data(ttl=600, show_spinner=False)
def gas_clean(since_iso):
    """최근 24시간 가스 기록 중 가장 낮은 값 = 깨끗한 공기 값으로 봄 (기록이 없으면 None)"""
    try:
        rows = get(f"indoor?select=gas&room_id=eq.1&gas=gte.{GAS_MIN_VALID}"
                   f"&measured_at=gte.{since_iso.replace('+', '%2B')}&order=gas.asc&limit=1")
        return rows[0]["gas"] if rows else None
    except Exception:
        return None


def now_state():
    """(자료, 오류 글자). 시연 모드(?test=)도 여기서 처리"""
    try:
        rows = latest_rows()
    except Exception:
        return None, "자료를 불러오지 못했어요. 잠시 뒤 다시 시도해요."
    if not rows:
        return None, "아직 올라온 값이 없어요."
    r = rows[0]
    t = datetime.fromisoformat(r["measured_at"]).astimezone(KST)
    ago = int((datetime.now(KST) - t).total_seconds() // 60)
    air, wx = outdoor()

    case = TESTS.get(st.query_params.get("test", ""))
    if case:
        r = dict(r, co2=case["co2"], gas=case.get("gas", r.get("gas")))
        air = {"pm25": case["pm25"], "pm10": case["pm10"], "time": "시험값"}
        wx = dict(wx, rain=0) if wx else wx      # 시험 때는 비 조건을 빼고 미세먼지만 봄
        was_open = case["was_open"]
        base = case.get("gas_base")
    else:
        mem = high_memory()   # 10초마다 들어오는 지금 값을 보고, 800을 넘은 마지막 때를 기억
        if r["co2"] >= OPEN_AT:
            mem["at"] = datetime.now(KST)
        recent = mem["at"] is not None and datetime.now(KST) - mem["at"] < timedelta(minutes=HIGH_MEMORY_MIN)
        was_open = r["co2"] < OPEN_AT and (recent or was_high_cached())
        since = (datetime.now(KST) - timedelta(hours=24)).replace(minute=0, second=0, microsecond=0)
        base = gas_clean(since.isoformat())

    gas_v = r.get("gas")   # MQ-2 가연성 가스 센서 (표에 gas 칸이 없거나 센서가 없으면 None)
    if gas_v is not None and gas_v >= GAS_MIN_VALID:
        if base is None:
            base = GAS_DEFAULT_CLEAN   # 24시간 안에 믿을 만한 깨끗한 값이 없으면 평소 값으로
        base = min(base, gas_v)
    gp = gas_ppm(gas_v, base)
    if gas_v is not None and gas_v >= GAS_ALARM:   # 가스는 공기 판단보다 먼저 (안전)
        color, head, sub = ("#B91C1C", "🚨 가스 감지 · 불씨 확인하고 창문 열기",
                            f"가스센서 값이 {gas_v}로 기준 {GAS_ALARM}을 넘었어요"
                            + (f" (LPG 기준 {ppm_text(gp)} 추정)" if gp is not None else "")
                            + ". 가스레인지·라이터를 확인하고 창문을 열어 주세요.")
    else:
        color, head, sub = judge(r["co2"], air, wx, was_open)
    return dict(r=r, t=t, ago=ago, air=air, wx=wx, case=case, color=color, head=head, sub=sub,
                gas=gas_v, gas_ppm=gp, gas_base=base), None


@st.fragment(run_every="10s")
def block_judge():
    s, err = now_state()
    if err:
        st.info(err)
        return
    if s["case"]:
        st.info(f"🧪 **시연 모드** — {s['case']['name']}  \n실제 측정값이 아니라 시험용 값이에요. "
                "주소 뒤의 `?test=` 를 지우면 실제 값으로 돌아가요.")
    st.markdown(f'<div class="lamp" style="background:{s["color"]}"><h2>{s["head"]}</h2><p>{s["sub"]}</p></div>',
                unsafe_allow_html=True)
    st.markdown(number_strip(s), unsafe_allow_html=True)
    if s["ago"] >= 5:
        st.warning(f"⚠️ {s['t']:%m월 %d일 %H:%M} 측정 · {s['ago']}분 동안 새 값이 없어요. "
                   "라즈베리파이 연결을 확인해 주세요.")


@st.fragment(run_every="60s")
def block_ai():
    s, err = now_state()
    if err:
        return
    r = s["r"]
    ai_panel(r["co2"], r["temp"], r["hum"], s["air"], s["wx"], s["head"])


@st.fragment(run_every="10s")
def block_now():
    s, err = now_state()
    if err:
        st.info(err)
        return
    r, air, wx, gas_v, gp, t, ago = s["r"], s["air"], s["wx"], s["gas"], s["gas_ppm"], s["t"], s["ago"]
    ot_v = wx["temp"] if wx and wx["temp"] is not None else None
    ip = hum20(r["temp"], r["hum"])
    op = hum20(wx["temp"], wx["hum"]) if wx and wx["temp"] is not None and wx["hum"] is not None else None
    pv = air["pm25"] if air else None

    st.markdown("**지금 공기**")
    st.markdown('<div class="sub2">한 카드 안에서 외부와 실내를 같은 눈금으로 나란히 비교해요</div>' + LEGEND,
                unsafe_allow_html=True)
    c = r["co2"]
    v_co2 = ("좋음", GOOD) if c < WARN_AT else ("곧 환기", WARN) if c < OPEN_AT else ("환기 필요", BAD)
    tv = r["temp"]
    v_t = ("난방 기준 안", GOOD) if 18 <= tv <= 20 else (("난방 기준보다 높음" if tv > 20 else "난방 기준보다 낮음"), WARN)
    v_h = ("적당", GOOD) if 30 <= ip <= 80 else (("건조" if ip < 30 else "습함"), WARN)
    g, _ = pm25_grade(pv)
    v_pm = (g, GOOD if pv is not None and pv <= 15 else WARN if pv is not None and pv <= 35 else BAD) \
        if pv is not None else ("정보 없음", "#6B7280")
    pm_sub = f"35 넘으면 창문 대신 복도 문만 짧게 · 미세먼지 {air['pm10'] if air and air['pm10'] is not None else '-'}"
    if air and air.get("old"):
        pm_sub += f" · {air['time'][-5:]} 값"

    cards = {
        "co2": cmp_card(
            "이산화탄소", v_co2, f"숨 쉬면 올라가요 · {OPEN_AT:,} 넘으면 창문 열기 · 외부는 보통 약 420",
            track(400, 1600, 200, (400, OPEN_AT), f"괜찮음 ~{OPEN_AT:,}",
                  [("외부", "pt", 420, "약 420", True), ("실내", "pt", c, f"{c:,}", False)],
                  fmt=lambda x: f"{int(x):,}", diff=gap_text(c - 420, "", "약 "))),
        "temp": cmp_card(
            "온도", v_t, "난방 기준 18~20℃" + (f" · 외부와 {abs(tv - ot_v):.1f}℃ 차이" if ot_v is not None else ""),
            track(-10, 30, 10, (18, 20), "난방 기준 18~20",
                  [("외부", "pt", ot_v, f"{ot_v:.1f}℃" if ot_v is not None else "정보 없음", False),
                   ("실내", "pt", tv, f"{tv:.1f}℃", False)],
                  diff=gap_text(tv - ot_v, "℃", digits=1) if ot_v is not None else None)),
        "hum": cmp_card(
            "습도 (20℃로 맞춰 본 값)", v_h,
            f"실내 {abs_hum(tv, r['hum']):.1f} g/㎥ · 상대습도 {r['hum']:.0f}% · 같은 온도로 맞춰야 바로 비교돼요",
            track(0, 100, 20, (30, 80), "적정 30~80%",
                  [("외부", "pt", op, f"{op:.0f}%" if op is not None else "정보 없음", False),
                   ("실내", "pt", ip, f"{ip:.0f}%", False)], fmt=PCT,
                  diff=gap_text(ip - op, "%p") if op is not None else None)),
        "pm": cmp_card(
            "초미세먼지", v_pm, pm_sub,
            track(0, 80, 10, (0, 35), "창문 열어도 됨 ~35",
                  [("외부", "pt", pv, f"{pv} ㎍/㎥" if pv is not None else "정보 없음", False),
                   ("실내", "none", None, "재지 않아요", True)])),
    }
    if gas_v is not None:
        v_gas = ("감지!", BAD) if gas_v >= GAS_ALARM else ("정상", GOOD)
        cards["gas"] = cmp_card(
            "가연성 가스 (MQ-2 센서)", v_gas,
            (f"영점 맞춘 값 {gas_pct(gas_v, s['gas_base'])[0]:.0f}% (깨끗한 공기 {s['gas_base']} = 0%, "
             f"경보 {GAS_ALARM} = 100%) · 센서 {gas_v}" if gas_pct(gas_v, s["gas_base"])[1]
             else f"센서 값 {gas_v} · {GAS_ALARM} 넘으면 경보 · 영점 맞추는 중")
            + (f" · LPG 기준 {ppm_text(gp)} (추정)" if gp is not None and gp >= 200 else ""),
            track(0, 1000, 200, (0, GAS_ALARM), f"정상 ~{GAS_ALARM}",
                  [("실내", "pt", gas_v, f"{gas_v}", False)], fmt=lambda x: f"{int(x)}"))

    st.markdown(card_grid("now", cards), unsafe_allow_html=True)

    src = []
    if air:
        src.append(f"에어코리아 {STATION} {air['time']}")
    if wx:
        src.append(f"기상청 초단기실황 {wx['time']}")
    st.caption(f"🕒 실내 {t:%m월 %d일 %H:%M} 측정 · {max(ago, 0)}분 전" + (" · 외부 출처: " + " · ".join(src) if src else
               " · 공공데이터 열쇠를 넣으면 외부 값이 나와요"))



SERIES = [  # 이름, 실내 열, 외부 열, 색, 기준 아래, 기준 위, 최소 눈금 폭
    ("이산화탄소 (ppm)", "co2", None, "#E4572E", None, None, 60),
    ("온도 (℃) · 실내 / 외부", "temp", "temp", "#E08A00", 18, 20, 2),
    ("절대습도 (g/㎥) · 공기 1㎥ 속 물의 양", "ah", "ah", "#2F6FB0", None, None, 1),
    ("외부 초미세먼지 (㎍/㎥)", None, "pm25", "#7B61C9", 0, 15, 10),
    ("가연성 가스 (센서 값 0~1023 · 빨간 점선 = 경보 400)", "gas", None, "#C0392B", None, None, 100),
]
GAP = {  # 실내·외부 차이 글자: 단위, 실내가 클 때, 외부가 클 때
    "temp": ("℃", "실내가 따뜻", "외부가 따뜻"),
    "ah": (" g/㎥", "실내가 더 습함", "외부가 더 습함"),
}


def fit(v, min_span):
    """값이 그래프 높이를 꽉 채우도록 위아래 범위를 데이터에 딱 맞춤"""
    lo, hi = float(v.min()), float(v.max())
    if hi - lo < min_span:
        mid = (hi + lo) / 2
        lo, hi = mid - min_span / 2, mid + min_span / 2
    pad = (hi - lo) * 0.12
    return [lo - pad, hi + pad]


def combo_chart(df, out):
    """실내(실선)·바깥(점선)을 위아래로 붙인 한 덩어리 그래프 + 같이 움직이는 세로선"""
    hover = alt.selection_point(fields=["시각"], nearest=True, on="pointerover",
                                empty=False, clear="pointerout", name="hover")
    panels = [p for p in SERIES if (p[1] and p[1] in df and df[p[1]].notna().any())
              or (not p[1] and not out.empty and out[p[2]].notna().any())]
    rows = []
    for i, (name, col, oc, color, lo, hi, span) in enumerate(panels):
        last = True   # 그래프마다 따로 옮길 수 있어서 시각 눈금은 모두에
        has_out = oc is not None and not out.empty and out[oc].notna().any()
        vals = [df[col]] if col else []
        if has_out:
            vals.append(out[oc].dropna())
        dom = fit(pd.concat(vals), span)
        if col == "co2" and dom[1] < OPEN_AT <= dom[1] * 1.15:
            dom[1] = OPEN_AT * 1.03
        if col == "gas":   # 경보선이 늘 보이게
            dom[1] = max(dom[1], GAS_ALARM * 1.08)
        x = alt.X("시각:T", title=None, axis=alt.Axis(
            format="%H:%M", grid=False, labels=last, ticks=last, domain=last))
        sc = alt.Scale(domain=dom, nice=False, zero=False)
        yax = alt.Axis(tickCount=4, gridOpacity=0.4)
        base = alt.Chart(df).encode(x=x)
        layers = []
        if lo is not None and hi > dom[0] and lo < dom[1]:   # 학교 기준 띠 (범위 안에 든 만큼만)
            layers.append(base.mark_area(opacity=0.13, color="#2A9D8F", clip=True).encode(
                y=alt.YDatum(max(lo, dom[0]), scale=sc, title=None, axis=yax),
                y2=alt.Y2Datum(min(hi, dom[1]))))
        if col == "co2" and dom[1] >= OPEN_AT:
            layers.append(base.mark_rule(strokeDash=[6, 4], color="#D64545").encode(
                y=alt.YDatum(OPEN_AT, scale=sc, title=None, axis=yax)))
        if col == "gas":
            layers.append(base.mark_rule(strokeDash=[6, 4], color="#D64545").encode(
                y=alt.YDatum(GAS_ALARM, scale=sc, title=None, axis=yax)))
        if has_out:   # 바깥 = 점선
            layers.append(alt.Chart(out).mark_line(
                interpolate="monotone", strokeWidth=2.5 if not col else 2, color=color, clip=True,
                strokeDash=[] if not col else [6, 4], opacity=1 if not col else 0.75).encode(
                x=x, y=alt.Y(f"{oc}:Q", title=None, scale=sc, axis=yax)))
        if col:       # 실내 = 실선 + 색 채움
            y = alt.Y(f"{col}:Q", title=None, scale=sc, axis=yax)
            layers += [
                base.mark_area(interpolate="monotone", clip=True, color=color, opacity=0.16).encode(
                    y=y, y2=alt.Y2Datum(dom[0])),
                base.mark_line(interpolate="monotone", strokeWidth=2.5, color=color, clip=True).encode(y=y),
            ]
        # 마우스 올린 시각 표시 (세로선 + 점 + 숫자)
        hy = alt.Y(f"{col or 'o_' + oc}:Q", title=None, scale=sc, axis=yax)
        layers += [
            base.mark_point(size=80, opacity=0).encode(y=hy, tooltip=alt.value(None)).add_params(hover),
            base.mark_rule(color="#9CA3AF").transform_filter(hover),
            base.mark_point(size=90, filled=True, color=color).encode(y=hy).transform_filter(hover),
        ]
        label = dict(align="left", dx=9, fontSize=15, fontWeight="bold", color=color)
        if col and has_out:   # 실내·외부 둘 다: 숫자는 각자 선 위에, 차이는 둘 사이 가운데에
            unit, warm_in, warm_out = GAP[col]
            o = f"datum.o_{oc}"
            ok = f"isValid({o})"
            up = f"{ok} && {o} > datum.{col}"          # 외부가 위쪽이면 → 외부 글자는 위, 실내 글자는 아래
            oy = alt.Y(f"o_{oc}:Q", title=None, scale=sc, axis=yax)
            layers += [
                # 실내 숫자: 외부와 안 겹치게 반대쪽에
                base.mark_text(dy=-12, **label).encode(y=hy, text=alt.Text(f"{col}:Q", format=",.1~f"))
                .transform_filter(hover).transform_filter(f"!({up})"),
                base.mark_text(dy=16, **label).encode(y=hy, text=alt.Text(f"{col}:Q", format=",.1~f"))
                .transform_filter(hover).transform_filter(up),
                # 실내 ↔ 외부 잇는 막대 + 외부 점 (외부 점선 위)
                base.mark_rule(color=color, strokeWidth=3, opacity=0.55).encode(y=hy, y2=f"o_{oc}:Q")
                .transform_filter(hover).transform_filter(ok),
                base.mark_point(size=70, filled=True, color="white", stroke=color, strokeWidth=2).encode(y=oy)
                .transform_filter(hover).transform_filter(ok),
                # 외부 숫자: 외부 점선 위의 점 바로 옆
                base.mark_text(dy=-12, opacity=0.85, **dict(label, fontSize=13, fontWeight="normal"))
                .encode(y=oy, text="t:N").transform_filter(hover).transform_filter(up)
                .transform_calculate(t=f"'외부 ' + format({o}, '.1f')"),
                base.mark_text(dy=16, opacity=0.85, **dict(label, fontSize=13, fontWeight="normal"))
                .encode(y=oy, text="t:N").transform_filter(hover).transform_filter(f"{ok} && !({up})")
                .transform_calculate(t=f"'외부 ' + format({o}, '.1f')"),
                # 차이: 실내와 외부의 정확히 가운데 높이, 막대 왼쪽
                base.mark_text(align="right", dx=-10, fontSize=13, fontWeight="bold", color=color).encode(
                    y=alt.Y("mid:Q", title=None, scale=sc, axis=yax), text="gap:N")
                .transform_filter(hover).transform_filter(ok)
                .transform_calculate(mid=f"(datum.{col} + {o}) / 2",
                                     gap=f"'차이 ' + format(abs(datum.{col} - {o}), '.1f') + '{unit} '"
                                         f" + (datum.{col} >= {o} ? '({warm_in})' : '({warm_out})')"),
            ]
        elif col:             # 실내만 (이산화탄소)
            layers.append(base.mark_text(dy=-12, **label).encode(
                y=hy, text=alt.Text(f"{col}:Q", format=",.1~f")).transform_filter(hover))
        else:                 # 외부만 (초미세먼지): 숫자 + 등급을 선 위 점 옆에
            layers.append(base.mark_text(dy=-12, **label).encode(y=hy, text="t:N")
                          .transform_filter(hover).transform_filter(f"isValid(datum.o_{oc})")
                          .transform_calculate(t=f"format(datum.o_{oc}, '.0f') + ' · ' + "
                                                 f"(datum.o_{oc} <= 15 ? '좋음' : datum.o_{oc} <= 35 ? '보통' : "
                                                 f"datum.o_{oc} <= 75 ? '나쁨' : '매우 나쁨')"))
        if True:   # 마우스 올린 시각 (그래프마다)
            layers.append(base.mark_text(align="left", dx=9, dy=-30, fontSize=12, color="#6B7280").encode(
                y=hy, text=alt.Text("시각:T", format="%H:%M")).transform_filter(hover))
        rows.append(alt.layer(*layers).properties(
            width=640, height=150 if last else 140,
            title=alt.TitleParams(name, anchor="start", fontSize=14, color=color, offset=4)))
    with st.container(key="aw_g_ch"):   # 그래프 한 장씩 끌어서 순서 바꾸기
        for (name, col, oc, *_), row in zip(panels, rows):
            with st.container(key=f"aw_ch_{col or oc}"):
                st.altair_chart(row.configure_view(stroke=None), width="stretch")


@st.cache_data(ttl=1800, show_spinner=False)
def outdoor_24h(key, anchor):
    """공공데이터에서 최근 24시간 바깥 값을 직접 가져오기 (기상청 매시 + 에어코리아)"""
    from concurrent.futures import ThreadPoolExecutor
    top = datetime.fromisoformat(anchor)

    def one(h):
        t = top - timedelta(hours=h)
        try:
            r = requests.get(
                "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getUltraSrtNcst",
                params={"serviceKey": key, "pageNo": 1, "numOfRows": 10, "dataType": "JSON",
                        "base_date": f"{t:%Y%m%d}", "base_time": f"{t:%H}00", "nx": NX, "ny": NY},
                timeout=10)
            v = {i["category"]: float(i["obsrValue"]) for i in r.json()["response"]["body"]["items"]["item"]}
            return {"시각": t.replace(tzinfo=None), "temp": v.get("T1H"), "hum": v.get("REH")}
        except Exception:
            return None

    with ThreadPoolExecutor(8) as ex:
        wx = [w for w in ex.map(one, range(24)) if w]
    o = pd.DataFrame(wx, columns=["시각", "temp", "hum"])

    try:
        r = requests.get(
            "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMsrstnAcctoRltmMesureDnsty",
            params={"serviceKey": key, "returnType": "json", "numOfRows": 24, "pageNo": 1,
                    "stationName": STATION, "dataTerm": "DAILY", "ver": "1.0"}, timeout=10)
        pm = []
        for it in r.json()["response"]["body"]["items"]:
            day, hm = it["dataTime"].split()
            t = datetime.strptime(day, "%Y-%m-%d") + timedelta(hours=int(hm[:2]))
            num = lambda v: float(v) if str(v).replace(".", "", 1).isdigit() else None
            pm.append({"시각": t, "pm10": num(it.get("pm10Value")), "pm25": num(it.get("pm25Value"))})
        p = pd.DataFrame(pm, columns=["시각", "pm10", "pm25"])
    except Exception:
        p = pd.DataFrame(columns=["시각", "pm10", "pm25"])
    o = o.merge(p, on="시각", how="outer") if not o.empty or not p.empty else \
        pd.DataFrame(columns=["시각", "temp", "hum", "pm10", "pm25"])
    return o.sort_values("시각").reset_index(drop=True)


def outdoor_rows(start, end):
    """바깥 값: Supabase에 쌓인 기록 → 없으면 공공데이터에서 최근 24시간 직접"""
    cols = ["시각", "temp", "hum", "pm10", "pm25"]
    try:
        rows = get("outdoor?select=measured_at,temp,hum,pm10,pm25"
                   f"&measured_at=gte.{start.isoformat().replace('+', '%2B')}"
                   f"&measured_at=lt.{end.isoformat().replace('+', '%2B')}"
                   "&order=measured_at.asc")
    except Exception:
        rows = []
    saved = pd.DataFrame(rows, columns=["measured_at"] + cols[1:])
    saved["시각"] = (pd.to_datetime(saved["measured_at"]).dt.tz_convert(KST).dt.tz_localize(None)
                   if not saved.empty else pd.Series(dtype="datetime64[ns]"))
    saved = saved[cols]
    # 최근 24시간은 공공데이터에서도 직접 받아, 저장된 기록의 빈칸을 메움 (파이가 끊겼던 시간 등)
    key = secret("DATA_GO_KR_KEY")
    if not key or end < datetime.now(KST) - timedelta(hours=25):
        return saved.reset_index(drop=True)
    anchor = (datetime.now(KST) - timedelta(minutes=45)).replace(minute=0, second=0, microsecond=0)
    live = outdoor_24h(key, anchor.isoformat())
    if live.empty:
        return saved.reset_index(drop=True)
    live = live.copy()
    live["시각"] = pd.to_datetime(live["시각"])
    lo, hi = start.replace(tzinfo=None), end.replace(tzinfo=None)
    live = live[(live["시각"] >= lo) & (live["시각"] < hi)][cols]
    if saved.empty:
        return live.reset_index(drop=True)
    both = saved.set_index("시각").combine_first(live.set_index("시각")).reset_index()[cols]
    for c in cols[1:]:
        both[c] = pd.to_numeric(both[c], errors="coerce")
    return both.sort_values("시각").reset_index(drop=True)


@st.fragment(run_every="60s")
def day_chart(day):
    start = datetime.combine(day, datetime.min.time(), KST)
    end = start + timedelta(days=1)
    try:
        rows = get("indoor?select=measured_at,co2,temp,hum,gas&room_id=eq.1"
                   f"&measured_at=gte.{start.isoformat().replace('+', '%2B')}"
                   f"&measured_at=lt.{end.isoformat().replace('+', '%2B')}"
                   "&order=measured_at.asc")
    except Exception:
        st.error("기록을 불러오지 못했어요.")
        return
    df = pd.DataFrame(rows)
    if df.empty:
        st.info("이 날은 기록이 없어요.")
        return
    df["시각"] = pd.to_datetime(df["measured_at"]).dt.tz_convert(KST).dt.tz_localize(None)
    df["ah"] = [abs_hum(t, h) for t, h in zip(df.temp, df.hum)]
    df["gas"] = pd.to_numeric(df["gas"], errors="coerce") if "gas" in df else float("nan")
    out = outdoor_rows(start, end)
    if not out.empty:   # 실내 각 시각에 그때의 외부 값(1시간 단위)을 붙임
        out = out.copy()
        out["ah"] = [abs_hum(t, h) if pd.notna(t) and pd.notna(h) else None
                     for t, h in zip(out.temp, out.hum)]
        out["ah"] = pd.to_numeric(out["ah"])
        o = out[["시각", "temp", "hum", "ah", "pm25"]].rename(
            columns={"temp": "o_temp", "hum": "o_hum", "ah": "o_ah", "pm25": "o_pm25"})
        df = pd.merge_asof(df.sort_values("시각"), o.sort_values("시각"), on="시각",
                           direction="backward", tolerance=pd.Timedelta("90min"))

    # 하루 동안 오르내린 폭 (막대 잣대는 실시간 칸과 같음)
    gap = df["시각"].diff().shift(-1).dt.total_seconds().div(60).clip(upper=60).fillna(0)
    over_min = int(gap[df.co2 >= OPEN_AT].sum())
    peak_at = df.loc[df.co2.idxmax(), "시각"]
    df["h20"] = df["ah"] / SAT20 * 100
    o_t = o_h = None
    if not out.empty:
        ot, oah = out["temp"].dropna(), out["ah"].dropna() / SAT20 * 100
        o_t = (ot.min(), ot.max()) if len(ot) else None
        o_h = (oah.min(), oah.max()) if len(oah) else None
    it, ih = (df.temp.min(), df.temp.max()), (df.h20.min(), df.h20.max())
    st.markdown('<div class="sub2">막대 = 그날 가장 낮았던 값 ~ 가장 높았던 값 · 짧을수록 하루 종일 안정적</div>' + LEGEND,
                unsafe_allow_html=True)
    cmin, cmax = int(df.co2.min()), int(df.co2.max())
    v_co2 = ("하루 종일 좋음", GOOD) if cmax < WARN_AT else ("가끔 답답", WARN) if cmax < OPEN_AT \
        else (f"{OPEN_AT:,} 넘은 시간 {over_min}분", BAD)
    lo_t, hi_t = it[0] < 18, it[1] > 20
    v_t = ("하루 종일 난방 기준 안", GOOD) if not (lo_t or hi_t) else (
        "기준 밖인 때 있음" if lo_t and hi_t else "기준보다 높은 때 있음" if hi_t else "기준보다 낮은 때 있음", WARN)
    lo_h, hi_h = ih[0] < 30, ih[1] > 80
    v_h = ("하루 종일 적당", GOOD) if not (lo_h or hi_h) else (
        "건조한 때 있음" if lo_h else "습한 때 있음", WARN)
    pm = out["pm25"].dropna() if not out.empty and "pm25" in out else pd.Series(dtype=float)
    o_pm = (pm.min(), pm.max()) if len(pm) else None
    bad_h = int((pm > 35).sum())
    v_pm = ("정보 없음", "#6B7280") if o_pm is None else ("하루 종일 좋음", GOOD) if o_pm[1] <= 15 \
        else ("창문 열어도 됨", GOOD) if bad_h == 0 else (f"나쁨 {bad_h}시간", WARN)
    cards = {
        "co2": cmp_card(
            "이산화탄소", v_co2, f"최고 {cmax:,} ({peak_at:%H:%M}) · {OPEN_AT:,} 넘은 시간 {over_min}분",
            track(400, 1600, 200, (400, OPEN_AT), f"괜찮음 ~{OPEN_AT:,}",
                  [("외부", "none", None, "재지 않아요", True),
                   ("실내", "rg", (cmin, cmax), f"{cmin:,} ~ {cmax:,}", False)], fmt=lambda x: f"{int(x):,}")),
        "temp": cmp_card(
            "온도", v_t, (f"외부는 {o_t[1] - o_t[0]:.1f}℃, " if o_t else "") + f"실내는 {it[1] - it[0]:.1f}℃ 오르내렸어요",
            track(-10, 30, 10, (18, 20), "난방 기준 18~20",
                  [("외부", "rg", o_t, f"{o_t[0]:.1f} ~ {o_t[1]:.1f}℃" if o_t else "기록 없음", False),
                   ("실내", "rg", it, f"{it[0]:.1f} ~ {it[1]:.1f}℃", False)])),
        "hum": cmp_card(
            "습도 (20℃로 맞춰 본 값)", v_h,
            (f"외부 {o_h[0]:.0f}~{o_h[1]:.0f}% · " if o_h else "") + f"실내 {ih[0]:.0f}~{ih[1]:.0f}% "
            f"({df.ah.min():.1f}~{df.ah.max():.1f} g/㎥)",
            track(0, 100, 20, (30, 80), "적정 30~80%",
                  [("외부", "rg", o_h, f"{o_h[0]:.0f} ~ {o_h[1]:.0f}%" if o_h else "기록 없음", False),
                   ("실내", "rg", ih, f"{ih[0]:.0f} ~ {ih[1]:.0f}%", False)], fmt=PCT)),
        "pm": cmp_card(
            "초미세먼지", v_pm, f"창문 못 여는 시간(35 넘음) {bad_h}시간" if o_pm else "이 날 외부 기록이 없어요",
            track(0, 80, 10, (0, 35), "창문 열어도 됨 ~35",
                  [("외부", "rg", o_pm, f"{o_pm[0]:.0f} ~ {o_pm[1]:.0f}" if o_pm else "기록 없음", False),
                   ("실내", "none", None, "재지 않아요", True)])),
    }
    gs = df["gas"].dropna()
    if len(gs):
        gmin, gmax = int(gs.min()), int(gs.max())
        n_alarm = int((gs >= GAS_ALARM).sum())
        g_at = df.loc[df["gas"].idxmax(), "시각"]
        v_g = ("하루 종일 정상", GOOD) if gmax < GAS_ALARM else (f"경보 {n_alarm}번", BAD)
        gp = ppm_text(gas_ppm(gmax, gmin))
        cards["gas"] = cmp_card(
            "가연성 가스", v_g,
            f"최고 {gmax} ({g_at:%H:%M})" + (f" · LPG 기준 {gp} (추정)" if gp else "") + f" · {GAS_ALARM} 넘으면 경보",
            track(0, 1000, 200, (0, GAS_ALARM), f"정상 ~{GAS_ALARM}",
                  [("실내", "rg", (gmin, gmax), f"{gmin} ~ {gmax}", False)], fmt=lambda x: f"{int(x)}"))
    st.markdown(card_grid("day", cards), unsafe_allow_html=True)
    st.caption("💡 주황 막대가 초록 칸 안에 들어와 있으면 그날 강의실은 괜찮았다는 뜻이에요.")

    st.markdown(CHART_LEGEND, unsafe_allow_html=True)
    combo_chart(df, out)
    st.caption("외부 값은 기상청·에어코리아 1시간마다 · 지난 날짜 온도·습도는 기상청 대전 관측소  \n"
               "마우스(손가락)를 그래프에 올리면 그 시각의 값이 보여요 · ⠿ 손잡이를 끌면 그래프 순서가 바뀌어요.  \n"
               "절대습도 = 공기 1㎥에 든 물의 양. 온도가 달라도 실내·외부를 바로 비교할 수 있어요 "
               "(겨울엔 외부 %가 높아 보여도 물은 더 적어요)")

    with st.expander("표로 보기"):
        st.dataframe(df[["시각", "co2", "temp", "hum", "ah", "gas"]].round({"ah": 1}).rename(
            columns={"co2": "이산화탄소(ppm)", "temp": "실내 온도(℃)", "hum": "실내 습도(%)",
                     "ah": "절대습도(g/㎥)", "gas": "가연성 가스(0~1023)"}),
            hide_index=True, width="stretch")



# ───────── 요일·시간 패턴: 언제 답답해지나 ─────────
DAYS = ["월", "화", "수", "목", "금", "토", "일"]


@st.cache_data(ttl=1800, show_spinner=False)
def indoor_since(since_iso):
    """실내 기록 전부 (Supabase는 한 번에 1,000줄까지라 나눠서 받음)"""
    rows, off = [], 0
    while True:
        part = get("indoor?select=measured_at,co2&room_id=eq.1"
                   f"&measured_at=gte.{since_iso.replace('+', '%2B')}"
                   f"&order=measured_at.asc&limit=1000&offset={off}")
        rows += part
        if len(part) < 1000:
            return rows
        off += 1000


def pattern_panel():
    since = (datetime.now(KST) - timedelta(days=28)).replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        rows = indoor_since(since.isoformat())
    except Exception:
        st.error("기록을 불러오지 못했어요.")
        return
    df = pd.DataFrame(rows)
    if len(df) < 20:
        st.info("기록이 더 쌓이면 요일·시간별 패턴이 나와요.")
        return
    t = pd.to_datetime(df["measured_at"]).dt.tz_convert(KST)
    df = df.assign(요일=t.dt.weekday.map(lambda d: DAYS[d]), 시=t.dt.hour, 날=t.dt.date)
    g = (df.groupby(["요일", "시"]).co2.agg(평균="mean", 최고="max", 기록="count").reset_index())
    g["평균"] = g["평균"].round()
    g["넘음"] = g["평균"] >= OPEN_AT
    days = [d for d in DAYS if d in set(g["요일"])]
    full = pd.MultiIndex.from_product([days, range(24)], names=["요일", "시"])   # 기록 없는 칸도 회색으로
    g = g.set_index(["요일", "시"]).reindex(full).reset_index()

    worst = g.loc[g["평균"].idxmax()]
    over = g[g["넘음"] == True]  # noqa: E712 (빈 칸은 NaN)
    n_days = df["날"].nunique()
    a, b, c = st.columns(3)
    a.metric("가장 답답한 때", f"{worst['요일']} {int(worst['시'])}시",
             help=f"평균 {int(worst['평균']):,}ppm · 최고 {int(worst['최고']):,}ppm")
    b.metric(f"평균이 {OPEN_AT:,}ppm 넘는 칸", f"{len(over)}칸", help="요일 × 시간 칸 중 평균이 환기 권고 기준을 넘는 칸")
    c.metric("분석한 기록", f"{n_days}일 · {len(df):,}개", help="최근 4주")

    base = alt.Chart(g).encode(
        x=alt.X("시:O", title="시각", axis=alt.Axis(labelAngle=0, labelExpr="datum.value + '시'", grid=False)),
        y=alt.Y("요일:N", sort=days, title=None, axis=alt.Axis(grid=False)),
    )
    cells = base.mark_rect(cornerRadius=3, stroke=None).encode(
        color=alt.condition("isValid(datum.평균)",
                            alt.Color("평균:Q", title="평균 ppm",
                                      scale=alt.Scale(scheme="oranges", domain=[400, 1200], clamp=True),
                                      legend=alt.Legend(orient="bottom", gradientLength=260,
                                                        values=[400, 600, 800, 1000, 1200])),
                            alt.value("rgba(156,163,175,0.5)")),
        tooltip=[alt.Tooltip("요일:N"), alt.Tooltip("시:O", title="시"),
                 alt.Tooltip("평균:Q", title="평균 ppm", format=",.0f"),
                 alt.Tooltip("최고:Q", title="최고 ppm", format=",.0f"),
                 alt.Tooltip("기록:Q", title="기록 수")],
    )
    marks = base.mark_text(fontSize=11, fontWeight="bold", color="white").encode(
        text=alt.Text("평균:Q", format=",.0f")).transform_filter(f"datum.평균 >= {OPEN_AT}")
    chart = (cells + marks).properties(width=640, height=34 * len(days) + 150).configure_view(stroke=None)
    st.altair_chart(chart, width="stretch")

    tip = (f"**{worst['요일']}요일 {int(worst['시'])}시** 앞 쉬는 시간에 미리 열어 두면 좋아요."
           if worst["평균"] >= WARN_AT else "아직 기준을 넘는 시간대가 없어요. 지금처럼 닫아 두세요.")
    st.caption(f"색이 진할수록 이산화탄소가 많아요. 칸 안 숫자 = 평균이 {OPEN_AT:,}ppm을 넘은 시간 · 흐린 회색 = 기록 없음.  \n"
               f"💡 {tip}")
    with st.expander("표로 보기 (요일·시간별)"):
        st.dataframe(g.dropna(subset=["평균"]).rename(columns={"평균": "평균(ppm)", "최고": "최고(ppm)", "기록": "기록 수"})
                     .drop(columns="넘음"), hide_index=True, width="stretch")


# ───────── 위성 지도: 어디서 잰 값인가요 ─────────
PLACES = {  # 위도, 경도
    "room": (36.3003, 127.5729),      # 충북도립대 정보관 (지도 검색 좌표)
    "air": (36.3063, 127.5714),       # 에어코리아 옥천읍 측정소 (옥천읍 시내, 대략)
    "asos": (36.3720, 127.3721),      # 기상청 대전 관측소(133)
    "grid": (36.2825, 127.5969),      # 기상청 격자 (71,99) 가운데
}
GRID_CELL = [(36.2600, 127.5678), (36.2591, 127.6248), (36.3051, 127.6260), (36.3060, 127.5689)]
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def map_panel():
    try:
        import folium
        from streamlit_folium import st_folium
    except Exception:
        st.info("지도 부품(folium)이 아직 설치되지 않았어요.")
        return
    try:
        r = get("latest?select=*&room_id=eq.1")[0]
    except Exception:
        r = None
    air, _ = outdoor()
    wide = st.toggle("대전 관측소까지 크게 보기", value=False,
                     help="지난 날짜 바깥 온도·습도는 옥천에 관측소가 없어 가장 가까운 대전(약 20km) 값을 써요")
    center, zoom = ((36.335, 127.485), 11) if wide else ((36.303, 127.573), 15)
    m = folium.Map(location=center, zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer(ESRI, attr="위성 사진: Esri World Imagery", name="위성").add_to(m)

    # 기상청 격자 (71,99) 네 모서리 — 기상청 격자 변환식(람베르트 도법)으로 계산. 우리 강의실이 이 칸 안에 있음
    folium.Polygon(GRID_CELL, color="#FBBF24", weight=2, dash_array="6 6", fill=True, fill_opacity=.12,
                   tooltip=f"기상청 격자 ({NX},{NY}) · 오늘 바깥 온도·습도 · 우리 강의실이 들어 있는 5km 칸").add_to(m)
    pv = air["pm25"] if air else None
    g, gc = pm25_grade(pv)
    folium.CircleMarker(PLACES["air"], radius=11, color="white", weight=3, fill=True, fill_color=gc,
                        fill_opacity=1, tooltip=f"에어코리아 {STATION} 측정소 · 초미세먼지 "
                        f"{pv if pv is not None else '-'} ({g})").add_to(m)
    room = f"{ROOM} (우리 센서)"
    if r:
        head = judge(r["co2"], air, None)[1]
        room += f" · 이산화탄소 {r['co2']:,}ppm · {r['temp']:.1f}℃ · {head}"
    folium.CircleMarker(PLACES["room"], radius=13, color="white", weight=3, fill=True, fill_color="#E85D3A",
                        fill_opacity=1, tooltip=room).add_to(m)
    folium.CircleMarker(PLACES["asos"], radius=9, color="white", weight=3, fill=True, fill_color="#F59E0B",
                        fill_opacity=1, tooltip="기상청 대전 관측소 · 지난 날짜 온도·습도").add_to(m)
    folium.PolyLine([PLACES["asos"], PLACES["room"]], color="#FBBF24", weight=2, dash_array="8 6",
                    tooltip="약 20km").add_to(m)
    st_folium(m, height=420, use_container_width=True, returned_objects=[])
    st.caption("🟠 우리 센서 · 🟢 미세먼지 측정소 (색 = 등급) · 🟨 오늘 온도·습도 칸(기상청 격자) · "
               "🟡 지난 날짜 온도·습도(대전 관측소)  \n점에 마우스를 올리면 지금 값이 나와요 · 확대·이동할 수 있어요")


# ───────── 화면 그리기 (보이는 순서는 끌어서 바꿀 수 있음) ─────────
with st.container(key="aw_g_sec"):
    for sid in SECTIONS:
        with st.container(key=f"aw_sec_{sid}"):
            if sid in ("day", "map", "pattern"):
                st.divider()
            if sid == "judge":
                block_judge()
            elif sid == "ai":
                block_ai()
            elif sid == "now":
                block_now()
            elif sid == "day":
                st.subheader("📈 하루 기록")
                today = datetime.now(KST).date()
                day = st.date_input("날짜", value=today, max_value=today, format="YYYY-MM-DD")
                day_chart(day)
            elif sid == "map":
                st.subheader("📍 어디서 잰 값인가요")
                map_panel()
            elif sid == "pattern":
                st.subheader("🗓️ 언제 답답해지나 — 요일·시간 패턴")
                pattern_panel()

st.divider()
st.caption("기준: 학교보건법 시행규칙 — 이산화탄소 1,000ppm 이하, 난방 온도 18\\~20℃, 습도 30\\~80% · AirWatch는 600ppm부터 곧 환기, 800ppm부터 환기  \n"
           "외부 공기: 공공데이터포털 — 한국환경공단 에어코리아, 기상청 초단기실황  \n"
           "만든 사람: 충북도립대학교 AI산업학과 컴퓨터드론전공 임건호  \n"
           "⠿ 칸·구간·그래프는 마우스로 잡고 끌면 자리가 바뀌어요 (휴대폰은 ⠿ 손잡이를 꾹 눌러 끌기)  \n"
           "🎨 화면에서 우클릭(또는 왼쪽 아래 🎨)하면 색을 종류별로 한 번에 바꿀 수 있어요 · Shift+우클릭은 원래 메뉴")
components.html(DRAG_JS, height=0)
if st.button("↺ 배치 처음으로"):
    st.session_state["aw_reset"] = st.session_state.get("aw_reset", 0) + 1
if st.session_state.get("aw_reset"):   # 누를 때마다 내용이 바뀌어 한 번씩 실행됨
    components.html(f"<script>window.parent.__awReset && window.parent.__awReset();</script>"
                    f"<!-- {st.session_state['aw_reset']} -->", height=0)
