-- ════════════════════════════════════════════════════════════════════════════
-- ARBITRAGE — images dans les questions (énoncé, correction, réponses d'un QCM)
-- À exécuter dans le SQL Editor APRÈS add_numeric.sql et add_storage.sql (idempotent).
-- Les images sont rangées dans le bucket public « quiz » (écrit par les admins, noms = UUID aléatoire).
-- La base ne garde que le NOM du fichier (contrainte : <uuid>.webp) : aucune URL externe n'est possible.
-- Comme le contenu des questions, les noms d'images ne sont délivrés que par les fonctions (quiz_fetch, quiz_answer, get_question).
-- ════════════════════════════════════════════════════════════════════════════

alter table public.quizz_engine_question
  add column if not exists image text,                 -- illustration de l'énoncé
  add column if not exists image_alt text,
  add column if not exists explanation_image text,     -- illustration de la correction
  add column if not exists explanation_image_alt text;
alter table public.quizz_engine_choice
  add column if not exists image text,                 -- illustration d'une réponse (QCM)
  add column if not exists image_alt text;

alter table public.quizz_engine_question drop constraint if exists question_images_chk;
alter table public.quizz_engine_question add constraint question_images_chk check (
  (image is null or image ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.webp$') and (explanation_image is null or explanation_image ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.webp$')
  and char_length(coalesce(image_alt,'')) <= 200 and char_length(coalesce(explanation_image_alt,'')) <= 200);
alter table public.quizz_engine_choice drop constraint if exists choice_image_chk;
alter table public.quizz_engine_choice add constraint choice_image_chk check (
  (image is null or image ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.webp$') and char_length(coalesce(image_alt,'')) <= 200);
-- Pas de grant select sur ces colonnes : elles ne sont lisibles que via les fonctions ci-dessous (les droits insert/update existants suffisent aux admins).

-- ════════════ quiz_fetch : + image de l'énoncé, images des réponses ════════════
drop function if exists public.quiz_fetch(uuid[]);
create function public.quiz_fetch(ids uuid[])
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
     where q.id = any(ids) and (not q.is_premium or public.has_premium());
end $$;

-- ════════════ quiz_answer : + image de la correction (reste identique à add_numeric.sql) ════════════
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
  select * into q from public.quizz_engine_question where id = qid and (not is_premium or public.has_premium());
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

-- ════════════ get_question : + images (déjà répondue, ou admin) ════════════
create or replace function public.get_question(qid uuid) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare uid uuid := auth.uid(); q record; adm boolean := public.is_admin();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into q from public.quizz_engine_question where id = qid and (not is_premium or public.has_premium());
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

revoke execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid) from public, anon;
grant execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid) to authenticated;

-- ════════════ Contrôles ════════════
--  1. select column_name from information_schema.columns where table_name in ('quizz_engine_question','quizz_engine_choice') and column_name like '%image%';   -- 6 lignes
--  2. update public.quizz_engine_question set image = 'https://x.test/a.png' where false;  -- sans effet ; avec une vraie ligne : violation de question_images_chk
--  3. GET /rest/v1/quizz_engine_question?select=image  → doit échouer (permission denied)
--  4. supabase/recette.sql : « 0 échec(s) »
