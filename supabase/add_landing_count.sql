-- ARBITRAGE — nombre approximatif de questions pour la landing (visiteurs non connectés).
-- Relançable. Le vrai nombre n'est jamais exposé : l'arrondi (multiple de 10 inférieur) se fait dans la fonction.
create or replace function public.landing_question_count() returns int
language sql stable security definer set search_path = public as $$
  select (count(*) / 10 * 10)::int from public.quizz_engine_question
$$;
revoke all on function public.landing_question_count() from public;
grant execute on function public.landing_question_count() to anon, authenticated;
