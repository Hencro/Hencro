import 'dart:convert';

import 'package:http/http.dart' as http;

class HencroApiClient {
  HencroApiClient({http.Client? client}) : _client = client ?? http.Client();

  final http.Client _client;
  static const baseUrl = String.fromEnvironment('HENCRO_API_URL');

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
