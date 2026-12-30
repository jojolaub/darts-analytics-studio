/// Responsive Darts Analytics Studio Shell mirroring all 8 workspaces of
/// `app/dashboard.py` with live Supabase data and pull-to-refresh.
library;

import 'package:flutter/material.dart';

import '../data/studio_repository.dart';
import 'theme.dart';
import 'views/big_game_view.dart';
import 'views/gegner_druck_view.dart';
import 'views/gesamtstats_view.dart';
import 'views/match_ranking_view.dart';
import 'views/overview_view.dart';
import 'views/pdc_open_view.dart';
import 'views/spieler_dna_view.dart';
import 'views/wm_2027_view.dart';

class _WorkspaceMeta {
  const _WorkspaceMeta(this.label, this.icon);
  final String label;
  final IconData icon;
}

const List<_WorkspaceMeta> _workspaces = [
  _WorkspaceMeta('Übersicht', Icons.dashboard_outlined),
  _WorkspaceMeta('WM 2027', Icons.emoji_events_outlined),
  _WorkspaceMeta('Gesamtstats', Icons.bar_chart_rounded),
  _WorkspaceMeta('Big-Game', Icons.whatshot_outlined),
  _WorkspaceMeta('Match-Ranking', Icons.leaderboard_outlined),
  _WorkspaceMeta('Spieler-DNA', Icons.fingerprint_rounded),
  _WorkspaceMeta('Gegner & Druck', Icons.psychology_outlined),
  _WorkspaceMeta('PDC Open Data', Icons.show_chart_rounded),
];

class StudioShell extends StatefulWidget {
  const StudioShell({super.key, this.initialBundle});
  final StudioBundle? initialBundle;

  @override
  State<StudioShell> createState() => _StudioShellState();
}

class _StudioShellState extends State<StudioShell> {
  int _selectedIndex = 0;
  StudioBundle? _bundle;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    if (widget.initialBundle != null) {
      _bundle = widget.initialBundle;
      _loading = false;
    } else {
      _loadData();
    }
  }

  Future<void> _loadData() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await StudioRepository.instance.fetchAllSnapshots();
      if (!mounted) return;
      setState(() {
        _bundle = data;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _loading = false;
      });
    }
  }

  Widget _buildWorkspace(StudioBundle bundle) {
    return switch (_selectedIndex) {
      0 => OverviewView(
          bundle: bundle,
          onJumpToWorkspace: (i) => setState(() => _selectedIndex = i),
        ),
      1 => Wm2027View(bundle: bundle),
      2 => GesamtstatsView(bundle: bundle),
      3 => BigGameView(bundle: bundle),
      4 => MatchRankingView(bundle: bundle),
      5 => SpielerDnaView(bundle: bundle),
      6 => GegnerDruckView(bundle: bundle),
      _ => PdcOpenView(bundle: bundle),
    };
  }

  @override
  Widget build(BuildContext context) {
    final bool isWide = MediaQuery.of(context).size.width >= 880;
    final bundle = _bundle;

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            Container(
              width: 30,
              height: 30,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(8),
                gradient: const LinearGradient(
                  colors: [CockpitColors.accentBlue, CockpitColors.accentSky],
                ),
              ),
              alignment: Alignment.center,
              child: const Text(
                'DA',
                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 13),
              ),
            ),
            const SizedBox(width: 10),
            const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'DARTS ANALYTICS STUDIO',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
                ),
                Text(
                  'TELEMETRY COCKPIT • SUPABASE LIVE',
                  style: TextStyle(
                    fontSize: 9.5,
                    color: CockpitColors.accentSky,
                    letterSpacing: 1.0,
                  ),
                ),
              ],
            ),
          ],
        ),
        actions: [
          if (bundle != null)
            Padding(
              padding: const EdgeInsets.only(right: 4),
              child: Chip(
                avatar: const Icon(
                  Icons.cloud_done_outlined,
                  size: 15,
                  color: CockpitColors.accentEmerald,
                ),
                label: Text(
                  'Supabase • ${bundle.datasetCount}',
                  style: const TextStyle(fontSize: 11),
                ),
                backgroundColor: CockpitColors.bgSurface,
                side: const BorderSide(color: CockpitColors.accentEmerald),
              ),
            ),
          IconButton(
            tooltip: 'Daten aus Supabase neu laden',
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadData,
          ),
        ],
      ),
      body: _loading
          ? const Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CircularProgressIndicator(),
                  SizedBox(height: 12),
                  Text(
                    'Lade Darts Analytics Studio aus Supabase...',
                    style: TextStyle(color: CockpitColors.textSecondary),
                  ),
                ],
              ),
            )
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(
                          Icons.cloud_off_rounded,
                          size: 44,
                          color: CockpitColors.accentRose,
                        ),
                        const SizedBox(height: 12),
                        const Text(
                          'Verbindung zu Supabase fehlgeschlagen',
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          _error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(
                            fontSize: 12,
                            color: CockpitColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 16),
                        FilledButton.icon(
                          onPressed: _loadData,
                          icon: const Icon(Icons.refresh_rounded),
                          label: const Text('Erneut verbinden'),
                        ),
                      ],
                    ),
                  ),
                )
              : isWide
                  ? Row(
                      children: [
                        NavigationRail(
                          selectedIndex: _selectedIndex,
                          onDestinationSelected: (i) =>
                              setState(() => _selectedIndex = i),
                          backgroundColor: CockpitColors.bgDeep,
                          extended: MediaQuery.of(context).size.width >= 1120,
                          destinations: [
                            for (final w in _workspaces)
                              NavigationRailDestination(
                                icon: Icon(w.icon),
                                label: Text(w.label),
                              ),
                          ],
                        ),
                        const VerticalDivider(
                          width: 1,
                          color: CockpitColors.borderSubtle,
                        ),
                        Expanded(
                          child: RefreshIndicator(
                            onRefresh: _loadData,
                            child: _buildWorkspace(bundle!),
                          ),
                        ),
                      ],
                    )
                  : Column(
                      children: [
                        SizedBox(
                          height: 48,
                          child: ListView.separated(
                            scrollDirection: Axis.horizontal,
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 6,
                            ),
                            itemCount: _workspaces.length,
                            separatorBuilder: (context, index) =>
                                const SizedBox(width: 6),
                            itemBuilder: (context, i) {
                              final w = _workspaces[i];
                              return ChoiceChip(
                                avatar: Icon(w.icon, size: 15),
                                label: Text(w.label),
                                selected: _selectedIndex == i,
                                onSelected: (_) =>
                                    setState(() => _selectedIndex = i),
                              );
                            },
                          ),
                        ),
                        const Divider(
                          height: 1,
                          color: CockpitColors.borderSubtle,
                        ),
                        Expanded(
                          child: RefreshIndicator(
                            onRefresh: _loadData,
                            child: _buildWorkspace(bundle!),
                          ),
                        ),
                      ],
                    ),
    );
  }
}
