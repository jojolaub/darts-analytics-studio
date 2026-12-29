-- ============================================================================
-- Migration 001: Core 4-Stage Darts Data Model (Matches -> Legs -> Visits -> Darts)
-- Aligned with src/darts_stats/schema.py and extended for live play + Markov WPA.
-- ============================================================================

create extension if not exists pgcrypto;

-- ----------------------------------------------------------------------------
-- 1. Players (Stage 0 / Entity table)
-- ----------------------------------------------------------------------------
create table if not exists public.players (
    id uuid primary key default gen_random_uuid(),
    external_id text unique,
    user_id uuid references auth.users(id) on delete set null,
    name text not null check (length(trim(name)) > 0),
    country text,
    is_bot boolean not null default false,
    bot_target_avg numeric(5,2) check (bot_target_avg is null or bot_target_avg between 20.0 and 140.0),
    source text not null default 'flutter_app',
    created_at timestamptz not null default now()
);

create index if not exists idx_players_user_id on public.players(user_id);
create index if not exists idx_players_name on public.players(lower(name));

-- ----------------------------------------------------------------------------
-- 2. Matches (Stage 1)
-- ----------------------------------------------------------------------------
create table if not exists public.matches (
    id uuid primary key default gen_random_uuid(),
    external_id text unique,
    owner_user_id uuid references auth.users(id) on delete set null,
    match_date date not null default current_date,
    tournament text not null default 'Local Match',
    stage text not null default 'friendly',
    is_televised boolean not null default false,
    game_mode text not null default '501' check (game_mode in ('501', '301')),
    out_rule text not null default 'double_out' check (out_rule in ('double_out', 'straight_out')),
    target_legs int not null default 3 check (target_legs >= 1),
    format_legs int check (format_legs is null or format_legs >= 1),
    status text not null default 'active' check (status in ('active', 'completed', 'abandoned')),
    player1_id uuid not null references public.players(id),
    player2_id uuid not null references public.players(id),
    player1_legs int not null default 0 check (player1_legs >= 0),
    player2_legs int not null default 0 check (player2_legs >= 0),
    player1_avg numeric(6,2),
    player2_avg numeric(6,2),
    winner_id uuid references public.players(id),
    data_source text not null default 'flutter_app',
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint chk_matches_distinct_players check (player1_id <> player2_id)
);

create index if not exists idx_matches_owner on public.matches(owner_user_id);
create index if not exists idx_matches_players on public.matches(player1_id, player2_id);
create index if not exists idx_matches_date on public.matches(match_date desc);

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists trg_matches_updated_at on public.matches;
create trigger trg_matches_updated_at
before update on public.matches
for each row execute function public.set_updated_at();

-- ----------------------------------------------------------------------------
-- 3. Legs (Stage 2 parent)
-- ----------------------------------------------------------------------------
create table if not exists public.legs (
    id uuid primary key default gen_random_uuid(),
    external_id text unique,
    match_id uuid not null references public.matches(id) on delete cascade,
    leg_number int not null check (leg_number >= 1),
    starting_score int not null default 501 check (starting_score in (301, 501)),
    starter_id uuid not null references public.players(id),
    winner_id uuid references public.players(id),
    is_deciding_leg boolean not null default false,
    darts_thrown_winner int check (darts_thrown_winner is null or darts_thrown_winner >= 6),
    data_source text not null default 'flutter_app',
    created_at timestamptz not null default now(),
    unique (match_id, leg_number)
);

create index if not exists idx_legs_match_id on public.legs(match_id, leg_number);

-- ----------------------------------------------------------------------------
-- 4. Visits (Stage 2 core table: 3-dart turn with full game-state context)
-- ----------------------------------------------------------------------------
create table if not exists public.visits (
    id uuid primary key default gen_random_uuid(),
    external_id text unique,
    match_id uuid not null references public.matches(id) on delete cascade,
    leg_id uuid not null references public.legs(id) on delete cascade,
    leg_number int not null check (leg_number >= 1),
    visit_number int not null check (visit_number >= 1),
    player_id uuid not null references public.players(id),
    opponent_id uuid not null references public.players(id),
    score_before int not null check (score_before between 2 and 501),
    points int not null check (points between 0 and 180),
    score_after int not null check (score_after between 0 and 501),
    opp_score_before int not null check (opp_score_before between 2 and 501),
    darts_used smallint not null check (darts_used between 1 and 3),
    double_attempts smallint not null default 0 check (double_attempts between 0 and 3),
    is_checkout boolean not null default false,
    is_bust boolean not null default false,
    is_deciding_leg boolean not null default false,
    opp_missed_double_prev_visit boolean not null default false,
    opp_double_attempts_prev_visit smallint not null default 0 check (opp_double_attempts_prev_visit between 0 and 3),
    win_prob_before numeric(6,5) check (win_prob_before is null or win_prob_before between 0 and 1),
    win_prob_after numeric(6,5) check (win_prob_after is null or win_prob_after between 0 and 1),
    wpa numeric(7,5) generated always as (win_prob_after - win_prob_before) stored,
    data_source text not null default 'flutter_app',
    created_at timestamptz not null default now(),
    unique (leg_id, visit_number),
    constraint chk_visits_score_transition check (
        (not is_bust and score_after = score_before - points)
        or (is_bust and score_after = score_before and points = 0)
    ),
    constraint chk_visits_checkout_consistency check (
        (not is_checkout and score_after > 0)
        or (is_checkout and score_after = 0 and not is_bust)
    )
);

create index if not exists idx_visits_player_score on public.visits(player_id, score_before);
create index if not exists idx_visits_leg_seq on public.visits(leg_id, visit_number);
create index if not exists idx_visits_match on public.visits(match_id, leg_number);
create index if not exists idx_visits_pressure on public.visits(player_id, opp_score_before) where double_attempts > 0;

-- ----------------------------------------------------------------------------
-- 5. Darts (Stage 3 Dart-by-Dart + Stage 4 Spatial coordinates in mm)
-- ----------------------------------------------------------------------------
create table if not exists public.darts (
    id uuid primary key default gen_random_uuid(),
    external_id text unique,
    visit_id uuid not null references public.visits(id) on delete cascade,
    dart_in_visit smallint not null check (dart_in_visit in (1, 2, 3)),
    target_segment text,
    hit_segment text not null,
    multiplier smallint not null check (multiplier in (0, 1, 2, 3)),
    value smallint not null check (value between 0 and 25),
    points smallint generated always as (multiplier * value) stored,
    is_double_attempt boolean not null default false,
    is_checkout_dart boolean not null default false,
    x_mm double precision,
    y_mm double precision,
    created_at timestamptz not null default now(),
    unique (visit_id, dart_in_visit)
);

create index if not exists idx_darts_visit_id on public.darts(visit_id);

-- ----------------------------------------------------------------------------
-- 6. Enable Supabase Realtime for live match synchronization
-- ----------------------------------------------------------------------------
do $$
begin
    if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
        alter publication supabase_realtime add table public.matches, public.legs, public.visits;
    end if;
exception
    when duplicate_object then null;
end $$;
