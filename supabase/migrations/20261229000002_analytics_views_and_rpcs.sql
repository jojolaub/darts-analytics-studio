-- ============================================================================
-- Migration 002: Mathematical Analytics Views & Transactional Scoring RPC
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Exact Wilson Score Confidence Interval for Binomial Proportion p = k / n
--    Avoids Wald degeneracy near p = 0 or p = 1 and small-n undercoverage.
-- ----------------------------------------------------------------------------
create or replace function public.wilson_ci(
    k bigint,
    n bigint,
    z double precision default 1.95996398454
)
returns table (ci_low double precision, ci_high double precision)
language sql
immutable
as $$
    select
        case
            when n is null or n <= 0 then null::double precision
            else greatest(
                0.0,
                (
                    (k::double precision / n::double precision)
                    + (z * z) / (2.0 * n::double precision)
                    - z * sqrt(
                        (
                            (k::double precision / n::double precision)
                            * (1.0 - (k::double precision / n::double precision))
                            + (z * z) / (4.0 * n::double precision)
                        ) / n::double precision
                    )
                ) / (1.0 + (z * z) / n::double precision)
            )
        end as ci_low,
        case
            when n is null or n <= 0 then null::double precision
            else least(
                1.0,
                (
                    (k::double precision / n::double precision)
                    + (z * z) / (2.0 * n::double precision)
                    + z * sqrt(
                        (
                            (k::double precision / n::double precision)
                            * (1.0 - (k::double precision / n::double precision))
                            + (z * z) / (4.0 * n::double precision)
                        ) / n::double precision
                    )
                ) / (1.0 + (z * z) / n::double precision)
            )
        end as ci_high;
$$;

-- ----------------------------------------------------------------------------
-- 2. Advanced Player Metrics View
--    Computes 3DA, First-9, Unpressured Scoring, Classical vs Functional Double%,
--    Empirical-Bayes shrunk Functional Double% (Beta(6, 9) prior, mean = 0.40),
--    Wilson 95% CI, Pressure Checkout% (opp <= 50), Punish Rate, and mean WPA.
-- ----------------------------------------------------------------------------
create or replace view public.v_player_advanced_stats
with (security_invoker = true) as
with ranked_visits as (
    select
        v.*,
        row_number() over (partition by v.leg_id, v.player_id order by v.visit_number) as player_visit_in_leg
    from public.visits v
),
agg as (
    select
        p.id as player_id,
        p.name as player_name,
        p.is_bot,
        count(rv.id) as total_visits,
        coalesce(sum(rv.darts_used), 0) as total_darts,
        coalesce(sum(rv.points), 0) as total_points,
        coalesce(sum(rv.points) filter (where rv.player_visit_in_leg <= 3), 0) as first9_points,
        coalesce(sum(rv.darts_used) filter (where rv.player_visit_in_leg <= 3), 0) as first9_darts,
        coalesce(sum(rv.points) filter (where rv.score_before > 170), 0) as scoring_points,
        coalesce(sum(rv.darts_used) filter (where rv.score_before > 170), 0) as scoring_darts,
        count(*) filter (where rv.score_before > 170) as scoring_visits,
        count(*) filter (where rv.score_before > 170 and rv.points >= 100) as ton_plus_visits,
        coalesce(sum(rv.double_attempts), 0) as total_double_attempts,
        count(*) filter (where rv.double_attempts > 0) as functional_double_visits,
        count(*) filter (where rv.is_checkout and rv.double_attempts > 0) as functional_checkouts,
        count(*) filter (where rv.is_checkout) as total_checkouts,
        count(*) filter (where rv.double_attempts > 0 and rv.opp_score_before <= 50) as pressure_visits,
        count(*) filter (where rv.is_checkout and rv.double_attempts > 0 and rv.opp_score_before <= 50) as pressure_checkouts,
        count(*) filter (where rv.double_attempts > 0 and rv.opp_missed_double_prev_visit) as punish_visits,
        count(*) filter (where rv.is_checkout and rv.double_attempts > 0 and rv.opp_missed_double_prev_visit) as punish_checkouts,
        avg(rv.wpa) as mean_wpa
    from public.players p
    left join ranked_visits rv on rv.player_id = p.id
    group by p.id, p.name, p.is_bot
)
select
    a.player_id,
    a.player_name,
    a.is_bot,
    a.total_visits,
    a.total_darts,
    case when a.total_darts > 0 then round((3.0 * a.total_points / a.total_darts)::numeric, 2) else null end as three_dart_avg,
    case when a.first9_darts > 0 then round((3.0 * a.first9_points / a.first9_darts)::numeric, 2) else null end as first_9_avg,
    case when a.scoring_darts > 0 then round((3.0 * a.scoring_points / a.scoring_darts)::numeric, 2) else null end as unpressured_scoring_avg,
    case when a.scoring_visits > 0 then round((a.ton_plus_visits::double precision / a.scoring_visits)::numeric, 4) else null end as ton_plus_rate,
    a.total_checkouts,
    a.total_double_attempts,
    case when a.total_double_attempts > 0 then round((a.total_checkouts::double precision / a.total_double_attempts)::numeric, 4) else null end as classical_double_pct,
    a.functional_double_visits,
    case when a.functional_double_visits > 0 then round((a.functional_checkouts::double precision / a.functional_double_visits)::numeric, 4) else null end as functional_double_pct,
    -- Empirical-Bayes posterior mean with Beta(alpha_0 = 6.0, beta_0 = 9.0) prior
    round(((a.functional_checkouts + 6.0) / (a.functional_double_visits + 15.0))::numeric, 4) as functional_double_eb_pct,
    round(w.ci_low::numeric, 4) as functional_double_ci_low,
    round(w.ci_high::numeric, 4) as functional_double_ci_high,
    a.pressure_visits,
    case when a.pressure_visits > 0 then round((a.pressure_checkouts::double precision / a.pressure_visits)::numeric, 4) else null end as pressure_checkout_pct,
    a.punish_visits,
    case when a.punish_visits > 0 then round((a.punish_checkouts::double precision / a.punish_visits)::numeric, 4) else null end as punish_checkout_pct,
    round(a.mean_wpa::numeric, 5) as mean_wpa
