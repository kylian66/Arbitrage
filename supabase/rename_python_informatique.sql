-- ARBITRAGE — la catégorie « Python » devient « Informatique » (slug informatique).
-- Relançable. À exécuter avant de réimporter les questions réécrites.
update public.quizz_engine_category
   set name = 'Informatique', slug = 'informatique'
 where slug = 'python';

insert into public.quizz_engine_category (name, slug)
select 'Informatique', 'informatique'
where not exists (select 1 from public.quizz_engine_category where slug = 'informatique');

-- Contrôle :  select name, slug from public.quizz_engine_category order by id;   -- 5 lignes, dont Informatique / informatique
