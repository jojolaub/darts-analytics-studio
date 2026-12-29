/// Responsive Live Darts Scorer (Mobile Portrait + Desktop/Web Split View)
/// with Stage-3 Dart-by-Dart Keypad, Stage-2 Quick Score, Optimal Checkout,
/// and Live Markov Leg Win-Probability + ΔWPA telemetry.
library;

import 'package:flutter/material.dart';

import '../../domain/darts_rules.dart';
import '../match_controller.dart';
import '../theme.dart';
import 'analytics_screen.dart';
import 'live_ranking_screen.dart';

class ScorerScreen extends StatefulWidget {
  const ScorerScreen({super.key, required this.controller});
  final MatchController controller;

  @override
  State<ScorerScreen> createState() => _ScorerScreenState();
}

class _ScorerScreenState extends State<ScorerScreen> {
  bool _dartByDartMode = true;
  int _selectedMultiplier = 1; // 1 = Single, 2 = Double, 3 = Treble
  String _quickBuffer = '';
  int _quickDoubleAttempts = 0;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_onChanged);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_onChanged);
    widget.controller.dispose();
    super.dispose();
  }

  void _onChanged() {
    if (mounted) setState(() {});
  }

  void _submitDart(int value) {
    int mult = _selectedMultiplier;
    if (value == 0) mult = 0;
    if (value == 25 && mult == 3) mult = 2; // No Treble Bull
    widget.controller.addDart(multiplier: mult, value: value);
    setState(() => _selectedMultiplier = 1);
  }

  void _submitQuickScore([int? preset]) {
    final int? points = preset ?? int.tryParse(_quickBuffer);
    if (points == null || points < 0 || points > 180) return;
    widget.controller.submitQuickScore(
      points: points,
      doubleAttempts: _quickDoubleAttempts,
    );
    setState(() {
      _quickBuffer = '';
      _quickDoubleAttempts = 0;
    });
  }

  @override
  Widget build(BuildContext context) {
    final c = widget.controller;
    final bool isWide = MediaQuery.of(context).size.width >= 900;

    return Scaffold(
      appBar: AppBar(
        title: Text(
          'Leg ${c.currentLegNumber} • ${c.config.gameMode.dbValue} ${c.config.outRule.label}',
          style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
        ),
        actions: [
          IconButton(
            tooltip: _dartByDartMode
                ? 'Wechsle zu Quick-Score (Stufe 2)'
                : 'Wechsle zu Dart-by-Dart (Stufe 3)',
            icon: Icon(_dartByDartMode ? Icons.dialpad : Icons.gps_fixed),
            onPressed: () => setState(() => _dartByDartMode = !_dartByDartMode),
          ),
          IconButton(
            tooltip: 'Undo',
            icon: const Icon(Icons.undo_rounded),
            onPressed: c.canUndo ? c.undo : null,
          ),
          IconButton(
            tooltip: 'Live-Spiele & MEQS-Ranking',
            icon: const Icon(Icons.live_tv_rounded, color: CockpitColors.accentEmerald),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const LiveRankingScreen(),
                ),
              );
            },
          ),
          IconButton(
            tooltip: 'Match & Supabase Analytics',
            icon: const Icon(Icons.analytics_outlined),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => AnalyticsScreen(
                    sessionVisits: c.visits,
                    player1: c.config.player1,
                    player2: c.config.player2,
                  ),
                ),
              );
            },
          ),
        ],
      ),
      body: isWide
          ? Row(
              children: [
                Expanded(flex: 5, child: _buildScoreboardAndMarkov(c)),
                const VerticalDivider(width: 1, color: CockpitColors.borderSubtle),
                Expanded(flex: 5, child: _buildInputPanel(c)),
              ],
            )
          : Column(
              children: [
                _buildScoreboardAndMarkov(c),
                Expanded(child: _buildInputPanel(c)),
              ],
            ),
    );
  }

  Widget _buildScoreboardAndMarkov(MatchController c) {
    final p1Stats = c.player1Stats;
    final p2Stats = c.player2Stats;
    final double wp1 = c.winProbPlayer1;
    final last = c.lastVisit;
    final meqs = c.liveMeqs;

    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 10, 12, 8),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (c.isMatchOver)
            Container(
              width: double.infinity,
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: CockpitColors.accentEmerald.withValues(alpha: 0.16),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: CockpitColors.accentEmerald),
              ),
              child: Text(
                'Match beendet! Sieger: ${c.winnerId == c.config.player1.id ? c.config.player1.name : c.config.player2.name} (${c.legs1} : ${c.legs2})',
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontWeight: FontWeight.w700,
                  color: CockpitColors.accentEmerald,
                ),
              ),
            ),

          // Player Scoreboard Row
          Row(
            children: [
              Expanded(
                child: _PlayerScoreCard(
                  name: c.config.player1.name,
                  score: c.isPlayer1Turn ? c.pendingEffectiveScore : c.score1,
                  legs: c.legs1,
                  isActive: c.isPlayer1Turn && !c.isMatchOver,
                  avg: p1Stats.threeDartAvg,
                  expectedVisits: c.expectedVisitsFor(true),
                  checkoutRoute: optimalCheckoutRoute(
                    c.isPlayer1Turn ? c.pendingEffectiveScore : c.score1,
                    outRule: c.config.outRule,
                  ),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: _PlayerScoreCard(
                  name: c.config.player2.name,
                  score: !c.isPlayer1Turn ? c.pendingEffectiveScore : c.score2,
                  legs: c.legs2,
                  isActive: !c.isPlayer1Turn && !c.isMatchOver,
                  avg: p2Stats.threeDartAvg,
                  expectedVisits: c.expectedVisitsFor(false),
                  checkoutRoute: optimalCheckoutRoute(
                    !c.isPlayer1Turn ? c.pendingEffectiveScore : c.score2,
                    outRule: c.config.outRule,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),

          // Live Markov Leg Win-Probability Bar + ΔWPA Telemetry
          Card(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'P(Win ${c.config.player1.name}): ${(wp1 * 100).toStringAsFixed(1)}%',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                      if (last != null)
                        Text(
                          'Last ΔWPA: ${last.wpa >= 0 ? '+' : ''}${(last.wpa * 100).toStringAsFixed(1)} pp',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: last.wpa >= 0
                                ? CockpitColors.accentEmerald
                                : CockpitColors.accentRose,
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(6),
                    child: LinearProgressIndicator(
                      value: wp1,
                      minHeight: 8,
                      backgroundColor: CockpitColors.accentRose.withValues(alpha: 0.45),
                      valueColor: const AlwaysStoppedAnimation(CockpitColors.accentSky),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        'Live MEQS: ${meqs.meqsPureOnboard.toStringAsFixed(1)} / 100',
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: CockpitColors.accentSky,
                        ),
                      ),
                      Text(
                        'GEI: ${meqs.geiTotalSwing.toStringAsFixed(2)}  •  Parity-Avg: ${meqs.parityAvg.toStringAsFixed(1)}',
                        style: const TextStyle(
                          fontSize: 11,
                          color: CockpitColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                  if (c.opponentMissedDoubleLastVisit && !c.isMatchOver) ...[
                    const SizedBox(height: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: CockpitColors.accentAmber.withValues(alpha: 0.16),
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: const Text(
                        'PUNISH-CHANCE: Gegner hat in der vorherigen Aufnahme auf Doppel verworfen',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          color: CockpitColors.accentAmber,
                        ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildInputPanel(MatchController c) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
      child: _dartByDartMode ? _buildDartByDartPad(c) : _buildQuickScorePad(c),
    );
  }

  Widget _buildDartByDartPad(MatchController c) {
    final pending = c.pendingDarts;

    return Column(
      children: [
        // Current 3-dart tray + multiplier selector
        Row(
          children: [
            for (int i = 0; i < 3; i++)
              Expanded(
                child: Container(
                  margin: EdgeInsets.only(right: i < 2 ? 6 : 0),
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  decoration: BoxDecoration(
                    color: CockpitColors.bgSurfaceElevated,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(
                      color: i == pending.length
                          ? CockpitColors.accentSky
                          : CockpitColors.borderSubtle,
                    ),
                  ),
                  alignment: Alignment.center,
                  child: Text(
                    i < pending.length ? pending[i].hitSegment : 'Dart ${i + 1}',
                    style: TextStyle(
                      fontWeight: FontWeight.w700,
                      color: i < pending.length
                          ? CockpitColors.textPrimary
                          : CockpitColors.textMuted,
                    ),
                  ),
                ),
              ),
          ],
        ),
        const SizedBox(height: 8),
        SegmentedButton<int>(
          segments: const [
            ButtonSegment(value: 1, label: Text('Single')),
            ButtonSegment(value: 2, label: Text('Double')),
            ButtonSegment(value: 3, label: Text('Treble')),
          ],
          selected: {_selectedMultiplier},
          onSelectionChanged: (s) => setState(() => _selectedMultiplier = s.first),
        ),
        const SizedBox(height: 8),
        Expanded(
          child: GridView.count(
            crossAxisCount: 5,
            mainAxisSpacing: 6,
            crossAxisSpacing: 6,
            childAspectRatio: 1.45,
            children: [
              for (int n = 1; n <= 20; n++)
                _PadKey(
                  label: _selectedMultiplier == 3
                      ? 'T$n'
                      : (_selectedMultiplier == 2 ? 'D$n' : '$n'),
                  accent: _selectedMultiplier > 1,
                  onTap: () => _submitDart(n),
                ),
              _PadKey(
                label: '25',
                onTap: () {
                  setState(() => _selectedMultiplier = 1);
                  _submitDart(25);
                },
              ),
              _PadKey(
                label: 'BULL',
                accent: true,
                onTap: () {
                  setState(() => _selectedMultiplier = 2);
                  _submitDart(25);
                },
              ),
              _PadKey(
                label: 'MISS',
                danger: true,
                onTap: () => _submitDart(0),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildQuickScorePad(MatchController c) {
    const presets = [180, 140, 100, 85, 60, 45, 41, 26];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: CockpitColors.bgSurfaceElevated,
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: CockpitColors.borderGlow),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                _quickBuffer.isEmpty ? 'Score (0–180)' : _quickBuffer,
                style: TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                  color: _quickBuffer.isEmpty
                      ? CockpitColors.textMuted
                      : CockpitColors.textPrimary,
                ),
              ),
              Row(
                children: [
                  const Text('Doppel-Versuche: ', style: TextStyle(fontSize: 12)),
                  DropdownButton<int>(
                    value: _quickDoubleAttempts,
                    underline: const SizedBox.shrink(),
                    items: const [0, 1, 2, 3]
                        .map((v) => DropdownMenuItem(value: v, child: Text('$v')))
                        .toList(),
                    onChanged: (v) => setState(() => _quickDoubleAttempts = v ?? 0),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 6,
          runSpacing: 6,
          children: [
            for (final p in presets)
              ActionChip(
                label: Text('$p'),
                onPressed: () => _submitQuickScore(p),
              ),
          ],
        ),
        const SizedBox(height: 8),
        Expanded(
          child: GridView.count(
            crossAxisCount: 3,
            mainAxisSpacing: 6,
            crossAxisSpacing: 6,
            childAspectRatio: 2.0,
            children: [
              for (final digit in ['1', '2', '3', '4', '5', '6', '7', '8', '9'])
                _PadKey(
                  label: digit,
                  onTap: () {
                    if (_quickBuffer.length < 3) {
                      setState(() => _quickBuffer += digit);
                    }
                  },
                ),
              _PadKey(
                label: 'CLR',
                danger: true,
                onTap: () => setState(() => _quickBuffer = ''),
              ),
              _PadKey(
                label: '0',
                onTap: () {
                  if (_quickBuffer.length < 3) {
                    setState(() => _quickBuffer += '0');
                  }
                },
              ),
              _PadKey(
                label: 'OK',
                accent: true,
                onTap: _submitQuickScore,
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _PlayerScoreCard extends StatelessWidget {
  const _PlayerScoreCard({
    required this.name,
    required this.score,
    required this.legs,
    required this.isActive,
    required this.avg,
    required this.expectedVisits,
    required this.checkoutRoute,
  });

  final String name;
  final int score;
  final int legs;
  final bool isActive;
  final double? avg;
  final double expectedVisits;
  final String? checkoutRoute;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: isActive ? CockpitColors.bgSurfaceElevated : CockpitColors.bgSurface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(
          color: isActive ? CockpitColors.accentSky : CockpitColors.borderSubtle,
          width: isActive ? 1.8 : 1.0,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Text(
                  name,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: isActive ? CockpitColors.accentSky : CockpitColors.textSecondary,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                decoration: BoxDecoration(
                  color: CockpitColors.accentBlue.withValues(alpha: 0.25),
                  borderRadius: BorderRadius.circular(6),
                ),
                child: Text(
                  'Legs: $legs',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            '$score',
            style: const TextStyle(
              fontSize: 42,
              fontWeight: FontWeight.w800,
              height: 1.0,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            '3DA: ${avg != null ? avg!.toStringAsFixed(1) : '—'}  •  E[K]: ${expectedVisits.toStringAsFixed(1)}',
            style: const TextStyle(fontSize: 11, color: CockpitColors.textSecondary),
          ),
          if (checkoutRoute != null) ...[
            const SizedBox(height: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(
                color: CockpitColors.accentEmerald.withValues(alpha: 0.16),
                borderRadius: BorderRadius.circular(6),
              ),
              child: Text(
                checkoutRoute!,
                style: const TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w700,
                  color: CockpitColors.accentEmerald,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _PadKey extends StatelessWidget {
  const _PadKey({
    required this.label,
    required this.onTap,
    this.accent = false,
    this.danger = false,
  });

  final String label;
  final VoidCallback onTap;
  final bool accent;
  final bool danger;

  @override
  Widget build(BuildContext context) {
    final Color bg = danger
        ? CockpitColors.accentRose.withValues(alpha: 0.22)
        : (accent
            ? CockpitColors.accentBlue.withValues(alpha: 0.28)
            : CockpitColors.bgSurface);
    final Color border = danger
        ? CockpitColors.accentRose
        : (accent ? CockpitColors.accentSky : CockpitColors.borderSubtle);

    return Material(
      color: bg,
      borderRadius: BorderRadius.circular(10),
      child: InkWell(
        borderRadius: BorderRadius.circular(10),
        onTap: onTap,
        child: Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(10),
            border: Border.all(color: border),
          ),
          alignment: Alignment.center,
          child: Text(
            label,
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
          ),
        ),
      ),
    );
  }
}
