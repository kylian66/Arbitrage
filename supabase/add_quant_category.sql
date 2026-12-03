-- ARBITRAGE — catégorie « Quantitatif » (slug quantitatif). Relançable : n'ajoute la catégorie que si elle n'existe pas.
-- Nécessaire pour l'éditeur, l'import CSV, le classement par catégorie et les propositions de questions des joueurs
-- (inbox_check_question refuse une catégorie absente de la base).
insert into public.quizz_engine_category (name, slug)
select 'Quantitatif', 'quantitatif'
where not exists (select 1 from public.quizz_engine_category where slug = 'quantitatif');

-- Contrôle :  select name, slug from public.quizz_engine_category order by id;   -- 5 lignes, dont Quantitatif / quantitatif
