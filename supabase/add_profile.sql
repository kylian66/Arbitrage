-- ARBITRAGE — profils enrichis (à exécuter dans le SQL Editor, après add_gamification.sql ; idempotent)

alter table public.profiles
  add column if not exists first_name text,
  add column if not exists last_name  text,
  add column if not exists job        text,
  add column if not exists bio        text,
  add column if not exists avatar     text,
  add column if not exists badge      text,
  add column if not exists is_private boolean not null default false;

alter table public.profiles drop constraint if exists profiles_len_chk;
alter table public.profiles add constraint profiles_len_chk check (
  char_length(coalesce(first_name,'')) <= 40 and char_length(coalesce(last_name,'')) <= 40
  and char_length(coalesce(name,'')) <= 90    and char_length(coalesce(job,'')) <= 80
  and char_length(coalesce(bio,'')) <= 280    and char_length(coalesce(avatar,'')) <= 30
  and char_length(coalesce(badge,'')) <= 30);

-- Le client peut modifier ces champs ; `plan` et `stripe_customer_id` restent réservés au serveur.
grant update (name, first_name, last_name, job, bio, avatar, badge, is_private) on public.profiles to authenticated;

-- Classement : + user_id, avatar, blason, poste (masqués pour un profil privé, sauf le sien)
drop function if exists public.leaderboard(text, text, int);
create function public.leaderboard(period text default 'week', cat text default null, lim int default 10)
returns table(rnk bigint, name text, xp bigint, xp_total bigint, mastered bigint, last_day date, me boolean,
              user_id uuid, avatar text, badge text, job text)
language sql stable security definer set search_path = public as $$
  with agg as (
    select a.user_id, sum(a.xp)::bigint xp,
           count(distinct a.question_id) filter (where a.correct) mastered, max(a.answered_on) last_day
      from public.answers a
      join public.quizz_engine_question q on q.id = a.question_id
      join public.quizz_engine_category c on c.id = q.category_id
     where (period <> 'week' or a.answered_on > current_date - 7) and (cat is null or c.slug = cat)
     group by a.user_id having sum(a.xp) > 0
  ), ranked as (
    select rank() over (order by xp desc, mastered desc) rnk, user_id, xp, mastered, last_day from agg
  )
  select r.rnk,
         case when p.is_private and r.user_id <> auth.uid() then 'Anonyme' else coalesce(nullif(p.name, ''), 'Anonyme') end,
         r.xp,
         (select coalesce(sum(t.xp), 0)::bigint from public.answers t where t.user_id = r.user_id),
         r.mastered::bigint, r.last_day, r.user_id = auth.uid(),
         case when p.is_private and r.user_id <> auth.uid() then null else r.user_id end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.avatar end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.badge end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.job end
    from ranked r left join public.profiles p on p.id = r.user_id
   where r.rnk <= greatest(lim, 1) or r.user_id = auth.uid()
   order by r.rnk, 2
$$;

drop function if exists public.daily_board(date);
create function public.daily_board(day date default current_date)
returns table(rnk bigint, name text, correct bigint, xp bigint, me boolean, user_id uuid, avatar text, badge text, job text)
language sql stable security definer set search_path = public as $$
  with agg as (
    select a.user_id, count(*) filter (where a.correct) ok, sum(a.xp)::bigint xp
      from public.answers a
     where a.answered_on = day and a.question_id in (select public.daily_ids(day)) group by a.user_id
  ), ranked as (select rank() over (order by ok desc, xp desc) rnk, user_id, ok, xp from agg)
  select r.rnk,
         case when p.is_private and r.user_id <> auth.uid() then 'Anonyme' else coalesce(nullif(p.name, ''), 'Anonyme') end,
         r.ok::bigint, r.xp, r.user_id = auth.uid(),
         case when p.is_private and r.user_id <> auth.uid() then null else r.user_id end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.avatar end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.badge end,
         case when p.is_private and r.user_id <> auth.uid() then null else p.job end
    from ranked r left join public.profiles p on p.id = r.user_id
   where r.rnk <= 10 or r.user_id = auth.uid() order by r.rnk, 2
$$;

-- Fiche publique (clic sur une ligne du classement) : jamais d'e-mail ; profil privé = « Anonyme »
create or replace function public.public_profile(uid uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare p record;
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into p from public.profiles where id = uid;
  if not found or (p.is_private and uid <> auth.uid()) then return jsonb_build_object('name', 'Anonyme', 'private', true); end if;
  return jsonb_build_object(
    'name', coalesce(nullif(p.name, ''), 'Anonyme'), 'job', p.job, 'bio', p.bio, 'avatar', p.avatar, 'badge', p.badge,
    'xp_total', (select coalesce(sum(xp), 0) from public.answers where user_id = uid),
    'mastered', (select count(distinct question_id) from public.answers where user_id = uid and correct),
    'private', false);
end $$;

revoke execute on function public.leaderboard(text, text, int), public.daily_board(date), public.public_profile(uuid) from public, anon;
grant execute on function public.leaderboard(text, text, int), public.daily_board(date), public.public_profile(uuid) to authenticated;

-- Indicateurs pour les blasons (secrets compris) ; calculés côté serveur, non falsifiables
create or replace function public.my_extra() returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare uid uuid := auth.uid(); res jsonb;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select jsonb_build_object(
    'night',   exists (select 1 from public.answers where user_id = uid
                        and extract(hour from created_at at time zone 'Europe/Paris') < 5),
    'weekend', exists (select 1 from public.answers a where a.user_id = uid and extract(dow from a.answered_on) = 6
                        and exists (select 1 from public.answers b where b.user_id = uid and b.answered_on = a.answered_on + 1)),
    'best_run', coalesce((select max(c) from (
                  select count(*) c from (
                    select correct, sum(case when correct then 0 else 1 end) over (order by created_at, id) grp
                      from public.answers where user_id = uid) t
                   where correct group by grp) u), 0),
    'marathon', coalesce((select max(n) from (select count(*) n from public.answers where user_id = uid group by answered_on) t), 0),
    'hard',    (select count(distinct a.question_id) from public.answers a
                  join public.quizz_engine_question q on q.id = a.question_id where a.user_id = uid and a.correct and q.difficulty >= 3),
    'daily_any', exists (select 1 from public.answers a, generate_series(current_date - 60, current_date, '1 day') d
                          where a.user_id = uid and a.answered_on = d::date and a.question_id in (select public.daily_ids(d::date))),
    'daily_perfect', exists (select 1 from generate_series(current_date - 60, current_date, '1 day') d
                          where (select count(*) from public.answers a where a.user_id = uid and a.answered_on = d::date and a.correct
                                  and a.question_id in (select public.daily_ids(d::date))) >= 5)
  ) into res;
  return res;
end $$;
revoke execute on function public.my_extra() from public, anon;
grant execute on function public.my_extra() to authenticated;

-- ════════════ Contrôles (connecté en utilisateur normal) ════════════
--  1. PATCH /rest/v1/profiles?id=eq.<moi> {"plan":"admin"}          → doit échouer (permission denied)
--  2. PATCH … {"bio":"<281 caractères>"}                              → doit échouer (contrainte)
--  3. PATCH … {"is_private":true} puis leaderboard avec un 2e compte → « Anonyme », avatar/blason/poste nuls
--  5. POST /rest/v1/rpc/my_extra {}                                   → {night, weekend, best_run, marathon, hard, daily_any, daily_perfect}
--  4. POST /rest/v1/rpc/public_profile {"uid":"<autre>"}              → pas d'e-mail dans la réponse
