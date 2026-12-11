#!/usr/bin/env bash
set -euo pipefail
umask 077
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo"
for tool in initdb pg_ctl pg_dump psql node openssl python3; do
  command -v "$tool" >/dev/null || { printf 'Missing prerequisite: %s\n' "$tool" >&2; exit 1; }
done
if [[ $(pg_ctl --version) != *" 17."* ]]; then
  printf 'Put PostgreSQL 17 tools on PATH.\n' >&2
  exit 1
fi
pg_ctl --version
# Operate only with the fresh local clusters below, ignoring caller libpq settings.
for name in "${!PG@}"; do unset "$name"; done
export PGPASSFILE=/dev/null
area=$(mktemp -d)
cleanup() {
  pg_ctl -D "$area/target" -m immediate -w stop >/dev/null 2>&1 || true
  pg_ctl -D "$area/source" -m immediate -w stop >/dev/null 2>&1 || true
  rm -rf -- "$area"
}
trap cleanup EXIT
mkdir "$area/archive" "$area/restored" "$area/test-key"
openssl rand -hex 32 > "$area/password"
read -r source_port port < <(python3 - <<'PYPORT'
import socket
with socket.socket() as source, socket.socket() as target:
    source.bind(("127.0.0.1", 0))
    target.bind(("127.0.0.1", 0))
    print(source.getsockname()[1], target.getsockname()[1])
PYPORT
)
export PGPASSWORD=$(<"$area/password")
for side in source target; do
  if [[ $side == source ]]; then side_port=$source_port; else side_port=$port; fi
  initdb -D "$area/$side" -U postgres --no-locale --encoding=UTF8 --auth-local=trust --auth-host=scram-sha-256 --pwfile "$area/password" >/dev/null
  pg_ctl -D "$area/$side" -l "$area/$side.log" -w -o "-h 127.0.0.1 -p $side_port -k '' -c jit=off" start >/dev/null || { cat "$area/$side.log"; exit 1; }
  psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p "$side_port" -U postgres -d postgres -q <<'SQL'
CREATE SCHEMA auth;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE SQL STABLE
AS $$ SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
SQL
done
cat > "$area/archive/roles.sql" <<'SQL'
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN BYPASSRLS;
GRANT USAGE ON SCHEMA auth TO authenticated;
SQL
s=(psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p "$source_port" -U postgres -d postgres -q)
t=(psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p "$port" -U postgres -d postgres -q)
"${s[@]}" -f "$area/archive/roles.sql" -f supabase/migrations/20261210190302_checkpoint_completions.sql
"${s[@]}" <<'SQL'
INSERT INTO auth.users VALUES
  ('00000000-0000-0000-0000-000000000001'),
  ('00000000-0000-0000-0000-000000000002');
INSERT INTO public.checkpoint_completions VALUES
  ('00000000-0000-0000-0000-000000000001', 'pl', 'A2', 'synthetic-owner-one', '2026-01-10'),
  ('00000000-0000-0000-0000-000000000002', 'es', 'B1', 'synthetic-owner-two', '2026-01-11');
SQL
dump=(pg_dump --host=127.0.0.1 --port="$source_port" --username=postgres --dbname=postgres)
"${dump[@]}" --schema-only --table=public.checkpoint_completions > "$area/archive/schema.sql"
"${dump[@]}" --data-only --table=auth.users --table=public.checkpoint_completions > "$area/archive/data.sql"
node ops/backup-drill.mjs seal "$area/archive"
node ops/backup-drill.mjs verify "$area/archive"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=LingoFlow Synthetic Drill' \
  -keyout "$area/test-key/key.pem" -out "$area/test-key/cert.pem" 2>/dev/null
tar -C "$area/archive" -cf - roles.sql schema.sql data.sql manifest.json |
  openssl cms -encrypt -binary -aes-256-gcm -outform DER -out "$area/copy.tar.cms" "$area/test-key/cert.pem"
openssl cms -decrypt -binary -inform DER -in "$area/copy.tar.cms" -recip "$area/test-key/cert.pem" \
  -inkey "$area/test-key/key.pem" | tar -C "$area/restored" -xf -
chmod 600 "$area/restored/"*
node ops/backup-drill.mjs verify "$area/restored"
LINGOFLOW_RESTORE_PASSWORD=$(<"$area/password") node ops/backup-drill.mjs restore-local "$area/restored" --port "$port" --execute
for row in auth.users public.checkpoint_completions; do
  "${s[@]}" -Atc "TABLE $row ORDER BY 1" > "$area/source-rows"
  "${t[@]}" -Atc "TABLE $row ORDER BY 1" > "$area/target-rows"
  cmp "$area/source-rows" "$area/target-rows"
done
"${t[@]}" <<'SQL'
DO $$
BEGIN
  IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'public.checkpoint_completions'::regclass)
    OR has_table_privilege('anon', 'public.checkpoint_completions', 'SELECT')
    OR has_table_privilege('authenticated', 'public.checkpoint_completions', 'INSERT')
    OR NOT has_table_privilege('service_role', 'public.checkpoint_completions', 'INSERT')
  THEN RAISE EXCEPTION 'Unexpected restored permissions'; END IF;
END $$;
SET ROLE authenticated;
SET request.jwt.claim.sub = '00000000-0000-0000-0000-000000000001';
DO $$
BEGIN
  IF (SELECT array_agg(unit_id) FROM public.checkpoint_completions)
     IS DISTINCT FROM ARRAY['synthetic-owner-one']::text[]
  THEN RAISE EXCEPTION 'First owner not isolated'; END IF;
END $$;
SET request.jwt.claim.sub = '00000000-0000-0000-0000-000000000002';
DO $$
BEGIN
  IF (SELECT array_agg(unit_id) FROM public.checkpoint_completions)
     IS DISTINCT FROM ARRAY['synthetic-owner-two']::text[]
  THEN RAISE EXCEPTION 'Second owner not isolated'; END IF;
END $$;
RESET ROLE;
DELETE FROM auth.users WHERE id = '00000000-0000-0000-0000-000000000001';
DO $$
BEGIN
  IF (SELECT array_agg(unit_id) FROM public.checkpoint_completions)
     IS DISTINCT FROM ARRAY['synthetic-owner-two']::text[]
  THEN RAISE EXCEPTION 'Cascade did not preserve the other owner'; END IF;
END $$;
SQL
set +e
second=$(LINGOFLOW_RESTORE_PASSWORD=$(<"$area/password") node ops/backup-drill.mjs restore-local "$area/restored" --port "$port" --execute 2>&1)
status=$?
set -e
[[ $status == 2 && $second == *empty_local_supabase_required* ]]
printf 'SYNTHETIC_RESTORE_ACCEPTED: encrypted round-trip, exact rows, RLS/grants, cascade, and nonempty target rejection\n'
