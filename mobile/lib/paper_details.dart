import 'package:flutter/material.dart';

const _muted = Color(0xFF8995A3);
const _green = Color(0xFF43D6A0);
const _panel = Color(0xFF1A222C);

double? paperNumber(dynamic value) {
  final n = double.tryParse(value?.toString() ?? '');
  return n != null && n.isFinite ? n : null;
}

String paperFormat(dynamic value, {int decimals = 2, String suffix = ''}) {
  final n = paperNumber(value);
  return n == null ? '—' : '${n.toStringAsFixed(decimals).replaceAll('.', ',')}$suffix';
}

String paperTime(dynamic value) {
  final t = DateTime.tryParse(value?.toString() ?? '')?.toLocal();
  if (t == null) return '—';
  String two(int v) => v.toString().padLeft(2, '0');
  return '${two(t.day)}.${two(t.month)}.${t.year} · ${two(t.hour)}:${two(t.minute)}';
}

String paperMessage(dynamic value) {
  final s = value?.toString() ?? 'Keine Meldung';
  final warmup = RegExp(r'^Collecting completed minute bars \((\d+)/(\d+)\)\.?$').firstMatch(s);
  if (warmup != null) return 'Sammle Minutenkerzen (${warmup[1]}/${warmup[2]}).';
  final event = RegExp(r'^Paper (\d+)x: (\w+)$').firstMatch(s);
  if (event != null) return '${event[1]}x · ${paperReason(event[2])}';
  const messages = {
    'Paper bot started. Waiting for live Kraken BTC/EUR ticker updates.': 'Paper-Bot gestartet. Warte auf BTC/EUR-Live-Kurse von Kraken.',
    'Paper bot stopped.': 'Paper-Bot gestoppt.',
    'Bot is stopped.': 'Bot ist gestoppt.',
    'Paper bot resumed after process restart.': 'Paper-Bot nach Serverneustart fortgesetzt.',
    'Waiting for enough completed market candles. No order was placed.': 'Warte auf ausreichend abgeschlossene Marktkerzen. Keine Order ausgeführt.',
    'Buy signal ignored because a paper position already exists.': 'Kaufsignal ignoriert: Es besteht bereits eine virtuelle Position.',
    'Sell signal ignored because there is no paper position.': 'Verkaufssignal ignoriert: Keine virtuelle Position vorhanden.',
    'Paper order simulated and added to the virtual portfolio. No real funds were used.': 'Simulierte Order zum virtuellen Portfolio hinzugefügt. Kein echtes Geld verwendet.',
    'Strategy signal: hold. No order was placed.': 'Signal: Abwarten. Keine Order ausgeführt.',
    'No last-trade price in quote.': 'Kein letzter Handelspreis verfügbar.',
    'Missing bid/ask.': 'Geld- oder Briefkurs fehlt.',
    'Out-of-order quote.': 'Kursupdate in falscher zeitlicher Reihenfolge.',
    'Spread guard: spread exceeds 0.25%.': 'Spread zu groß (über 0,25 %).',
    'Volatility outside configured range.': 'Volatilität außerhalb des erlaubten Bereichs.',
    'EMA trend, momentum and RSI agree.': 'EMA-Trend, Momentum und RSI stimmen überein.',
    'Trend, momentum and RSI confirmation not aligned.': 'Indikatoren bestätigen sich nicht ausreichend.',
    'Paper checkpoint/engine failure: trading paused.': 'Speicher- oder Bot-Fehler: Handel pausiert.',
    'Could not disarm stored restart intent; inspect database before restarting.': 'Automatischen Neustart nicht deaktiviert. Datenbank vor Neustart prüfen.',
    'Paper buy simulated from live BTC/EUR ticker.': 'Virtueller BTC/EUR-Kauf ausgeführt.',
    'Paper sell simulated from live BTC/EUR ticker.': 'Virtueller BTC/EUR-Verkauf ausgeführt.',
  };
  if (s.startsWith('Quote rejected: market data status is ')) {
    return 'Kursupdate verworfen: Marktdaten nicht aktuell.';
  }
  final simulated = RegExp(r'^Paper (buy|sell) order simulated for (.+)\.
}

String paperReason(dynamic value) => const {
  'opened': 'Position eröffnet',
  'stop_loss': 'Stop-Loss',
  'take_profit': 'Take-Profit',
  'reverse_signal': 'Gegensignal',
  'margin_exhausted': 'Margin aufgebraucht (Modell)',
}[value?.toString()] ?? (value?.toString() ?? '—');

String paperSignal(String value) => const {
  'buy': 'KAUF / LONG', 'sell': 'VERKAUF / SHORT', 'hold': 'ABWARTEN',
}[value.toLowerCase()] ?? value;

class StrategyDetails extends StatelessWidget {
  const StrategyDetails({super.key, required this.warmup, required this.indicators, required this.active});
  final Map<String, dynamic> warmup, indicators;
  final bool active;

  @override
  Widget build(BuildContext context) {
    final required = paperNumber(warmup['required']) ?? 30;
    final count = paperNumber(warmup['completed']);
    final ready = warmup['ready'] == true;
    final ema9 = paperNumber(indicators['ema9']);
    final ema21 = paperNumber(indicators['ema21']);
    final trend = ema9 == null || ema21 == null ? '—' :
        ema9 > ema21 ? 'Aufwärts' : ema9 < ema21 ? 'Abwärts' : 'Neutral';
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 12),
      Text(!active ? 'Strategie pausiert / Daten nicht aktuell' : ready ? 'Strategie bereit' : 'Aufwärmphase', style: const TextStyle(fontWeight: FontWeight.w700)),
      if (count != null && required > 0) ...[
        Text('${count.toInt()} / ${required.toInt()} Minutenkerzen', style: const TextStyle(color: _muted, fontSize: 11)),
        const SizedBox(height: 5),
        LinearProgressIndicator(value: (count / required).clamp(0.0, 1.0).toDouble()),
      ] else const Text('Fortschritt noch nicht verfügbar.', style: TextStyle(color: _muted)),
      const SizedBox(height: 10),
      if (!ready) const Text('Erst nach 30 aufeinanderfolgenden abgeschlossenen Minutenkerzen sind neue Einstiegssignale möglich.', style: TextStyle(color: _muted, fontSize: 11)),
      const SizedBox(height: 8),
      Text('INDIKATOREN · ${active && ready ? 'aktuell' : 'nicht aktuell / unvollständig'}', style: const TextStyle(color: _muted, fontWeight: FontWeight.w700, fontSize: 10)),
      Wrap(spacing: 8, runSpacing: 8, children: [
        _metric('RSI 14', paperFormat(indicators['rsi14'], decimals: 1)),
        _metric('EMA 9', paperFormat(ema9, suffix: ' €')),
        _metric('EMA 21', paperFormat(ema21, suffix: ' €')),
        _metric('ATR 14', paperFormat(indicators['atr14_eur'], suffix: ' €')),
        _metric('EMA-Trend', trend),
      ]),
    ]);
  }

  Widget _metric(String label, String value) => Container(
    padding: const EdgeInsets.all(9),
    decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(9)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
      Text(label, style: const TextStyle(color: _muted, fontSize: 10)),
      Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
    ]),
  );
}

