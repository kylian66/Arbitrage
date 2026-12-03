-- ════════════════════════════════════════════════════════════════════════════
-- ARBITRAGE — Question du jour : choisie par un admin, affichée dans un widget du dashboard de tous les joueurs.
-- À exécuter APRÈS add_quiz_images.sql (et add_contrib_pro.sql). Relançable.
--  • table daily_question (un jour → une question), sans droit direct : tout passe par les fonctions ci-dessous ;
--  • le jour J, la question est ouverte à tous les comptes, même Free si elle est premium (quiz_fetch / quiz_answer / get_question) ;
--  • tant qu'elle est programmée (aujourd'hui ou à venir), elle est cachée de la Bibliothèque (qotd_hidden, côté front) et exclue du Défi du jour ;
--  • le lendemain elle redevient une question normale de la Bibliothèque (jours UTC, comme le reste de l'app).
-- ════════════════════════════════════════════════════════════════════════════

create table if not exists public.daily_question (
  day         date primary key,
  question_id uuid not null references public.quizz_engine_question(id) on delete cascade,
  set_by      uuid references auth.users(id) on delete set null,
  created_at  timestamptz not null default now()
);
create index if not exists daily_question_q_idx on public.daily_question (question_id);
alter table public.daily_question enable row level security;
revoke all on public.daily_question from anon, authenticated;

create or replace function public.is_qotd(qid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.daily_question d where d.day = current_date and d.question_id = qid)
$$;

-- ════════════ Ouverture le jour J : seul le prédicat premium change (le reste = add_quiz_images.sql) ════════════
create or replace function public.quiz_fetch(ids uuid[])
returns table(qid uuid, qtext text, choices jsonb, kind text, unit text, image text, image_alt text)
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if coalesce(array_length(ids, 1), 0) > 40 then raise exception 'too many ids' using errcode = '22023'; end if;
  return query
    select q.id, q.content,
           (select coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'text', c.text, 'image', c.image, 'image_alt', c.image_alt) order by random()), '[]'::jsonb)
              from public.quizz_engine_choice c where c.question_id = q.id and q.kind = 'mcq'),
           q.kind, q.unit, q.image, q.image_alt
      from public.quizz_engine_question q
     where q.id = any(ids) and (not q.is_premium or public.has_premium() or public.is_qotd(q.id));
end $$;

drop function if exists public.quiz_answer(uuid, bigint, text);
create function public.quiz_answer(qid uuid, choice bigint default null, val text default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare
  uid uuid := auth.uid();
  q record; cid bigint; ok boolean; v numeric; tol numeric;
  prev_ok boolean; prev_any boolean; today_done boolean;
  pts int := 0; tot bigint;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into q from public.quizz_engine_question where id = qid and (not is_premium or public.has_premium() or public.is_qotd(id));
  if not found then raise exception 'question not available' using errcode = '42501'; end if;

  if q.kind = 'numeric' then
    if choice is not null then raise exception 'invalid choice' using errcode = '22023'; end if;
    v := public.parse_num(val);
    tol := case when q.tolerance_mode = 'pct' then abs(q.answer_value) * q.tolerance / 100 else q.tolerance end;
    ok := v is not null and abs(v - q.answer_value) <= tol + 1e-12;
  else
    if val is not null then raise exception 'invalid answer' using errcode = '22023'; end if;
    select id into cid from public.quizz_engine_choice where question_id = qid and is_correct limit 1;
    if choice is not null and not exists (select 1 from public.quizz_engine_choice where id = choice and question_id = qid) then
      raise exception 'invalid choice' using errcode = '22023';
    end if;
    ok := choice is not null and choice = cid;
  end if;

  select coalesce(bool_or(correct), false), count(*) > 0, coalesce(bool_or(answered_on = current_date), false)
    into prev_ok, prev_any, today_done
    from public.answers where user_id = uid and question_id = qid;

  if ok and not prev_ok and not today_done then
    pts := case when prev_any then public.xp_base(q.difficulty) / 2 else public.xp_base(q.difficulty) end;
  end if;

  insert into public.answers (user_id, question_id, chosen_choice_id, given_value, correct, xp)
  values (uid, qid, case when q.kind = 'mcq' then choice end, v, ok, pts)
  on conflict (user_id, question_id, answered_on) do nothing;
  if not found then pts := 0; end if;

  select coalesce(sum(xp), 0) into tot from public.answers where user_id = uid;
  return jsonb_build_object('correct', ok, 'correct_choice_id', cid, 'explanation', q.explanation,
                            'xp', pts, 'total_xp', tot, 'first_try', not prev_any,
                            'kind', q.kind, 'correct_value', q.answer_value, 'unit', q.unit,
                            'tolerance', q.tolerance, 'tolerance_mode', q.tolerance_mode,
                            'explanation_image', q.explanation_image, 'explanation_image_alt', q.explanation_image_alt);
end $$;

create or replace function public.get_question(qid uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare uid uuid := auth.uid(); q record; adm boolean := public.is_admin();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into q from public.quizz_engine_question where id = qid and (not is_premium or public.has_premium() or public.is_qotd(id));
  if not found then raise exception 'question not available' using errcode = '42501'; end if;
  if not adm and not exists (select 1 from public.answers where user_id = uid and question_id = qid) then
    raise exception 'question locked' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'content', q.content, 'explanation', q.explanation, 'kind', q.kind, 'unit', q.unit,
    'answer_value', q.answer_value, 'tolerance', q.tolerance, 'tolerance_mode', q.tolerance_mode,
    'image', q.image, 'image_alt', q.image_alt, 'explanation_image', q.explanation_image, 'explanation_image_alt', q.explanation_image_alt,
    'choices', (select coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'text', c.text, 'is_correct', c.is_correct, 'image', c.image, 'image_alt', c.image_alt) order by c.id), '[]'::jsonb)
                  from public.quizz_engine_choice c where c.question_id = qid));
