/// Live match state machine coordinating Darts rules, Markov Win-Probability,
/// calibrated stochastic bot turns, Undo, and Supabase persistence.
library;

import 'dart:async';

import 'package:flutter/foundation.dart';

import '../data/supabase_service.dart';
import '../domain/darts_rules.dart';
import '../domain/markov_engine.dart';
import '../domain/models.dart';

class _MatchSnapshot {
  const _MatchSnapshot({
    required this.score1,
    required this.score2,
    required this.legs1,
    required this.legs2,
    required this.currentLegNumber,
    required this.legVisitCounter,
    required this.isPlayer1Turn,
    required this.isPlayer1LegStarter,
    required this.winnerId,
  });

  final int score1;
  final int score2;
  final int legs1;
  final int legs2;
  final int currentLegNumber;
  final int legVisitCounter;
  final bool isPlayer1Turn;
  final bool isPlayer1LegStarter;
  final String? winnerId;
}

class MatchController extends ChangeNotifier {
  MatchController({
    required this.config,
    SupabaseDartsService? supabaseService,
  })  : _supabase = supabaseService ?? SupabaseDartsService.instance,
        _score1 = config.gameMode.startingScore,
        _score2 = config.gameMode.startingScore,
        _markov = MarkovLegWinModel(
          player1Avg: config.player1.botTargetAvg ?? 70.0,
          player2Avg: config.player2.botTargetAvg ?? 70.0,
        ),
        _bot = config.player2.isBot
            ? StochasticDartsBot(targetAvg: config.player2.botTargetAvg ?? 75.0)
            : null {
    _initRemoteMatch();
  }

  final MatchConfig config;
  final SupabaseDartsService _supabase;
  final MarkovLegWinModel _markov;
  final StochasticDartsBot? _bot;

  RemoteMatchHandles? _remoteHandles;
  int _score1;
  int _score2;
  int _legs1 = 0;
  int _legs2 = 0;
  int _currentLegNumber = 1;
  int _legVisitCounter = 0;
  bool _isPlayer1Turn = true;
  bool _isPlayer1LegStarter = true;
  String? _winnerId;
  bool _botThinking = false;

  final List<VisitEntry> _visits = [];
  final List<_MatchSnapshot> _undoStack = [];
  final List<DartThrow> _pendingDarts = [];

  int get score1 => _score1;
  int get score2 => _score2;
  int get legs1 => _legs1;
  int get legs2 => _legs2;
  int get currentLegNumber => _currentLegNumber;
  bool get isPlayer1Turn => _isPlayer1Turn;
  String? get winnerId => _winnerId;
  bool get isMatchOver => _winnerId != null;
  bool get botThinking => _botThinking;
  List<VisitEntry> get visits => List.unmodifiable(_visits);
  List<DartThrow> get pendingDarts => List.unmodifiable(_pendingDarts);
  bool get canUndo => _pendingDarts.isNotEmpty || _undoStack.isNotEmpty;
  bool get isSyncedToSupabase => _remoteHandles != null;

  PlayerProfile get activePlayer =>
      _isPlayer1Turn ? config.player1 : config.player2;
  int get activeScore => _isPlayer1Turn ? _score1 : _score2;

  /// Effective remaining score accounting for pending Stage-3 darts in current visit.
  int get pendingEffectiveScore {
    if (_pendingDarts.isEmpty) return activeScore;
    final eval = evaluateDartsVisit(
      scoreBefore: activeScore,
      rawDarts: _pendingDarts,
      outRule: config.outRule,
    );
    return eval.scoreAfter;
  }

  bool get isDecidingLeg =>
      _legs1 == config.targetLegs - 1 && _legs2 == config.targetLegs - 1;

  bool get opponentMissedDoubleLastVisit {
    if (_visits.isEmpty) return false;
    final last = _visits.last;
    if (last.legNumber != _currentLegNumber) return false;
    return last.playerId != activePlayer.id &&
        !last.isCheckout &&
        last.doubleAttempts > 0;
  }

  double get winProbPlayer1 => _markov.winProbabilityPlayer1(
        score1: _score1,
        score2: _score2,
        isPlayer1Turn: _isPlayer1Turn,
      );

