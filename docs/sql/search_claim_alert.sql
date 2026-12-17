-- Sign-up alert for Search AI (founder, 17.12.2026: "put an agent on it, or have it pop up
-- if someone actually clicks"). Every new row in search_claims (the free-month sign-up on
-- meerada.app, a claim, or a request for a question we do not measure yet) drops a message
-- into the founder's "Claude 🛠️" thread in the Meerada app. The existing dm_messages push
-- trigger turns it into a phone notification within seconds. No edge function, no polling.

create or replace function public.fn_search_claim_alert()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $$
declare
  v_kind text := coalesce(nullif(new.kind, ''), 'claim');
  v_body text;
begin
  v_body := '🎯 Search AI — new ' || v_kind
    || E'\nBusiness: ' || coalesce(nullif(new.business, ''), '—')
    || E'\nWebsite: ' || coalesce(nullif(new.website, ''), '—')
    || E'\nQuestion: ' || coalesce(left(nullif(new.query, ''), 160), '—')
    || E'\nPhone: ' || coalesce(nullif(new.phone, ''), '—')
    || E'\nEmail: ' || coalesce(nullif(new.contact, ''), '—')
    || E'\nLanguage: ' || coalesce(nullif(new.lang, ''), '—')
    || E'\nRow #' || new.id || ' in search_claims';
  insert into public.dm_messages (sender_id, receiver_id, content)
  values (
    'f0000000-0000-0000-0000-00000000c1a0',  -- Claude 🛠️ (the in-app channel)
    'eaa65563-1756-49f6-aee5-5746e645b72c',  -- the founder
    v_body
  );
  return new;
exception when others then
  -- an alert must never block a sign-up
  return new;
end;
$$;

drop trigger if exists trg_search_claim_alert on public.search_claims;
create trigger trg_search_claim_alert
after insert on public.search_claims
for each row execute function public.fn_search_claim_alert();
