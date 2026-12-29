-- ============================================================================
-- Migration 004: Live Spectator Mode (Public Live Matches) + Live MEQS
-- Match-Ranking & 4-Pillar Match Rating v1 Views directly in PostgreSQL.
-- Mirrors src/darts_stats/metrics/match_excitement.py & match_rating.py.
-- ============================================================================

-- 1. Allow cross-device live spectating on public matches
alter table public.matches
    add column if not exists is_public boolean not null default true;

drop policy if exists "matches_select_own_or_public" on public.matches;
create policy "matches_select_own_or_public"
    on public.matches for select
    to authenticated
    using (is_public = true or owner_user_id = auth.uid() or owner_user_id is null);

drop policy if exists "legs_select_via_match" on public.legs;
create policy "legs_select_via_match"
    on public.legs for select
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = legs.match_id
              and (m.is_public = true or m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

drop policy if exists "visits_select_via_match" on public.visits;
create policy "visits_select_via_match"
    on public.visits for select
    to authenticated
    using (
        exists (
            select 1 from public.matches m
            where m.id = visits.match_id
              and (m.is_public = true or m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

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
              and (m.is_public = true or m.owner_user_id = auth.uid() or m.owner_user_id is null)
        )
    );

-- 2. Live Match Entertainment & Quality Score (MEQS 0-100) View
--    Updates automatically on every recorded visit for both active & completed matches.
create or replace view public.v_live_match_ranking
with (security_invoker = true) as
with visit_agg as (
    select
        v.match_id,
        count(*) as total_visits,
        count(distinct v.leg_id) as legs_played,
        -- Per-player live 3-dart averages
        3.0 * sum(v.points) filter (where v.player_id = m.player1_id)
            / nullif(sum(v.darts_used) filter (where v.player_id = m.player1_id), 0) as live_p1_avg,
        3.0 * sum(v.points) filter (where v.player_id = m.player2_id)
            / nullif(sum(v.darts_used) filter (where v.player_id = m.player2_id), 0) as live_p2_avg,
        -- Game Excitement Index (GEI): cumulative absolute Win-Probability swings
        coalesce(sum(abs(v.wpa)), 0.0) as gei_total_swing,
        -- 180s & high finishes (>= 100)
        count(*) filter (where v.points = 180) as count_180s,
        count(*) filter (where v.is_checkout and v.score_before >= 100) as high_finishes_100,
        count(*) filter (where v.is_checkout and v.score_before >= 100 and (v.opp_score_before <= 80 or v.is_deciding_leg)) as clutch_high_finishes,
        -- 3rd-dart checkouts
        count(*) filter (where v.is_checkout and v.darts_used = 3) as third_dart_checkouts,
        count(*) filter (where v.is_checkout) as total_checkouts,
        -- Head-to-head close finish-zone visits (both <= 170 and within 60 pts)
        count(*) filter (where v.score_before <= 170 and v.opp_score_before <= 170 and abs(v.score_before - v.opp_score_before) <= 60) as close_finish_visits,
        count(*) filter (where v.score_before <= 170 or v.opp_score_before <= 170) as finish_zone_visits
    from public.visits v
    join public.matches m on m.id = v.match_id
    group by v.match_id
),
leg_agg as (
    select
        l.match_id,
        count(*) filter (where l.winner_id is not null and l.winner_id <> l.starter_id) as breaks,
        count(*) filter (where l.darts_thrown_winner is not null and l.darts_thrown_winner <= 11) as magic_legs,
        count(*) filter (
            where exists (
                select 1 from public.visits v1 where v1.leg_id = l.id and v1.double_attempts > 0 and v1.player_id = l.starter_id
            ) and exists (
                select 1 from public.visits v2 where v2.leg_id = l.id and v2.double_attempts > 0 and v2.player_id <> l.starter_id
            )
        ) as dual_double_legs
    from public.legs l
    group by l.match_id
),
pillars as (
    select
        m.id as match_id,
        m.status,
        m.tournament,
        m.stage,
        m.game_mode,
        m.target_legs,
        m.match_date,
        m.updated_at,
        p1.name as player1_name,
        p2.name as player2_name,
        m.player1_legs,
        m.player2_legs,
        round(coalesce(va.live_p1_avg, m.player1_avg, 0)::numeric, 2) as p1_avg,
        round(coalesce(va.live_p2_avg, m.player2_avg, 0)::numeric, 2) as p2_avg,
        coalesce(va.total_visits, 0) as total_visits,
        coalesce(va.legs_played, 0) as legs_played,
        coalesce(va.count_180s, 0) as count_180s,
        coalesce(va.high_finishes_100, 0) as high_finishes_100,
        round(coalesce(va.gei_total_swing, 0)::numeric, 3) as gei_total_swing,
        -- Parity-adjusted Match Average: 0.6 * min(avg) + 0.4 * max(avg)
        (
            0.6 * least(coalesce(va.live_p1_avg, m.player1_avg, 0), coalesce(va.live_p2_avg, m.player2_avg, 0))
            + 0.4 * greatest(coalesce(va.live_p1_avg, m.player1_avg, 0), coalesce(va.live_p2_avg, m.player2_avg, 0))
        ) as parity_avg,
        -- Pillar 1: Tension (closeness + GEI swing density)
        least(100.0, greatest(0.0,
            55.0 * (1.0 - abs(m.player1_legs - m.player2_legs)::double precision / greatest(m.target_legs, 1))
            + 45.0 * least(1.0, coalesce(va.gei_total_swing, 0.0) / greatest(coalesce(va.legs_played, 1) * 1.4, 1.0))
        )) as score_tension,
        -- Pillar 2: Leg-to-Leg Intensity (dual-double legs + close finish visits + 3rd-dart checkouts)
        least(100.0, greatest(0.0,
            45.0 * (coalesce(la.dual_double_legs, 0)::double precision / greatest(coalesce(va.legs_played, 1), 1))
            + 35.0 * (coalesce(va.close_finish_visits, 0)::double precision / greatest(coalesce(va.finish_zone_visits, 1), 1))
            + 20.0 * (coalesce(va.third_dart_checkouts, 0)::double precision / greatest(coalesce(va.total_checkouts, 1), 1))
        )) as score_intensity,
        -- Pillar 3: Playing Quality (parity average + 180 density)
        least(100.0, greatest(0.0,
            75.0 * least(1.0, greatest(0.0,
                (
                    0.6 * least(coalesce(va.live_p1_avg, m.player1_avg, 0), coalesce(va.live_p2_avg, m.player2_avg, 0))
                    + 0.4 * greatest(coalesce(va.live_p1_avg, m.player1_avg, 0), coalesce(va.live_p2_avg, m.player2_avg, 0))
                    - 55.0
                ) / 50.0
            ))
            + 25.0 * least(1.0, coalesce(va.count_180s, 0)::double precision / greatest(coalesce(va.legs_played, 1) * 0.6, 1.0))
        )) as score_quality,
        -- Pillar 4: Highlights & Clutch Finishes
        least(100.0, greatest(0.0,
            35.0 * least(1.0, coalesce(la.magic_legs, 0)::double precision / 1.0)
            + 40.0 * least(1.0, coalesce(va.high_finishes_100, 0)::double precision / greatest(coalesce(va.legs_played, 1) * 0.35, 1.0))
            + 25.0 * least(1.0, coalesce(va.clutch_high_finishes, 0)::double precision / 1.0)
        )) as score_highlights
    from public.matches m
    join public.players p1 on p1.id = m.player1_id
    join public.players p2 on p2.id = m.player2_id
    left join visit_agg va on va.match_id = m.id
    left join leg_agg la on la.match_id = m.id
)
select
    match_id,
    status,
    tournament,
    stage,
    game_mode,
    target_legs,
    match_date,
    updated_at,
    player1_name,
    player2_name,
    player1_legs,
    player2_legs,
    p1_avg,
    p2_avg,
    round(parity_avg::numeric, 2) as parity_avg,
    total_visits,
    legs_played,
    count_180s,
    high_finishes_100,
    gei_total_swing,
    round(score_tension::numeric, 1) as score_tension,
    round(score_intensity::numeric, 1) as score_intensity,
    round(score_quality::numeric, 1) as score_quality,
    round(score_highlights::numeric, 1) as score_highlights,
    -- Pure On-Board MEQS (weights 35 / 20 / 20 / 10 normalized to 100%)
    round((
        (0.35 * score_tension + 0.20 * score_intensity + 0.20 * score_quality + 0.10 * score_highlights) / 0.85
    )::numeric, 1) as meqs_pure_onboard,
    -- Multiplicative Gatekeeper Score: sqrt(Quality * Tension)
    round(sqrt(greatest(0.0, score_quality * score_tension))::numeric, 1) as meqs_multiplicative
from pillars
order by (status = 'active') desc, meqs_pure_onboard desc, updated_at desc;

-- 3. 4-Pillar Player Match Rating v1 (mirrors src/darts_stats/metrics/match_rating.py)
create or replace view public.v_player_match_rating_v1
with (security_invoker = true) as
with agg as (
    select
        p.id as player_id,
        p.name as player_name,
        count(distinct v.match_id) as matches_played,
        count(v.id) as total_visits,
        3.0 * sum(v.points) / nullif(sum(v.darts_used), 0) as overall_avg,
        avg(v.points) filter (where v.score_before > 170) as scoring_avg_gt170,
        100.0 * count(*) filter (where v.double_attempts > 0 and v.is_checkout)
            / nullif(count(*) filter (where v.double_attempts > 0), 0) as functional_double_pct,
        100.0 * count(*) filter (where v.double_attempts > 0 and (v.opp_score_before < 100 or v.is_deciding_leg) and v.is_checkout)
            / nullif(count(*) filter (where v.double_attempts > 0 and (v.opp_score_before < 100 or v.is_deciding_leg)), 0) as clutch_func_dbl_pct,
        100.0 * count(*) filter (where v.score_before > 170 and v.points >= 100)
            / nullif(count(*) filter (where v.score_before > 170), 0) as ton_plus_pct,
        100.0 * count(*) filter (where v.score_before > 170 and v.points < 45)
            / nullif(count(*) filter (where v.score_before > 170), 0) as low_visit_lt45_pct
    from public.players p
    join public.visits v on v.player_id = p.id
    group by p.id, p.name
),
scored as (
    select
        *,
        least(100.0, greatest(0.0, (coalesce(scoring_avg_gt170, 55.0) - 55.0) / 55.0 * 100.0)) as score_scoring,
        least(100.0, greatest(0.0, (coalesce(functional_double_pct, 25.0) - 20.0) / 50.0 * 100.0)) as score_finishing,
        least(100.0, greatest(0.0, (coalesce(clutch_func_dbl_pct, functional_double_pct, 25.0) - 20.0) / 50.0 * 100.0)) as score_clutch,
        least(100.0, greatest(0.0, ((coalesce(ton_plus_pct, 0.0) - coalesce(low_visit_lt45_pct, 0.0)) + 15.0) / 60.0 * 100.0)) as score_consistency
    from agg
)
select
    player_id,
    player_name,
    matches_played,
    total_visits,
    round(overall_avg::numeric, 2) as overall_avg,
    round(scoring_avg_gt170::numeric, 2) as scoring_avg_gt170,
    round(functional_double_pct::numeric, 1) as functional_double_pct,
    round(score_scoring::numeric, 1) as rating_scoring,
    round(score_finishing::numeric, 1) as rating_finishing,
    round(score_clutch::numeric, 1) as rating_clutch,
    round(score_consistency::numeric, 1) as rating_consistency,
    round((0.40 * score_scoring + 0.30 * score_finishing + 0.20 * score_clutch + 0.10 * score_consistency)::numeric, 1) as match_rating_v1
from scored
order by match_rating_v1 desc;