from agg a
cross join lateral public.wilson_ci(a.functional_checkouts, a.functional_double_visits) w;

-- ----------------------------------------------------------------------------
-- 3. Empirical Checkout Curve (Score 2..170) with Wilson 95% CI
-- ----------------------------------------------------------------------------
create or replace view public.v_checkout_empirical_curve
with (security_invoker = true) as
with grouped as (
    select
        score_before,
        count(*) as attempts,
        count(*) filter (where is_checkout) as checkouts
    from public.visits
    where score_before between 2 and 170
    group by score_before
)
select
    g.score_before,
    g.attempts,
    g.checkouts,
    round((g.checkouts::double precision / nullif(g.attempts, 0))::numeric, 4) as empirical_checkout_rate,
    round(w.ci_low::numeric, 4) as ci_low,
    round(w.ci_high::numeric, 4) as ci_high
from grouped g
cross join lateral public.wilson_ci(g.checkouts, g.attempts) w
order by g.score_before;

-- ----------------------------------------------------------------------------
-- 4. Transactional RPC: Record a Visit (+ Optional Stage-3/4 Darts)
--    Validates bust/checkout semantics, computes opponent missed-double context,
--    and atomically updates leg & match state upon checkout.
-- ----------------------------------------------------------------------------
create or replace function public.rpc_record_visit(
    p_match_id uuid,
    p_leg_id uuid,
    p_player_id uuid,
    p_opponent_id uuid,
    p_score_before int,
    p_points int,
    p_opp_score_before int,
    p_darts_used smallint,
    p_double_attempts smallint default 0,
    p_is_bust boolean default false,
    p_win_prob_before numeric default null,
    p_win_prob_after numeric default null,
    p_darts jsonb default '[]'::jsonb
)
returns uuid
language plpgsql
security invoker
as $$
declare
    v_match public.matches%rowtype;
    v_leg public.legs%rowtype;
    v_next_visit_number int;
    v_prev_visit public.visits%rowtype;
    v_opp_missed_prev boolean := false;
    v_opp_da_prev smallint := 0;
    v_effective_points int;
    v_score_after int;
    v_is_checkout boolean := false;
    v_visit_id uuid;
    v_dart jsonb;
    v_darts_winner int;
    v_p1_legs int;
    v_p2_legs int;
    v_match_winner uuid := null;
    v_match_status text := 'active';
