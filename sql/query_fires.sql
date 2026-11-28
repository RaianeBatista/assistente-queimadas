-- Consulta os 20 focos de calor mais recentes já salvos no Supabase.
select
  id,
  latitude,
  longitude,
  acq_date,
  acq_time,
  satellite,
  confidence,
  frp,
  adquirido_em
from public.focos_calor
order by adquirido_em desc nulls last
limit 20;
