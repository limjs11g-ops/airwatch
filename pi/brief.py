# AI 한 줄 브리핑 - 라즈베리파이 안의 AI(Ollama)가 문장을 만들어 Supabase briefing 표에 올린다
# 숫자는 코드가 넣고, 문장만 AI가 만든다. 질문·데이터가 바깥 AI 서버로 나가지 않는다.
# 학교 네트워크는 "들어오는 길"이 막혀 있어도 "나가는 길"(Supabase 올리기)은 열려 있어서 이 방식을 쓴다.
#
#   python3 ~/brief.py        한 번 만들어 올리기 (crontab 으로 10분마다)
#
# 준비: Ollama 설치 + ollama pull qwen3.5:2b
# 열쇠 파일: ~/supabase_key.txt (기록기와 같은 것) · ~/data_go_kr_key.txt (바깥 값용, 없어도 됨)

import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ───────── 여기만 고치면 돼요 ─────────
MODEL = "qwen3.5:2b"           # 라즈베리파이 5 (8GB, 그래픽카드 없음)에 맞는 크기
OLLAMA = "http://localhost:11434"
CLOUD_URL = "https://tprfmmompqsjzphfvfyw.supabase.co"
ROOM_ID = 1
OPEN_AT, WARN_AT = 1000, 800
# ─────────────────────────────────────

KST = timezone(timedelta(hours=9))
HOME = Path.home()
SB_KEY = (HOME / "supabase_key.txt").read_text().strip() if (HOME / "supabase_key.txt").exists() else ""
sys.path.insert(0, str(HOME))


def sb(path, data=None):
    req = urllib.request.Request(
        f"{CLOUD_URL}/rest/v1/{path}", method="POST" if data else "GET",
        data=json.dumps(data).encode() if data else None,
        headers={"apikey": SB_KEY, "Content-Type": "application/json", "Prefer": "return=minimal"})
    with urllib.request.urlopen(req, timeout=15) as r:
        body = r.read()
    return json.loads(body) if body else None


def outside():
    """바깥 값: outdoor.py 의 함수를 그대로 빌려 씀 (없거나 실패하면 빈 값)"""
    try:
        import outdoor
        w = outdoor.weather(hours=2)
        d = outdoor.dust()
        temp = next((v["temp"] for t, v in sorted(w.items(), reverse=True) if v["temp"] is not None), None)
        pm25 = next((v["pm25"] for t, v in sorted(d.items(), reverse=True) if v["pm25"] is not None), None)
        return temp, pm25
    except Exception as e:
        print("바깥 값 실패:", e, flush=True)
        return None, None


def head(co2, pm25):
    """웹 화면과 같은 판단 (환기 중 여부는 빼고 단순하게)"""
    if co2 >= OPEN_AT:
        return "복도 문만 짧게 열기" if pm25 is not None and pm25 > 35 else "창문 5분 열기"
    if co2 >= WARN_AT:
        return "곧 환기가 필요해요"
    return "공기 좋음 · 닫아 두세요"


def grade(v):
    return "좋음" if v <= 15 else "보통" if v <= 35 else "나쁨" if v <= 75 else "매우 나쁨"


def main():
    if not SB_KEY:
        print("열쇠 파일이 없어요: ~/supabase_key.txt", flush=True)
        return
    r = sb(f"latest?select=*&room_id=eq.{ROOM_ID}")[0]
    otemp, pm25 = outside()
    facts = [f"판단: {head(r['co2'], pm25)}",
             f"실내 이산화탄소 {r['co2']:,}ppm (1,000 넘으면 환기, 800 넘으면 곧 환기)",
             f"실내 온도 {float(r['temp']):.1f}℃ (난방 기준 18~20℃)",
             f"실내 상대습도 {float(r['hum']):.0f}% (기준 30~80%)"]
    if otemp is not None:
        facts.append(f"바깥 온도 {otemp:.1f}℃")
    if pm25 is not None:
        facts.append(f"바깥 초미세먼지 {pm25}㎍/㎥ ({grade(pm25)})")
    facts.append("가장 답답해지기 쉬운 때: 목요일 11시")
    facts = "\n".join(facts)
    prompt = ("너는 강의실 공기 안내판이야. 아래 '주어진 값'만 써서 학생에게 2문장으로 쉽게 알려 줘. "
              "숫자는 바꾸거나 새로 만들지 말고 그대로 써. 창문을 열지 닫을지는 '판단'을 따라. "
              "존댓말(~요)로, 영어 쓰지 말고.\n\n주어진 값:\n" + facts)
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps({
        "model": MODEL, "stream": False, "think": False, "options": {"temperature": 0.2},
        "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"Content-Type": "application/json"})
    t0 = datetime.now()
    with urllib.request.urlopen(req, timeout=300) as res:
        text = json.loads(res.read())["message"]["content"].strip()
    sb("briefing", {"room_id": ROOM_ID, "text": text, "model": MODEL, "facts": facts})
    print(f"{datetime.now(KST):%m-%d %H:%M} 브리핑 올림 ({(datetime.now() - t0).seconds}초): {text}", flush=True)


if __name__ == "__main__":
    main()
