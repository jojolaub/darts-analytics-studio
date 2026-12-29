/// Absorbing Discrete-Time Markov Chain (Dynamic Programming) Leg Win-Probability
/// Engine, Empirical-Bayes Shrinkage, Wilson Score Intervals, and Calibrated Bot.
///
/// Mathematical Formulation:
/// For a player parameterized by 3-dart scoring mean `mu` and single-dart double
/// hit probability `pDouble`, let `K_s` denote the random number of visits needed
/// to reach the absorbing state `s = 0` from score `s in {2..501}`.
///
/// Backward DP computes the exact PMF `f_s(k) = P(K_s = k)` for `k = 1..K_max`
/// from the visit-transition kernel `P(S' | S = s)`.
///
/// For two independent players at `(sA, sB)` with Player A at the oche:
///   P(Win_A | sA, sB, turn=A) = P(K_A <= K_B) = sum_k f_{sA}(k) * (1 - F_{sB}(k - 1))
/// and when Player B is at the oche:
///   P(Win_A | sA, sB, turn=B) = P(K_A < K_B)  = sum_k f_{sA}(k) * (1 - F_{sB}(k))
/// where `F_s(k) = sum_{j=1}^k f_s(j)` is the CDF of `K_s`.
library;

import 'dart:math' as math;

import 'darts_rules.dart';
import 'models.dart';