class PaperAccountCard extends StatelessWidget {
  const PaperAccountCard({super.key, required this.account, this.fresh = false});
  final Map<String, dynamic> account;
  final bool fresh;

  @override
  Widget build(BuildContext context) {
    final pnl = paperNumber(account['net_pnl_eur']);
    final position = account['position'];
    final history = (account['balance_history'] as List? ?? []).whereType<Map>()
        .map((x) => paperNumber(x['balance_eur'])).whereType<double>().toList();
    final color = pnl == null ? _muted : pnl >= 0 ? _green : Colors.redAccent;
    return Container(
      margin: const EdgeInsets.only(top: 8), padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(12)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('${account['leverage']}x · Virtuelles Konto', style: const TextStyle(fontWeight: FontWeight.bold)),
        Text(paperFormat(account['balance_eur'], suffix: ' €'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
        Text('Realisierter Kontostand · ${account['closed_trades'] ?? 0} abgeschlossene Trades', style: const TextStyle(color: _muted, fontSize: 11)),
        Text('Kontowert: ${fresh || position == null ? paperFormat(account['equity_eur'], suffix: ' €') : '— (Kurs nicht aktuell)'}'),
        if (fresh || position == null)
          Text('Netto: ${pnl != null && pnl > 0 ? '+' : ''}${paperFormat(pnl, suffix: ' €')} · ${paperFormat(account['return_pct'], suffix: ' %')}', style: TextStyle(color: color, fontWeight: FontWeight.w600)),
        if (history.length >= 2) ...[
          const SizedBox(height: 8),
          const Text('Realisierter Kontoverlauf · letzte Abschlüsse', style: TextStyle(color: _muted, fontSize: 10)),
          SizedBox(height: 48, width: double.infinity, child: CustomPaint(painter: _BalancePainter(history))),
        ] else const Text('Verlauf erscheint nach mindestens zwei Abschlüssen.', style: TextStyle(color: _muted, fontSize: 10)),
        const SizedBox(height: 8),
        if (position is Map) ...[
          Text('Offene Position: ${position['side'] == 'long' ? 'LONG' : 'SHORT'}', style: const TextStyle(fontWeight: FontWeight.w600)),
          Text('Einstieg: ${paperFormat(position['entry'], suffix: ' €')} · Menge: ${paperFormat(position['quantity'], decimals: 8)} BTC'),
          Text('Positionswert: ${paperFormat(position['notional_eur'], suffix: ' €')} · Margin: ${paperFormat(position['margin_eur'], suffix: ' €')}'),
          Text('Margin-Auslastung: ${paperFormat(position['margin_utilization_pct'], suffix: ' %')} · Effektiver Kontohebel: ${paperFormat(position['effective_account_leverage'], suffix: 'x')}'),
          Text('Stop: ${paperFormat(position['stop'], suffix: ' €')} · Ziel: ${paperFormat(position['target'], suffix: ' €')}'),
          Text('Geplanter Verlust: ${paperFormat(position['planned_loss_eur'], suffix: ' €')} · Nettoziel: ${paperFormat(position['planned_target_net_eur'], suffix: ' €')}', style: const TextStyle(color: _muted, fontSize: 11)),
          const Text('Kurslücken können Verluste über den geplanten Betrag hinaus verursachen.', style: TextStyle(color: _muted, fontSize: 10)),
        ] else const Text('Keine offene Position', style: TextStyle(color: _muted)),
      ]),
    );
  }
}