  double expectedVisitsFor(bool forPlayer1) => _markov.expectedVisitsToFinish(
        score: forPlayer1 ? _score1 : _score2,
        forPlayer1: forPlayer1,
      );

  VisitEntry? get lastVisit => _visits.isEmpty ? null : _visits.last;

  PlayerAnalyticsSummary get player1Stats => computePlayerAnalytics(
        playerId: config.player1.id,
        playerName: config.player1.name,
        allVisits: _visits,
      );

  PlayerAnalyticsSummary get player2Stats => computePlayerAnalytics(
        playerId: config.player2.id,
        playerName: config.player2.name,
        allVisits: _visits,
      );

  LiveMeqsSnapshot get liveMeqs => computeLiveMeqs(
        visits: _visits,
        player1Id: config.player1.id,
        player2Id: config.player2.id,
        legs1: _legs1,
        legs2: _legs2,
        targetLegs: config.targetLegs,
      );

  Future<void> _initRemoteMatch() async {
    if (!_supabase.isConnected) return;
    _remoteHandles = await _supabase.createMatch(config);
    notifyListeners();
  }

  /// Appends a single Stage-3 dart to the current visit; auto-commits on 3rd dart,
  /// checkout, or bust.
  void addDart({
    required int multiplier,
    required int value,
  }) {
    if (isMatchOver || _botThinking) return;
    final dart = DartThrow(
      dartInVisit: _pendingDarts.length + 1,
      hitSegment: formatSegment(multiplier, value),
      multiplier: multiplier,
      value: value,
    );
    _pendingDarts.add(dart);

    final eval = evaluateDartsVisit(
      scoreBefore: activeScore,
      rawDarts: _pendingDarts,
      outRule: config.outRule,
    );

    if (eval.isCheckout || eval.isBust || _pendingDarts.length == 3) {
      _pendingDarts.clear();
      _commitEvaluation(eval);
    } else {
      notifyListeners();
    }
  }

  /// Commits a Stage-2 quick-entry visit by total points.
  void submitQuickScore({
    required int points,
    int dartsUsed = 3,
    int doubleAttempts = 0,
  }) {
    if (isMatchOver || _botThinking) return;
    _pendingDarts.clear();
    final eval = evaluateQuickVisit(
      scoreBefore: activeScore,
      points: points,
      dartsUsed: dartsUsed,
      doubleAttempts: doubleAttempts,
      outRule: config.outRule,
    );
    _commitEvaluation(eval);
  }

  void undo() {
    if (_botThinking) return;
    if (_pendingDarts.isNotEmpty) {
      _pendingDarts.removeLast();
      notifyListeners();
      return;
    }
    if (_undoStack.isEmpty) return;
    final snap = _undoStack.removeLast();
    _visits.removeLast();
    _score1 = snap.score1;
    _score2 = snap.score2;
    _legs1 = snap.legs1;
    _legs2 = snap.legs2;
    _currentLegNumber = snap.currentLegNumber;
    _legVisitCounter = snap.legVisitCounter;
    _isPlayer1Turn = snap.isPlayer1Turn;
    _isPlayer1LegStarter = snap.isPlayer1LegStarter;
    _winnerId = snap.winnerId;
    notifyListeners();
  }

