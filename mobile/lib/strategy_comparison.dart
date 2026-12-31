import 'package:flutter/material.dart';
import 'paper_details.dart';
import 'services/api_client.dart';

class StrategyComparisonCard extends StatefulWidget {
  const StrategyComparisonCard({super.key});
  @override
  State<StrategyComparisonCard> createState() => _StrategyComparisonCardState();
}

class _StrategyComparisonCardState extends State<StrategyComparisonCard> {
  final api = HencroApiClient();
  bool busy = false;
  String? error;
  Map<String, dynamic>? comparison;

  Future<void> run() async {
    if (busy) return;
    setState(() { busy = true; error = null; comparison = null; });
    try {
      final result = await api.compareCostFilter();
      if (mounted) setState(() => comparison = result);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    api.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(14),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('STRATEGIEVERGLEICH', style: TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        const Text('Vergleicht die bisherige Strategie mit einem experimentellen Kostenfilter auf denselben historischen BTC/EUR-Minutenkerzen (bis zu 720). Keine Änderung am laufenden Bot.'),
        const SizedBox(height: 8),
        FilledButton.tonal(onPressed: busy ? null : run,
          child: Text(busy ? 'Vergleich läuft …' : 'Historischen Vergleich starten')),
        if (busy) const LinearProgressIndicator(),
        if (error != null) Text(error!, style: const TextStyle(color: Colors.orangeAccent)),
        if (comparison != null) ...[
          for (final name in ['baseline', 'candidate'])
            if (comparison![name] is Map) _result(name, comparison![name] as Map),
          const Text('Zwei angenommene Kursverläufe innerhalb jeder Kerze. Modellgebühren und fester Spread; kein echter Tick-Backtest, keine Prognose. Auch weniger Trades oder ein besseres Testergebnis belegen keine dauerhafte Rentabilität.', style: TextStyle(fontSize: 11)),
        ],
      ]),
    ),
  );

  Widget _result(String name, Map data) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
    const Divider(),
    Text(name == 'baseline' ? 'Bisherige Strategie' : 'Experimenteller Kostenfilter', style: const TextStyle(fontWeight: FontWeight.bold)),
    Text('${data['candles']} Kerzen · ${paperTime(data['from'])} – ${paperTime(data['to'])}', style: const TextStyle(fontSize: 11)),
    for (final scenario in (data['scenarios'] as List? ?? []).whereType<Map>()) ...[
      const SizedBox(height: 8),
      Text(scenario['assumed_intrabar_path'] == 'open-high-low-close' ? 'Verlauf: Eröffnung – Hoch – Tief – Schluss' : 'Verlauf: Eröffnung – Tief – Hoch – Schluss', style: const TextStyle(fontSize: 11)),
      for (final account in (scenario['variants'] as List? ?? []).whereType<Map>())
        Padding(padding: const EdgeInsets.only(top: 5), child: Text(
          '${account['leverage']}x · Netto ${paperFormat(account['net_return_pct'], suffix: ' %')} · ${account['closed_trades']} Abschlüsse · Max. Rückgang ${paperFormat(account['max_sampled_drawdown_pct'], suffix: ' %')}')),
    ],
  ]);
}