class _BalancePainter extends CustomPainter {
  _BalancePainter(this.values);
  final List<double> values;
  @override
  void paint(Canvas canvas, Size size) {
    if (values.length < 2) return;
    var low = values.first, high = values.first;
    for (final v in values) {
      if (v < low) low = v;
      if (v > high) high = v;
    }
    final span = high - low;
    final path = Path();
    for (var i = 0; i < values.length; i++) {
      final x = size.width * i / (values.length - 1);
      final y = span == 0 ? size.height / 2 : 3 + (high-values[i])/span*(size.height-6);
      if (i == 0) { path.moveTo(x, y); } else { path.lineTo(x, y); }
    }
    canvas.drawPath(path, Paint()..color = (values.last >= values.first ? _green : Colors.redAccent)..strokeWidth = 2..style = PaintingStyle.stroke);
  }
  @override
  bool shouldRepaint(covariant _BalancePainter oldDelegate) => true;
}

class PaperTradeHistory extends StatelessWidget {
  const PaperTradeHistory({super.key, required this.accounts});
  final List<Map<String, dynamic>> accounts;
  @override
  Widget build(BuildContext context) {
    final records = <Map<String, dynamic>>[];
    for (final a in accounts) {
      for (final t in (a['recent_trades'] as List? ?? []).whereType<Map>()) {
        records.add({...Map<String, dynamic>.from(t), 'leverage': a['leverage']});
      }
    }
    records.sort((a, b) => (b['closed_at']?.toString() ?? '').compareTo(a['closed_at']?.toString() ?? ''));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('ABGESCHLOSSENE BOT-TRADES', style: TextStyle(fontWeight: FontWeight.w700)),
      if (records.isEmpty) const Text('Noch keine abgeschlossenen Trades verfügbar.', style: TextStyle(color: _muted)),
      ...records.take(60).map((t) {
        final pnl = paperNumber(t['net_pnl_eur']);
        return Container(
          margin: const EdgeInsets.only(top: 8), padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(10)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('BTC/EUR · ${t['leverage']}x · ${t['side'] == 'long' ? 'LONG' : 'SHORT'}', style: const TextStyle(fontWeight: FontWeight.w700)),
            Text('Nettoergebnis: ${paperFormat(pnl, suffix: ' €')}', style: TextStyle(color: pnl == null ? _muted : pnl >= 0 ? _green : Colors.redAccent, fontWeight: FontWeight.w600)),
            Text('Eröffnet: ${paperTime(t['opened_at'])} · Geschlossen: ${paperTime(t['closed_at'])}'),
            Text('Einstieg: ${paperFormat(t['entry'], suffix: ' €')} · Ausstieg: ${paperFormat(t['exit'], suffix: ' €')}'),
            Text('Menge: ${paperFormat(t['quantity'], decimals: 8)} BTC · Gebühren: ${paperFormat(t['fees_eur'], suffix: ' €')}'),
            Text('Positionswert: ${paperFormat(t['notional_eur'], suffix: ' €')} · Geplantes Risiko: ${paperFormat(t['planned_loss_eur'], suffix: ' €')}'),
            Text('Ausstiegsgrund: ${paperReason(t['reason'])}', style: const TextStyle(color: _muted)),
          ]),
        );
      }),
    ]);
  }
}
).firstMatch(s);
  if (simulated != null) {
    return 'Virtuelle ${simulated[1] == 'buy' ? 'Kauforder' : 'Verkaufsorder'} für ${simulated[2]} ausgeführt.';
  }
  if (s.startsWith('Risk gate blocked the order:')) {
    return 'Risikoprüfung hat die Order blockiert. Details: ${s.substring('Risk gate blocked the order:'.length).trim()}';
  }
  return messages[s] ?? s;
}

