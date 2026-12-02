-- ════════════════════════════════════════════════════════════════════════════
-- ARBITRAGE — photos d'avatar (à exécuter APRÈS add_avatars.sql et add_storage.sql ; idempotent)
-- Une photo est un fichier du bucket public « avatars », rangé dans le dossier de son propriétaire : avatars/<uid>/<uuid>.webp
-- (≤ 150 Ko, WebP/JPEG : limites du bucket). Le profil la référence par  profiles.avatar = 'ph:<uuid>'.
-- Le trigger refuse une photo qui n'existe pas dans le dossier de l'utilisateur lui-même : impossible d'afficher le fichier d'un autre.
-- Pas de seuil d'XP pour une photo (les avatars prédéfinis gardent le leur).
-- ════════════════════════════════════════════════════════════════════════════

-- 'ph:' + 36 caractères = 39 : la limite de 30 passe à 45 (reste de la contrainte inchangé, voir add_avatars.sql)
alter table public.profiles drop constraint if exists profiles_len_chk;
alter table public.profiles add constraint profiles_len_chk check (
  char_length(coalesce(first_name,'')) <= 40 and char_length(coalesce(last_name,'')) <= 40
  and char_length(coalesce(name,'')) <= 90    and char_length(coalesce(job,'')) <= 80
  and char_length(coalesce(avatar,'')) <= 45  and char_length(coalesce(badge,'')) <= 30);

create or replace function public.check_avatar() returns trigger
language plpgsql security definer set search_path = public as $$
declare xp bigint;
begin
  if new.avatar is not null and new.avatar is distinct from old.avatar then
    if new.avatar ~ '^ph:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
      -- photo : le fichier doit exister dans le dossier de cet utilisateur
      if not exists (select 1 from storage.objects o
                      where o.bucket_id = 'avatars' and o.name = new.id::text || '/' || substr(new.avatar, 4) || '.webp') then
        raise exception 'photo introuvable' using errcode = '22023';
      end if;
    else
      if new.avatar not in ('bull','bear','case','calc','chart','globe','fox','owl','wolf','rocket','bolt','eagle','shark','gem','lion','moon',
                            'panther','dragon','robot','phoenix','unicorn','yeti','crown','galaxy','trophy') then
        raise exception 'avatar inconnu' using errcode = '22023';
      end if;
      select coalesce(sum(a.xp), 0) into xp from public.answers a where a.user_id = new.id;
      if xp < public.avatar_min_xp(new.avatar) then
        raise exception 'avatar verrouillé : % XP requis', public.avatar_min_xp(new.avatar) using errcode = '42501';
      end if;
    end if;
  end if;
  return new;
end $$;
drop trigger if exists profiles_check_avatar on public.profiles;
create trigger profiles_check_avatar before update on public.profiles for each row execute function public.check_avatar();

-- Modération : un admin peut supprimer n'importe quelle photo (le propriétaire supprime déjà les siennes, voir add_storage.sql)
drop policy if exists avatars_admin_delete on storage.objects;
create policy avatars_admin_delete on storage.objects for delete to authenticated using (bucket_id = 'avatars' and public.is_admin());

-- ════════════ Retirer une photo inappropriée (admin, SQL Editor) ════════════
--   update public.profiles set avatar = null where id = '<uid du joueur>';          -- le joueur retombe sur ses initiales
--   puis supprimer le fichier : Supabase → Storage → avatars → <uid> → supprimer    (ou DELETE /storage/v1/object/avatars/<uid>/<uuid>.webp avec un jeton admin)

-- ════════════ Contrôles (utilisateur normal) ════════════
--  1. PATCH /rest/v1/profiles?id=eq.<moi> {"avatar":"ph:00000000-0000-4000-8000-000000000000"}  → échoue (« photo introuvable »)
--  2. envoyer une photo dans avatars/<moi>/<uuid>.webp puis PATCH {"avatar":"ph:<uuid>"}          → OK
--  3. PATCH {"avatar":"ph:<uuid d'une photo d'un autre joueur>"}                                  → échoue (introuvable dans TON dossier)
