-- ARBITRAGE — logos des actions, tickers ajoutés et cryptos (à exécuter après supabase/add_market.sql et supabase/add_storage.sql).
-- La collecte (ingest.py logos) récupère chaque logo une seule fois, le range dans le bucket « logos » et renseigne ces colonnes ;
-- le front lit `logo` (nom de fichier) avec la liste des symboles. Relançable sans risque.
alter table public.market_symbols
  add column if not exists logo            text,          -- nom du fichier dans le bucket « logos » (ex. EQ.AAPL.webp) ; null = pas de logo (initiales)
  add column if not exists logo_checked_at timestamptz;   -- dernière tentative : un échec est retenté après 7 jours, un logo vérifié après 90 jours

-- Rien d'autre à faire : market_symbols est lisible en entier par les utilisateurs connectés (droit de lecture au niveau de la table).

-- Contrôles :
--   select column_name from information_schema.columns where table_name = 'market_symbols' and column_name like 'logo%';   -- 2 lignes
--   select count(*) filter (where logo is not null) as avec_logo, count(*) as total from public.market_symbols where active;
