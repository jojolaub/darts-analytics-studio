/// Live Matches & Live Matchranking (MEQS 0–100) powered by Supabase Realtime.
/// Allows watching active games from any device and tracking MEQS, GEI,
/// Parity-Average, and visit-by-visit telemetry in real time.
library;

import 'dart:async';

import 'package:flutter/material.dart';

import '../../data/supabase_service.dart';
import '../theme.dart';

class LiveRankingScreen extends StatefulWidget {
  const LiveRankingScreen({super.key});

  @override
  State<LiveRankingScreen> createState() => _LiveRankingScreenState();
}

class _LiveRankingScreenState extends State<LiveRankingScreen> {
  List<Map<String, dynamic>> _ranking = const [];
  bool _loading = true;
  StreamSubscription<List<Map<String, dynamic>>>? _sub;

  @override
  void initState() {
    super.initState();
    _refresh();
    // Subscribe to Realtime updates on `matches` to auto-refresh live MEQS ranking
    if (SupabaseDartsService.instance.isConnected) {
      _sub = SupabaseDartsService.instance.watchMatchesStream().listen((_) {
        _refresh();
      });
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _refresh() async {
    final rows = await SupabaseDartsService.instance.fetchLiveMatchRanking();
    if (!mounted) return;
    setState(() {
      _ranking = rows;
      _loading = false;
    });
  }

  String _num(dynamic v, [int digits = 1]) {
    if (v == null) return '—';
    if (v is num) return v.toDouble().toStringAsFixed(digits);
    return double.tryParse('$v')?.toStringAsFixed(digits) ?? '—';
  }

  @override
  Widget build(BuildContext context) {
    final connected = SupabaseDartsService.instance.isConnected;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Live-Spiele & Matchranking (MEQS)'),
        actions: [
          IconButton(
            tooltip: 'Aktualisieren',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _refresh,
          ),
        ],
      ),
      body: !connected
          ? const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'Supabase ist im Local Mode nicht verbunden. Verbinde SUPABASE_URL und SUPABASE_ANON_KEY, um Live-Spiele in Echtzeit zu verfolgen.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: CockpitColors.textSecondary),
                ),
              ),
            )
          : _loading
              ? const Center(child: CircularProgressIndicator())
              : _ranking.isEmpty
                  ? const Center(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: Text(
                          'Noch keine Spiele in Supabase vorhanden. Starte ein Match — es erscheint hier sofort live inkl. MEQS-Ranking!',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: CockpitColors.textSecondary),
                        ),
                      ),
                    )
                  : RefreshIndicator(
                      onRefresh: _refresh,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(14),
                        itemCount: _ranking.length,
                        itemBuilder: (context, index) {
                          final m = _ranking[index];
                          final bool isLive = m['status'] == 'active';
                          final matchId = m['match_id'] as String;

                          return Card(
                            margin: const EdgeInsets.only(bottom: 12),
                            child: InkWell(
                              borderRadius: BorderRadius.circular(14),
                              onTap: () => _openSpectator(context, matchId, m),
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      mainAxisAlignment:
                                          MainAxisAlignment.spaceBetween,
                                      children: [
                                        Row(
                                          children: [
                                            Container(
                                              padding:
                                                  const EdgeInsets.symmetric(
                                                horizontal: 8,
                                                vertical: 3,
                                              ),
                                              decoration: BoxDecoration(
                                                color: (isLive
                                                        ? CockpitColors
                                                            .accentEmerald
                                                        : CockpitColors
                                                            .accentBlue)
                                                    .withValues(alpha: 0.18),
                                                borderRadius:
                                                    BorderRadius.circular(6),
                                              ),
                                              child: Text(
                                                isLive
                                                    ? '● LIVE'
                                                    : '#${index + 1} FINAL',
                                                style: TextStyle(
                                                  fontSize: 11,
                                                  fontWeight: FontWeight.w800,
                                                  color: isLive
                                                      ? CockpitColors
                                                          .accentEmerald
                                                      : CockpitColors.accentSky,
                                                ),
                                              ),
                                            ),
                                            const SizedBox(width: 8),
                                            Text(
                                              '${m['tournament'] ?? 'Match'} • ${m['game_mode']}',
                                              style: const TextStyle(
                                                fontSize: 12,
                                                color:
                                                    CockpitColors.textSecondary,
                                              ),
                                            ),
                                          ],
                                        ),
                                        Container(
                                          padding: const EdgeInsets.symmetric(
                                            horizontal: 10,
                                            vertical: 4,
                                          ),
                                          decoration: BoxDecoration(
                                            color: CockpitColors.accentSky
                                                .withValues(alpha: 0.18),
                                            borderRadius:
                                                BorderRadius.circular(8),
                                          ),
                                          child: Text(
                                            'MEQS ${_num(m['meqs_pure_onboard'])}',
                                            style: const TextStyle(
                                              fontSize: 13,
                                              fontWeight: FontWeight.w800,
                                              color: CockpitColors.accentSky,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 10),
                                    Row(
                                      mainAxisAlignment:
                                          MainAxisAlignment.spaceBetween,
                                      children: [
                                        Expanded(
                                          child: Text(
                                            '${m['player1_name']}  ${m['player1_legs']} : ${m['player2_legs']}  ${m['player2_name']}',
                                            style: const TextStyle(
                                              fontSize: 16,
                                              fontWeight: FontWeight.w700,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 8),
                                    Wrap(
                                      spacing: 12,
                                      runSpacing: 6,
                                      children: [
                                        Text(
                                          'Avg: ${_num(m['p1_avg'])} vs ${_num(m['p2_avg'])}',
                                          style: const TextStyle(fontSize: 12),
                                        ),
                                        Text(
                                          'Parity-Avg: ${_num(m['parity_avg'])}',
                                          style: const TextStyle(
                                            fontSize: 12,
                                            color: CockpitColors.textSecondary,
                                          ),
                                        ),
                                        Text(
                                          'GEI: ${_num(m['gei_total_swing'], 2)}',
                                          style: const TextStyle(
                                            fontSize: 12,
                                            color: CockpitColors.accentAmber,
                                          ),
                                        ),
                                        Text(
                                          'Mult: ${_num(m['meqs_multiplicative'])}',
                                          style: const TextStyle(
                                            fontSize: 12,
                                            color: CockpitColors.textSecondary,
                                          ),
                                        ),
                                        Text(
                                          '180s: ${m['count_180s'] ?? 0}',
                                          style: const TextStyle(fontSize: 12),
                                        ),
                                        Text(
                                          'HF 100+: ${m['high_finishes_100'] ?? 0}',
                                          style: const TextStyle(fontSize: 12),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 6),
                                    Text(
                                      'Säulen: Spannung ${_num(m['score_tension'])} • Intensität ${_num(m['score_intensity'])} • Qualität ${_num(m['score_quality'])} • Highlights ${_num(m['score_highlights'])}',
                                      style: const TextStyle(
                                        fontSize: 11,
                                        color: CockpitColors.textMuted,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                    ),
    );
  }

  void _openSpectator(
    BuildContext context,
    String matchId,
    Map<String, dynamic> matchMeta,
  ) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CockpitColors.bgDeep,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(18)),
      ),
      builder: (_) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.72,
        maxChildSize: 0.94,
        builder: (context, scrollController) {
          return Column(
            children: [
              Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Expanded(
                      child: Text(
                        'Live-Ticker: ${matchMeta['player1_name']} vs ${matchMeta['player2_name']}',
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    Text(
                      'MEQS ${_num(matchMeta['meqs_pure_onboard'])}',
                      style: const TextStyle(
                        color: CockpitColors.accentSky,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ],
                ),
              ),
              const Divider(height: 1, color: CockpitColors.borderSubtle),
              Expanded(
                child: StreamBuilder<List<Map<String, dynamic>>>(
                  stream: SupabaseDartsService.instance
                      .watchMatchVisitsStream(matchId),
                  builder: (context, snapshot) {
                    if (!snapshot.hasData) {
                      return const Center(child: CircularProgressIndicator());
                    }
                    final visits = snapshot.data!;
                    if (visits.isEmpty) {
                      return const Center(
                        child: Text('Warte auf erste Aufnahme...'),
                      );
                    }
                    return ListView.separated(
                      controller: scrollController,
                      padding: const EdgeInsets.all(14),
                      itemCount: visits.length,
                      separatorBuilder: (context, index) => const Divider(
                        height: 12,
                        color: CockpitColors.borderSubtle,
                      ),
                      itemBuilder: (context, i) {
                        final v = visits[i];
                        final bool isCo = v['is_checkout'] == true;
                        final bool isBust = v['is_bust'] == true;
                        final num? wpa = v['wpa'] as num?;
                        return Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Leg ${v['leg_number']} • Visit #${v['visit_number']}',
                                  style: const TextStyle(
                                    fontSize: 11,
                                    color: CockpitColors.textSecondary,
                                  ),
                                ),
                                Text(
                                  isCo
                                      ? 'CHECKOUT ${v['score_before']} (${v['darts_used']} Darts)'
                                      : (isBust
                                          ? 'BUST (Rest ${v['score_before']})'
                                          : '${v['points']} Pkt  (${v['score_before']} → ${v['score_after']})'),
                                  style: TextStyle(
                                    fontSize: 14,
                                    fontWeight: FontWeight.w700,
                                    color: isCo
                                        ? CockpitColors.accentEmerald
                                        : (isBust
                                            ? CockpitColors.accentRose
                                            : CockpitColors.textPrimary),
                                  ),
                                ),
                              ],
                            ),
                            if (wpa != null)
                              Text(
                                'ΔWPA ${wpa >= 0 ? '+' : ''}${(wpa.toDouble() * 100).toStringAsFixed(1)} pp',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w700,
                                  color: wpa >= 0
                                      ? CockpitColors.accentEmerald
                                      : CockpitColors.accentRose,
                                ),
                              ),
                          ],
                        );
                      },
                    );
                  },
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
