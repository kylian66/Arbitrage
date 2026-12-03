-- ════════════════════════════════════════════════════════════════════════════
-- ARBITRAGE — boîte aux lettres des admins : propositions de questions et messages des joueurs
-- À exécuter dans le SQL Editor APRÈS add_gamification.sql (idempotent).
-- Un joueur connecté envoie une proposition de question ou un message (signalement, demande…) : 5 envois maximum par 24 h.
-- Tous les admins voient tous les envois, avec le NOM de l'auteur (jamais l'e-mail).
-- Aucun droit direct sur la table : tout passe par les fonctions ci-dessous (validation et droits côté base).
-- ════════════════════════════════════════════════════════════════════════════

create table if not exists public.inbox (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,   -- compte supprimé = envois supprimés
  kind        text not null check (kind in ('question','message')),
  topic       text check (topic in ('problem','ask','request','other')),   -- messages seulement : problème, question sur l'application, suggestion, autre
  body        text not null default '' check (char_length(body) <= 2000),  -- texte du message, ou commentaire accompagnant une question
  payload     jsonb,                                                       -- brouillon de question (voir inbox_check_question)
  context     jsonb,                                                       -- {"qid": …} quand le message vient d'une question
  status      text not null default 'new' check (status in ('new','accepted','rejected','done')),
  admin_note  text check (char_length(coalesce(admin_note,'')) <= 500),
  handled_by  uuid references auth.users(id) on delete set null,
  handled_at  timestamptz,
  created_at  timestamptz not null default now(),
  constraint inbox_shape_chk check (
    (kind = 'message' and topic is not null and char_length(btrim(body)) > 0 and payload is null)
    or (kind = 'question' and payload is not null))
);
-- Base où le fichier a déjà tourné avant l'ajout du sujet « ask » : on met la contrainte à jour (relançable)
alter table public.inbox drop constraint if exists inbox_topic_check;
alter table public.inbox add constraint inbox_topic_check check (topic in ('problem','ask','request','other'));

create index if not exists inbox_status_idx on public.inbox (status, created_at desc);
create index if not exists inbox_user_idx   on public.inbox (user_id, created_at desc);
alter table public.inbox enable row level security;        -- aucune politique : la table n'est lisible que par les fonctions
revoke all on public.inbox from anon, authenticated;

-- ════════════ Validation d'une proposition de question (interne, non appelable depuis le navigateur) ════════════
create or replace function public.inbox_check_question(p jsonb) returns void
language plpgsql stable set search_path = public as $$
declare k text; a jsonb; i int; bad constant text := 'invalid question';
begin
  if p is null or jsonb_typeof(p) <> 'object' or pg_column_size(p) > 8192 then raise exception using message = bad, errcode = '22023'; end if;
  if jsonb_typeof(p->'content') <> 'string' or char_length(btrim(p->>'content')) = 0 or char_length(p->>'content') > 2000 then raise exception using message = bad, errcode = '22023'; end if;
  if char_length(coalesce(p->>'explanation','')) > 2000 or char_length(coalesce(p->>'title','')) > 120
     or char_length(coalesce(p->>'theme','')) > 60 or char_length(coalesce(p->>'comment','')) > 500 then raise exception using message = bad, errcode = '22023'; end if;
  if coalesce(p->>'difficulty','2') not in ('1','2','3','4','5') then raise exception using message = bad, errcode = '22023'; end if;
  if not exists (select 1 from public.quizz_engine_category where slug = p->>'cat') then raise exception using message = bad, errcode = '22023'; end if;
  k := coalesce(p->>'kind','mcq');
  if k = 'mcq' then
    a := p->'answers';
    if jsonb_typeof(a) <> 'array' or jsonb_array_length(a) <> 4 then raise exception using message = bad, errcode = '22023'; end if;
    for i in 0..3 loop
      if jsonb_typeof(a->i) <> 'string' or char_length(btrim(a->>i)) = 0 or char_length(a->>i) > 300 then raise exception using message = bad, errcode = '22023'; end if;
    end loop;
    if jsonb_typeof(p->'correct') <> 'number' or (p->>'correct') not in ('0','1','2','3') then raise exception using message = bad, errcode = '22023'; end if;
  elsif k = 'numeric' then
    if jsonb_typeof(p->'value') <> 'number' or coalesce(jsonb_typeof(p->'tolerance'),'number') <> 'number'
       or coalesce((p->>'tolerance')::numeric, 0) < 0 or coalesce(p->>'mode','abs') not in ('abs','pct')
       or char_length(coalesce(p->>'unit','')) > 20 then raise exception using message = bad, errcode = '22023'; end if;
  else
    raise exception using message = bad, errcode = '22023';
  end if;
end $$;
revoke execute on function public.inbox_check_question(jsonb) from public, anon, authenticated;

