import 'package:http/http.dart' as http;

class HencroApiClient {
  HencroApiClient({http.Client? client}) : _client = client ?? http.Client();

  final http.Client _client;
  static const baseUrl = String.fromEnvironment('HENCRO_API_URL');

  bool get isConfigured => baseUrl.trim().isNotEmpty;

  Future<bool> checkHealth() async {
    if (!isConfigured) return false;
    final uri = Uri.parse(baseUrl).resolve('/health');
    try {
      final response = await _client.get(uri).timeout(const Duration(seconds: 8));
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  void close() => _client.close();
}