String paperReason(dynamic value) => const {
  'opened': 'Position eröffnet',
  'stop_loss': 'Stop-Loss',
  'take_profit': 'Take-Profit',
  'reverse_signal': 'Gegensignal',
  'margin_exhausted': 'Margin aufgebraucht (Modell)',
}[value?.toString()] ?? (value?.toString() ?? '—');

String paperSignal(String value) => const {
  'buy': 'KAUF / LONG', 'sell': 'VERKAUF / SHORT', 'hold': 'ABWARTEN',
}[value.toLowerCase()] ?? value;

class StrategyDetails extends StatelessWidget {
  const StrategyDetails({super.key, required this.warmup, required this.indicators, required this.active});
  final Map<String, dynamic> warmup, indicators;
  final bool active;

  @override
  Widget build(BuildContext context) {
    final required = paperNumber(warmup['required']) ?? 30;
    final count = paperNumber(warmup['completed']);
    final ready = warmup['ready'] == true;
    final ema9 = paperNumber(indicators['ema9']);
    final ema21 = paperNumber(indicators['ema21']);
    final trend = ema9 == null || ema21 == null ? '—' :
        ema9 > ema21 ? 'Aufwärts' : ema9 < ema21 ? 'Abwärts' : 'Neutral';
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 12),
      Text(!active ? 'Strategie pausiert / Daten nicht aktuell' : ready ? 'Strategie bereit' : 'Aufwärmphase', style: const TextStyle(fontWeight: FontWeight.w700)),
      if (count != null && required > 0) ...[
        Text('${count.toInt()} / ${required.toInt()} Minutenkerzen', style: const TextStyle(color: _muted, fontSize: 11)),
        const SizedBox(height: 5),
        LinearProgressIndicator(value: (count / required).clamp(0.0, 1.0).toDouble()),
      ] else const Text('Fortschritt noch nicht verfügbar.', style: TextStyle(color: _muted)),
      const SizedBox(height: 10),
      if (!ready) const Text('Erst nach 30 aufeinanderfolgenden abgeschlossenen Minutenkerzen sind neue Einstiegssignale möglich.', style: TextStyle(color: _muted, fontSize: 11)),
      const SizedBox(height: 8),
      Text('INDIKATOREN · ${active && ready ? 'aktuell' : 'nicht aktuell / unvollständig'}', style: const TextStyle(color: _muted, fontWeight: FontWeight.w700, fontSize: 10)),
      Wrap(spacing: 8, runSpacing: 8, children: [
        _metric('RSI 14', paperFormat(indicators['rsi14'], decimals: 1)),
        _metric('EMA 9', paperFormat(ema9, suffix: ' €')),
        _metric('EMA 21', paperFormat(ema21, suffix: ' €')),
        _metric('ATR 14', paperFormat(indicators['atr14_eur'], suffix: ' €')),
        _metric('EMA-Trend', trend),
      ]),
    ]);
  }

  Widget _metric(String label, String value) => Container(
    padding: const EdgeInsets.all(9),
    decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(9)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
      Text(label, style: const TextStyle(color: _muted, fontSize: 10)),
      Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
    ]),
  );
}

