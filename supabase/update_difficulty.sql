-- ARBITRAGE — difficulté de 1 à 5 (1 facile, 2 moyen, 3 difficile, 4 très difficile, 5 expert).
-- Relançable sans risque. À exécuter dans le SQL Editor.
do $$
declare c record;
begin
  for c in select conname from pg_constraint
           where conrelid = 'public.quizz_engine_question'::regclass and contype = 'c'
             and pg_get_constraintdef(oid) ilike '%difficulty%' loop
    execute format('alter table public.quizz_engine_question drop constraint %I', c.conname);
  end loop;
  alter table public.quizz_engine_question
    add constraint quizz_engine_question_difficulty_chk check (difficulty between 1 and 5);
end $$;

-- XP par difficulté : 10 / 20 / 40 / 60 / 80
create or replace function public.xp_base(d int) returns int
language sql immutable as $$ select case d when 1 then 10 when 2 then 20 when 3 then 40 when 4 then 60 else 80 end $$;
