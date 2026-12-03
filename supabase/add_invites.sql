-- ARBITRAGE — codes d'invitation pour la bêta fermée. Relançable.
-- Principe : l'inscription envoie `invite_code` dans les métadonnées ; un « Before User Created » Auth Hook (Postgres)
-- refuse la création du compte si le code est absent, inconnu, désactivé, expiré ou épuisé, et le consomme sinon.
-- À EXÉCUTER, puis ACTIVER le hook : Dashboard → Authentication → Hooks → « Before User Created » → type Postgres
-- → fonction public.hook_before_user_created. (Tant que le hook n'est pas activé, l'inscription reste ouverte.)

create table if not exists public.invite_codes (
  code text primary key check (code = upper(trim(code)) and length(code) between 4 and 40),
  max_uses int not null default 1 check (max_uses > 0),
  used int not null default 0,
  expires_at timestamptz,
  active boolean not null default true,
  note text not null default '',
  created_at timestamptz not null default now()
);
alter table public.invite_codes enable row level security;
revoke all on public.invite_codes from anon, authenticated;

-- ── Hook : exécuté par supabase_auth_admin avant chaque création de compte ──
create or replace function public.hook_before_user_created(event jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare c text := upper(trim(coalesce(event->'user'->'user_metadata'->>'invite_code', ''))); r public.invite_codes;
begin
  select * into r from public.invite_codes where code = c for update;
  if c = '' or not found or not r.active or r.used >= r.max_uses or (r.expires_at is not null and r.expires_at < now()) then
    return jsonb_build_object('error', jsonb_build_object('http_code', 403,
      'message', 'Code d''invitation invalide, expiré ou déjà utilisé.'));
  end if;
  update public.invite_codes set used = used + 1 where code = c;
  return '{}'::jsonb;
end $$;
revoke all on function public.hook_before_user_created(jsonb) from public, anon, authenticated;
grant execute on function public.hook_before_user_created(jsonb) to supabase_auth_admin;

-- ── Administration (admin seulement) ──
create or replace function public.invite_list() returns setof public.invite_codes
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'admin only' using errcode = '42501'; end if;
  return query select * from public.invite_codes order by created_at desc;
end $$;

create or replace function public.invite_create(p_code text, p_max_uses int default 1, p_expires timestamptz default null, p_note text default '')
returns void language plpgsql security definer set search_path = public as $$
declare c text := upper(trim(p_code));
begin
  if not public.is_admin() then raise exception 'admin only' using errcode = '42501'; end if;
  if length(c) < 4 or length(c) > 40 then raise exception 'code : 4 à 40 caractères'; end if;
  insert into public.invite_codes(code, max_uses, expires_at, note) values (c, greatest(coalesce(p_max_uses, 1), 1), p_expires, left(coalesce(p_note, ''), 200))
  on conflict (code) do update set max_uses = excluded.max_uses, expires_at = excluded.expires_at, note = excluded.note, active = true;
end $$;

create or replace function public.invite_delete(p_code text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'admin only' using errcode = '42501'; end if;
  update public.invite_codes set active = false where code = upper(trim(p_code));
end $$;

revoke all on function public.invite_list() from public, anon;
revoke all on function public.invite_create(text, int, timestamptz, text) from public, anon;
revoke all on function public.invite_delete(text) from public, anon;
grant execute on function public.invite_list() to authenticated;
grant execute on function public.invite_create(text, int, timestamptz, text) to authenticated;
grant execute on function public.invite_delete(text) to authenticated;

-- Exemples (SQL Editor) :
--   select public.invite_create('BETA-JEAN', 1, now() + interval '30 days', 'Jean');   -- (nécessite d'être connecté admin : sinon insérer directement)
--   insert into public.invite_codes(code, max_uses, expires_at, note) values ('BETA2026', 10, now() + interval '30 days', 'code partagé');
--   select code, used, max_uses, active, expires_at, note from public.invite_codes order by created_at desc;
