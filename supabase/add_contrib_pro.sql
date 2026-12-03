-- ARBITRAGE — un joueur Free dont 25 propositions de questions ont été acceptées passe Pro (définitivement).
-- À exécuter APRÈS add_contrib_xp.sql. Relançable.
--  • on compte les lignes de xp_bonus du joueur (une par proposition acceptée, unique par envoi → jamais comptée deux fois) ;
--  • dès que le total atteint le seuil, profiles.plan passe de 'Free' à 'Pro' ; un 'Pro' ou un 'admin' n'est jamais modifié ;
--  • seul le serveur écrit plan (fonction security definer). Aucune notification au joueur : le plan est relu à la prochaine connexion.
--  • limite : si le compte a aussi un abonnement Stripe qui se résilie, le webhook peut le remettre à Free.
-- Tests manuels : (admin) accepter 24 propositions d'un compte Free → reste Free ; la 25e → Pro ; ré-accepter → inchangé ; compte admin → reste admin.

create or replace function public.inbox_resolve(p_id uuid, p_status text, p_note text default null) returns void
language plpgsql security definer set search_path = public as $$
declare r public.inbox%rowtype; cid bigint; contrib_pro_threshold int := 25;
begin
  if not public.is_admin() then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_status not in ('new','accepted','rejected','done') then raise exception 'invalid status' using errcode = '22023'; end if;
  update public.inbox
     set status = p_status, admin_note = left(nullif(btrim(coalesce(p_note, '')), ''), 500),
         handled_by = case when p_status = 'new' then null else auth.uid() end,
         handled_at = case when p_status = 'new' then null else now() end
   where id = p_id returning * into r;
  if not found then raise exception 'not found' using errcode = '22023'; end if;
  if p_status = 'accepted' and r.kind = 'question' then
    select c.id into cid from public.quizz_engine_category c where c.slug = r.payload->>'cat';
    insert into public.xp_bonus (user_id, inbox_id, category_id, xp) values (r.user_id, r.id, cid, 50)
    on conflict (inbox_id) do nothing;
    if (select count(*) from public.xp_bonus b where b.user_id = r.user_id) >= contrib_pro_threshold then
      update public.profiles set plan = 'Pro' where id = r.user_id and plan = 'Free';
    end if;
  end if;
end $$;