class PaperAccountCard extends StatelessWidget {
  const PaperAccountCard({super.key, required this.account, this.fresh = false});
  final Map<String, dynamic> account;
  final bool fresh;

  @override
  Widget build(BuildContext context) {
    final pnl = paperNumber(account['net_pnl_eur']);
    final position = account['position'];
    final history = (account['balance_history'] as List? ?? []).whereType<Map>()
        .map((x) => paperNumber(x['balance_eur'])).whereType<double>().toList();
    final color = pnl == null ? _muted : pnl >= 0 ? _green : Colors.redAccent;
    return Container(
      margin: const EdgeInsets.only(top: 8), padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(12)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('${account['leverage']}x · Virtuelles Konto', style: const TextStyle(fontWeight: FontWeight.bold)),
        Text(paperFormat(account['balance_eur'], suffix: ' €'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
        Text('Realisierter Kontostand · ${account['closed_trades'] ?? 0} abgeschlossene Trades', style: const TextStyle(color: _muted, fontSize: 11)),
        Text('Kontowert: ${fresh || position == null ? paperFormat(account['equity_eur'], suffix: ' €') : '— (Kurs nicht aktuell)'}'),
        if (fresh || position == null)
          Text('Netto: ${pnl != null && pnl > 0 ? '+' : ''}${paperFormat(pnl, suffix: ' €')} · ${paperFormat(account['return_pct'], suffix: ' %')}', style: TextStyle(color: color, fontWeight: FontWeight.w600)),
        if (history.length >= 2) ...[
          const SizedBox(height: 8),
          const Text('Realisierter Kontoverlauf · letzte Abschlüsse', style: TextStyle(color: _muted, fontSize: 10)),
          SizedBox(height: 48, width: double.infinity, child: CustomPaint(painter: _BalancePainter(history))),
        ] else const Text('Verlauf erscheint nach mindestens zwei Abschlüssen.', style: TextStyle(color: _muted, fontSize: 10)),
        const SizedBox(height: 8),
        if (position is Map) ...[
          Text('Offene Position: ${position['side'] == 'long' ? 'LONG' : 'SHORT'}', style: const TextStyle(fontWeight: FontWeight.w600)),
          Text('Einstieg: ${paperFormat(position['entry'], suffix: ' €')} · Menge: ${paperFormat(position['quantity'], decimals: 8)} BTC'),
          Text('Positionswert: ${paperFormat(position['notional_eur'], suffix: ' €')} · Margin: ${paperFormat(position['margin_eur'], suffix: ' €')}'),
          Text('Margin-Auslastung: ${paperFormat(position['margin_utilization_pct'], suffix: ' %')} · Effektiver Kontohebel: ${paperFormat(position['effective_account_leverage'], suffix: 'x')}'),
          Text('Stop: ${paperFormat(position['stop'], suffix: ' €')} · Ziel: ${paperFormat(position['target'], suffix: ' €')}'),
          Text('Geplanter Verlust: ${paperFormat(position['planned_loss_eur'], suffix: ' €')} · Nettoziel: ${paperFormat(position['planned_target_net_eur'], suffix: ' €')}', style: const TextStyle(color: _muted, fontSize: 11)),
          const Text('Kurslücken können Verluste über den geplanten Betrag hinaus verursachen.', style: TextStyle(color: _muted, fontSize: 10)),
        ] else const Text('Keine offene Position', style: TextStyle(color: _muted)),
      ]),
    );
  }
}

