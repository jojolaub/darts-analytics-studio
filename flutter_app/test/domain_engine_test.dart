import 'package:darts_cockpit/domain/darts_rules.dart';
import 'package:darts_cockpit/domain/markov_engine.dart';
import 'package:darts_cockpit/domain/models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('Darts rules & state transitions', () {
    test('detects bogey numbers and 1-dart double finishes', () {
      for (final b in [169, 168, 166, 165, 163, 162, 159]) {
        expect(isCheckoutPossible(b), isFalse);
        expect(optimalCheckoutRoute(b), isNull);
      }
      expect(isCheckoutPossible(170), isTrue);
      expect(optimalCheckoutRoute(170), equals('T20 • T20 • DB'));
      expect(isOneDartDoubleFinish(32), isTrue);
      expect(isOneDartDoubleFinish(50), isTrue);
      expect(isOneDartDoubleFinish(31), isFalse);
    });

    test('evaluates Stage-3 checkout with exact double-attempt count', () {
      final eval = evaluateDartsVisit(
        scoreBefore: 32,
        rawDarts: const [
          DartThrow(dartInVisit: 1, hitSegment: 'S16', multiplier: 1, value: 16),
          DartThrow(dartInVisit: 2, hitSegment: 'D8', multiplier: 2, value: 8),
        ],
      );
      expect(eval.isCheckout, isTrue);
      expect(eval.isBust, isFalse);
      expect(eval.scoreAfter, equals(0));
      expect(eval.dartsUsed, equals(2));
      expect(eval.doubleAttempts, equals(2));
      expect(eval.darts.last.isCheckoutDart, isTrue);
    });

    test('triggers bust on score 1 or finishing without double in Double-Out', () {
      final bustToOne = evaluateDartsVisit(
        scoreBefore: 17,
        rawDarts: const [
          DartThrow(dartInVisit: 1, hitSegment: 'S16', multiplier: 1, value: 16),
        ],
      );
      expect(bustToOne.isBust, isTrue);
      expect(bustToOne.scoreAfter, equals(17));
      expect(bustToOne.points, equals(0));

      final bustNoDouble = evaluateDartsVisit(
        scoreBefore: 20,
        rawDarts: const [
          DartThrow(dartInVisit: 1, hitSegment: 'S20', multiplier: 1, value: 20),
        ],
      );
      expect(bustNoDouble.isBust, isTrue);
      expect(bustNoDouble.doubleAttempts, equals(1));
    });
  });

  group('Markov leg win-probability & statistical estimators', () {
    test('Markov DP satisfies monotonicity and first-throw advantage', () {
      final model = MarkovLegWinModel(player1Avg: 85.0, player2Avg: 85.0);

      // Equal scores: player at the oche has strictly > 50% win probability
      final pThrow = model.winProbabilityPlayer1(
        score1: 501,
        score2: 501,
        isPlayer1Turn: true,
      );
      final pReceive = model.winProbabilityPlayer1(
        score1: 501,
        score2: 501,
        isPlayer1Turn: false,
      );
      expect(pThrow, greaterThan(0.5));
      expect(pThrow + pReceive, closeTo(1.0, 1e-6));

      // Lower remaining score strictly increases win probability
      final pAhead = model.winProbabilityPlayer1(
        score1: 120,
        score2: 240,
        isPlayer1Turn: true,
      );
      expect(pAhead, greaterThan(pThrow));
    });

    test('Wilson CI and Empirical-Bayes shrinkage behave rigorously', () {
      // Zero successes out of 10 still yields non-degenerate upper bound
      final ci0 = wilsonConfidenceInterval(0, 10)!;
      expect(ci0.low, equals(0.0));
      expect(ci0.high, greaterThan(0.20));

      // Empirical Bayes shrinks 1/1 = 100% strongly toward prior mean 0.40
      final eb = empiricalBayesBetaBinomial(1, 1);
      expect(eb, closeTo(7.0 / 16.0, 1e-9));
    });
  });
}
