-- MQ-2 가스센서 칸 추가 (Supabase → SQL Editor 에 붙여 넣고 Run, 한 번만)
-- 값은 0~1023 센서 지수 (ppm 아님). 아두이노 → 라즈베리파이 → 여기.
ALTER TABLE latest ADD COLUMN IF NOT EXISTS gas INT;
ALTER TABLE indoor ADD COLUMN IF NOT EXISTS gas INT;
