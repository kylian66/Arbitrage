-- ARBITRAGE — 8 grades (Stagiaire café → Quant) et 27 avatars. À exécuter APRÈS add_avatars.sql et add_contrib_xp.sql. Relançable.
--  • nouveaux avatars : coffee (0 XP), monkey (2 200 XP) ; trophy passe de 3 500 à 5 000 XP (grade Quant) ;
--  • les avatars déjà choisis restent valables (le contrôle ne s'applique qu'au changement d'avatar).
-- Seuils des grades (front, GRADES) : 0 / 100 / 300 / 700 / 1 300 / 2 200 / 3 500 / 5 000.

create or replace function public.avatar_min_xp(a text) returns int
language sql immutable as $$
  select case a
    when 'bull' then 0 when 'bear' then 0 when 'case' then 0 when 'calc' then 0 when 'coffee' then 0
    when 'chart' then 100 when 'globe' then 100 when 'fox' then 100 when 'owl' then 100
    when 'wolf' then 300 when 'rocket' then 300 when 'bolt' then 300 when 'eagle' then 300
    when 'shark' then 700 when 'gem' then 700 when 'lion' then 700 when 'moon' then 700
    when 'panther' then 1300 when 'dragon' then 1300 when 'robot' then 1300
    when 'phoenix' then 2200 when 'unicorn' then 2200 when 'yeti' then 2200 when 'monkey' then 2200
    when 'crown' then 3500 when 'galaxy' then 3500
    when 'trophy' then 5000
    else 0 end
$$;

-- Changer d'avatar exige l'XP correspondante (quiz + bonus des questions acceptées)
create or replace function public.check_avatar() returns trigger
language plpgsql security definer set search_path = public as $$
declare xp bigint;
begin
  if new.avatar is not null and new.avatar is distinct from old.avatar then
    if new.avatar not in ('bull','bear','case','calc','coffee','chart','globe','fox','owl','wolf','rocket','bolt','eagle','shark','gem','lion','moon',
                          'panther','dragon','robot','phoenix','unicorn','yeti','monkey','crown','galaxy','trophy') then
      raise exception 'avatar inconnu' using errcode = '22023';
    end if;
    select coalesce((select sum(a.xp) from public.answers a where a.user_id = new.id), 0)
         + coalesce((select sum(b.xp) from public.xp_bonus b where b.user_id = new.id), 0) into xp;
    if xp < public.avatar_min_xp(new.avatar) then
      raise exception 'avatar verrouillé : % XP requis', public.avatar_min_xp(new.avatar) using errcode = '42501';
    end if;
  end if;
  return new;
end $$;

-- ════════════ Contrôles ════════════
--  1. select public.avatar_min_xp('coffee'), public.avatar_min_xp('monkey'), public.avatar_min_xp('trophy');   -- 0, 2200, 5000
--  2. PATCH /rest/v1/profiles?id=eq.<moi> {"avatar":"trophy"} avec moins de 5 000 XP → échoue (« avatar verrouillé : 5000 XP requis »)
