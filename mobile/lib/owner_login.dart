import 'package:flutter/material.dart';
import 'services/api_client.dart';

class OwnerLogin extends StatefulWidget {
  const OwnerLogin({super.key});
  @override
  State<OwnerLogin> createState() => _OwnerLoginState();
}

class _OwnerLoginState extends State<OwnerLogin> {
  final _key = TextEditingController();
  bool _busy = false;
  String? _error;

  Future<void> _signIn() async {
    if (_busy) return;
    setState(() { _busy = true; _error = null; });
    try {
      await HencroApiClient.signIn(_key.text.trim());
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _key.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              const Icon(Icons.lock_outline, color: Color(0xFF43D6A0), size: 44),
              const SizedBox(height: 18),
              const Text('HENCRO', textAlign: TextAlign.center, style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold, letterSpacing: 4)),
              const SizedBox(height: 8),
              const Text('Privater Zugang · Virtueller Handel', textAlign: TextAlign.center),
              const SizedBox(height: 32),
              TextField(controller: _key, obscureText: true, autocorrect: false,
                enableSuggestions: false, textInputAction: TextInputAction.done,
                enabled: !_busy, onSubmitted: (_) => _signIn(),
                decoration: const InputDecoration(labelText: 'Zugangsschlüssel', border: OutlineInputBorder(), prefixIcon: Icon(Icons.key))),
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(_error!, style: const TextStyle(color: Colors.orangeAccent)),
              ],
              const SizedBox(height: 16),
              FilledButton(onPressed: _busy ? null : _signIn, child: Text(_busy ? 'Anmeldung läuft …' : 'Anmelden')),
              const SizedBox(height: 14),
              const Text('Dein Schlüssel wird nicht dauerhaft im Browser gespeichert. Beim Abmelden oder Neuladen ist eine erneute Anmeldung erforderlich. Der Serverbot läuft unabhängig davon weiter.', style: TextStyle(color: Color(0xFF8995A3), fontSize: 12)),
            ]),
          ),
        ),
      ),
    ),
  );
}
