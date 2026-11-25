-- À exécuter UNE fois dans le SQL Editor d'un projet Supabase existant
-- (les nouveaux projets l'ont déjà via schema.sql).
-- Ajoute les étiquettes de la Bibliothèque : entreprises, métiers, desks.
alter table public.quizz_engine_question
  add column if not exists companies text[] not null default '{}',
  add column if not exists jobs      text[] not null default '{}',
  add column if not exists desks     text[] not null default '{}';

-- Exemple : étiqueter une question
-- update public.quizz_engine_question
--   set companies = '{"Goldman Sachs","JP Morgan"}', jobs = '{"Quant"}', desks = '{"Vol","EQD"}'
--   where title = 'Delta d''un call ATM';
