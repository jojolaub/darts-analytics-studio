-- ============================================================================
-- Migration 003: Row-Level Security (RLS) Policies
-- Supports authenticated users (including Supabase Anonymous Sign-In for instant
-- mobile/web play) plus public read access to imported open-data analytics rows.
-- ============================================================================

alter table public.players enable row level security;
alter table public.matches enable row level security;
alter table public.legs enable row level security;
alter table public.visits enable row level security;
alter table public.darts enable row level security;

-- Players: readable by authenticated users; users can insert/update their own or guest players
drop policy if exists "players_select_authenticated" on public.players;
create policy "players_select_authenticated"
    on public.players for select
    to authenticated
    using (true);

drop policy if exists "players_insert_authenticated" on public.players;
create policy "players_insert_authenticated"
    on public.players for insert
    to authenticated
    with check (user_id is null or user_id = auth.uid());

drop policy if exists "players_update_own" on public.players;
create policy "players_update_own"
    on public.players for update
    to authenticated
    using (user_id = auth.uid() or user_id is null)
    with check (user_id = auth.uid() or user_id is null);

-- Matches: users read their own matches + shared open-data matches (owner_user_id is null)
drop policy if exists "matches_select_own_or_public" on public.matches;
create policy "matches_select_own_or_public"
    on public.matches for select
    to authenticated
    using (owner_user_id = auth.uid() or owner_user_id is null);

drop policy if exists "matches_insert_own" on public.matches;
create policy "matches_insert_own"
    on public.matches for insert
    to authenticated
    with check (owner_user_id = auth.uid());

drop policy if exists "matches_update_own" on public.matches;
create policy "matches_update_own"
    on public.matches for update
    to authenticated
    using (owner_user_id = auth.uid())
    with check (owner_user_id = auth.uid());

drop policy if exists "matches_delete_own" on public.matches;
create policy "matches_delete_own"
    on public.matches for delete
    to authenticated
    using (owner_user_id = auth.uid());

-- Legs: access inherited from parent match ownership
drop policy if exists "legs_select_via_match" on public.legs;
create policy "legs_select_via_match"
    on public.legs for select
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = legs.match_id
              and (m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

drop policy if exists "legs_modify_via_match" on public.legs;
create policy "legs_modify_via_match"
    on public.legs for all
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = legs.match_id
              and m.owner_user_id = auth.uid()
        )
    )
    with check (
        exists (
            select 1 from public.matches m
            where m.id = legs.match_id
              and m.owner_user_id = auth.uid()
        )
    );

-- Visits: access inherited from parent match ownership
drop policy if exists "visits_select_via_match" on public.visits;
create policy "visits_select_via_match"
    on public.visits for select
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = visits.match_id
              and (m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

drop policy if exists "visits_modify_via_match" on public.visits;
create policy "visits_modify_via_match"
    on public.visits for all
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = visits.match_id
              and m.owner_user_id = auth.uid()
        )
    )
    with check (
        exists (
            select 1 from public.matches m
            where m.id = visits.match_id
              and m.owner_user_id = auth.uid()
        )
    );

-- Darts: access inherited from parent visit -> match ownership
drop policy if exists "darts_select_via_visit" on public.darts;
create policy "darts_select_via_visit"
    on public.darts for select
    to authenticated
    using (
        exists (
            select 1
            from public.visits v
            join public.matches m on m.id = v.match_id
            where v.id = darts.visit_id
              and (m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

drop policy if exists "darts_modify_via_visit" on public.darts;
create policy "darts_modify_via_visit"
    on public.darts for all
    to authenticated
    using (
        exists (
            select 1
            from public.visits v
            join public.matches m on m.id = v.match_id
            where v.id = darts.visit_id
              and m.owner_user_id = auth.uid()
        )
    )
    with check (
        exists (
            select 1
            from public.visits v
            join public.matches m on m.id = v.match_id
            where v.id = darts.visit_id
              and m.owner_user_id = auth.uid()
        )
    );
