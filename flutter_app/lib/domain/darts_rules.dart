/// Deterministic Darts 501/301 state-transition rules, double-attempt inference,
/// bogey-number classification, and optimal checkout route suggestions.
library;

import 'models.dart';

/// Impossible 3-dart Double-Out checkouts <= 170.
const Set<int> bogeyNumbers = {169, 168, 166, 165, 163, 162, 159};

/// Impossible 1-dart Double-Out checkouts (anything not in {50} U {2k : 1..20}).
bool isOneDartDoubleFinish(int score) {
  if (score == 50) return true;
  return score >= 2 && score <= 40 && score.isEven;
}

/// Whether [score] can be checked out within [dartsRemaining] (1..3).
bool isCheckoutPossible(
  int score, {
  OutRule outRule = OutRule.doubleOut,
  int dartsRemaining = 3,
}) {
  if (score < 1 || dartsRemaining < 1) return false;
  if (outRule == OutRule.straightOut) {
    return score <= 60 * dartsRemaining;
  }
  if (score < 2 || score > 170) return false;
  if (dartsRemaining == 1) return isOneDartDoubleFinish(score);
  if (dartsRemaining == 2) {
    if (score > 110) return false;
    const Set<int> twoDartBogeys = {99, 102, 103, 105, 106, 108, 109};
    return !twoDartBogeys.contains(score);
  }
  return !bogeyNumbers.contains(score);
}

class VisitEvaluation {
  const VisitEvaluation({
    required this.scoreBefore,
    required this.points,
    required this.scoreAfter,
    required this.dartsUsed,
    required this.doubleAttempts,
    required this.isCheckout,
    required this.isBust,
    required this.darts,
  });

  final int scoreBefore;
  final int points;
  final int scoreAfter;
  final int dartsUsed;
  final int doubleAttempts;
  final bool isCheckout;
  final bool isBust;
  final List<DartThrow> darts;
}

/// Evaluates a Stage-3 sequence of 1..3 [rawDarts] from [scoreBefore].
///
/// Enforces exact state-transition semantics:
/// - Tracks exact `isDoubleAttempt` per dart (in Double-Out, a dart thrown when
///   remaining score is a 1-dart double finish counts as a double attempt).
/// - Stops immediately on checkout or bust (remaining score < 0, == 1 in
///   Double-Out, or == 0 without a finishing double in Double-Out).
VisitEvaluation evaluateDartsVisit({
  required int scoreBefore,
  required List<DartThrow> rawDarts,
  OutRule outRule = OutRule.doubleOut,
}) {
  if (rawDarts.isEmpty || rawDarts.length > 3) {
    throw ArgumentError('A visit must contain between 1 and 3 darts.');
  }

  int currentScore = scoreBefore;
  int doubleAttempts = 0;
  final List<DartThrow> annotated = [];

  for (int i = 0; i < rawDarts.length; i++) {
    final d = rawDarts[i];
    final bool wasOnDouble = outRule == OutRule.doubleOut
        ? isOneDartDoubleFinish(currentScore)
        : currentScore <= 60;
    if (wasOnDouble) {
      doubleAttempts++;
    }

    final int nextScore = currentScore - d.points;
    final bool bust = nextScore < 0 ||
        (outRule == OutRule.doubleOut && nextScore == 1) ||
        (outRule == OutRule.doubleOut && nextScore == 0 && !d.isDouble);

    if (bust) {
      annotated.add(
        DartThrow(
          dartInVisit: i + 1,
          targetSegment: d.targetSegment,
          hitSegment: d.hitSegment,
          multiplier: d.multiplier,
          value: d.value,
          isDoubleAttempt: wasOnDouble,
          isCheckoutDart: false,
          xMm: d.xMm,
          yMm: d.yMm,
        ),
      );
      return VisitEvaluation(
        scoreBefore: scoreBefore,
        points: 0,
        scoreAfter: scoreBefore,
        dartsUsed: i + 1,
        doubleAttempts: doubleAttempts,
        isCheckout: false,
        isBust: true,
        darts: annotated,
      );
    }

    final bool checkout = nextScore == 0;
    annotated.add(
      DartThrow(
        dartInVisit: i + 1,
        targetSegment: d.targetSegment,
        hitSegment: d.hitSegment,
        multiplier: d.multiplier,
        value: d.value,
        isDoubleAttempt: wasOnDouble,
        isCheckoutDart: checkout,
        xMm: d.xMm,
        yMm: d.yMm,
      ),
    );

    currentScore = nextScore;
    if (checkout) {
      return VisitEvaluation(
        scoreBefore: scoreBefore,
        points: scoreBefore,
        scoreAfter: 0,
        dartsUsed: i + 1,
        doubleAttempts: doubleAttempts,
        isCheckout: true,
        isBust: false,
        darts: annotated,
      );
    }
  }

  return VisitEvaluation(
    scoreBefore: scoreBefore,
    points: scoreBefore - currentScore,
    scoreAfter: currentScore,
    dartsUsed: annotated.length,
    doubleAttempts: doubleAttempts,
    isCheckout: false,
    isBust: false,
    darts: annotated,
  );
}

