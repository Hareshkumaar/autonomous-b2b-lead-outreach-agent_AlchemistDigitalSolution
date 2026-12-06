-- Supabase PostgreSQL schema for Autonomous B2B Lead Research & Outreach Copilot

create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  url text not null,
  company_name text,
  icp_offer text,
  dossier jsonb,
  fit_score int,
  fit_label text,
  score_breakdown jsonb,
  pain_points jsonb,
  pitch_angle text,
  created_at timestamptz default now()
);

create table if not exists agent_runs (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid references leads(id) on delete cascade,
  status text default 'running',
  steps jsonb default '[]'::jsonb,
  total_latency_ms int,
  error text,
  created_at timestamptz default now()
);

create table if not exists outreach_drafts (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid references leads(id) on delete cascade,
  channel text not null check (channel in ('cold_email', 'followup_email', 'linkedin_note', 'linkedin_dm')),
  subject text,
  body text not null,
  status text default 'pending_approval' check (status in ('pending_approval', 'approved')),
  version int default 1,
  feedback text,
  approved_at timestamptz,
  created_at timestamptz default now()
);

create table if not exists icp_settings (
  id text primary key default 'default',
  offer text default '',
  industries text default '',
  notes text default '',
  sender_name text default '',
  updated_at timestamptz default now()
);

create index if not exists idx_leads_created_at on leads (created_at desc);
create index if not exists idx_agent_runs_lead_id on agent_runs (lead_id);
create index if not exists idx_outreach_drafts_lead_id on outreach_drafts (lead_id);

-- Ensure service_role has full access when using new or legacy Supabase secret keys
grant usage on schema public to service_role;
grant all on table public.leads, public.agent_runs, public.outreach_drafts, public.icp_settings to service_role;
