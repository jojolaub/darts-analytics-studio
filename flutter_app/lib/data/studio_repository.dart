/// Supabase Analytics Repository for Darts Analytics Studio.
///
/// Connects directly to `public.studio_snapshots` using the public Supabase URL
/// and `publishableKey` (protected by read-only RLS in PostgreSQL) — no manual
/// CLI flags, no anonymous login friction, and no "Local Mode" errors.
library;

import 'package:supabase_flutter/supabase_flutter.dart';

class StudioBundle {
  const StudioBundle({
    required this.datasets,
    required this.lastUpdated,
  });

  final Map<String, dynamic> datasets;
  final DateTime? lastUpdated;

  int get datasetCount => datasets.length;

  List<Map<String, dynamic>> listOf(String key) {
    final raw = datasets[key];
    if (raw is List) {
      return raw.map((e) => Map<String, dynamic>.from(e as Map)).toList();
    }
    return const [];
  }

  Map<String, dynamic> mapOf(String key) {
    final raw = datasets[key];
    if (raw is Map) {
      return Map<String, dynamic>.from(raw);
    }
    return const {};
  }

  static double asDouble(dynamic v, [double fallback = 0.0]) {
    if (v == null) return fallback;
    if (v is num) return v.toDouble();
    return double.tryParse('$v') ?? fallback;
  }

  static int asInt(dynamic v, [int fallback = 0]) {
    if (v == null) return fallback;
    if (v is int) return v;
    if (v is num) return v.round();
    return int.tryParse('$v') ?? fallback;
  }

  static String asStr(dynamic v, [String fallback = '—']) {
    if (v == null) return fallback;
    final s = '$v'.trim();
    return s.isEmpty ? fallback : s;
  }
}

class StudioRepository {
  StudioRepository._();
  static final StudioRepository instance = StudioRepository._();

  // Public Supabase project URL & publishable key (read-only via PostgreSQL RLS).
  // Can still be overridden at build time via `--dart-define=SUPABASE_URL=...`
  // and `--dart-define=SUPABASE_ANON_KEY=...`.
  static const String _defaultSupabaseUrl =
      'https://omuhqmupwiannhujtjns.supabase.co';
  static const String _defaultPublishableKey =
      'sb_publishable_Hx3iKcp-3lNL4J8C4Xv2_Q_FKSz30Bx';

  static const String _envUrl =
      String.fromEnvironment('SUPABASE_URL', defaultValue: '');
  static const String _envKey =
      String.fromEnvironment('SUPABASE_ANON_KEY', defaultValue: '');

  static String get resolvedUrl =>
      _envUrl.trim().isNotEmpty ? _envUrl.trim() : _defaultSupabaseUrl;
  static String get resolvedKey =>
      _envKey.trim().isNotEmpty ? _envKey.trim() : _defaultPublishableKey;

  bool _initialized = false;
  String? _initError;

  bool get isInitialized => _initialized;
  String? get initError => _initError;

  Future<void> initialize() async {
    if (_initialized) return;
    try {
      await Supabase.initialize(
        url: resolvedUrl,
        publishableKey: resolvedKey,
      );
      _initialized = true;
      _initError = null;
    } catch (e) {
      _initialized = false;
      _initError = e.toString();
    }
  }

  Future<StudioBundle> fetchAllSnapshots() async {
    if (!_initialized) {
      await initialize();
    }
    if (!_initialized) {
      throw StateError(
        'Supabase-Verbindung fehlgeschlagen: ${_initError ?? 'Unbekannter Fehler'}',
      );
    }

    final rows = await Supabase.instance.client
        .from('studio_snapshots')
        .select('dataset_key, payload, updated_at');

    final Map<String, dynamic> map = {};
    DateTime? latest;
    for (final row in rows) {
      final key = row['dataset_key'] as String?;
      if (key != null) {
        map[key] = row['payload'];
      }
      final ts = row['updated_at'] as String?;
      if (ts != null) {
        final parsed = DateTime.tryParse(ts);
        if (parsed != null && (latest == null || parsed.isAfter(latest))) {
          latest = parsed;
        }
      }
    }
    return StudioBundle(datasets: map, lastUpdated: latest);
  }
}
