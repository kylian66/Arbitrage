-- ARBITRAGE — déclenchement de la collecte de marché depuis Supabase (secours du planificateur GitHub).
-- Supabase appelle l'API GitHub « Run workflow » sur market-ingest.yml : « tick » aux mêmes horaires que le cron du workflow,
-- et « crypto » (marché ouvert en continu) toutes les 30 min la nuit et le week-end.
--
-- AVANT d'exécuter ce fichier :
--  1. GitHub → Settings (du compte) → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token :
--     « Only select repositories » = Arbitrage ; Repository permissions → Actions : Read and write ; rien d'autre.
--  2. Supabase → Vault → New secret : nom EXACT github_actions_token, valeur = le jeton.
--     (Ne jamais écrire le jeton dans ce fichier, dans une requête SQL ni dans une conversation.)
-- Le fichier peut être relancé sans risque. Projet existant uniquement (non inclus dans schema.sql).

create extension if not exists pg_cron;
create extension if not exists pg_net;

-- Schéma non exposé à l'API : personne ne peut déclencher la collecte depuis le navigateur
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

drop function if exists private.trigger_market_ingest();
create or replace function private.trigger_market_ingest(cmd text default 'tick')
returns bigint language plpgsql security definer set search_path = '' as $$
declare tok text;
begin
  select decrypted_secret into tok from vault.decrypted_secrets where name = 'github_actions_token';
  if tok is null then raise exception 'secret github_actions_token absent du Vault'; end if;
  return net.http_post(
    url     := 'https://api.github.com/repos/kylian66/Arbitrage/actions/workflows/market-ingest.yml/dispatches',
    headers := jsonb_build_object('Authorization', 'Bearer ' || tok, 'Accept', 'application/vnd.github+json',
                                  'X-GitHub-Api-Version', '2022-11-28', 'User-Agent', 'arbitrage-cron', 'Content-Type', 'application/json'),
    body    := jsonb_build_object('ref', 'main', 'inputs', jsonb_build_object('cmd', cmd, 'write', 'true')),
    timeout_milliseconds := 10000);
end $$;
revoke all on function private.trigger_market_ingest(text) from public, anon, authenticated;

-- Horaires en UTC (cron.schedule remplace la tâche du même nom)
select cron.schedule('market-ingest-semaine', '3-59/10 6-21 * * 1-5', 'select private.trigger_market_ingest()');
select cron.schedule('market-ingest-weekend', '17 */2 * * 0,6',       'select private.trigger_market_ingest()');

select cron.schedule('market-crypto-nuit',    '13,43 0-5,22,23 * * 1-5', $$select private.trigger_market_ingest('crypto')$$);
select cron.schedule('market-crypto-weekend', '43 * * * 0,6',            $$select private.trigger_market_ingest('crypto')$$);
select cron.schedule('market-crypto-weekend2','13 1-23/2 * * 0,6',       $$select private.trigger_market_ingest('crypto')$$);

-- ════════════ Contrôles (à lancer un par un) ════════════
-- 1) essai immédiat :                    select private.trigger_market_ingest();
-- 2) réponse de GitHub (~10 s après) :   select status_code, content, error_msg, created from net._http_response order by created desc limit 3;
--       204 ou 200 = accepté ; 401 = jeton faux ou expiré ; 403 ou 404 = dépôt ou droit « Actions » manquant
-- 3) tâches planifiées :                 select jobname, schedule, active from cron.job;
-- Tout arrêter :
--       select cron.unschedule('market-ingest-semaine');
--       select cron.unschedule('market-ingest-weekend');
--       select cron.unschedule('market-crypto-nuit'); select cron.unschedule('market-crypto-weekend'); select cron.unschedule('market-crypto-weekend2');