-- ════════════ Envoi (joueur) : 5 par 24 h ════════════
create or replace function public.inbox_submit(p_kind text, p_topic text, p_body text, p_payload jsonb default null, p_context jsonb default null)
returns uuid language plpgsql security definer set search_path = public as $$
declare uid uuid := auth.uid(); n int; qid uuid; rid uuid;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select count(*) into n from public.inbox where user_id = uid and created_at > now() - interval '24 hours';
  if n >= 5 then raise exception 'limit reached' using errcode = '54000'; end if;
  p_body := btrim(coalesce(p_body, ''));
  if char_length(p_body) > 2000 then raise exception 'message too long' using errcode = '22023'; end if;
  if p_kind = 'message' then
    if p_topic is null or p_topic not in ('problem','ask','request','other') or p_body = '' then raise exception 'invalid message' using errcode = '22023'; end if;
    p_payload := null;
  elsif p_kind = 'question' then
    p_topic := null;
    perform public.inbox_check_question(p_payload);
  else
    raise exception 'invalid kind' using errcode = '22023';
  end if;
  if p_context is not null then
    begin
      if jsonb_typeof(p_context) <> 'object' or pg_column_size(p_context) > 500 then raise exception 'invalid context'; end if;
      qid := (p_context->>'qid')::uuid;
    exception when others then raise exception 'invalid context' using errcode = '22023';
    end;
    if qid is not null and not exists (select 1 from public.quizz_engine_question where id = qid) then raise exception 'invalid context' using errcode = '22023'; end if;
    p_context := case when qid is null then null else jsonb_build_object('qid', qid) end;
  end if;
  insert into public.inbox (user_id, kind, topic, body, payload, context) values (uid, p_kind, p_topic, p_body, p_payload, p_context) returning id into rid;
  return rid;
end $$;

-- ════════════ Lecture et traitement (admins) ════════════
create or replace function public.inbox_list(p_filter text default 'new')
returns table(id uuid, kind text, topic text, body text, payload jsonb, context jsonb, status text, admin_note text,
              created_at timestamptz, handled_at timestamptz, author text, handler text)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  return query
    select i.id, i.kind, i.topic, i.body, i.payload, i.context, i.status, i.admin_note, i.created_at, i.handled_at,
           coalesce(nullif(pa.name, ''), 'Joueur'), nullif(ph.name, '')
      from public.inbox i
      left join public.profiles pa on pa.id = i.user_id
      left join public.profiles ph on ph.id = i.handled_by
     where case p_filter when 'new' then i.status = 'new' when 'done' then i.status <> 'new' else true end
     order by i.created_at desc limit 200;
end $$;

create or replace function public.inbox_count() returns int
language sql stable security definer set search_path = public as $$
  select case when public.is_admin() then (select count(*)::int from public.inbox where status = 'new') else 0 end $$;

create or replace function public.inbox_resolve(p_id uuid, p_status text, p_note text default null) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_status not in ('new','accepted','rejected','done') then raise exception 'invalid status' using errcode = '22023'; end if;
  update public.inbox
     set status = p_status, admin_note = left(nullif(btrim(coalesce(p_note, '')), ''), 500),
         handled_by = case when p_status = 'new' then null else auth.uid() end,
         handled_at = case when p_status = 'new' then null else now() end
   where id = p_id;
  if not found then raise exception 'not found' using errcode = '22023'; end if;
end $$;

create or replace function public.inbox_delete(p_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  delete from public.inbox where id = p_id;
end $$;

revoke execute on function public.inbox_submit(text, text, text, jsonb, jsonb), public.inbox_list(text), public.inbox_count(),
                           public.inbox_resolve(uuid, text, text), public.inbox_delete(uuid) from public, anon;
grant execute on function public.inbox_submit(text, text, text, jsonb, jsonb), public.inbox_list(text), public.inbox_count(),
                          public.inbox_resolve(uuid, text, text), public.inbox_delete(uuid) to authenticated;

-- ════════════ Contrôles ════════════
--  1. GET /rest/v1/inbox                                  → doit échouer (permission denied) pour tout le monde, admin compris
--  2. inbox_submit {"p_kind":"message","p_topic":"problem","p_body":"test"}             → renvoie un uuid (sujets : problem, ask, request, other) ; 6e envoi en 24 h → erreur 54000
--  3. inbox_submit {"p_kind":"question","p_payload":{"cat":"finance-de-marche","content":"…","answers":["a","b","c","d"],"correct":0}} → OK ;
--     avec 3 réponses, une catégorie inconnue ou un énoncé vide → erreur 22023
--  4. inbox_list / inbox_resolve / inbox_delete avec un compte non admin → erreur 42501 ; inbox_count → 0
--  5. supabase/recette.sql : « 0 échec(s) »
