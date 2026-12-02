-- ARBITRAGE — retrait des photos d'avatar (à exécuter UNE fois si add_storage.sql / add_avatar_photos.sql ont déjà été exécutés ; idempotent)
-- Les joueurs ne peuvent choisir que les avatars prédéfinis. Ce fichier remet la base dans cet état.

-- 1. Aucun profil ne doit garder une référence de photo
update public.profiles set avatar = null where avatar like 'ph:%';

-- 2. Contrainte de longueur d'origine (avatar ≤ 30 caractères, voir add_avatars.sql)
alter table public.profiles drop constraint if exists profiles_len_chk;
alter table public.profiles add constraint profiles_len_chk check (
  char_length(coalesce(first_name,'')) <= 40 and char_length(coalesce(last_name,'')) <= 40
  and char_length(coalesce(name,'')) <= 90    and char_length(coalesce(job,'')) <= 80
  and char_length(coalesce(avatar,'')) <= 30  and char_length(coalesce(badge,'')) <= 30);

-- 3. Contrôle d'avatar d'origine : avatars prédéfinis seulement, avec leur seuil d'XP (voir add_avatars.sql)
create or replace function public.check_avatar() returns trigger
language plpgsql security definer set search_path = public as $$
declare xp bigint;
begin
  if new.avatar is not null and new.avatar is distinct from old.avatar then
    if new.avatar not in ('bull','bear','case','calc','chart','globe','fox','owl','wolf','rocket','bolt','eagle','shark','gem','lion','moon',
                          'panther','dragon','robot','phoenix','unicorn','yeti','crown','galaxy','trophy') then
      raise exception 'avatar inconnu' using errcode = '22023';
    end if;
    select coalesce(sum(a.xp), 0) into xp from public.answers a where a.user_id = new.id;
    if xp < public.avatar_min_xp(new.avatar) then
      raise exception 'avatar verrouillé : % XP requis', public.avatar_min_xp(new.avatar) using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
drop trigger if exists profiles_check_avatar on public.profiles;
create trigger profiles_check_avatar before update on public.profiles for each row execute function public.check_avatar();

-- 4. Plus aucune écriture possible dans le bucket « avatars »
drop policy if exists avatars_own_insert   on storage.objects;
drop policy if exists avatars_own_update   on storage.objects;
drop policy if exists avatars_own_delete   on storage.objects;
drop policy if exists avatars_own_select   on storage.objects;
drop policy if exists avatars_admin_delete on storage.objects;
-- Le bucket est supprimé seulement s'il est vide (sinon il reste, sans aucun droit d'écriture)
delete from storage.buckets b where b.id = 'avatars' and not exists (select 1 from storage.objects o where o.bucket_id = 'avatars');

-- ════════════ Contrôles ════════════
--  1. select count(*) from public.profiles where avatar like 'ph:%';                                   -- 0
--  2. select policyname from pg_policies where schemaname = 'storage' and policyname like 'avatars_%';  -- aucune ligne
--  3. select id from storage.buckets where id = 'avatars';                                              -- aucune ligne (ou 1 si des fichiers restaient)
--  4. PATCH /rest/v1/profiles?id=eq.<moi> {"avatar":"ph:00000000-0000-4000-8000-000000000000"}          -- échoue (« avatar inconnu »)
