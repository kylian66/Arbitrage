-- Correctif parse_num (le groupe capturant faisait renvoyer l'exposant au lieu du nombre) — à exécuter une fois
create or replace function public.parse_num(t text) returns numeric
language plpgsql immutable as $$
declare s text; m text;
begin
  if t is null then return null; end if;
  s := replace(replace(replace(replace(replace(t, chr(8722), '-'), chr(160), ''), chr(8239), ''), ' ', ''), ',', '.');
  m := substring(s from '^[+-]?[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?');
  if m is null or m = '' then return null; end if;
  return m::numeric;
exception when others then return null;
end $$;
select public.parse_num('1 250,5') = 1250.5 as a, public.parse_num('0,52') = 0.52 as b, public.parse_num(chr(8722)||'3.5') = -3.5 as c, public.parse_num('12 %') = 12 as d, public.parse_num('abc') is null as e;