begin
    select * into v_match from public.matches where id = p_match_id for update;
    if not found then
        raise exception 'Match % not found', p_match_id;
    end if;

    select * into v_leg from public.legs where id = p_leg_id and match_id = p_match_id for update;
    if not found then
        raise exception 'Leg % not found in match %', p_leg_id, p_match_id;
    end if;

    select coalesce(max(visit_number), 0) + 1
    into v_next_visit_number
    from public.visits
    where leg_id = p_leg_id;

    -- Inspect immediately preceding visit by opponent for Punish-Checkout context
    select * into v_prev_visit
    from public.visits
    where leg_id = p_leg_id
    order by visit_number desc
    limit 1;

    if found and v_prev_visit.player_id = p_opponent_id and not v_prev_visit.is_checkout and v_prev_visit.double_attempts > 0 then
        v_opp_missed_prev := true;
        v_opp_da_prev := v_prev_visit.double_attempts;
    end if;

    if p_is_bust then
        v_effective_points := 0;
        v_score_after := p_score_before;
    else
        v_effective_points := p_points;
        v_score_after := p_score_before - p_points;
        if v_score_after < 0 or (v_match.out_rule = 'double_out' and v_score_after = 1) then
            raise exception 'Invalid non-bust score transition: % - % = %', p_score_before, p_points, v_score_after;
        end if;
        v_is_checkout := (v_score_after = 0);
    end if;

    insert into public.visits (
        match_id,
        leg_id,
        leg_number,
        visit_number,
        player_id,
        opponent_id,
        score_before,
        points,
        score_after,
        opp_score_before,
        darts_used,
        double_attempts,
        is_checkout,
        is_bust,
        is_deciding_leg,
        opp_missed_double_prev_visit,
        opp_double_attempts_prev_visit,
        win_prob_before,
        win_prob_after
    )
    values (
        p_match_id,
        p_leg_id,
        v_leg.leg_number,
        v_next_visit_number,
        p_player_id,
        p_opponent_id,
        p_score_before,
        v_effective_points,
        v_score_after,
        p_opp_score_before,
        p_darts_used,
        p_double_attempts,
        v_is_checkout,
        p_is_bust,
        v_leg.is_deciding_leg,
        v_opp_missed_prev,
        v_opp_da_prev,
        p_win_prob_before,
        p_win_prob_after
    )
    returning id into v_visit_id;

    -- Persist optional Stage-3/4 dart rows
    if p_darts is not null and jsonb_typeof(p_darts) = 'array' then
        for v_dart in select * from jsonb_array_elements(p_darts)
        loop
            insert into public.darts (
                visit_id,
                dart_in_visit,
                target_segment,
                hit_segment,
                multiplier,
                value,
                is_double_attempt,
                is_checkout_dart,
                x_mm,
                y_mm
            )
            values (
                v_visit_id,
                (v_dart->>'dart_in_visit')::smallint,
                v_dart->>'target_segment',
                v_dart->>'hit_segment',
                (v_dart->>'multiplier')::smallint,
                (v_dart->>'value')::smallint,
                coalesce((v_dart->>'is_double_attempt')::boolean, false),
                coalesce((v_dart->>'is_checkout_dart')::boolean, false),
                (v_dart->>'x_mm')::double precision,
                (v_dart->>'y_mm')::double precision
            );
        end loop;
    end if;

    -- Update leg and match totals if checkout occurred
    if v_is_checkout then
        select coalesce(sum(darts_used), 0)
        into v_darts_winner
        from public.visits
        where leg_id = p_leg_id and player_id = p_player_id;

        update public.legs
        set winner_id = p_player_id,
            darts_thrown_winner = v_darts_winner
        where id = p_leg_id;

        v_p1_legs := v_match.player1_legs + case when p_player_id = v_match.player1_id then 1 else 0 end;
        v_p2_legs := v_match.player2_legs + case when p_player_id = v_match.player2_id then 1 else 0 end;

        if v_p1_legs >= v_match.target_legs then
            v_match_winner := v_match.player1_id;
            v_match_status := 'completed';
        elsif v_p2_legs >= v_match.target_legs then
            v_match_winner := v_match.player2_id;
            v_match_status := 'completed';
        end if;

        update public.matches
        set player1_legs = v_p1_legs,
            player2_legs = v_p2_legs,
            winner_id = v_match_winner,
            status = v_match_status
        where id = p_match_id;
    end if;

    return v_visit_id;
end;
$$;
