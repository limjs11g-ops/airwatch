-- AI 한 줄 브리핑 표 (Supabase → SQL Editor 에 붙여 넣고 Run, 한 번만)
-- 라즈베리파이가 자기 안의 AI(Ollama)로 만든 문장을 여기에 올리고, 웹은 읽기만 한다.

CREATE TABLE IF NOT EXISTS briefing (
  id          BIGSERIAL    PRIMARY KEY,
  made_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
  room_id     INT          NOT NULL DEFAULT 1,
  text        TEXT         NOT NULL,           -- AI가 만든 2문장
  model       TEXT,                            -- 쓴 모델 이름 (예: qwen3.5:2b)
  facts       TEXT                             -- AI에게 넘긴 숫자들 (검증용)
);

ALTER TABLE briefing ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "웹은 읽기만" ON briefing;
CREATE POLICY "웹은 읽기만" ON briefing FOR SELECT TO anon USING (true);
