import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';

class HencroApiClient {
  HencroApiClient({http.Client? client}) : _client = _OwnerClient(client ?? http.Client());

  final http.Client _client;
  static const baseUrl = String.fromEnvironment('HENCRO_API_URL');

  // Memory only: never put credentials in the build, URL or browser storage.
  static String? _accessKey;
  static final authenticated = ValueNotifier<bool>(false);

  static Future<void> signIn(String key) async {
    if (key.length < 32 || key.length > 128 || RegExp(r'[^A-Za-z0-9_-]').hasMatch(key)) {
      throw Exception('Der Zugangsschlüssel muss 32–128 Zeichen aus A–Z, a–z, 0–9, _ oder - enthalten.');
    }
    final uri = Uri.parse(baseUrl).resolve('/api/v1/auth/session');
    if (uri.scheme != 'https') {
      throw Exception('Anmeldung erfordert eine HTTPS-Verbindung.');
    }
    final client = http.Client();
    try {
      final request = http.Request('GET', uri)
        ..followRedirects = false
        ..headers['Authorization'] = 'Bearer $key';
      final response = await http.Response.fromStream(await client.send(request).timeout(const Duration(seconds: 15))).timeout(const Duration(seconds: 15));
      if (response.statusCode == 401) throw Exception('Zugangsschlüssel ungültig.');
      if (response.statusCode == 503) throw Exception('Zugangsschutz auf dem Server noch nicht eingerichtet.');
      if (response.statusCode != 200) throw Exception('Anmeldung derzeit nicht möglich.');
      final data = jsonDecode(response.body);
      if (data is! Map || data['authenticated'] != true) throw Exception('Anmeldung vom Server nicht bestätigt.');
      _accessKey = key;
      authenticated.value = true;
    } finally {
      client.close();
    }
  }

  static void signOut() {
    _accessKey = null;
    authenticated.value = false;
  }

  bool get isConfigured => baseUrl.trim().isNotEmpty;

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse(baseUrl).resolve(path).replace(queryParameters: query);

