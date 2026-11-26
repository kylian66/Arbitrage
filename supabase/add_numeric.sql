-- ════════════════════════════════════════════════════════════════════════════
-- ARBITRAGE — questions numériques (l'utilisateur tape une valeur au lieu de choisir un QCM)
-- À exécuter dans le SQL Editor APRÈS add_gamification.sql (idempotent).
-- La valeur attendue et la tolérance ne sont jamais lisibles par le navigateur avant la réponse.
-- ════════════════════════════════════════════════════════════════════════════

alter table public.quizz_engine_question
  add column if not exists kind text not null default 'mcq',
  add column if not exists answer_value numeric,
  add column if not exists tolerance numeric not null default 0,
  add column if not exists tolerance_mode text not null default 'abs',
  add column if not exists unit text;

alter table public.quizz_engine_question drop constraint if exists question_numeric_chk;
alter table public.quizz_engine_question add constraint question_numeric_chk check (
  kind in ('mcq','numeric') and tolerance_mode in ('abs','pct') and tolerance >= 0
  and (kind <> 'numeric' or answer_value is not null) and char_length(coalesce(unit,'')) <= 20);

-- Le catalogue voit le type et l'unité ; answer_value / tolerance* restent privés
grant select (kind, unit) on public.quizz_engine_question to authenticated;
alter table public.answers add column if not exists given_value numeric;

-- « 1 250 », « 0,52 », « 12 % », « −3.5 » → numeric ; null si illisible
create or replace function public.parse_num(t text) returns numeric
language plpgsql immutable as $$
declare s text; m text;
begin
  if t is null then return null; end if;
  s := replace(replace(replace(replace(replace(t, chr(8722), '-'), chr(160), ''), chr(8239), ''), ' ', ''), ',', '.');
  m := substring(s from '^[+-]?[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?');
  if m is null or m = '' then return null; end if;
  return m::numeric;
exception when others then return null;
end $$;

-- ════════════ quiz_fetch : + kind, unit (choices vide pour une numérique) ════════════
drop function if exists public.quiz_fetch(uuid[]);
create function public.quiz_fetch(ids uuid[])
returns table(qid uuid, qtext text, choices jsonb, kind text, unit text)
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if coalesce(array_length(ids, 1), 0) > 40 then raise exception 'too many ids' using errcode = '22023'; end if;
  return query
    select q.id, q.content,
           (select coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'text', c.text) order by random()), '[]'::jsonb)
              from public.quizz_engine_choice c where c.question_id = q.id and q.kind = 'mcq'),
           q.kind, q.unit
      from public.quizz_engine_question q
     where q.id = any(ids) and (not q.is_premium or public.has_premium());
end $$;

-- ════════════ quiz_answer : QCM (choice) ou numérique (val) ════════════
drop function if exists public.quiz_answer(uuid, bigint);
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
                            'tolerance', q.tolerance, 'tolerance_mode', q.tolerance_mode);
end $$;

-- ════════════ get_question : + champs numériques (déjà répondue ou admin) ════════════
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
    'choices', (select coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'text', c.text, 'is_correct', c.is_correct) order by c.id), '[]'::jsonb)
                  from public.quizz_engine_choice c where c.question_id = qid));
end $$;

revoke execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid) from public, anon;
grant execute on function public.quiz_fetch(uuid[]), public.quiz_answer(uuid, bigint, text), public.get_question(uuid) to authenticated;

-- ════════════ Contrôles (utilisateur normal) ════════════
--  1. GET /rest/v1/quizz_engine_question?select=answer_value → doit échouer (permission denied)
--  2. quiz_fetch sur une numérique                           → kind='numeric', choices = []
--  3. quiz_answer {"qid":..,"val":"0,52"} avec 0.52 ± 0.01   → correct (aussi « 0.525 », « 52 % » si pct)
--  4. quiz_answer {"qid":..,"val":"0,6"}                     → faux, xp 0 ; {"choice":1} sur une numérique → erreur
--  5. SELECT parse_num('1 250,5'), parse_num('−3.5'), parse_num('12 %'), parse_num('abc')  → 1250.5, -3.5, 12, null