/// Exact Wilson score confidence interval for binomial proportion `k / n`.
ConfidenceInterval? wilsonConfidenceInterval(
  int successes,
  int trials, {
  double z = 1.95996398454,
}) {
  if (trials <= 0) return null;
  final double n = trials.toDouble();
  final double p = successes.clamp(0, trials) / n;
  final double z2 = z * z;
  final double denom = 1.0 + z2 / n;
  final double center = (p + z2 / (2.0 * n)) / denom;
  final double margin =
      (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom;
  return ConfidenceInterval(
    (center - margin).clamp(0.0, 1.0),
    (center + margin).clamp(0.0, 1.0),
  );
}

/// Empirical-Bayes posterior mean under conjugate Beta(alpha0, beta0) prior.
/// Default Beta(6, 9) corresponds to prior mean 0.40 with effective sample size 15.
double empiricalBayesBetaBinomial(
  int successes,
  int trials, {
  double alpha0 = 6.0,
  double beta0 = 9.0,
}) {
  return (successes + alpha0) / (trials + alpha0 + beta0);
}

/// Calibrated single-player Markov visit-count PMF table `f_s(k) = P(K_s = k)`.
class SinglePlayerMarkovTable {
  SinglePlayerMarkovTable._({
    required this.targetAvg,
    required this.pDouble,
    required this.maxVisits,
    required this.pmf,
    required this.cdf,
    required this.expectedVisits,
  });

  final double targetAvg;
  final double pDouble;
  final int maxVisits;
  final List<List<double>> pmf; // [score][k], k in 0..maxVisits
  final List<List<double>> cdf; // [score][k]
  final List<double> expectedVisits; // E[K_s]

  /// Constructs and solves the backward DP table in O(501 * maxVisits).
  factory SinglePlayerMarkovTable.solve({
    required double targetAvg,
    double? pDoubleOverride,
    int maxVisits = 35,
  }) {
    final double mu = targetAvg.clamp(25.0, 130.0);
    // Empirical PDC calibration: 3DA = 60 -> pD ~ 0.18, 3DA = 95 -> pD ~ 0.38
    final double pD =
        (pDoubleOverride ?? (0.06 + 0.0033 * mu)).clamp(0.10, 0.58);

    final List<List<double>> pmf = List.generate(
      502,
      (_) => List<double>.filled(maxVisits + 1, 0.0),
    );
    final List<List<double>> cdf = List.generate(
      502,
      (_) => List<double>.filled(maxVisits + 1, 0.0),
    );
    final List<double> expV = List<double>.filled(502, 0.0);

    // Absorbing state s = 0 requires 0 additional visits.
    pmf[0][0] = 1.0;
    for (int k = 0; k <= maxVisits; k++) {
      cdf[0][k] = 1.0;
    }

    // Solve strictly bottom-up for s = 2..501 (s = 1 is unreachable in Double-Out).
    for (int s = 2; s <= 501; s++) {
      final _TransitionDist trans = _visitTransitionKernel(s, mu, pD);
      final double stayProb = trans.stayProb.clamp(0.0, 0.95);
      final double invOneMinusStay = 1.0 / (1.0 - stayProb);

      // Exact geometric-mixture recursion for self-loop (stay at s):
      // f_s(k) = stayProb * f_s(k-1) + sum_{s' < s} P(s -> s') * f_{s'}(k-1)
      for (int k = 1; k <= maxVisits; k++) {
        double prob = stayProb * pmf[s][k - 1];
        for (final entry in trans.lowerTargets) {
          prob += entry.prob * pmf[entry.nextScore][k - 1];
        }
        pmf[s][k] = prob;
      }

      // Normalize tail mass into maxVisits so distribution sums to 1.
      double running = 0.0;
      for (int k = 1; k <= maxVisits; k++) {
        running += pmf[s][k];
        cdf[s][k] = running.clamp(0.0, 1.0);
      }
      if (running < 1.0) {
        pmf[s][maxVisits] += (1.0 - running);
        cdf[s][maxVisits] = 1.0;
      }

      // Exact expected visits E[K_s] = (1 + sum_{s'<s} P(s->s') E[K_{s'}]) / (1 - stayProb)
      double rhs = 1.0;
      for (final entry in trans.lowerTargets) {
        rhs += entry.prob * expV[entry.nextScore];
      }
      expV[s] = rhs * invOneMinusStay;
    }

    return SinglePlayerMarkovTable._(
      targetAvg: mu,
      pDouble: pD,
      maxVisits: maxVisits,
      pmf: pmf,
      cdf: cdf,
      expectedVisits: expV,
    );
  }

  /// Empirical visit-level checkout probability from score `s` in 2..170.
  static double visitCheckoutProbability(int s, double pD) {
    if (s < 2 || s > 170 || bogeyNumbers.contains(s)) return 0.0;
    // 1-dart double finish (3 darts at double): 1 - (1 - pD)^3
    if (isOneDartDoubleFinish(s)) {
      final double effectivePd = s == 50 ? pD * 0.72 : pD;
      return (1.0 - math.pow(1.0 - effectivePd, 3).toDouble()).clamp(0.02, 0.96);
    }
    // Single + Double (41..60, odd < 40): ~2 darts at double after setup
    if (s <= 60) {
      final double setupHit = (0.72 + 0.45 * pD).clamp(0.65, 0.96);
      final double twoDartDouble = 1.0 - math.pow(1.0 - pD, 2).toDouble();
      return (setupHit * twoDartDouble).clamp(0.02, 0.90);
    }
    // 2-dart finish with Treble + Double (61..100)
    if (s <= 100) {
      final double trebleHit = (0.30 + 0.85 * pD).clamp(0.18, 0.78);
      return (trebleHit * (1.0 - math.pow(1.0 - pD, 1.4).toDouble()))
          .clamp(0.01, 0.65);
    }
    // 3-dart high finish (101..170): requires treble(s) + 1 dart at double
    final double difficulty = ((s - 100) / 70.0).clamp(0.0, 1.0);
    final double base = (0.28 * (1.0 - 0.78 * difficulty)) * (pD / 0.38);
    return base.clamp(0.005, 0.35);
  }

  static _TransitionDist _visitTransitionKernel(int s, double mu, double pD) {
    final List<_TargetProb> targets = [];
    double stayProb = 0.0;

    if (s <= 170) {
      final double pCo = visitCheckoutProbability(s, pD);
      if (pCo > 0) {
        targets.add(_TargetProb(0, pCo));
      }
      final double pRem = 1.0 - pCo;

      if (s <= 40 && s.isEven) {
        // Missed double: either stays on same double, splits to s/2, or busts
        final int half = s ~/ 2;
        if (half >= 2 && half.isEven) {
          targets.add(_TargetProb(half, pRem * 0.45));
          stayProb += pRem * 0.55;
        } else {
          stayProb += pRem;
        }
      } else if (s <= 50) {
        // Setup to D16/D8 or bust/stay
        final int setupTarget = s > 32 ? 32 : (s > 16 ? 16 : 8);
        if (setupTarget < s) {
          targets.add(_TargetProb(setupTarget, pRem * 0.65));
          stayProb += pRem * 0.35;
        } else {
          stayProb += pRem;
        }
      } else {
        // 51..170 non-checkout: drops by ~0.75*mu towards a finishable double
        final int dropMid = (mu * 0.78).round().clamp(20, s - 2);
        final int dropLow = (mu * 0.45).round().clamp(10, s - 2);
        final int nextMid = _sanitizeNonBust(s - dropMid);
        final int nextLow = _sanitizeNonBust(s - dropLow);
        if (nextMid < s) {
          targets.add(_TargetProb(nextMid, pRem * 0.65));
        } else {
          stayProb += pRem * 0.65;
        }
        if (nextLow < s) {
          targets.add(_TargetProb(nextLow, pRem * 0.35));
        } else {
          stayProb += pRem * 0.35;
        }
      }
      return _TransitionDist(stayProb: stayProb, lowerTargets: targets);
    }

    // Scoring regime (s > 170): 3-point discrete scoring mixture matching mean `mu`
    // Weights: 0.25 low, 0.50 mid, 0.25 high (variance calibrated to PDC visits)
    final double spread = (0.36 * mu).clamp(14.0, 42.0);
    final int lowPts = (mu - spread).round().clamp(15, 180);
    final int midPts = mu.round().clamp(20, 180);
    final int highPts = (mu + spread).round().clamp(25, 180);

    final List<(int, double)> mix = [
      (lowPts, 0.25),
      (midPts, 0.50),
      (highPts, 0.25),
    ];

    for (final (pts, w) in mix) {
      final int next = s - pts;
      if (next >= 2) {
        targets.add(_TargetProb(next, w));
      } else {
        // Near 170 boundary: clamp to safe setup state 32
        targets.add(_TargetProb(32, w));
      }
    }
    return _TransitionDist(stayProb: 0.0, lowerTargets: targets);
  }

  static int _sanitizeNonBust(int candidate) {
    if (candidate <= 1) return 2;
    return candidate;
  }
}

class _TargetProb {
  const _TargetProb(this.nextScore, this.prob);
  final int nextScore;
  final double prob;
}

class _TransitionDist {
  const _TransitionDist({required this.stayProb, required this.lowerTargets});
  final double stayProb;
  final List<_TargetProb> lowerTargets;
}

/// Two-player Leg Win-Probability engine backed by exact PMF/CDF evaluation.
class MarkovLegWinModel {
  MarkovLegWinModel({
    double player1Avg = 70.0,
    double player2Avg = 70.0,
  })  : _table1 = SinglePlayerMarkovTable.solve(targetAvg: player1Avg),
        _table2 = SinglePlayerMarkovTable.solve(targetAvg: player2Avg);

  SinglePlayerMarkovTable _table1;
  SinglePlayerMarkovTable _table2;

  void updateAverages({
    required double player1Avg,
    required double player2Avg,
  }) {
    if ((player1Avg - _table1.targetAvg).abs() >= 2.0) {
      _table1 = SinglePlayerMarkovTable.solve(targetAvg: player1Avg);
    }
    if ((player2Avg - _table2.targetAvg).abs() >= 2.0) {
      _table2 = SinglePlayerMarkovTable.solve(targetAvg: player2Avg);
    }
  }

  double expectedVisitsToFinish({
    required int score,
    required bool forPlayer1,
  }) {
    final int s = score.clamp(0, 501);
    if (s == 1) return 1e9;
    return (forPlayer1 ? _table1 : _table2).expectedVisits[s];
  }

  /// Exact leg win probability for Player 1 given `(score1, score2, isPlayer1Turn)`.
  double winProbabilityPlayer1({
    required int score1,
    required int score2,
    required bool isPlayer1Turn,
  }) {
    if (score1 == 0) return 1.0;
    if (score2 == 0) return 0.0;
    final int s1 = score1.clamp(2, 501);
    final int s2 = score2.clamp(2, 501);
    final int maxK = _table1.maxVisits;

    double prob = 0.0;
    if (isPlayer1Turn) {
      // P(K1 <= K2) = sum_{k=1..maxK} f1(k) * (1 - F2(k - 1))
      for (int k = 1; k <= maxK; k++) {
        final double f1 = _table1.pmf[s1][k];
        final double surv2 = 1.0 - _table2.cdf[s2][k - 1];
        prob += f1 * surv2;
      }
    } else {
      // P(K1 < K2) = sum_{k=1..maxK} f1(k) * (1 - F2(k))
      for (int k = 1; k <= maxK; k++) {
        final double f1 = _table1.pmf[s1][k];
        final double surv2 = 1.0 - _table2.cdf[s2][k];
        prob += f1 * surv2;
      }
    }
    return prob.clamp(0.0, 1.0);
  }
}

/// Calibrated stochastic bot for solo play against realistic skill levels.
class StochasticDartsBot {
  StochasticDartsBot({
    required this.targetAvg,
    int? seed,
  }) : _rng = math.Random(seed);

  final double targetAvg;
  final math.Random _rng;

  /// Samples a realistic Stage-2 visit from [scoreBefore].
  VisitEvaluation sampleVisit({
    required int scoreBefore,
    OutRule outRule = OutRule.doubleOut,
  }) {
    final double pD = (0.06 + 0.0033 * targetAvg).clamp(0.10, 0.58);

    // Check if within checkout range
    if (scoreBefore <= 170 &&
        isCheckoutPossible(scoreBefore, outRule: outRule)) {
      final double pCo =
          SinglePlayerMarkovTable.visitCheckoutProbability(scoreBefore, pD);
      final bool checkedOut = _rng.nextDouble() < pCo;
      if (checkedOut) {
        final int dartsUsed = isOneDartDoubleFinish(scoreBefore)
            ? (_rng.nextInt(3) + 1)
            : (scoreBefore <= 100 ? (_rng.nextBool() ? 2 : 3) : 3);
        return evaluateQuickVisit(
          scoreBefore: scoreBefore,
          points: scoreBefore,
          dartsUsed: dartsUsed,
          doubleAttempts: isOneDartDoubleFinish(scoreBefore) ? dartsUsed : 1,
          outRule: outRule,
        );
      }

      // Missed checkout
      final int da = isOneDartDoubleFinish(scoreBefore)
          ? (_rng.nextInt(3) + 1)
          : (scoreBefore <= 60 ? 1 : 0);
      if (scoreBefore <= 40 && scoreBefore.isEven) {
        final bool split = _rng.nextDouble() < 0.45 && (scoreBefore ~/ 2) >= 2;
        final int pts = split ? (scoreBefore ~/ 2) : 0;
        return evaluateQuickVisit(
          scoreBefore: scoreBefore,
          points: pts,
          dartsUsed: 3,
          doubleAttempts: da,
          outRule: outRule,
        );
      }
      final int maxDrop = math.max(0, scoreBefore - 2);
      final int rawDrop = _sampleNormal(targetAvg * 0.72, targetAvg * 0.25)
          .round()
          .clamp(0, maxDrop);
      return evaluateQuickVisit(
        scoreBefore: scoreBefore,
        points: rawDrop,
        dartsUsed: 3,
        doubleAttempts: da,
        outRule: outRule,
      );
    }

    // Pure scoring visit (normal mixture clamped to valid dart visit scores)
    final double sigma = (0.34 * targetAvg).clamp(14.0, 38.0);
    int pts = _sampleNormal(targetAvg, sigma).round().clamp(0, 180);
    // Exclude impossible 3-dart totals (179, 178, 176, 175, 173, 172, 169, 166, 163)
    const Set<int> impossible3Dart = {179, 178, 176, 175, 173, 172, 169, 166, 163};
    while (impossible3Dart.contains(pts)) {
      pts--;
    }
    if (scoreBefore - pts == 1 && outRule == OutRule.doubleOut) {
      pts = math.max(0, pts - 1);
    }
    if (scoreBefore - pts < 0) {
      pts = math.max(0, scoreBefore - 32);
    }
    return evaluateQuickVisit(
      scoreBefore: scoreBefore,
      points: pts,
      dartsUsed: 3,
      doubleAttempts: 0,
      outRule: outRule,
    );
  }

  double _sampleNormal(double mean, double stdDev) {
    // Box-Muller transform
    final double u1 = (_rng.nextDouble()).clamp(1e-12, 1.0);
    final double u2 = _rng.nextDouble();
    final double z0 = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2);
    return mean + z0 * stdDev;
  }
}