/// Evaluates a Stage-2 quick-entry visit by total [points] (0..180).
VisitEvaluation evaluateQuickVisit({
  required int scoreBefore,
  required int points,
  int dartsUsed = 3,
  int doubleAttempts = 0,
  OutRule outRule = OutRule.doubleOut,
}) {
  if (points < 0 || points > 180) {
    throw ArgumentError('Visit points must be in [0, 180].');
  }
  final int nextScore = scoreBefore - points;
  final bool impossibleCheckout = nextScore == 0 &&
      outRule == OutRule.doubleOut &&
      !isCheckoutPossible(scoreBefore, outRule: outRule, dartsRemaining: dartsUsed);
  final bool bust = nextScore < 0 ||
      (outRule == OutRule.doubleOut && nextScore == 1) ||
      impossibleCheckout;

  if (bust) {
    return VisitEvaluation(
      scoreBefore: scoreBefore,
      points: 0,
      scoreAfter: scoreBefore,
      dartsUsed: dartsUsed.clamp(1, 3),
      doubleAttempts: doubleAttempts.clamp(0, 3),
      isCheckout: false,
      isBust: true,
      darts: const [],
    );
  }

  final bool isCheckout = nextScore == 0;
  final int resolvedDoubleAttempts = isCheckout
      ? (doubleAttempts < 1 ? 1 : doubleAttempts.clamp(1, 3))
      : doubleAttempts.clamp(0, 3);

  return VisitEvaluation(
    scoreBefore: scoreBefore,
    points: points,
    scoreAfter: nextScore,
    dartsUsed: dartsUsed.clamp(1, 3),
    doubleAttempts: resolvedDoubleAttempts,
    isCheckout: isCheckout,
    isBust: false,
    darts: const [],
  );
}

/// Formats a dart segment label (e.g. `T20`, `D16`, `S5`, `DB`, `SB`, `MISS`).
String formatSegment(int multiplier, int value) {
  if (multiplier == 0 || value == 0) return 'MISS';
  if (value == 25) return multiplier == 2 ? 'DB' : 'SB';
  return switch (multiplier) {
    3 => 'T$value',
    2 => 'D$value',
    _ => 'S$value',
  };
}