class _BalancePainter extends CustomPainter {
  _BalancePainter(this.values);
  final List<double> values;
  @override
  void paint(Canvas canvas, Size size) {
    if (values.length < 2) return;
    var low = values.first, high = values.first;
    for (final v in values) {
      if (v < low) low = v;
      if (v > high) high = v;
    }
    final span = high - low;
    final path = Path();
    for (var i = 0; i < values.length; i++) {
      final x = size.width * i / (values.length - 1);
      final y = span == 0 ? size.height / 2 : 3 + (high-values[i])/span*(size.height-6);
      if (i == 0) { path.moveTo(x, y); } else { path.lineTo(x, y); }
    }
    canvas.drawPath(path, Paint()..color = (values.last >= values.first ? _green : Colors.redAccent)..strokeWidth = 2..style = PaintingStyle.stroke);
  }
  @override
  bool shouldRepaint(covariant _BalancePainter oldDelegate) => true;
}

class PaperTradeHistory extends StatelessWidget {
  const PaperTradeHistory({super.key, required this.accounts});
  final List<Map<String, dynamic>> accounts;
  @override
  Widget build(BuildContext context) {
    final records = <Map<String, dynamic>>[];
    for (final a in accounts) {
      for (final t in (a['recent_trades'] as List? ?? []).whereType<Map>()) {
        records.add({...Map<String, dynamic>.from(t), 'leverage': a['leverage']});
      }
    }
    records.sort((a, b) => (b['closed_at']?.toString() ?? '').compareTo(a['closed_at']?.toString() ?? ''));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('ABGESCHLOSSENE BOT-TRADES', style: TextStyle(fontWeight: FontWeight.w700)),
      if (records.isEmpty) const Text('Noch keine abgeschlossenen Trades verfügbar.', style: TextStyle(color: _muted)),
      ...records.take(60).map((t) {
        final pnl = paperNumber(t['net_pnl_eur']);
        return Container(
          margin: const EdgeInsets.only(top: 8), padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: _panel, borderRadius: BorderRadius.circular(10)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('BTC/EUR · ${t['leverage']}x · ${t['side'] == 'long' ? 'LONG' : 'SHORT'}', style: const TextStyle(fontWeight: FontWeight.w700)),
            Text('Nettoergebnis: ${paperFormat(pnl, suffix: ' €')}', style: TextStyle(color: pnl == null ? _muted : pnl >= 0 ? _green : Colors.redAccent, fontWeight: FontWeight.w600)),
            Text('Eröffnet: ${paperTime(t['opened_at'])} · Geschlossen: ${paperTime(t['closed_at'])}'),
            Text('Einstieg: ${paperFormat(t['entry'], suffix: ' €')} · Ausstieg: ${paperFormat(t['exit'], suffix: ' €')}'),
            Text('Menge: ${paperFormat(t['quantity'], decimals: 8)} BTC · Gebühren: ${paperFormat(t['fees_eur'], suffix: ' €')}'),
            Text('Positionswert: ${paperFormat(t['notional_eur'], suffix: ' €')} · Geplantes Risiko: ${paperFormat(t['planned_loss_eur'], suffix: ' €')}'),
            Text('Ausstiegsgrund: ${paperReason(t['reason'])}', style: const TextStyle(color: _muted)),
          ]),
        );
      }),
    ]);
  }
}