/// Computes full advanced analytics from a list of visits for a given player.
PlayerAnalyticsSummary computePlayerAnalytics({
  required String playerId,
  required String playerName,
  required List<VisitEntry> allVisits,
}) {
  final List<VisitEntry> visits =
      allVisits.where((v) => v.playerId == playerId).toList();
  if (visits.isEmpty) {
    return PlayerAnalyticsSummary(
      playerId: playerId,
      playerName: playerName,
      totalVisits: 0,
      totalDarts: 0,
      threeDartAvg: null,
      first9Avg: null,
      unpressuredScoringAvg: null,
      classicalDoublePct: null,
      functionalDoublePct: null,
      functionalDoubleEbPct: empiricalBayesBetaBinomial(0, 0),
      functionalDoubleCi: null,
      pressureCheckoutPct: null,
      punishCheckoutPct: null,
      meanWpa: null,
      functionalDoubleVisits: 0,
      functionalCheckouts: 0,
      pressureVisits: 0,
      punishVisits: 0,
    );
  }

  int totalDarts = 0;
  int totalPoints = 0;
  int first9Darts = 0;
  int first9Points = 0;
  int scoringDarts = 0;
  int scoringPoints = 0;
  int totalDoubleAttempts = 0;
  int totalCheckouts = 0;
  int funcVisits = 0;
  int funcCheckouts = 0;
  int pressureVisits = 0;
  int pressureCheckouts = 0;
  int punishVisits = 0;
  int punishCheckouts = 0;
  double wpaSum = 0.0;

  final Map<int, int> legVisitCounter = {};

  for (final v in visits) {
    final int idxInLeg = (legVisitCounter[v.legNumber] ?? 0) + 1;
    legVisitCounter[v.legNumber] = idxInLeg;

    totalDarts += v.dartsUsed;
    totalPoints += v.points;
    wpaSum += v.wpa;

    if (idxInLeg <= 3) {
      first9Darts += v.dartsUsed;
      first9Points += v.points;
    }
    if (v.scoreBefore > 170) {
      scoringDarts += v.dartsUsed;
      scoringPoints += v.points;
    }
    totalDoubleAttempts += v.doubleAttempts;
    if (v.isCheckout) totalCheckouts++;

    if (v.doubleAttempts > 0) {
      funcVisits++;
      if (v.isCheckout) funcCheckouts++;
      if (v.oppScoreBefore <= 50) {
        pressureVisits++;
        if (v.isCheckout) pressureCheckouts++;
      }
      if (v.oppMissedDoublePrevVisit) {
        punishVisits++;
        if (v.isCheckout) punishCheckouts++;
      }
    }
  }

  return PlayerAnalyticsSummary(
    playerId: playerId,
    playerName: playerName,
    totalVisits: visits.length,
    totalDarts: totalDarts,
    threeDartAvg: totalDarts > 0 ? (3.0 * totalPoints / totalDarts) : null,
    first9Avg: first9Darts > 0 ? (3.0 * first9Points / first9Darts) : null,
    unpressuredScoringAvg:
        scoringDarts > 0 ? (3.0 * scoringPoints / scoringDarts) : null,
    classicalDoublePct: totalDoubleAttempts > 0
        ? totalCheckouts / totalDoubleAttempts
        : null,
    functionalDoublePct:
        funcVisits > 0 ? funcCheckouts / funcVisits : null,
    functionalDoubleEbPct:
        empiricalBayesBetaBinomial(funcCheckouts, funcVisits),
    functionalDoubleCi: wilsonConfidenceInterval(funcCheckouts, funcVisits),
    pressureCheckoutPct:
        pressureVisits > 0 ? pressureCheckouts / pressureVisits : null,
    punishCheckoutPct:
        punishVisits > 0 ? punishCheckouts / punishVisits : null,
    meanWpa: wpaSum / visits.length,
    functionalDoubleVisits: funcVisits,
    functionalCheckouts: funcCheckouts,
    pressureVisits: pressureVisits,
    punishVisits: punishVisits,
  );
}

