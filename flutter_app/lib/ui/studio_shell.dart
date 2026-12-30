/// Responsive Darts Analytics Studio Shell mirroring all 8 workspaces of
/// `app/dashboard.py` with live Supabase data, global Filter popup, and
/// in-app Settings / Update dialog.
library;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';

import '../data/studio_filters.dart';
import '../data/studio_repository.dart';
import '../data/update_service.dart';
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
  int _gegnerDruckTab = 0;
  StudioFilters _filters = StudioFilters.defaults;
  StudioBundle? _bundle;
  bool _loading = true;
  String? _error;
  UpdateInfo? _updateInfo;

  @override
  void initState() {
    super.initState();
    if (widget.initialBundle != null) {
      _bundle = widget.initialBundle;
      _loading = false;
    } else {
      _loadData();
      _checkForUpdateSilently();
    }
  }

  Future<void> _checkForUpdateSilently() async {
    final info = await UpdateService.instance.checkForUpdate();
    if (!mounted) return;
    setState(() => _updateInfo = info);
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

  void _jumpToWorkspace(int index, {int? subTab}) {
    setState(() {
      _selectedIndex = index;
      if (index == 6 && subTab != null) {
        _gegnerDruckTab = subTab;
      }
    });
  }

  Future<void> _openFilterSheet() async {
    final result = await showModalBottomSheet<StudioFilters>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CockpitColors.bgDeep,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => _GlobalFilterSheet(initial: _filters),
    );
    if (result != null && mounted) {
      setState(() => _filters = result);
    }
  }

  Future<void> _openSettingsDialog() async {
    await showDialog<void>(
      context: context,
      builder: (ctx) => _SettingsUpdateDialog(
        bundle: _bundle,
        initialUpdateInfo: _updateInfo,
        onUpdateInfoChanged: (info) {
          if (mounted) setState(() => _updateInfo = info);
        },
      ),
    );
  }

  Widget _buildWorkspace(StudioBundle bundle) {
    return switch (_selectedIndex) {
      0 => OverviewView(
          bundle: bundle,
          filters: _filters,
          onJumpToWorkspace: _jumpToWorkspace,
        ),
      1 => Wm2027View(bundle: bundle),
      2 => GesamtstatsView(bundle: bundle),
      3 => BigGameView(bundle: bundle, filters: _filters),
      4 => MatchRankingView(bundle: bundle, filters: _filters),
      5 => SpielerDnaView(bundle: bundle, filters: _filters),
      6 => GegnerDruckView(
          bundle: bundle,
          filters: _filters,
          initialTab: _gegnerDruckTab,
        ),
      _ => PdcOpenView(bundle: bundle, filters: _filters),
    };
  }

  @override
  Widget build(BuildContext context) {
    final bool isWide = MediaQuery.of(context).size.width >= 880;
    final bundle = _bundle;
    final hasUpdate = _updateInfo?.hasUpdate ?? false;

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
            const Flexible(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'DARTS ANALYTICS STUDIO',
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    'TELEMETRY COCKPIT • SUPABASE LIVE',
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 9.5,
                      color: CockpitColors.accentSky,
                      letterSpacing: 0.9,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          if (bundle != null && isWide)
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
            tooltip: 'Globale Filter (Top-N, Gegner, Turnier)',
            onPressed: _openFilterSheet,
            icon: Badge(
              isLabelVisible: _filters.hasActiveFilters,
              label: Text('${_filters.activeCount}'),
              backgroundColor: CockpitColors.accentSky,
              textColor: CockpitColors.bgDeep,
              child: const Icon(Icons.tune_rounded),
            ),
          ),
          IconButton(
            tooltip: 'Einstellungen & App-Update',
            onPressed: _openSettingsDialog,
            icon: Badge(
              isLabelVisible: hasUpdate,
              backgroundColor: CockpitColors.accentAmber,
              child: const Icon(Icons.settings_outlined),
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
                          child: Column(
                            children: [
                              if (_filters.hasActiveFilters)
                                _ActiveFilterBar(
                                  filters: _filters,
                                  onEdit: _openFilterSheet,
                                  onReset: () => setState(
                                    () => _filters = StudioFilters.defaults,
                                  ),
                                ),
                              Expanded(
                                child: RefreshIndicator(
                                  onRefresh: _loadData,
                                  child: _buildWorkspace(bundle!),
                                ),
                              ),
                            ],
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
                        if (_filters.hasActiveFilters)
                          _ActiveFilterBar(
                            filters: _filters,
                            onEdit: _openFilterSheet,
                            onReset: () => setState(
                              () => _filters = StudioFilters.defaults,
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

class _ActiveFilterBar extends StatelessWidget {
  const _ActiveFilterBar({
    required this.filters,
    required this.onEdit,
    required this.onReset,
  });

  final StudioFilters filters;
  final VoidCallback onEdit;
  final VoidCallback onReset;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      color: CockpitColors.bgSurface,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      child: Row(
        children: [
          const Icon(
            Icons.filter_alt_rounded,
            size: 15,
            color: CockpitColors.accentSky,
          ),
          const SizedBox(width: 6),
          Expanded(
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  for (final label in filters.activeLabels)
                    Padding(
                      padding: const EdgeInsets.only(right: 6),
                      child: ActionChip(
                        visualDensity: VisualDensity.compact,
                        label: Text(
                          label,
                          style: const TextStyle(fontSize: 11),
                        ),
                        onPressed: onEdit,
                      ),
                    ),
                ],
              ),
            ),
          ),
          TextButton(
            onPressed: onReset,
            style: TextButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 8),
              minimumSize: const Size(0, 28),
            ),
            child: const Text('Reset', style: TextStyle(fontSize: 11)),
          ),
        ],
      ),
    );
  }
}