/// Standard PDC optimal Double-Out checkout routes for scores 2..170.
String? optimalCheckoutRoute(int score, {OutRule outRule = OutRule.doubleOut}) {
  if (outRule == OutRule.straightOut) {
    if (score <= 0 || score > 180) return null;
    if (score <= 20) return 'S$score';
    if (score == 25) return 'SB';
    if (score == 50) return 'DB';
    if (score <= 60 && score % 3 == 0) return 'T${score ~/ 3}';
    if (score <= 40 && score.isEven) return 'D${score ~/ 2}';
    return null;
  }

  if (score < 2 || score > 170 || bogeyNumbers.contains(score)) return null;
  if (score == 50) return 'DB';
  if (score <= 40 && score.isEven) return 'D${score ~/ 2}';

  const Map<int, String> routes = {
    170: 'T20 • T20 • DB',
    167: 'T20 • T19 • DB',
    164: 'T20 • T18 • DB',
    161: 'T20 • T17 • DB',
    160: 'T20 • T20 • D20',
    158: 'T20 • T20 • D19',
    157: 'T20 • T19 • D20',
    156: 'T20 • T20 • D18',
    155: 'T20 • T19 • D19',
    154: 'T20 • T18 • D20',
    153: 'T20 • T19 • D18',
    152: 'T20 • T20 • D16',
    151: 'T20 • T17 • D20',
    150: 'T20 • T18 • D18',
    149: 'T20 • T19 • D16',
    148: 'T20 • T16 • D20',
    147: 'T20 • T17 • D18',
    146: 'T20 • T18 • D16',
    145: 'T20 • T15 • D20',
    144: 'T20 • T20 • D12',
    143: 'T20 • T17 • D16',
    142: 'T20 • T14 • D20',
    141: 'T20 • T19 • D12',
    140: 'T20 • T20 • D10',
    139: 'T19 • T14 • D20',
    138: 'T20 • T18 • D12',
    137: 'T19 • T16 • D16',
    136: 'T20 • T20 • D8',
    135: 'DB • T15 • D20',
    134: 'T20 • T14 • D16',
    133: 'T20 • T19 • D8',
    132: 'DB • DB • D16',
    131: 'T20 • T13 • D16',
    130: 'T20 • T20 • D5',
    129: 'T19 • T16 • D12',
    128: 'T18 • T14 • D16',
    127: 'T20 • T17 • D8',
    126: 'T19 • T19 • D6',
    125: 'SB • T20 • D20',
    124: 'T20 • T16 • D8',
    123: 'T19 • T16 • D9',
    122: 'T18 • T20 • D4',
    121: 'T20 • T11 • D14',
    120: 'T20 • S20 • D20',
    119: 'T19 • T12 • D13',
    118: 'T20 • S18 • D20',
    117: 'T20 • S17 • D20',
    116: 'T20 • S16 • D20',
    115: 'T20 • S15 • D20',
    114: 'T20 • S14 • D20',
    113: 'T20 • S13 • D20',
    112: 'T20 • S12 • D20',
    111: 'T20 • S19 • D16',
    110: 'T20 • S18 • D16',
    109: 'T20 • S17 • D16',
    108: 'T20 • S16 • D16',
    107: 'T19 • S18 • D16',
    106: 'T20 • S14 • D16',
    105: 'T20 • S13 • D16',
    104: 'T18 • S18 • D16',
    103: 'T19 • S10 • D18',
    102: 'T20 • S10 • D16',
    101: 'T20 • S9 • D16',
    100: 'T20 • D20',
    99: 'T19 • S10 • D16',
    98: 'T20 • D19',
    97: 'T19 • D20',
    96: 'T20 • D18',
    95: 'T19 • D19',
    94: 'T18 • D20',
    93: 'T19 • D18',
    92: 'T20 • D16',
    91: 'T17 • D20',
    90: 'T18 • D18',
    89: 'T19 • D16',
    88: 'T16 • D20',
    87: 'T17 • D18',
    86: 'T18 • D16',
    85: 'T15 • D20',
    84: 'T20 • D12',
    83: 'T17 • D16',
    82: 'DB • D16',
    81: 'T19 • D12',
    80: 'T20 • D10',
    79: 'T19 • D11',
    78: 'T18 • D12',
    77: 'T19 • D10',
    76: 'T20 • D8',
    75: 'T17 • D12',
    74: 'T14 • D16',
    73: 'T19 • D8',
    72: 'T16 • D12',
    71: 'T13 • D16',
    70: 'T18 • D8',
    69: 'T19 • D6',
    68: 'T20 • D4',
    67: 'T17 • D8',
    66: 'T10 • D18',
    65: 'SB • D20',
    64: 'T16 • D8',
    63: 'T13 • D12',
    62: 'T10 • D16',
    61: 'SB • D18',
    60: 'S20 • D20',
    59: 'S19 • D20',
    58: 'S18 • D20',
    57: 'S17 • D20',
    56: 'S16 • D20',
    55: 'S15 • D20',
    54: 'S14 • D20',
    53: 'S13 • D20',
    52: 'S20 • D16',
    51: 'S19 • D16',
    49: 'S17 • D16',
    48: 'S16 • D16',
    47: 'S15 • D16',
    46: 'S14 • D16',
    45: 'S13 • D16',
    44: 'S12 • D16',
    43: 'S11 • D16',
    42: 'S10 • D16',
    41: 'S9 • D16',
  };

  if (routes.containsKey(score)) return routes[score];

  // Odd scores 3..39 -> single to leave highest power-of-2 double (D16/D8/D4/D2/D1)
  if (score < 40 && score.isOdd) {
    final int s = score - 1;
    if (s >= 32) return 'S${score - 32} • D16';
    if (s >= 16) return 'S${score - 16} • D8';
    if (s >= 8) return 'S${score - 8} • D4';
    if (s >= 4) return 'S${score - 4} • D2';
    return 'S1 • D1';
  }
  return null;
}
