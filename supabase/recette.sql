-- ARBITRAGE — recette de l'état de la base (lecture seule, rejouable dans le SQL Editor)
-- Résultat : une ligne par contrôle, `ok` = true/false. Tout doit être true.
-- Ne teste pas les RPC (elles exigent un utilisateur connecté) : voir les « Contrôles » de chaque fichier add_*.sql.

with t(grp, test, ok) as (values
  -- ── Tables & colonnes ──
  ('schema','table answers',                to_regclass('public.answers') is not null),
  ('schema','table profiles',               to_regclass('public.profiles') is not null),
  ('schema','answers.given_value',          exists(select 1 from information_schema.columns where table_schema='public' and table_name='answers' and column_name='given_value')),
  ('schema','profiles : first_name,last_name,job,avatar,badge,is_private',
        (select count(*) from information_schema.columns where table_schema='public' and table_name='profiles'
          and column_name in ('first_name','last_name','job','avatar','badge','is_private')) = 6),
  ('schema','profiles.bio supprimée',       not exists(select 1 from information_schema.columns where table_schema='public' and table_name='profiles' and column_name='bio')),
  ('schema','question : kind,answer_value,tolerance,tolerance_mode,unit',
        (select count(*) from information_schema.columns where table_schema='public' and table_name='quizz_engine_question'
          and column_name in ('kind','answer_value','tolerance','tolerance_mode','unit')) = 5),
  ('schema','question : companies,jobs,desks',
        (select count(*) from information_schema.columns where table_schema='public' and table_name='quizz_engine_question'
          and column_name in ('companies','jobs','desks')) = 3),
  -- ── Fonctions ──
  ('rpc','quiz_fetch(uuid[])',              to_regprocedure('public.quiz_fetch(uuid[])') is not null),
  ('rpc','quiz_answer(uuid,bigint,text)',   to_regprocedure('public.quiz_answer(uuid,bigint,text)') is not null),
  ('rpc','quiz_answer ancienne signature supprimée', to_regprocedure('public.quiz_answer(uuid,bigint)') is null),
  ('rpc','my_progress / my_stats / my_extra',
        to_regprocedure('public.my_progress()') is not null and to_regprocedure('public.my_stats()') is not null and to_regprocedure('public.my_extra()') is not null),
  ('rpc','get_question(uuid)',              to_regprocedure('public.get_question(uuid)') is not null),
  -- ── Boîte aux lettres (add_inbox.sql) ──
  ('inbox','table inbox : RLS activée, aucun droit direct pour les joueurs',
        case when to_regclass('public.inbox') is null then false
             else (select relrowsecurity from pg_class where oid = 'public.inbox'::regclass)
                  and not has_table_privilege('authenticated','public.inbox','select') and not has_table_privilege('authenticated','public.inbox','insert')
                  and not has_table_privilege('anon','public.inbox','select') end),
  ('inbox','5 fonctions inbox_* (submit, list, count, resolve, delete)',
        to_regprocedure('public.inbox_submit(text,text,text,jsonb,jsonb)') is not null and to_regprocedure('public.inbox_list(text)') is not null
        and to_regprocedure('public.inbox_count()') is not null and to_regprocedure('public.inbox_resolve(uuid,text,text)') is not null
        and to_regprocedure('public.inbox_delete(uuid)') is not null),
  ('inbox','fonctions inbox_* : pas d''accès anonyme, validation interne non appelable',
        case when to_regprocedure('public.inbox_submit(text,text,text,jsonb,jsonb)') is null or to_regprocedure('public.inbox_check_question(jsonb)') is null then false
             else not has_function_privilege('anon','public.inbox_submit(text,text,text,jsonb,jsonb)','execute')
                  and not has_function_privilege('anon','public.inbox_list(text)','execute')
                  and has_function_privilege('authenticated','public.inbox_submit(text,text,text,jsonb,jsonb)','execute')
                  and not has_function_privilege('authenticated','public.inbox_check_question(jsonb)','execute') end),
  -- ── Récompense d'une question acceptée (add_contrib_xp.sql) ──
  ('xp','table xp_bonus : RLS activée, aucun droit direct pour les joueurs',
        case when to_regclass('public.xp_bonus') is null then false
             else (select relrowsecurity from pg_class where oid = 'public.xp_bonus'::regclass)
                  and not has_table_privilege('authenticated','public.xp_bonus','select') and not has_table_privilege('authenticated','public.xp_bonus','insert')
                  and not has_table_privilege('anon','public.xp_bonus','select') end),
  ('rpc','leaderboard(text,text,int)',      to_regprocedure('public.leaderboard(text,text,int)') is not null),
  ('rpc','daily_ids / daily_board',         to_regprocedure('public.daily_ids(date)') is not null and to_regprocedure('public.daily_board(date)') is not null),
  ('rpc','public_profile(uuid)',            to_regprocedure('public.public_profile(uuid)') is not null),
  ('rpc','admin_dup_check(text[],uuid)',    to_regprocedure('public.admin_dup_check(text[],uuid)') is not null),
  ('rpc','trigger profiles_check_avatar',   exists(select 1 from pg_trigger where tgname='profiles_check_avatar' and not tgisinternal)),
  ('rpc','trigger on_auth_user_created',    exists(select 1 from pg_trigger where tgname='on_auth_user_created' and not tgisinternal)),
  -- ── Secret du contenu : le navigateur ne doit pas lire ces colonnes ──
  ('secret','authenticated ne lit pas content',       not has_column_privilege('authenticated','public.quizz_engine_question','content','select')),
  ('secret','authenticated ne lit pas explanation',   not has_column_privilege('authenticated','public.quizz_engine_question','explanation','select')),
  ('secret','authenticated ne lit pas answer_value',   not has_column_privilege('authenticated','public.quizz_engine_question','answer_value','select')),
  ('secret','authenticated ne lit pas tolerance',      not has_column_privilege('authenticated','public.quizz_engine_question','tolerance','select')),
  ('secret','authenticated ne lit pas is_correct',     not has_column_privilege('authenticated','public.quizz_engine_choice','is_correct','select')),
  ('secret','authenticated ne lit pas choice.text',    not has_column_privilege('authenticated','public.quizz_engine_choice','text','select')),
  ('secret','anon ne lit pas content',                 not has_column_privilege('anon','public.quizz_engine_question','content','select')),
  ('secret','catalogue lisible (title, kind, unit)',
        has_column_privilege('authenticated','public.quizz_engine_question','title','select')
        and has_column_privilege('authenticated','public.quizz_engine_question','kind','select')
        and has_column_privilege('authenticated','public.quizz_engine_question','unit','select')),
  -- ── Écritures interdites au client ──
  ('droits','plan non modifiable par le client',       not has_column_privilege('authenticated','public.profiles','plan','update')),
  ('droits','stripe_customer_id non modifiable',       not has_column_privilege('authenticated','public.profiles','stripe_customer_id','update')),
  ('droits','profil : avatar/badge/job modifiables',
        has_column_privilege('authenticated','public.profiles','avatar','update') and has_column_privilege('authenticated','public.profiles','badge','update')
        and has_column_privilege('authenticated','public.profiles','job','update')),
  ('droits','answers : pas d''insert direct',          not has_table_privilege('authenticated','public.answers','insert')),
  ('droits','answers : pas d''update/delete direct',   not has_table_privilege('authenticated','public.answers','update') and not has_table_privilege('authenticated','public.answers','delete')),
  ('droits','RPC exécutables par authenticated',
        has_function_privilege('authenticated','public.quiz_answer(uuid,bigint,text)','execute') and has_function_privilege('authenticated','public.leaderboard(text,text,int)','execute')),
  ('droits','RPC non exécutables par anon',
        not has_function_privilege('anon','public.quiz_answer(uuid,bigint,text)','execute') and not has_function_privilege('anon','public.quiz_fetch(uuid[])','execute')
        and not has_function_privilege('anon','public.get_question(uuid)','execute')),
  ('droits','RLS activée : answers, profiles, question, choice',
        (select count(*) from pg_class where oid in ('public.answers'::regclass,'public.profiles'::regclass,'public.quizz_engine_question'::regclass,'public.quizz_engine_choice'::regclass) and relrowsecurity) = 4),
  -- ── Logique pure ──
  ('logique','xp_base 1/2/3/4 = 10/20/40/60',   public.xp_base(1)=10 and public.xp_base(2)=20 and public.xp_base(3)=40 and public.xp_base(4)=60),
  ('logique','parse_num « 1 250,5 » = 1250.5',  public.parse_num('1 250,5') = 1250.5),
  ('logique','parse_num « 0,52 » = 0.52',       public.parse_num('0,52') = 0.52),
  ('logique','parse_num « −3.5 » = -3.5',       public.parse_num(chr(8722)||'3.5') = -3.5),
  ('logique','parse_num « 12 % » = 12',         public.parse_num('12 %') = 12),
  ('logique','parse_num « abc » = null',        public.parse_num('abc') is null),
  ('logique','avatar_min_xp bull=0, dragon=1300, crown=3500, monkey=2200, trophy=5000 (update_grades.sql)',
        public.avatar_min_xp('bull')=0 and public.avatar_min_xp('dragon')=1300 and public.avatar_min_xp('crown')=3500
        and public.avatar_min_xp('monkey')=2200 and public.avatar_min_xp('trophy')=5000),
  -- ── Données de marché (add_market.sql) ──
  ('marché','tables market_* présentes',
        (select count(*) from pg_class where relnamespace='public'::regnamespace and relname in ('market_symbols','market_quotes','market_hist','market_fundamentals','market_events','market_news','market_status','market_adds')) = 8),
  ('marché','RLS activée sur les 8 tables',
        (select count(*) from pg_class where relnamespace='public'::regnamespace and relname like 'market\_%' and relkind='r' and relrowsecurity) = 8),
  ('marché','lecture connectée : quotes, symbols, hist, news',
        has_table_privilege('authenticated','public.market_quotes','select') and has_table_privilege('authenticated','public.market_symbols','select')
        and has_table_privilege('authenticated','public.market_hist','select') and has_table_privilege('authenticated','public.market_news','select')),
  ('marché','anon ne lit rien',                          not has_table_privilege('anon','public.market_quotes','select') and not has_table_privilege('anon','public.market_symbols','select')),
  ('marché','client : aucune écriture (quotes/symbols/hist/news)',
        not has_table_privilege('authenticated','public.market_quotes','insert') and not has_table_privilege('authenticated','public.market_symbols','insert')
        and not has_table_privilege('authenticated','public.market_hist','update') and not has_table_privilege('authenticated','public.market_news','insert')),
  ('marché','market_adds inaccessible au client',        not has_table_privilege('authenticated','public.market_adds','select') and not has_table_privilege('authenticated','public.market_adds','insert')),
  ('marché','RPC market_add_symbol / market_touch',
        to_regprocedure('public.market_add_symbol(text)') is not null and to_regprocedure('public.market_touch(text[])') is not null),
  ('marché','RPC marché : connectés oui, anon non',
        has_function_privilege('authenticated','public.market_add_symbol(text)','execute') and not has_function_privilege('anon','public.market_add_symbol(text)','execute')
        and not has_function_privilege('anon','public.market_touch(text[])','execute')),
  -- ── Contenu ──
  ('contenu','au moins une catégorie',          exists(select 1 from public.quizz_engine_category)),
  ('contenu','catégorie Quantitatif présente (add_quant_category.sql)', exists(select 1 from public.quizz_engine_category where slug = 'quantitatif')),
  ('contenu','numériques : answer_value renseignée',
        not exists(select 1 from public.quizz_engine_question where kind='numeric' and answer_value is null)),
  ('contenu','QCM : exactement 1 bonne réponse',
        not exists(select 1 from public.quizz_engine_question q where q.kind='mcq'
                    and (select count(*) from public.quizz_engine_choice c where c.question_id=q.id and c.is_correct) <> 1)),
  ('contenu','QCM : au moins 2 choix',
        not exists(select 1 from public.quizz_engine_question q where q.kind='mcq'
                    and (select count(*) from public.quizz_engine_choice c where c.question_id=q.id) < 2))
)
select grp, test, ok from (
  select grp, test, coalesce(ok, false) as ok, 0 as ord from t
  union all
  select 'bilan', count(*) filter (where not coalesce(ok,false)) || ' échec(s) sur ' || count(*), count(*) filter (where not coalesce(ok,false)) = 0, 1 from t
) r
order by ord, grp, test;
