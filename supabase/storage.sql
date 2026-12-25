-- Utility bills are private. The backend uploads them with the service role key,
-- which bypasses row level security. No other role gets a policy on this bucket.
-- It is safe to run this file again on an existing project.
insert into storage.buckets (id, name, public)
values ('audit-documents', 'audit-documents', false)
on conflict (id) do update set public = false;

-- Policies from earlier versions of this file, which made the bills public.
drop policy if exists "audit_documents_public_read" on storage.objects;
drop policy if exists "audit_documents_anon_insert" on storage.objects;
drop policy if exists "audit_documents_anon_update" on storage.objects;