end $$;

-- Le Défi du jour (5 questions au hasard) ne tire pas une question programmée
create or replace function public.daily_ids(day date default current_date) returns setof uuid
language sql stable security definer set search_path = public as $$
  select q.id from public.quizz_engine_question q
   where not q.is_premium
     and not exists (select 1 from public.daily_question d where d.question_id = q.id and d.day >= current_date)
   order by md5(q.id::text || day::text) limit 5
$$;

-- ════════════ Joueurs ════════════
-- La question d'aujourd'hui (sans la bonne réponse) ; null s'il n'y en a pas. done = déjà répondue (la correction est alors lisible via get_question).
create or replace function public.qotd_today() returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare uid uuid := auth.uid(); r jsonb;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select jsonb_build_object(
           'qid', q.id, 'qtext', q.content, 'kind', q.kind, 'unit', q.unit, 'image', q.image, 'image_alt', q.image_alt,
           'cat', c.slug, 'topic', t.name, 'difficulty', q.difficulty,
           'choices', (select coalesce(jsonb_agg(jsonb_build_object('id', ch.id, 'text', ch.text, 'image', ch.image, 'image_alt', ch.image_alt) order by random()), '[]'::jsonb)
                         from public.quizz_engine_choice ch where ch.question_id = q.id and q.kind = 'mcq'),
           'done', exists (select 1 from public.answers a where a.user_id = uid and a.question_id = q.id))
    into r
    from public.daily_question d
    join public.quizz_engine_question q on q.id = d.question_id
    left join public.quizz_engine_category c on c.id = q.category_id
    left join public.quizz_engine_theme t on t.id = q.theme_id
   where d.day = current_date;
  return r;
end $$;

-- Ids à cacher de la Bibliothèque : programmées aujourd'hui ou plus tard (rien pour un admin)
create or replace function public.qotd_hidden() returns setof uuid
language sql stable security definer set search_path = public as $$
  select d.question_id from public.daily_question d
   where d.day >= current_date and auth.uid() is not null and not public.is_admin()
$$;

-- ════════════ Admin ════════════
create or replace function public.qotd_list() returns table(day date, qid uuid, title text, cat text)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  return query
    select d.day, q.id, q.title::text, c.slug::text
      from public.daily_question d
      join public.quizz_engine_question q on q.id = d.question_id
      left join public.quizz_engine_category c on c.id = q.category_id
     where d.day >= current_date - 14 order by d.day;
end $$;

create or replace function public.qotd_set(p_day date, p_qid uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_day is null or p_day < current_date then raise exception 'date passée' using errcode = '22023'; end if;
  if not exists (select 1 from public.quizz_engine_question where id = p_qid) then raise exception 'question introuvable' using errcode = '22023'; end if;
  insert into public.daily_question (day, question_id, set_by) values (p_day, p_qid, auth.uid())
  on conflict (day) do update set question_id = excluded.question_id, set_by = excluded.set_by, created_at = now();
end $$;

create or replace function public.qotd_delete(p_day date) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_day < current_date then raise exception 'date passée' using errcode = '22023'; end if;
  delete from public.daily_question where day = p_day;
end $$;

revoke execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid), public.daily_ids(date),
  public.is_qotd(uuid), public.qotd_today(), public.qotd_hidden(), public.qotd_list(), public.qotd_set(date, uuid), public.qotd_delete(date) from public, anon;
grant execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid), public.daily_ids(date),
  public.is_qotd(uuid), public.qotd_today(), public.qotd_hidden(), public.qotd_list(), public.qotd_set(date, uuid), public.qotd_delete(date) to authenticated;

-- ════════════ Contrôles (SQL Editor, en admin puis avec un compte Free) ════════════
--  1. select qotd_set(current_date, '<id d'une question premium>');  select qotd_today();   → l'énoncé, sans bonne réponse
--  2. Compte Free : quiz_fetch / quiz_answer sur cet id → OK aujourd'hui ; le lendemain → 42501 (question premium)
--  3. Compte non admin : qotd_hidden() contient l'id ; qotd_set(...) → 42501 ; qotd_set(current_date - 1, ...) → « date passée »
--  4. Le lendemain : qotd_hidden() ne contient plus l'id (la question est revenue dans la Bibliothèque)