  void _commitEvaluation(VisitEvaluation eval) {
    _undoStack.add(
      _MatchSnapshot(
        score1: _score1,
        score2: _score2,
        legs1: _legs1,
        legs2: _legs2,
        currentLegNumber: _currentLegNumber,
        legVisitCounter: _legVisitCounter,
        isPlayer1Turn: _isPlayer1Turn,
        isPlayer1LegStarter: _isPlayer1LegStarter,
        winnerId: _winnerId,
      ),
    );

    final bool wasP1 = _isPlayer1Turn;
    final PlayerProfile player = wasP1 ? config.player1 : config.player2;
    final PlayerProfile opp = wasP1 ? config.player2 : config.player1;
    final int oppScoreBefore = wasP1 ? _score2 : _score1;

    final double wpP1Before = winProbPlayer1;
    final double wpPlayerBefore = wasP1 ? wpP1Before : (1.0 - wpP1Before);

    final bool oppMissedPrev = opponentMissedDoubleLastVisit;
    final int oppDaPrev = oppMissedPrev ? _visits.last.doubleAttempts : 0;

    if (wasP1) {
      _score1 = eval.scoreAfter;
    } else {
      _score2 = eval.scoreAfter;
    }

    final double wpP1After = eval.isCheckout
        ? (wasP1 ? 1.0 : 0.0)
        : _markov.winProbabilityPlayer1(
            score1: _score1,
            score2: _score2,
            isPlayer1Turn: !wasP1,
          );
    final double wpPlayerAfter = wasP1 ? wpP1After : (1.0 - wpP1After);

    _legVisitCounter++;
    final visit = VisitEntry(
      legNumber: _currentLegNumber,
      visitNumber: _legVisitCounter,
      playerId: player.id,
      opponentId: opp.id,
      scoreBefore: eval.scoreBefore,
      points: eval.points,
      scoreAfter: eval.scoreAfter,
      oppScoreBefore: oppScoreBefore,
      dartsUsed: eval.dartsUsed,
      doubleAttempts: eval.doubleAttempts,
      isCheckout: eval.isCheckout,
      isBust: eval.isBust,
      isDecidingLeg: isDecidingLeg,
      oppMissedDoublePrevVisit: oppMissedPrev,
      oppDoubleAttemptsPrevVisit: oppDaPrev,
      winProbBefore: wpPlayerBefore,
      winProbAfter: wpPlayerAfter,
      darts: eval.darts,
    );
    _visits.add(visit);

    // Dynamically recalibrate Markov model using empirical match averages (with prior shrinkage)
    final p1Avg = player1Stats.threeDartAvg;
    final p2Avg = player2Stats.threeDartAvg;
    _markov.updateAverages(
      player1Avg: p1Avg != null ? (0.65 * p1Avg + 0.35 * 70.0) : 70.0,
      player2Avg: p2Avg != null
          ? (0.65 * p2Avg + 0.35 * (config.player2.botTargetAvg ?? 70.0))
          : (config.player2.botTargetAvg ?? 70.0),
    );

    // Async persist to Supabase
    if (_remoteHandles != null) {
      unawaited(
        _supabase.recordVisit(
          handles: _remoteHandles!,
          isPlayer1: wasP1,
          visit: visit,
        ),
      );
    }

    if (eval.isCheckout) {
      if (wasP1) {
        _legs1++;
      } else {
        _legs2++;
      }

      if (_legs1 >= config.targetLegs) {
        _winnerId = config.player1.id;
      } else if (_legs2 >= config.targetLegs) {
        _winnerId = config.player2.id;
      } else {
        _startNextLeg();
      }
    } else {
      _isPlayer1Turn = !wasP1;
    }

    notifyListeners();
    _maybeTriggerBotTurn();
  }

  void _startNextLeg() {
    _currentLegNumber++;
    _legVisitCounter = 0;
    _score1 = config.gameMode.startingScore;
    _score2 = config.gameMode.startingScore;
    _isPlayer1LegStarter = !_isPlayer1LegStarter;
    _isPlayer1Turn = _isPlayer1LegStarter;

    if (_remoteHandles != null) {
      final handles = _remoteHandles!;
      final starterDbId =
          _isPlayer1LegStarter ? handles.player1DbId : handles.player2DbId;
      unawaited(
        _supabase
            .createLeg(
              matchId: handles.matchId,
              legNumber: _currentLegNumber,
              startingScore: config.gameMode.startingScore,
              starterDbId: starterDbId,
              isDecidingLeg: isDecidingLeg,
            )
            .then((legId) {
          if (legId != null && _remoteHandles != null) {
            _remoteHandles = _remoteHandles!.copyWith(currentLegId: legId);
          }
        }),
      );
    }
  }

  void _maybeTriggerBotTurn() {
    if (isMatchOver || _isPlayer1Turn || _bot == null) return;
    _botThinking = true;
    notifyListeners();
    Future.delayed(const Duration(milliseconds: 520), () {
      if (isMatchOver || _isPlayer1Turn) {
        _botThinking = false;
        notifyListeners();
        return;
      }
      final eval = _bot.sampleVisit(
        scoreBefore: _score2,
        outRule: config.outRule,
      );
      _botThinking = false;
      _commitEvaluation(eval);
    });
  }
}
