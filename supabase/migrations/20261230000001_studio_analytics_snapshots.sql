-- ============================================================================
-- Migration 005: Darts Analytics Studio Gold Serving Layer (`studio_snapshots`)
-- Stores precomputed Gold analytics datasets from the Python/DuckDB pipeline
-- with public read-only RLS (`anon` & `authenticated`) so Mobile & Web apps
-- connect directly via the Supabase Publishable Key without login friction.
-- ============================================================================

create table if not exists public.studio_snapshots (
    dataset_key text primary key,
    title text not null,
    category text not null default 'analytics',
    row_count int not null default 0 check (row_count >= 0),
    payload jsonb not null default '[]'::jsonb,
    updated_at timestamptz not null default now()
);

create index if not exists idx_studio_snapshots_category on public.studio_snapshots(category);

drop trigger if exists trg_studio_snapshots_updated_at on public.studio_snapshots;
create trigger trg_studio_snapshots_updated_at
before update on public.studio_snapshots
for each row execute function public.set_updated_at();

alter table public.studio_snapshots enable row level security;

-- Read-only public access for Mobile & Web Studio clients (no anonymous login required)
drop policy if exists "studio_snapshots_public_read" on public.studio_snapshots;
create policy "studio_snapshots_public_read"
    on public.studio_snapshots for select
    to anon, authenticated
    using (true);

-- Enable Realtime so live refreshes from Python/WM scraper push immediately to clients
do $$
begin
    if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
        alter publication supabase_realtime add table public.studio_snapshots;
    end if;
exception
    when duplicate_object then null;
end $$;
