/// In-app update checker for Darts Analytics Studio.
///
/// Queries the GitHub Releases API (`releases/latest`), parses the CI-injected
/// `BUILD_NUMBER: N` marker, and launches the direct APK download URL on
/// Android so updates can be installed from inside the app settings.
library;

import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:url_launcher/url_launcher.dart';

const String kAppVersion = '2.1.0';
const int kAppBuildNumber =
    int.fromEnvironment('APP_BUILD_NUMBER', defaultValue: 0);

const String kLatestReleaseApi =
    'https://api.github.com/repos/jojolaub/darts-analytics-studio/releases/latest';
const String kDirectApkUrl =
    'https://github.com/jojolaub/darts-analytics-studio/releases/latest/download/darts-cockpit.apk';

class UpdateInfo {
  const UpdateInfo({
    required this.currentBuild,
    required this.latestBuild,
    required this.publishedAt,
    required this.releaseTitle,
    required this.apkUrl,
    this.error,
  });

  final int currentBuild;
  final int? latestBuild;
  final String? publishedAt;
  final String? releaseTitle;
  final String apkUrl;
  final String? error;

  bool get hasUpdate => latestBuild != null && latestBuild! > currentBuild;
}

class UpdateService {
  UpdateService._();
  static final UpdateService instance = UpdateService._();

  static final RegExp _buildPattern = RegExp(r'BUILD_NUMBER:\s*(\d+)');

  /// Extracts `BUILD_NUMBER: N` from GitHub Release notes.
  static int? parseBuildNumber(String? releaseNotes) {
    if (releaseNotes == null || releaseNotes.isEmpty) return null;
    final match = _buildPattern.firstMatch(releaseNotes);
    if (match == null) return null;
    return int.tryParse(match.group(1) ?? '');
  }

  Future<UpdateInfo> checkForUpdate({http.Client? client}) async {
    final httpClient = client ?? http.Client();
    try {
      final response = await httpClient
          .get(
            Uri.parse(kLatestReleaseApi),
            headers: const {'Accept': 'application/vnd.github+json'},
          )
          .timeout(const Duration(seconds: 8));

      if (response.statusCode != 200) {
        return UpdateInfo(
          currentBuild: kAppBuildNumber,
          latestBuild: null,
          publishedAt: null,
          releaseTitle: null,
          apkUrl: kDirectApkUrl,
          error: 'GitHub API HTTP ${response.statusCode}',
        );
      }

      final Map<String, dynamic> data =
          jsonDecode(response.body) as Map<String, dynamic>;
      final notes = data['body'] as String?;
      final published = data['published_at'] as String?;
      final title = data['name'] as String?;
      final latestBuild = parseBuildNumber(notes);

      String apkUrl = kDirectApkUrl;
      final assets = data['assets'];
      if (assets is List) {
        for (final asset in assets) {
          if (asset is Map &&
              '${asset['name']}'.endsWith('.apk') &&
              asset['browser_download_url'] != null) {
            apkUrl = '${asset['browser_download_url']}';
            break;
          }
        }
      }

      return UpdateInfo(
        currentBuild: kAppBuildNumber,
        latestBuild: latestBuild,
        publishedAt: published,
        releaseTitle: title,
        apkUrl: apkUrl,
      );
    } catch (e) {
      return UpdateInfo(
        currentBuild: kAppBuildNumber,
        latestBuild: null,
        publishedAt: null,
        releaseTitle: null,
        apkUrl: kDirectApkUrl,
        error: e.toString(),
      );
    } finally {
      if (client == null) {
        httpClient.close();
      }
    }
  }

  Future<bool> launchApkInstall([String url = kDirectApkUrl]) async {
    final uri = Uri.parse(url);
    return launchUrl(uri, mode: LaunchMode.externalApplication);
  }
}