class _GlobalFilterSheet extends StatefulWidget {
  const _GlobalFilterSheet({required this.initial});
  final StudioFilters initial;

  @override
  State<_GlobalFilterSheet> createState() => _GlobalFilterSheetState();
}

class _GlobalFilterSheetState extends State<_GlobalFilterSheet> {
  late StudioFilters _draft;

  static const List<int?> _rankOptions = [null, 8, 16, 20, 32, 64];
  static const List<int?> _oppOptions = [null, 8, 16, 32];
  static const Map<String, String> _scopeOptions = {
    'all': 'Alle Turniere',
    'majors': 'Nur Majors',
    'tv': 'Nur TV',
    'floor': 'Nur Floor',
  };

  @override
  void initState() {
    super.initState();
    _draft = widget.initial;
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.tune_rounded, color: CockpitColors.accentSky),
                  const SizedBox(width: 8),
                  const Expanded(
                    child: Text(
                      'Globale Studio-Filter',
                      style:
                          TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                  ),
                  TextButton(
                    onPressed: () =>
                        setState(() => _draft = StudioFilters.defaults),
                    child: const Text('Zurücksetzen'),
                  ),
                ],
              ),
              const SizedBox(height: 12),

              const Text(
                'Spieler-Fokus (PDC Order of Merit)',
                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  for (final r in _rankOptions)
                    ChoiceChip(
                      label: Text(r == null ? 'Alle' : 'Top $r'),
                      selected: _draft.maxDisplayRank == r,
                      onSelected: (_) => setState(
                        () => _draft = r == null
                            ? _draft.copyWith(clearDisplayRank: true)
                            : _draft.copyWith(maxDisplayRank: r),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 14),

              const Text(
                'Gegner-Fokus (Gegner-Effekt, Druck, Punish & Match Rating)',
                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 2),
              const Text(
                'Nutzt exakt vorberechnete Gegner-Slices aus Supabase.',
                style: TextStyle(
                  fontSize: 11,
                  color: CockpitColors.textSecondary,
                ),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  for (final o in _oppOptions)
                    ChoiceChip(
                      label: Text(o == null ? 'Alle Gegner' : 'Gegner Top $o'),
                      selected: _draft.maxOppRank == o,
                      onSelected: (_) => setState(
                        () => _draft = o == null
                            ? _draft.copyWith(clearOppRank: true)
                            : _draft.copyWith(maxOppRank: o),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 14),

              const Text(
                'Turnier-Kategorie (Match-Ranking)',
                style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  for (final e in _scopeOptions.entries)
                    ChoiceChip(
                      label: Text(e.value),
                      selected: _draft.tournamentScope == e.key,
                      onSelected: (_) => setState(
                        () => _draft = _draft.copyWith(tournamentScope: e.key),
                      ),
                    ),
                ],
              ),
              const SizedBox(height: 14),

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Mindest-Average (3DA)',
                    style:
                        TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    _draft.minAvg <= 0
                        ? 'Aus'
                        : '≥ ${_draft.minAvg.toStringAsFixed(0)}',
                    style: const TextStyle(
                      color: CockpitColors.accentSky,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
              Slider(
                value: _draft.minAvg.clamp(0.0, 102.0),
                min: 0,
                max: 102,
                divisions: 17,
                onChanged: (v) => setState(
                  () => _draft = _draft.copyWith(minAvg: v < 75 ? 0 : v),
                ),
              ),

              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Mindestanzahl Matches',
                    style:
                        TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    _draft.minMatches <= 0 ? 'Alle' : '≥ ${_draft.minMatches}',
                    style: const TextStyle(
                      color: CockpitColors.accentSky,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
              Slider(
                value: _draft.minMatches.toDouble().clamp(0, 30),
                min: 0,
                max: 30,
                divisions: 15,
                onChanged: (v) => setState(
                  () => _draft = _draft.copyWith(minMatches: v.round()),
                ),
              ),
              const SizedBox(height: 12),

              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: () => Navigator.of(context).pop(_draft),
                  icon: const Icon(Icons.check_rounded),
                  label: const Text('Filter anwenden'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SettingsUpdateDialog extends StatefulWidget {
  const _SettingsUpdateDialog({
    required this.bundle,
    required this.initialUpdateInfo,
    required this.onUpdateInfoChanged,
  });

  final StudioBundle? bundle;
  final UpdateInfo? initialUpdateInfo;
  final ValueChanged<UpdateInfo> onUpdateInfoChanged;

  @override
  State<_SettingsUpdateDialog> createState() => _SettingsUpdateDialogState();
}

class _SettingsUpdateDialogState extends State<_SettingsUpdateDialog> {
  UpdateInfo? _info;
  bool _checking = false;

  @override
  void initState() {
    super.initState();
    _info = widget.initialUpdateInfo;
  }

  Future<void> _checkNow() async {
    setState(() => _checking = true);
    final res = await UpdateService.instance.checkForUpdate();
    if (!mounted) return;
    setState(() {
      _info = res;
      _checking = false;
    });
    widget.onUpdateInfoChanged(res);
  }

  Future<void> _installApk() async {
    final url = _info?.apkUrl ?? kDirectApkUrl;
    final ok = await UpdateService.instance.launchApkInstall(url);
    if (!mounted) return;
    if (!ok) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Download-Link konnte nicht geöffnet werden.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final info = _info;
    final buildText = kAppBuildNumber > 0 ? '#$kAppBuildNumber' : 'dev';

    return AlertDialog(
      backgroundColor: CockpitColors.bgSurface,
      title: const Row(
        children: [
          Icon(Icons.system_update_rounded, color: CockpitColors.accentSky),
          SizedBox(width: 8),
          Text('Einstellungen & Updates', style: TextStyle(fontSize: 16)),
        ],
      ),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Installierte Version: v$kAppVersion (Build $buildText)',
              style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
            ),
            const SizedBox(height: 6),
            if (widget.bundle != null)
              Text(
                'Supabase Live: ${widget.bundle!.datasetCount} Datensätze verbunden',
                style: const TextStyle(
                  fontSize: 12,
                  color: CockpitColors.accentEmerald,
                ),
              ),
            const Divider(height: 20, color: CockpitColors.borderSubtle),
            if (_checking)
              const Row(
                children: [
                  SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                  SizedBox(width: 10),
                  Text('Prüfe GitHub Release...', style: TextStyle(fontSize: 12)),
                ],
              )
            else if (info == null)
              const Text(
                'Tippe auf „Nach Updates suchen“, um die neueste APK-Version abzurufen.',
                style:
                    TextStyle(fontSize: 12, color: CockpitColors.textSecondary),
              )
            else if (info.error != null)
              Text(
                'Update-Prüfung fehlgeschlagen: ${info.error}',
                style: const TextStyle(
                  fontSize: 12,
                  color: CockpitColors.accentRose,
                ),
              )
            else if (info.hasUpdate)
              Text(
                'Neues Update verfügbar: Build #${info.latestBuild}! Tippe unten zum direkten Herunterladen & Installieren.',
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  color: CockpitColors.accentAmber,
                ),
              )
            else
              Text(
                'Deine App ist aktuell (Neuester Release-Build: ${info.latestBuild != null ? '#${info.latestBuild}' : 'unbekannt'}).',
                style: const TextStyle(
                  fontSize: 12,
                  color: CockpitColors.accentEmerald,
                ),
              ),
            const SizedBox(height: 12),
            if (kIsWeb)
              const Text(
                'Web-App: Neue Versionen werden automatisch beim Neuladen der Seite aktiv.',
                style:
                    TextStyle(fontSize: 11.5, color: CockpitColors.textMuted),
              )
            else
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _installApk,
                  icon: const Icon(Icons.download_rounded),
                  label: Text(
                    info?.hasUpdate == true
                        ? 'Update jetzt laden & installieren'
                        : 'Aktuelle APK laden & installieren',
                  ),
                ),
              ),
          ],
        ),
      ),
      actions: [
        TextButton.icon(
          onPressed: _checking ? null : _checkNow,
          icon: const Icon(Icons.refresh_rounded, size: 16),
          label: const Text('Prüfen'),
        ),
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Schließen'),
        ),
      ],
    );
  }
}
