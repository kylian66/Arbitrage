-- ARBITRAGE — avatar secret « Sudo » réservé aux comptes admin. À exécuter APRÈS update_grades.sql. Relançable.
-- Seul le plan 'admin' peut choisir cet avatar (contrôle côté base) ; les autres avatars restent soumis à leur seuil d'XP.
create or replace function public.check_avatar() returns trigger
language plpgsql security definer set search_path = public as $$
declare xp bigint;
begin
  if new.avatar is not null and new.avatar is distinct from old.avatar then
    if new.avatar not in ('bull','bear','case','calc','coffee','chart','globe','fox','owl','wolf','rocket','bolt','eagle','shark','gem','lion','moon',
                          'panther','dragon','robot','phoenix','unicorn','yeti','monkey','crown','galaxy','trophy','admin') then
      raise exception 'avatar inconnu' using errcode = '22023';
    end if;
    if new.avatar = 'admin' then
      if not public.is_admin() then raise exception 'avatar réservé aux admins' using errcode = '42501'; end if;
      return new;
    end if;
    select coalesce((select sum(a.xp) from public.answers a where a.user_id = new.id), 0)
         + coalesce((select sum(b.xp) from public.xp_bonus b where b.user_id = new.id), 0) into xp;
    if xp < public.avatar_min_xp(new.avatar) then
      raise exception 'avatar verrouillé : % XP requis', public.avatar_min_xp(new.avatar) using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
-- Contrôle : en tant que non-admin, PATCH /rest/v1/profiles?id=eq.<moi> {"avatar":"admin"} → échoue (42501).
