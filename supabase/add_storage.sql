-- ARBITRAGE — Supabase Storage : buckets d'images (logos, images de quiz, photos d'avatar).
-- À exécuter une fois dans le SQL Editor (relançable sans risque). Prérequis : supabase/schema.sql (fonction public.is_admin()).
-- Buckets PUBLICS en lecture : le front charge les images par URL, sans clé. Aucune politique de listage : on ne peut pas énumérer les fichiers.
--  · logos   : logos d'actions et de cryptos (écrits par la collecte avec la clé service_role, qui contourne les politiques) ;
--              logos d'entreprises (dossier firms/) écrits par les admins.
--  · quiz    : images des questions et réponses, écrites par les admins. Noms aléatoires (UUID).
--  · avatars : photo de profil, chaque utilisateur n'écrit que dans son dossier <son uid>/.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types) values
  ('logos',   'logos',   true,  204800, array['image/webp','image/png','image/jpeg']),
  ('quiz',    'quiz',    true,  307200, array['image/webp','image/png','image/jpeg']),
  ('avatars', 'avatars', true,  153600, array['image/webp','image/jpeg'])
on conflict (id) do update set public = excluded.public, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

-- logos/firms/* : admins seulement (le reste du bucket n'est écrit que par la collecte)
drop policy if exists logos_firms_admin_insert on storage.objects;
drop policy if exists logos_firms_admin_update on storage.objects;
drop policy if exists logos_firms_admin_delete on storage.objects;
drop policy if exists logos_firms_admin_select on storage.objects;
create policy logos_firms_admin_insert on storage.objects for insert to authenticated with check (bucket_id = 'logos' and name like 'firms/%' and public.is_admin());
create policy logos_firms_admin_update on storage.objects for update to authenticated using (bucket_id = 'logos' and name like 'firms/%' and public.is_admin()) with check (bucket_id = 'logos' and name like 'firms/%' and public.is_admin());
create policy logos_firms_admin_delete on storage.objects for delete to authenticated using (bucket_id = 'logos' and name like 'firms/%' and public.is_admin());
create policy logos_firms_admin_select on storage.objects for select to authenticated using (bucket_id = 'logos' and name like 'firms/%' and public.is_admin());

-- quiz : admins seulement
drop policy if exists quiz_admin_insert on storage.objects;
drop policy if exists quiz_admin_update on storage.objects;
drop policy if exists quiz_admin_delete on storage.objects;
drop policy if exists quiz_admin_select on storage.objects;
create policy quiz_admin_insert on storage.objects for insert to authenticated with check (bucket_id = 'quiz' and public.is_admin());
create policy quiz_admin_update on storage.objects for update to authenticated using (bucket_id = 'quiz' and public.is_admin()) with check (bucket_id = 'quiz' and public.is_admin());
create policy quiz_admin_delete on storage.objects for delete to authenticated using (bucket_id = 'quiz' and public.is_admin());
create policy quiz_admin_select on storage.objects for select to authenticated using (bucket_id = 'quiz' and public.is_admin());

-- avatars : chacun dans son dossier <uid>/
drop policy if exists avatars_own_insert on storage.objects;
drop policy if exists avatars_own_update on storage.objects;
drop policy if exists avatars_own_delete on storage.objects;
drop policy if exists avatars_own_select on storage.objects;
create policy avatars_own_insert on storage.objects for insert to authenticated with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);
create policy avatars_own_update on storage.objects for update to authenticated using (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text) with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);
create policy avatars_own_delete on storage.objects for delete to authenticated using (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);
create policy avatars_own_select on storage.objects for select to authenticated using (bucket_id = 'avatars' and (storage.foldername(name))[1] = auth.uid()::text);

-- ════════════ Contrôles ════════════
-- 1) buckets :    select id, public, file_size_limit, allowed_mime_types from storage.buckets where id in ('logos','quiz','avatars');   -- 3 lignes, public = true
-- 2) politiques : select policyname from pg_policies where schemaname = 'storage' and tablename = 'objects' order by 1;               -- 12 politiques (logos_firms_*, quiz_*, avatars_*)