/// Live Match Entertainment & Quality Score (MEQS 0–100) snapshot mirroring
/// `src/darts_stats/metrics/match_excitement.py` and `public.v_live_match_ranking`.
class LiveMeqsSnapshot {
  const LiveMeqsSnapshot({
    required this.parityAvg,
    required this.geiTotalSwing,
    required this.scoreTension,
    required this.scoreIntensity,
    required this.scoreQuality,
    required this.scoreHighlights,
    required this.meqsPureOnboard,
    required this.meqsMultiplicative,
    required this.count180s,
    required this.highFinishes100,
  });

  final double parityAvg;
  final double geiTotalSwing;
  final double scoreTension;
  final double scoreIntensity;
  final double scoreQuality;
  final double scoreHighlights;
  final double meqsPureOnboard;
  final double meqsMultiplicative;
  final int count180s;
  final int highFinishes100;
}

/// Computes live MEQS (0–100) from the visits of an ongoing or completed match.
LiveMeqsSnapshot computeLiveMeqs({
  required List<VisitEntry> visits,
  required String player1Id,
  required String player2Id,
  required int legs1,
  required int legs2,
  required int targetLegs,
}) {
  if (visits.isEmpty) {
    return const LiveMeqsSnapshot(
      parityAvg: 0,
      geiTotalSwing: 0,
      scoreTension: 0,
      scoreIntensity: 0,
      scoreQuality: 0,
      scoreHighlights: 0,
      meqsPureOnboard: 0,
      meqsMultiplicative: 0,
      count180s: 0,
      highFinishes100: 0,
    );
  }

  int p1Pts = 0, p1Darts = 0, p2Pts = 0, p2Darts = 0;
  double gei = 0.0;
  int count180s = 0;
  int highFinishes = 0;
  int clutchHighFinishes = 0;
  int thirdDartCo = 0;
  int totalCo = 0;
  int closeFinishVisits = 0;
  int finishZoneVisits = 0;

  final Set<int> legNums = {};
  final Map<int, Set<String>> legDoublePlayers = {};

  for (final v in visits) {
    legNums.add(v.legNumber);
    if (v.playerId == player1Id) {
      p1Pts += v.points;
      p1Darts += v.dartsUsed;
    } else if (v.playerId == player2Id) {
      p2Pts += v.points;
      p2Darts += v.dartsUsed;
    }
    gei += v.wpa.abs();
    if (v.points == 180) count180s++;
    if (v.isCheckout) {
      totalCo++;
      if (v.dartsUsed == 3) thirdDartCo++;
      if (v.scoreBefore >= 100) {
        highFinishes++;
        if (v.oppScoreBefore <= 80 || v.isDecidingLeg) clutchHighFinishes++;
      }
    }
    if (v.doubleAttempts > 0) {
      legDoublePlayers.putIfAbsent(v.legNumber, () => {}).add(v.playerId);
    }
    if (v.scoreBefore <= 170 || v.oppScoreBefore <= 170) {
      finishZoneVisits++;
      if (v.scoreBefore <= 170 &&
          v.oppScoreBefore <= 170 &&
          (v.scoreBefore - v.oppScoreBefore).abs() <= 60) {
        closeFinishVisits++;
      }
    }
  }

  final int legsPlayed = math.max(1, legNums.length);
  final int dualDoubleLegs =
      legDoublePlayers.values.where((s) => s.length >= 2).length;
  final double avg1 = p1Darts > 0 ? 3.0 * p1Pts / p1Darts : 0.0;
  final double avg2 = p2Darts > 0 ? 3.0 * p2Pts / p2Darts : 0.0;
  final double parityAvg =
      0.6 * math.min(avg1, avg2) + 0.4 * math.max(avg1, avg2);

  final double tension = (55.0 *
              (1.0 - (legs1 - legs2).abs() / math.max(targetLegs, 1)) +
          45.0 * math.min(1.0, gei / math.max(legsPlayed * 1.4, 1.0)))
      .clamp(0.0, 100.0);

  final double intensity = (45.0 * (dualDoubleLegs / legsPlayed) +
          35.0 * (closeFinishVisits / math.max(finishZoneVisits, 1)) +
          20.0 * (thirdDartCo / math.max(totalCo, 1)))
      .clamp(0.0, 100.0);

  final double quality = (75.0 * ((parityAvg - 55.0) / 50.0).clamp(0.0, 1.0) +
          25.0 * math.min(1.0, count180s / math.max(legsPlayed * 0.6, 1.0)))
      .clamp(0.0, 100.0);

  final double highlights = (40.0 *
              math.min(1.0, highFinishes / math.max(legsPlayed * 0.35, 1.0)) +
          25.0 * math.min(1.0, clutchHighFinishes.toDouble()))
      .clamp(0.0, 100.0);

  final double pureOnboard = ((0.35 * tension +
              0.20 * intensity +
              0.20 * quality +
              0.10 * highlights) /
          0.85)
      .clamp(0.0, 100.0);
  final double mult = math.sqrt(math.max(0.0, quality * tension));

  return LiveMeqsSnapshot(
    parityAvg: parityAvg,
    geiTotalSwing: gei,
    scoreTension: tension,
    scoreIntensity: intensity,
    scoreQuality: quality,
    scoreHighlights: highlights,
    meqsPureOnboard: pureOnboard,
    meqsMultiplicative: mult,
    count180s: count180s,
    highFinishes100: highFinishes,
  );
}
