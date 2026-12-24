-- Isolated integration fixture only. Not a migration for the team database.
CREATE TABLE IF NOT EXISTS brands(
 brand_id BIGSERIAL PRIMARY KEY, brand_name text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS phone_models(
 model_id BIGSERIAL PRIMARY KEY, brand_id bigint NOT NULL REFERENCES brands,
 device_model varchar NOT NULL, storage_gb int NOT NULL CHECK(storage_gb>0), phone_model text NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS phone_prices(
 price_id BIGSERIAL PRIMARY KEY, model_id bigint NOT NULL REFERENCES phone_models,
 valid_from timestamptz NOT NULL,is_demo boolean NOT NULL,source_ref text NOT NULL,
 market_price_vnd bigint NOT NULL CHECK(market_price_vnd>0), battery_cost_vnd bigint,screen_cost_vnd bigint,
 speaker_mic_cost_vnd bigint,sensor_cost_vnd bigint,co2_kg numeric);
CREATE TABLE IF NOT EXISTS pricing_rules(
 rule_id BIGSERIAL PRIMARY KEY, rule_key text NOT NULL, version int NOT NULL,
 battery_full_at smallint,battery_zero_at smallint,grade_b_pct smallint,grade_c_pct smallint,
 display_pct smallint,touch_pct smallint,audio_pct smallint,sensor_pct smallint,parts_pct smallint,
 verified_model_costs_vnd jsonb NOT NULL, UNIQUE(rule_key,version));
CREATE TABLE IF NOT EXISTS device_sessions(
 session_id BIGSERIAL PRIMARY KEY,token_hash text UNIQUE NOT NULL, model_id bigint NOT NULL REFERENCES phone_models,
 mode text NOT NULL,created_at timestamptz NOT NULL,expires_at timestamptz NOT NULL,revoked_at timestamptz,
 UNIQUE(session_id,model_id,mode));
CREATE TABLE IF NOT EXISTS audits(
 audit_id text PRIMARY KEY,model_id bigint NOT NULL REFERENCES phone_models,session_id bigint,mode text,
 price_id bigint REFERENCES phone_prices,rule_id bigint REFERENCES pricing_rules,origin text NOT NULL,
 created_at timestamptz NOT NULL,original_market_price bigint NOT NULL,suggested_price bigint NOT NULL,
 hardware_summary text NOT NULL,system_log_note text,co2_saved_kg numeric,ai_advice text NOT NULL,qr_code_base64 text NOT NULL,
 FOREIGN KEY(session_id,model_id,mode) REFERENCES device_sessions(session_id,model_id,mode),
 CHECK(origin='legacy' OR (session_id IS NOT NULL AND mode IS NOT NULL AND price_id IS NOT NULL AND rule_id IS NOT NULL)));
CREATE TABLE IF NOT EXISTS hardware_tests(
 audit_id text PRIMARY KEY REFERENCES audits, screen_touch_ok boolean NOT NULL,screen_dead_pixel boolean NOT NULL,
 speaker_mic_ok boolean NOT NULL,gyro_gps_ok boolean NOT NULL);
CREATE TABLE IF NOT EXISTS ai_results(
 audit_id text PRIMARY KEY REFERENCES audits,grade text NOT NULL,defects text[] NOT NULL,confidence double precision,
 battery_health_percent smallint CHECK(battery_health_percent BETWEEN 0 AND 100),is_genuine_parts boolean NOT NULL,
 has_panic_full boolean,has_reset_counter boolean,raw_warning_text text);
CREATE TABLE IF NOT EXISTS price_deductions(
 audit_id text REFERENCES audits,line_no int,reason text NOT NULL,amount bigint NOT NULL CHECK(amount<0),
 PRIMARY KEY(audit_id,line_no));
CREATE TABLE IF NOT EXISTS green_passports(
 passport_id BIGSERIAL PRIMARY KEY,audit_id text NOT NULL REFERENCES audits,token_hash text NOT NULL UNIQUE,
 issued_at timestamptz NOT NULL,expires_at timestamptz NOT NULL,revoked_at timestamptz);
-- Private application storage, outside the proposed contract. No extra public API fields.
CREATE TABLE IF NOT EXISTS khmt2_snapshots(audit_id text PRIMARY KEY REFERENCES audits, payload jsonb NOT NULL);
