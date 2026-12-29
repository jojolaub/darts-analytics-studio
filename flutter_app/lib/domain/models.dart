/// Immutable domain models mirroring the 4-stage Supabase schema
/// (Matches -> Legs -> Visits -> Darts) plus statistical summaries.
library;

enum GameMode {
  x501(501, '501'),
  x301(301, '301');

  const GameMode(this.startingScore, this.dbValue);
  final int startingScore;
  final String dbValue;
}

enum OutRule {
  doubleOut('double_out', 'Double Out'),
  straightOut('straight_out', 'Straight Out');

  const OutRule(this.dbValue, this.label);
  final String dbValue;
  final String label;
}

class PlayerProfile {
  const PlayerProfile({
    required this.id,
    required this.name,
    this.isBot = false,
    this.botTargetAvg,
  });

  final String id;
  final String name;
  final bool isBot;
  final double? botTargetAvg;
}

class MatchConfig {
  const MatchConfig({
    required this.player1,
    required this.player2,
    this.gameMode = GameMode.x501,
    this.outRule = OutRule.doubleOut,
    this.targetLegs = 3,
    this.tournament = 'Local Match',
  });

  final PlayerProfile player1;
  final PlayerProfile player2;
  final GameMode gameMode;
  final OutRule outRule;
  final int targetLegs;
  final String tournament;

  int get maxLegs => 2 * targetLegs - 1;
}

class DartThrow {
  const DartThrow({
    required this.dartInVisit,
    required this.hitSegment,
    required this.multiplier,
    required this.value,
    this.targetSegment,
    this.isDoubleAttempt = false,
    this.isCheckoutDart = false,
    this.xMm,
    this.yMm,
  });

  final int dartInVisit; // 1, 2, or 3
  final String? targetSegment;
  final String hitSegment;
  final int multiplier; // 0, 1, 2, 3
  final int value; // 0..20, 25
  final bool isDoubleAttempt;
  final bool isCheckoutDart;
  final double? xMm;
  final double? yMm;

  int get points => multiplier * value;
  bool get isDouble => multiplier == 2;

  Map<String, dynamic> toJson() => {
        'dart_in_visit': dartInVisit,
        'target_segment': targetSegment,
        'hit_segment': hitSegment,
        'multiplier': multiplier,
        'value': value,
        'is_double_attempt': isDoubleAttempt,
        'is_checkout_dart': isCheckoutDart,
        'x_mm': xMm,
        'y_mm': yMm,
      };
}

class VisitEntry {
  const VisitEntry({
    required this.legNumber,
    required this.visitNumber,
    required this.playerId,
    required this.opponentId,
    required this.scoreBefore,
    required this.points,
    required this.scoreAfter,
    required this.oppScoreBefore,
    required this.dartsUsed,
    required this.doubleAttempts,
    required this.isCheckout,
    required this.isBust,
    required this.isDecidingLeg,
    required this.oppMissedDoublePrevVisit,
    required this.oppDoubleAttemptsPrevVisit,
    required this.winProbBefore,
    required this.winProbAfter,
    this.darts = const [],
  });

  final int legNumber;
  final int visitNumber;
  final String playerId;
  final String opponentId;
  final int scoreBefore;
  final int points;
  final int scoreAfter;
  final int oppScoreBefore;
  final int dartsUsed;
  final int doubleAttempts;
  final bool isCheckout;
  final bool isBust;
  final bool isDecidingLeg;
  final bool oppMissedDoublePrevVisit;
  final int oppDoubleAttemptsPrevVisit;
  final double winProbBefore;
  final double winProbAfter;
  final List<DartThrow> darts;

  double get wpa => winProbAfter - winProbBefore;
}

class ConfidenceInterval {
  const ConfidenceInterval(this.low, this.high);
  final double low;
  final double high;
}

class PlayerAnalyticsSummary {
  const PlayerAnalyticsSummary({
    required this.playerId,
    required this.playerName,
    required this.totalVisits,
    required this.totalDarts,
    required this.threeDartAvg,
    required this.first9Avg,
    required this.unpressuredScoringAvg,
    required this.classicalDoublePct,
    required this.functionalDoublePct,
    required this.functionalDoubleEbPct,
    required this.functionalDoubleCi,
    required this.pressureCheckoutPct,
    required this.punishCheckoutPct,
    required this.meanWpa,
    required this.functionalDoubleVisits,
    required this.functionalCheckouts,
    required this.pressureVisits,
    required this.punishVisits,
  });

  final String playerId;
  final String playerName;
  final int totalVisits;
  final int totalDarts;
  final double? threeDartAvg;
  final double? first9Avg;
  final double? unpressuredScoringAvg;
  final double? classicalDoublePct;
  final double? functionalDoublePct;
  final double functionalDoubleEbPct;
  final ConfidenceInterval? functionalDoubleCi;
  final double? pressureCheckoutPct;
  final double? punishCheckoutPct;
  final double? meanWpa;
  final int functionalDoubleVisits;
  final int functionalCheckouts;
  final int pressureVisits;
  final int punishVisits;
}