  Future<bool> checkHealth() async {
    if (!isConfigured) return false;
    try {
      final result = await _client.get(_uri('/health')).timeout(const Duration(seconds: 8));
      return result.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>> syncKraken({String interval = '1h', int limit = 500}) async {
    if (!isConfigured) throw Exception('Backend-Adresse fehlt.');
    final result = await _client.post(
      _uri('/api/v1/market-data/kraken/sync', {'interval': interval, 'limit': '$limit'}),
    ).timeout(const Duration(seconds: 25));
    if (result.statusCode != 200) {
      throw Exception('Kraken-Synchronisierung fehlgeschlagen (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchCandles({String interval = '1h', int limit = 100}) async {
    if (!isConfigured) throw Exception('Backend-Adresse fehlt.');
    final result = await _client.get(
      _uri('/api/v1/market-data/candles', {
        'instrument_id': 'crypto:btc-eur',
        'interval': interval,
        'limit': '$limit',
      }),
    ).timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Marktdaten konnten nicht geladen werden (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> setAutomaticMode() async {
    final result = await _client.put(
      _uri('/api/v1/settings/mode', {'mode': 'automatic'}),
    ).timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Automatic-Modus konnte nicht aktiviert werden (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> liveMarketStatus() async {
    final result = await _client.get(_uri('/api/v1/market-data/live/status'))
        .timeout(const Duration(seconds: 8));
    if (result.statusCode != 200) {
      throw Exception('Live-Marktdatenstatus nicht verfügbar.');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> paperPortfolio() async {
    final result = await _client.get(_uri('/api/v1/portfolio'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Server-Portfolio nicht verfügbar.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> botStatus() async {
    final result = await _client.get(_uri('/api/v1/bot/status'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Bot-Status nicht verfügbar.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> startBot() async {
    final result = await _client.post(_uri('/api/v1/bot/start'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Bot konnte nicht gestartet werden (${result.statusCode}): ${result.body}');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> stopBot() async {
    final result = await _client.post(_uri('/api/v1/bot/stop'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Bot konnte nicht gestoppt werden.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> tickBot() async {
    final result = await _client.post(
      _uri('/api/v1/bot/tick'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'instrument_id': 'crypto:btc-eur',
        'interval': '1h',
        'fast_period': 5,
        'slow_period': 20,
        'order_budget_eur': 50,
      }),
    ).timeout(const Duration(seconds: 20));
    if (result.statusCode != 200) {
      throw Exception('Bot-Auswertung fehlgeschlagen (${result.statusCode}): ${result.body}');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  void close() => _client.close();
}
).hasMatch(key)) {
      throw Exception('Der Zugangsschlüssel muss 32–128 Zeichen aus A–Z, a–z, 0–9, _ oder - enthalten.');
    }
    final uri = Uri.parse(baseUrl).resolve('/api/v1/auth/session');
    if (uri.scheme != 'https') {
      throw Exception('Anmeldung erfordert eine HTTPS-Verbindung.');
    }
    final client = http.Client();
    try {
      final request = http.Request('GET', uri)
        ..followRedirects = false
        ..headers['Authorization'] = 'Bearer $key';
      final response = await http.Response.fromStream(await client.send(request).timeout(const Duration(seconds: 15))).timeout(const Duration(seconds: 15));
      if (response.statusCode == 401) throw Exception('Zugangsschlüssel ungültig.');
      if (response.statusCode == 503) throw Exception('Zugangsschutz auf dem Server noch nicht eingerichtet.');
      if (response.statusCode != 200) throw Exception('Anmeldung derzeit nicht möglich.');
      final data = jsonDecode(response.body);
      if (data is! Map || data['authenticated'] != true) throw Exception('Anmeldung vom Server nicht bestätigt.');
      _accessKey = key;
      authenticated.value = true;
    } finally {
      client.close();
    }
  }

  static void signOut() {
    _accessKey = null;
    authenticated.value = false;
  }

  bool get isConfigured => baseUrl.trim().isNotEmpty;

  Uri _uri(String path, [Map<String, String>? query]) =>
      Uri.parse(baseUrl).resolve(path).replace(queryParameters: query);

  Future<bool> checkHealth() async {
    if (!isConfigured) return false;
    try {
      final result = await _client.get(_uri('/health')).timeout(const Duration(seconds: 8));
      return result.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>> syncKraken({String interval = '1h', int limit = 500}) async {
    if (!isConfigured) throw Exception('Backend-Adresse fehlt.');
    final result = await _client.post(
      _uri('/api/v1/market-data/kraken/sync', {'interval': interval, 'limit': '$limit'}),
    ).timeout(const Duration(seconds: 25));
    if (result.statusCode != 200) {
      throw Exception('Kraken-Synchronisierung fehlgeschlagen (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchCandles({String interval = '1h', int limit = 100}) async {
    if (!isConfigured) throw Exception('Backend-Adresse fehlt.');
    final result = await _client.get(
      _uri('/api/v1/market-data/candles', {
        'instrument_id': 'crypto:btc-eur',
        'interval': interval,
        'limit': '$limit',
      }),
    ).timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Marktdaten konnten nicht geladen werden (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> setAutomaticMode() async {
    final result = await _client.put(
      _uri('/api/v1/settings/mode', {'mode': 'automatic'}),
    ).timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Automatic-Modus konnte nicht aktiviert werden (${result.statusCode}).');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> liveMarketStatus() async {
    final result = await _client.get(_uri('/api/v1/market-data/live/status'))
        .timeout(const Duration(seconds: 8));
    if (result.statusCode != 200) {
      throw Exception('Live-Marktdatenstatus nicht verfügbar.');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> paperPortfolio() async {
    final result = await _client.get(_uri('/api/v1/portfolio'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Server-Portfolio nicht verfügbar.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> botStatus() async {
    final result = await _client.get(_uri('/api/v1/bot/status'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Bot-Status nicht verfügbar.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> startBot() async {
    final result = await _client.post(_uri('/api/v1/bot/start'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) {
      throw Exception('Bot konnte nicht gestartet werden (${result.statusCode}): ${result.body}');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> stopBot() async {
    final result = await _client.post(_uri('/api/v1/bot/stop'))
        .timeout(const Duration(seconds: 12));
    if (result.statusCode != 200) throw Exception('Bot konnte nicht gestoppt werden.');
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> tickBot() async {
    final result = await _client.post(
      _uri('/api/v1/bot/tick'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'instrument_id': 'crypto:btc-eur',
        'interval': '1h',
        'fast_period': 5,
        'slow_period': 20,
        'order_budget_eur': 50,
      }),
    ).timeout(const Duration(seconds: 20));
    if (result.statusCode != 200) {
      throw Exception('Bot-Auswertung fehlgeschlagen (${result.statusCode}): ${result.body}');
    }
    return jsonDecode(result.body) as Map<String, dynamic>;
  }

  void close() => _client.close();
}


class _OwnerClient extends http.BaseClient {
  _OwnerClient(this.inner);
  final http.Client inner;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    final key = HencroApiClient._accessKey;
    final target = Uri.tryParse(HencroApiClient.baseUrl);
    if (key != null && target != null && target.scheme == 'https' &&
        request.url.origin == target.origin && request.url.path != '/health') {
      request.headers['Authorization'] = 'Bearer $key';
      request.followRedirects = false;
    }
    final response = await inner.send(request);
    if (response.statusCode == 401 && key != null && HencroApiClient._accessKey == key) {
      HencroApiClient.signOut();
    }
    return response;
  }

  @override
  void close() => inner.close();
}
