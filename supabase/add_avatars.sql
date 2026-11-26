-- ARBITRAGE — description retirée + avatars à débloquer par grade (à exécuter après add_profile.sql ; idempotent)

-- 1. Plus de description de profil
alter table public.profiles drop constraint if exists profiles_len_chk;
alter table public.profiles drop column if exists bio;
alter table public.profiles add constraint profiles_len_chk check (
  char_length(coalesce(first_name,'')) <= 40 and char_length(coalesce(last_name,'')) <= 40
  and char_length(coalesce(name,'')) <= 90    and char_length(coalesce(job,'')) <= 80
  and char_length(coalesce(avatar,'')) <= 30  and char_length(coalesce(badge,'')) <= 30);
revoke update on public.profiles from authenticated;
grant update (name, first_name, last_name, job, avatar, badge, is_private) on public.profiles to authenticated;

create or replace function public.public_profile(uid uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare p record;
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into p from public.profiles where id = uid;
  if not found or (p.is_private and uid <> auth.uid()) then return jsonb_build_object('name', 'Anonyme', 'private', true); end if;
  return jsonb_build_object(
    'name', coalesce(nullif(p.name, ''), 'Anonyme'), 'job', p.job, 'avatar', p.avatar, 'badge', p.badge,
    'xp_total', (select coalesce(sum(xp), 0) from public.answers where user_id = uid),
    'mastered', (select count(distinct question_id) from public.answers where user_id = uid and correct),
    'private', false);
end $$;

-- 2. Avatars : XP minimum par avatar (mêmes seuils que les grades : 0 / 100 / 300 / 700 / 1300 / 2200 / 3500)
create or replace function public.avatar_min_xp(a text) returns int
language sql immutable as $$
  select case a
    when 'bull' then 0 when 'bear' then 0 when 'case' then 0 when 'calc' then 0
    when 'chart' then 100 when 'globe' then 100 when 'fox' then 100 when 'owl' then 100
    when 'wolf' then 300 when 'rocket' then 300 when 'bolt' then 300 when 'eagle' then 300
    when 'shark' then 700 when 'gem' then 700 when 'lion' then 700 when 'moon' then 700
    when 'panther' then 1300 when 'dragon' then 1300 when 'robot' then 1300
    when 'phoenix' then 2200 when 'unicorn' then 2200 when 'yeti' then 2200
    when 'crown' then 3500 when 'galaxy' then 3500 when 'trophy' then 3500
    else 0 end
$$;

-- Changer d'avatar exige l'XP correspondante (l'avatar déjà choisi reste valide)
create or replace function public.check_avatar() returns trigger
language plpgsql security definer set search_path = public as $$
declare xp bigint;
begin
  if new.avatar is not null and new.avatar is distinct from old.avatar then
    if new.avatar not in ('bull','bear','case','calc','chart','globe','fox','owl','wolf','rocket','bolt','eagle','shark','gem','lion','moon',
                          'panther','dragon','robot','phoenix','unicorn','yeti','crown','galaxy','trophy') then
      raise exception 'avatar inconnu' using errcode = '22023';
    end if;
    select coalesce(sum(a.xp), 0) into xp from public.answers a where a.user_id = new.id;
    if xp < public.avatar_min_xp(new.avatar) then
      raise exception 'avatar verrouillé : % XP requis', public.avatar_min_xp(new.avatar) using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
drop trigger if exists profiles_check_avatar on public.profiles;
create trigger profiles_check_avatar before update on public.profiles for each row execute function public.check_avatar();

-- ════════════ Contrôles (utilisateur normal, XP < 3500) ════════════
--  1. PATCH /rest/v1/profiles?id=eq.<moi> {"avatar":"crown"}  → doit échouer (« avatar verrouillé »)
--  2. PATCH … {"avatar":"bull"}                                → OK
--  3. PATCH … {"bio":"x"}                                      → doit échouer (colonne supprimée)
