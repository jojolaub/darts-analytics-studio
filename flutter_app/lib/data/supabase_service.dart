/// Supabase persistence & Realtime client with graceful offline/local fallback.
///
/// Configure at build/run time via:
/// - `--dart-define=SUPABASE_URL=https://<project>.supabase.co`
/// - `--dart-define=SUPABASE_ANON_KEY=<publishable-key>`
library;

import 'package:supabase_flutter/supabase_flutter.dart';

import '../domain/models.dart';

class RemoteMatchHandles {
  const RemoteMatchHandles({
    required this.matchId,
    required this.currentLegId,
    required this.player1DbId,
    required this.player2DbId,
  });

  final String matchId;
  final String currentLegId;
  final String player1DbId;
  final String player2DbId;

  RemoteMatchHandles copyWith({String? currentLegId}) => RemoteMatchHandles(
        matchId: matchId,
        currentLegId: currentLegId ?? this.currentLegId,
        player1DbId: player1DbId,
        player2DbId: player2DbId,
      );
}

class SupabaseDartsService {
  SupabaseDartsService._();
  static final SupabaseDartsService instance = SupabaseDartsService._();

  static const String supabaseUrl =
      String.fromEnvironment('SUPABASE_URL', defaultValue: '');
  static const String supabaseAnonKey =
      String.fromEnvironment('SUPABASE_ANON_KEY', defaultValue: '');

  bool _initialized = false;
  String? _lastError;

  bool get isConfigured =>
      supabaseUrl.isNotEmpty && supabaseAnonKey.isNotEmpty;
  bool get isConnected => _initialized;
  String? get lastError => _lastError;

  SupabaseClient? get _client =>
      _initialized ? Supabase.instance.client : null;

  Future<void> initialize() async {
    if (!isConfigured) return;
    try {
      await Supabase.initialize(
        url: supabaseUrl,
        publishableKey: supabaseAnonKey,
      );
      final client = Supabase.instance.client;
      if (client.auth.currentSession == null) {
        // Anonymous sign-in satisfies RLS (owner_user_id = auth.uid()) without friction
        await client.auth.signInAnonymously();
      }
      _initialized = true;
      _lastError = null;
    } catch (e) {
      _initialized = false;
      _lastError = e.toString();
    }
  }

  Future<String?> _ensurePlayer(PlayerProfile profile) async {
    final client = _client;
    if (client == null) return null;
    final userId = client.auth.currentUser?.id;

    final existing = await client
        .from('players')
        .select('id')
        .eq('external_id', profile.id)
        .maybeSingle();

    if (existing != null && existing['id'] != null) {
      return existing['id'] as String;
    }

    final inserted = await client
        .from('players')
        .insert({
          'external_id': profile.id,
          'user_id': profile.isBot ? null : userId,
          'name': profile.name,
          'is_bot': profile.isBot,
          'bot_target_avg': profile.botTargetAvg,
          'source': 'flutter_app',
        })
        .select('id')
        .single();

    return inserted['id'] as String;
  }

  Future<RemoteMatchHandles?> createMatch(MatchConfig config) async {
    final client = _client;
    if (client == null) return null;
    try {
      final p1Id = await _ensurePlayer(config.player1);
      final p2Id = await _ensurePlayer(config.player2);
      if (p1Id == null || p2Id == null) return null;

      final matchRow = await client
          .from('matches')
          .insert({
            'owner_user_id': client.auth.currentUser?.id,
            'tournament': config.tournament,
            'game_mode': config.gameMode.dbValue,
            'out_rule': config.outRule.dbValue,
            'target_legs': config.targetLegs,
            'format_legs': config.maxLegs,
            'player1_id': p1Id,
            'player2_id': p2Id,
            'status': 'active',
            'data_source': 'flutter_app',
          })
          .select('id')
          .single();

      final matchId = matchRow['id'] as String;
      final legId = await createLeg(
        matchId: matchId,
        legNumber: 1,
        startingScore: config.gameMode.startingScore,
        starterDbId: p1Id,
        isDecidingLeg: config.targetLegs == 1,
      );
      if (legId == null) return null;

      return RemoteMatchHandles(
        matchId: matchId,
        currentLegId: legId,
        player1DbId: p1Id,
        player2DbId: p2Id,
      );
    } catch (e) {
      _lastError = e.toString();
      return null;
    }
  }

  Future<String?> createLeg({
    required String matchId,
    required int legNumber,
    required int startingScore,
    required String starterDbId,
    required bool isDecidingLeg,
  }) async {
    final client = _client;
    if (client == null) return null;
    try {
      final legRow = await client
          .from('legs')
          .insert({
            'match_id': matchId,
            'leg_number': legNumber,
            'starting_score': startingScore,
            'starter_id': starterDbId,
            'is_deciding_leg': isDecidingLeg,
            'data_source': 'flutter_app',
          })
          .select('id')
          .single();
      return legRow['id'] as String;
    } catch (e) {
      _lastError = e.toString();
      return null;
    }
  }

  Future<void> recordVisit({
    required RemoteMatchHandles handles,
    required bool isPlayer1,
    required VisitEntry visit,
  }) async {
    final client = _client;
    if (client == null) return;
    try {
      await client.rpc('rpc_record_visit', params: {
        'p_match_id': handles.matchId,
        'p_leg_id': handles.currentLegId,
        'p_player_id': isPlayer1 ? handles.player1DbId : handles.player2DbId,
        'p_opponent_id': isPlayer1 ? handles.player2DbId : handles.player1DbId,
        'p_score_before': visit.scoreBefore,
        'p_points': visit.points,
        'p_opp_score_before': visit.oppScoreBefore,
        'p_darts_used': visit.dartsUsed,
        'p_double_attempts': visit.doubleAttempts,
        'p_is_bust': visit.isBust,
        'p_win_prob_before': visit.winProbBefore,
        'p_win_prob_after': visit.winProbAfter,
        'p_darts': visit.darts.map((d) => d.toJson()).toList(),
      });
    } catch (e) {
      _lastError = e.toString();
    }
  }

  Future<List<Map<String, dynamic>>> fetchGlobalPlayerStats() async {
    final client = _client;
    if (client == null) return const [];
    try {
      final rows = await client
          .from('v_player_advanced_stats')
          .select()
          .order('three_dart_avg', ascending: false)
          .limit(30);
      return List<Map<String, dynamic>>.from(rows);
    } catch (e) {
      _lastError = e.toString();
      return const [];
    }
  }

  /// Fetches live + completed matches ranked by MEQS (0–100) from Postgres.
  Future<List<Map<String, dynamic>>> fetchLiveMatchRanking() async {
    final client = _client;
    if (client == null) return const [];
    try {
      final rows = await client
          .from('v_live_match_ranking')
          .select()
          .limit(50);
      return List<Map<String, dynamic>>.from(rows);
    } catch (e) {
      _lastError = e.toString();
      return const [];
    }
  }

  /// Realtime stream of matches table updates (triggers live ranking refresh).
  Stream<List<Map<String, dynamic>>> watchMatchesStream() {
    final client = _client;
    if (client == null) return const Stream.empty();
    return client
        .from('matches')
        .stream(primaryKey: ['id'])
        .order('updated_at', ascending: false)
        .limit(30);
  }

  /// Realtime stream of visits for a single match (Live Spectator Mode).
  Stream<List<Map<String, dynamic>>> watchMatchVisitsStream(String matchId) {
    final client = _client;
    if (client == null) return const Stream.empty();
    return client
        .from('visits')
        .stream(primaryKey: ['id'])
        .eq('match_id', matchId)
        .order('created_at', ascending: false)
        .limit(40);
  }
}
