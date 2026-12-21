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

  void close() => _client.close();
}
