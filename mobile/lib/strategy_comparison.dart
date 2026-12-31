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


class ResearchComparisonCard extends StatefulWidget {
  const ResearchComparisonCard({super.key});
  @override
  State<ResearchComparisonCard> createState() => _ResearchComparisonCardState();
}

class _ResearchComparisonCardState extends State<ResearchComparisonCard> {
  final api = HencroApiClient();
  int limit = 720;
  int fee = 26;
  bool busy = false;
  String? error;
  Map<String, dynamic>? result;
  static const labels = {
    'cash': 'Ohne Handel', 'baseline': 'Bisherige Trendstrategie',
    'trend_cost': 'Trend + Kosten-/Marktfilter', 'trend_trailing': 'Trend + Trailing-Stop',
    'breakout': 'Ausbruch', 'mean_reversion': 'Rückkehr zum Mittelwert',
  };

  Future<void> run() async {
    if (busy) return;
    setState(() { busy = true; error = null; result = null; });
    try {
      final data = await api.researchComparison(limit: limit, feeBps: fee);
      if (mounted) setState(() => result = data);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() { api.close(); super.dispose(); }

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(padding: const EdgeInsets.all(14), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('STRATEGIEFORSCHUNG', style: TextStyle(fontWeight: FontWeight.w700)),
        const Text('Unabhängige historische Simulationen mit 100 € und max. 2x Hebel. Keine Änderung der laufenden Konten.'),
        const SizedBox(height: 8),
        DropdownButtonFormField<int>(
          isExpanded: true,
          initialValue: limit,
          decoration: const InputDecoration(labelText: 'Testzeitraum (max.)'),
          items: const [DropdownMenuItem(value: 720, child: Text('720 · bis zu 12 Std.')),
            DropdownMenuItem(value: 1440, child: Text('1440 · bis zu 24 Std.')),
            DropdownMenuItem(value: 2880, child: Text('2880 · bis zu 48 Std.'))],
          onChanged: busy ? null : (v) => setState(() { limit = v!; result = null; }),
        ),
        DropdownButtonFormField<int>(
          isExpanded: true,
          initialValue: fee,
          decoration: const InputDecoration(labelText: 'Modellgebühr je Seite'),
          items: const [DropdownMenuItem(value: 10, child: Text('0,10 %')),
            DropdownMenuItem(value: 26, child: Text('0,26 % (bisher)')),
            DropdownMenuItem(value: 40, child: Text('0,40 %'))],
          onChanged: busy ? null : (v) => setState(() { fee = v!; result = null; }),
        ),
        const SizedBox(height: 8),
        const Text('Längere Tests verwenden nur bereits archivierte Kerzen. Fehlende Daten werden nicht ergänzt. Gebühren sind Annahmen.'),
        FilledButton.tonal(onPressed: busy ? null : run, child: Text(busy ? 'Test läuft …' : 'Forschungstest starten')),
        if (busy) const LinearProgressIndicator(),
        if (error != null) Text(error!, style: const TextStyle(color: Colors.orangeAccent)),
        if (result != null) ...[
          Text('${result!['candles']} Kerzen · ${paperTime(result!['from'])} – ${paperTime(result!['to'])}'),
          for (final scenario in (result!['scenarios'] as List? ?? []).whereType<Map>()) ...[
            const Divider(),
            Text(scenario['path'] == 'open-high-low-close' ? 'Eröffnung – Hoch – Tief – Schluss' : 'Eröffnung – Tief – Hoch – Schluss'),
            for (final row in (scenario['strategies'] as List? ?? []).whereType<Map>())
              Padding(padding: const EdgeInsets.only(top: 8), child: Column(
                crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(labels[row['strategy']] ?? row['strategy'].toString(), style: const TextStyle(fontWeight: FontWeight.bold)),
                  Text('Netto ${paperFormat(row['net_return_pct'], suffix: ' %')} · ${row['closed_trades']} Abschlüsse · Max. Rückgang ${paperFormat(row['max_sampled_drawdown_pct'], suffix: ' %')}'),
                  Text('Gebühren abgeschlossener Trades: ${paperFormat(row['closed_trade_fees_eur'], suffix: ' €')} · Offene Position: ${row['open_position'] == true ? 'Ja' : 'Nein'}'),
                ])),
          ],
          const Text('Zwei synthetische Kerzenverläufe, fester Spread, keine Fundingkosten oder echte Tick-Ausführung. Keine automatische Strategieauswahl.', style: TextStyle(fontSize: 11)),
        ],
      ],
    )),
  );
}
