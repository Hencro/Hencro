import 'dart:async';

import 'package:flutter/material.dart';
import 'services/api_client.dart';
import 'paper_details.dart';
import 'owner_login.dart';
import 'strategy_comparison.dart';

void main() => runApp(const HencroApp());

const bg = Color(0xFF090B0F);
const panel = Color(0xFF131820);
const panel2 = Color(0xFF1A222C);
const green = Color(0xFF43D6A0);
const muted = Color(0xFF8995A3);

class Asset {
  const Asset(this.symbol, this.name, this.pair, this.price, this.icon);
  final String symbol, name, pair, icon;
  final double price;
}
const assets = [
  Asset('BTC', 'Bitcoin', 'BTC / EUR', 62000, '₿'),
  Asset('ETH', 'Ethereum', 'ETH / EUR', 2100, 'Ξ'),
  Asset('SOL', 'Solana', 'SOL / EUR', 125, '◎'),
  Asset('AAPL', 'Apple', 'AAPL / USD', 190, 'A'),
  Asset('VWCE', 'Vanguard FTSE All-World', 'VWCE / EUR', 128, 'V'),
  Asset('GOLD', 'Gold ETC (Demo)', 'GOLD / EUR', 75, 'Au'),
  Asset('EURUSD', 'Euro / US-Dollar', 'EUR / USD', 1.08, '€'),
];

class Trade {
  Trade(this.asset, this.buy, this.quantity, this.price, this.fee, this.time);
  final Asset asset;
  final bool buy;
  final double quantity, price, fee;
  final DateTime time;
  double get total => quantity * price;
}

class HencroApp extends StatelessWidget {
  const HencroApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'HENCRO', debugShowCheckedModeBanner: false,
    theme: ThemeData(brightness: Brightness.dark, scaffoldBackgroundColor: bg,
      colorScheme: const ColorScheme.dark(primary: green, surface: panel, secondary: Color(0xFF79A9FF)),
      useMaterial3: true, fontFamily: 'Roboto'),
    home: HencroApiClient.baseUrl.trim().isEmpty ? const DashboardScreen() :
      ValueListenableBuilder<bool>(valueListenable: HencroApiClient.authenticated,
        builder: (_, authenticated, child) => authenticated ? const DashboardScreen() : const OwnerLogin()),
  );
}

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});
  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  double cash = 100;
  final Map<String, double> holdings = {};
  final List<Trade> trades = [];
  int tab = 0;
  bool automatic = false;
  final HencroApiClient marketApi = HencroApiClient();
  double? liveBtcPrice;
  DateTime? marketUpdatedAt;
  bool loadingMarket = false;
  String? marketError;
  int storedCandles = 0;
  Timer? serverRefresh;
  bool loadingServer = false;
  String? serverError;
  Map<String, dynamic>? serverBot;
  List<Map<String, dynamic>> serverVariants = [];
  List<Map<String, dynamic>> strategyAccounts = [];
  String? labStartedAt;
  bool serverPricesFresh = false;

  Future<void> _refreshServer() async {
    if (!marketApi.isConfigured || loadingServer || !mounted) return;
    loadingServer = true;
    try {
      final results = await Future.wait([
        marketApi.botStatus(),
        marketApi.liveMarketStatus(),
      ]);
      if (!mounted) return;
      final leveraged = results[1]['leveraged_paper'];
      final lab = results[1]['strategy_lab'];
      setState(() {
        serverBot = results[0];
        serverPricesFresh = results[1]['connected'] == true && (results[1]['last_quote'] as Map?)?['status'] == 'live';
        serverVariants = ((leveraged is Map ? leveraged['variants'] : null) as List? ?? [])
            .whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
        strategyAccounts = ((lab is Map ? lab['accounts'] : null) as List? ?? [])
            .whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
        labStartedAt = lab is Map ? lab['started_at']?.toString() : null;
        serverError = null;
      });
    } catch (e) {
      if (mounted) setState(() => serverError = e.toString());
    } finally {
      loadingServer = false;
    }
  }

  @override
  void dispose() {
    serverRefresh?.cancel();
    marketApi.close();
    super.dispose();
  }

  Widget serverOverview() => Container(
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('SERVER-PAPER-TRADING', style: TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      if (!marketApi.isConfigured)
        const Text('Backend-Adresse nicht konfiguriert.', style: TextStyle(color: muted))
      else if (serverError != null)
        const Text('Serverdaten nicht aktuell – letzter bekannter Stand.', style: TextStyle(color: Colors.orange))
      else if (serverBot == null)
        const Text('Serverdaten werden geladen …', style: TextStyle(color: muted))
      else
        Text('Bot: ${serverBot!['running'] == true ? 'GESTARTET' : 'GESTOPPT'}', style: const TextStyle(color: muted)),
      if (serverVariants.isNotEmpty)
        ...serverVariants.map((v) => PaperAccountCard(account: v, fresh: serverError == null && serverPricesFresh))
      else
        const Text('Keine Hebel-Kontodaten verfügbar. Es wird kein Ersatzguthaben angezeigt.', style: TextStyle(color: muted)),
      TextButton(onPressed: _refreshServer, child: const Text('Serverstatus aktualisieren')),
    ]),
  );

  Widget serverActivity() {
    final records = (serverBot?['activity'] as List? ?? []).whereType<Map>().toList().reversed;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('BOT-AKTIVITÄTEN AUF DEM SERVER', style: TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      if (serverError != null) const Text('Letzter bekannter Stand – nicht aktuell.', style: TextStyle(color: Colors.orange)),
      if (records.isEmpty) const Text('Keine Serveraktivitäten verfügbar.', style: TextStyle(color: muted)),
      ...records.take(20).map((r) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 5),
        child: Text('${paperTime(r['timestamp'])} · ${paperMessage(r['message'] ?? r['event'])}', style: const TextStyle(color: muted, fontSize: 11)),
      )),
      const SizedBox(height: 15),
      PaperTradeHistory(accounts: [...serverVariants, ...strategyAccounts]),
      const SizedBox(height: 15),
      const Divider(),
      const SizedBox(height: 10),
      const Text('LOKALE MANUELLE DEMO-ORDERS', style: TextStyle(fontWeight: FontWeight.w700)),
    ]);
  }

  @override
  void initState() {
    super.initState();
    _refreshBtcMarket();
    if (marketApi.isConfigured) {
      _refreshServer();
      serverRefresh = Timer.periodic(const Duration(seconds: 10), (_) => _refreshServer());
    }
  }

  double priceFor(Asset asset) =>
      asset.symbol == 'BTC' && liveBtcPrice != null ? liveBtcPrice! : asset.price;

  Future<void> _refreshBtcMarket() async {
    if (!marketApi.isConfigured || loadingMarket) return;
    setState(() { loadingMarket = true; marketError = null; });
    try {
      await marketApi.syncKraken(interval: '1h', limit: 500);
      final data = await marketApi.fetchCandles(interval: '1h', limit: 100);
      final rows = (data['candles'] as List<dynamic>? ?? []);
      if (rows.isNotEmpty) {
        final latest = Map<String, dynamic>.from(rows.last as Map);
        final price = double.parse(latest['close'].toString());
        if (mounted) {
          setState(() {
            liveBtcPrice = price;
            storedCandles = rows.length;
            marketUpdatedAt = DateTime.now();
          });
        }
      } else if (mounted) {
        setState(() { storedCandles = 0; marketError = 'Noch keine abgeschlossenen BTC/EUR-Kerzen vorhanden.'; });
      }
    } catch (e) {
      if (mounted) setState(() { marketError = e.toString().replaceFirst('Exception: ', ''); });
    } finally {
      if (mounted) setState(() { loadingMarket = false; });
    }
  }

  double get invested => holdings.entries.fold(0, (s, e) => s + e.value * priceFor(assets.firstWhere((a) => a.symbol == e.key)));
  double get totalValue => cash + invested;
  double get fees => trades.fold(0, (s, t) => s + t.fee);
  String money(double v) => v.toStringAsFixed(2).replaceAll('.', ',') + ' €';
  String amount(double v) => v.toStringAsFixed(6).replaceAll('.', ',');
  void notify(String s) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s)));

  Future<void> order(Asset asset, bool buy) async {
    final controller = TextEditingController(text: buy ? '25' : '');
    final held = holdings[asset.symbol] ?? 0;
    final value = await showDialog<double>(context: context, builder: (context) => AlertDialog(
      backgroundColor: panel, title: Text((buy ? 'Kaufen: ' : 'Verkaufen: ') + asset.name),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Kurs: ' + money(priceFor(asset)), style: const TextStyle(color: muted)),
        if (!buy) Text('Bestand: ' + amount(held) + ' ' + asset.symbol, style: const TextStyle(color: muted)),
        const SizedBox(height: 14),
        TextField(controller: controller, keyboardType: const TextInputType.numberWithOptions(decimal: true),
          decoration: InputDecoration(labelText: buy ? 'Betrag in Euro' : 'Menge ' + asset.symbol,
            helperText: 'Gebühr: 0,1 %', border: const OutlineInputBorder())),
      ]),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Abbrechen')),
        FilledButton(onPressed: () {
          final parsed = double.tryParse(controller.text.replaceAll(',', '.'));
          if (parsed != null && parsed > 0) Navigator.pop(context, parsed);
        }, child: Text(buy ? 'Kaufen' : 'Verkaufen')),
      ],
    ));
    controller.dispose();
    if (value == null || !mounted) return;
    const rate = 0.001;
    if (buy) {
      final cost = value * (1 + rate);
      if (cost > cash) { notify('Nicht genügend virtuelles Guthaben.'); return; }
      final qty = value / priceFor(asset);
      setState(() {
        cash -= cost;
        holdings[asset.symbol] = held + qty;
        trades.insert(0, Trade(asset, true, qty, priceFor(asset), value * rate, DateTime.now()));
      });
      notify(asset.symbol + ' im Paper-Trading gekauft.');
    } else {
      if (value > held + 1e-10) { notify('Du hast nicht genügend ' + asset.symbol + '.'); return; }
      final gross = value * priceFor(asset);
      final fee = gross * rate;
      setState(() {
        cash += gross - fee;
        final left = held - value;
        if (left < 1e-10) { holdings.remove(asset.symbol); } else { holdings[asset.symbol] = left; }
        trades.insert(0, Trade(asset, false, value, priceFor(asset), fee, DateTime.now()));
      });
      notify(asset.symbol + ' im Paper-Trading verkauft.');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(child: IndexedStack(index: tab, children: [dashboard(), markets(), activity(), settings()])),
    bottomNavigationBar: NavigationBar(backgroundColor: panel, indicatorColor: green.withValues(alpha: .13),
      selectedIndex: tab, onDestinationSelected: (v) => setState(() => tab = v),
      destinations: const [
        NavigationDestination(icon: Icon(Icons.grid_view_rounded), label: 'Übersicht'),
        NavigationDestination(icon: Icon(Icons.show_chart_rounded), label: 'Märkte'),
        NavigationDestination(icon: Icon(Icons.receipt_long_rounded), label: 'Aktivität'),
        NavigationDestination(icon: Icon(Icons.tune_rounded), label: 'Einstellungen'),
      ]),
  );

  Widget header() => Row(children: [
    Container(width: 42, height: 42, decoration: BoxDecoration(color: green.withValues(alpha: .13), borderRadius: BorderRadius.circular(13)), child: const Icon(Icons.bolt_rounded, color: green)),
    const SizedBox(width: 11),
    const Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('HENCRO', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, letterSpacing: 2)),
      Text('TRADING TERMINAL', style: TextStyle(fontSize: 9, color: muted, letterSpacing: 1.7)),
    ])),
    const SizedBox(width: 8), pill('PAPER', green),
  ]);

  Widget strategyLabOverview() => Container(
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('STRATEGIELABOR', style: TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      const Text('Drei unabhängige Testkonten mit je 100 € Startkapital, maximal 2x Hebel und identischen Risikogrenzen. Kein Echtgeld.', style: TextStyle(color: muted, fontSize: 11)),
      if (labStartedAt != null) Text('Testbeginn: ${paperTime(labStartedAt)}', style: const TextStyle(color: muted)),
      if (serverError != null) const Text('Letzter bekannter Stand – nicht aktuell.', style: TextStyle(color: Colors.orange)),
      if (strategyAccounts.isEmpty)
        const Text('Noch keine Strategiekonten verfügbar.', style: TextStyle(color: muted))
      else
        ...strategyAccounts.map((a) => PaperAccountCard(account: a, fresh: serverError == null && serverPricesFresh)),
      const SizedBox(height: 8),
      const Text('Die bisherigen Hebelkonten haben einen früheren Testbeginn. Renditen sind erst über denselben Zeitraum sinnvoll vergleichbar.', style: TextStyle(color: muted, fontSize: 11)),
    ]),
  );

  Widget dashboard() => ListView(padding: const EdgeInsets.fromLTRB(20, 14, 20, 28), children: [
    header(), const SizedBox(height: 20),
    if (marketApi.isConfigured) ...[strategyLabOverview(), const SizedBox(height: 16)],
    serverOverview(), const SizedBox(height: 22),
    if (!marketApi.isConfigured)
      const Text('Kein Server konfiguriert. Manuelle Demo-Käufe findest du unter Märkte.', style: TextStyle(color: muted)),
    const Text('Die drei Hebelkonten sind voneinander unabhängige Testkonten. Ihre Guthaben sind nicht ein gemeinsames Anlagekapital.', style: TextStyle(color: muted, fontSize: 11)),
    if (marketApi.isConfigured) const StrategyComparisonCard(),
    if (marketApi.isConfigured) const ResearchComparisonCard(),
    TextButton.icon(onPressed: () => setState(() => tab = 2), icon: const Icon(Icons.receipt_long), label: const Text('Handelshistorie ansehen')),
    TextButton.icon(onPressed: () => setState(() => tab = 3), icon: const Icon(Icons.settings), label: const Text('Bot-Einstellungen')),
    TextButton.icon(onPressed: () => setState(() => tab = 1), icon: const Icon(Icons.arrow_forward), label: const Text('Manuelles Demo-Konto unter Märkte')),
  ]);

  Widget markets() => ListView(padding: const EdgeInsets.fromLTRB(20, 14, 20, 28), children: [
    header(), const SizedBox(height: 25),
    const Text('Märkte', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
    const Text('BTC/EUR von Kraken · übrige Kurse sind weiterhin Demo-Werte.', style: TextStyle(color: muted)),
    const SizedBox(height: 12),
    section('MANUELLES DEMO-KONTO', 'Unabhängig vom Serverbot'),
    Text('Lokaler Kontowert: ${money(totalValue)} · Guthaben: ${money(cash)}', style: const TextStyle(color: muted)),
    if (holdings.isNotEmpty) ...holdings.entries.map((e) => holding(assets.firstWhere((a) => a.symbol == e.key), e.value)),
    const SizedBox(height: 15),
    Container(padding: const EdgeInsets.all(14), decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        const Expanded(child: Text('BITCOIN / EURO', style: TextStyle(fontWeight: FontWeight.w700, letterSpacing: 1))),
        if (liveBtcPrice != null) pill('KRAKEN-DATEN', green) else pill('NOCH NICHT GELADEN', Colors.orange),
      ]),
      const SizedBox(height: 10),
      Text(liveBtcPrice == null ? '—' : money(liveBtcPrice!), style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
      Text(marketUpdatedAt == null ? 'Abgeschlossene 1-Stunden-Kerzen · keine Echtzeit-Tickdaten' : '$storedCandles gespeicherte Kerzen · abgerufen ${marketUpdatedAt!.hour.toString().padLeft(2, '0')}:${marketUpdatedAt!.minute.toString().padLeft(2, '0')}', style: const TextStyle(color: muted, fontSize: 11)),
      if (marketError != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(marketError!, style: const TextStyle(color: Colors.orange, fontSize: 11))),
      const SizedBox(height: 8),
      Align(alignment: Alignment.centerRight, child: FilledButton.tonalIcon(onPressed: loadingMarket ? null : _refreshBtcMarket, icon: loadingMarket ? const SizedBox(width: 15, height: 15, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.sync), label: Text(loadingMarket ? 'Lade Marktdaten …' : 'Kraken-Daten aktualisieren'))),
    ])),
    const SizedBox(height: 14),
    if (liveBtcPrice != null) ...[
      pill('BTC/EUR · ABGESCHLOSSENE MARKTKERZEN', green),
    ] else ...[
      pill('DEMO-KURSE · NOCH KEINE LIVE-DATEN', Colors.orange),
    ],
    const SizedBox(height: 14), ...assets.map((a) => assetTile(a, true)),
  ]);

  Widget activity() => ListView(padding: const EdgeInsets.fromLTRB(20, 14, 20, 28), children: [
    header(), const SizedBox(height: 25),
    const Text('Aktivität', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
    serverActivity(), const SizedBox(height: 8),
    Text(trades.length.toString() + ' lokale Demo-Orders · Gebühren: ' + money(fees), style: const TextStyle(color: muted)),
    const SizedBox(height: 16),
    if (trades.isEmpty) empty('Noch keine Aktivität', 'Deine Testkäufe und Verkäufe erscheinen hier.', Icons.receipt_long_rounded)
    else ...trades.map((t) => Container(
      margin: const EdgeInsets.only(bottom: 9), padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(14)),
      child: Row(children: [
        Icon(t.buy ? Icons.south_west : Icons.north_east, color: t.buy ? green : Colors.orange),
        const SizedBox(width: 10),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text((t.buy ? 'Kauf · ' : 'Verkauf · ') + t.asset.symbol, style: const TextStyle(fontWeight: FontWeight.w700)),
          Text(amount(t.quantity) + ' Stück · ' + t.time.day.toString().padLeft(2, '0') + '.' + t.time.month.toString().padLeft(2, '0') + '.' + t.time.year.toString(), style: const TextStyle(color: muted, fontSize: 10)),
        ])),
        Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
          Text(money(t.total), style: const TextStyle(fontWeight: FontWeight.w700)),
          Text('Gebühr ' + money(t.fee), style: const TextStyle(color: muted, fontSize: 10)),
        ]),
      ]),
    )),
  ]);

  Widget settings() => ListView(padding: const EdgeInsets.fromLTRB(20, 14, 20, 28), children: [
    header(), const SizedBox(height: 25),
    const Text('Einstellungen', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
    if (HencroApiClient.authenticated.value) ...[
      const SizedBox(height: 10),
      OutlinedButton.icon(onPressed: HencroApiClient.signOut, icon: const Icon(Icons.logout), label: const Text('Abmelden')),
      const Text('Abmelden beendet nur den App-Zugriff, nicht den Serverbot.', style: TextStyle(color: muted, fontSize: 11)),
    ],
    const SizedBox(height: 14),
    const ApiConnectionCard(),
    const SizedBox(height: 12),
    const PaperBotCard(),
    const SizedBox(height: 16),
    Container(padding: const EdgeInsets.all(15), decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(16)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Handelsmodus', style: TextStyle(fontWeight: FontWeight.w700)), const SizedBox(height: 8),
      Wrap(spacing: 8, runSpacing: 8, children: [
        ChoiceChip(label: const Text('Unterstützt'), selected: !automatic, onSelected: (_) => setState(() => automatic = false)),
        ChoiceChip(label: const Text('Automatisch'), selected: automatic, onSelected: (_) => setState(() => automatic = true)),
      ]),
      const SizedBox(height: 8),
      Text(automatic ? 'Lokale Demo-Auswahl. Der Serverbot wird separat oben gesteuert.' : 'Lokale Demo-Orders sind unabhängig vom Serverbot.', style: const TextStyle(color: muted, fontSize: 12)),
    ])),
    const SizedBox(height: 12),
    Container(padding: const EdgeInsets.all(15), decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(16)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Lokales Demo-Konto', style: TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 7),
      const Text('Startkapital: 100,00 €\nGebühr pro Order: 0,1 %\nKurse: feste Beispieldaten', style: TextStyle(color: muted, height: 1.6)),
      const SizedBox(height: 10),
      OutlinedButton.icon(onPressed: resetAccount, icon: const Icon(Icons.restart_alt), label: const Text('Lokales Demo-Konto zurücksetzen')),
    ])),
    const SizedBox(height: 18),
    const Text('Sicherheit: Orders bleiben Paper-Trading. Kraken liefert nur BTC/EUR-Marktdaten; andere Kurse sind Demo-Werte. Keine echten Orders.', style: TextStyle(color: muted, fontSize: 11, height: 1.5)),
  ]);

  Future<void> resetAccount() async {
    final yes = await showDialog<bool>(context: context, builder: (c) => AlertDialog(
      backgroundColor: panel, title: const Text('Paper-Konto zurücksetzen?'),
      content: const Text('Positionen und Aktivitäten werden gelöscht. Guthaben wird auf 100 € gesetzt.'),
      actions: [TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Abbrechen')), FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Zurücksetzen'))],
    ));
    if (yes == true) setState(() { cash = 100; holdings.clear(); trades.clear(); });
  }

  Widget assetTile(Asset a, bool actions) {
    final held = holdings[a.symbol] ?? 0;
    return Container(margin: const EdgeInsets.only(bottom: 9), padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(14)),
      child: Column(children: [
        Row(children: [
          CircleAvatar(radius: 18, backgroundColor: panel2, child: Text(a.icon, style: const TextStyle(color: green, fontWeight: FontWeight.bold))),
          const SizedBox(width: 10),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(a.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
            Text(a.pair, style: const TextStyle(color: muted, fontSize: 10)),
          ])),
          Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
            Text(money(priceFor(a)), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12)),
            Text(a.symbol == 'BTC' && liveBtcPrice != null ? 'Kraken · 1h-Daten' : held > 0 ? 'Bestand: ' + amount(held) : 'Demo-Kurs', style: const TextStyle(color: muted, fontSize: 9)),
          ]),
        ]),
        if (actions) ...[
          const SizedBox(height: 9),
          Row(children: [
            Expanded(child: OutlinedButton(onPressed: () => order(a, true), child: const Text('Kaufen'))),
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton(onPressed: held > 0 ? () => order(a, false) : null, child: const Text('Verkaufen'))),
          ]),
        ],
      ]),
    );
  }

  Widget holding(Asset a, double q) => Container(margin: const EdgeInsets.only(bottom: 8), padding: const EdgeInsets.all(13),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(13)),
    child: Row(children: [
      Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(a.name, style: const TextStyle(fontWeight: FontWeight.w700)),
        Text(amount(q) + ' ' + a.symbol, style: const TextStyle(color: muted, fontSize: 11)),
      ])),
      Text(money(q * priceFor(a)), style: const TextStyle(fontWeight: FontWeight.w700)),
    ]));

  Widget empty(String title, String subtitle, IconData icon) => Container(padding: const EdgeInsets.all(22),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)),
    child: Column(children: [Icon(icon, color: muted, size: 28), const SizedBox(height: 9),
      Text(title, style: const TextStyle(fontWeight: FontWeight.w700)), const SizedBox(height: 4),
      Text(subtitle, textAlign: TextAlign.center, style: const TextStyle(color: muted, fontSize: 11))]));

  Widget metric(String label, String value, IconData icon) => Expanded(child: Container(padding: const EdgeInsets.all(13),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Icon(icon, color: green, size: 18), const SizedBox(height: 10),
      FittedBox(child: Text(value, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700))),
      const SizedBox(height: 3), Text(label, style: const TextStyle(color: muted, fontSize: 10)),
    ])));

  Widget section(String title, String trailing) => Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Expanded(child: Text(title, style: const TextStyle(fontSize: 11, color: muted, letterSpacing: 1.2, fontWeight: FontWeight.w700))),
      const SizedBox(width: 8),
      Flexible(child: Text(trailing, textAlign: TextAlign.end, style: const TextStyle(fontSize: 10, color: green))),
    ],
  );
  Widget pill(String text, Color color) => Container(padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
    decoration: BoxDecoration(color: color.withValues(alpha: .12), borderRadius: BorderRadius.circular(30), border: Border.all(color: color.withValues(alpha: .25))),
    child: Text(text, style: TextStyle(color: color, fontSize: 9, fontWeight: FontWeight.w800, letterSpacing: .7)));
}


class ApiConnectionCard extends StatefulWidget {
  const ApiConnectionCard({super.key});
  @override
  State<ApiConnectionCard> createState() => _ApiConnectionCardState();
}

class _ApiConnectionCardState extends State<ApiConnectionCard> {
  final HencroApiClient client = HencroApiClient();
  bool checking = false;
  bool? connected;

  @override
  void initState() {
    super.initState();
    if (client.isConfigured) _check();
  }

  Future<void> _check() async {
    setState(() { checking = true; });
    final result = await client.checkHealth();
    if (!mounted) return;
    setState(() { connected = result; checking = false; });
  }

  @override
  void dispose() {
    client.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(15),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(16)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Backend-Verbindung', style: TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 8),
      Row(children: [
        Icon(
          !client.isConfigured ? Icons.link_off : connected == true ? Icons.cloud_done : Icons.cloud_off,
          color: !client.isConfigured ? muted : connected == true ? green : Colors.orange,
          size: 19,
        ),
        const SizedBox(width: 8),
        Expanded(child: Text(
          !client.isConfigured
              ? 'Noch nicht konfiguriert'
              : checking ? 'Verbindung wird geprüft …'
              : connected == true ? 'Backend erreichbar'
              : 'Backend nicht erreichbar',
          style: const TextStyle(fontSize: 12, color: muted),
        )),
        IconButton(
          tooltip: 'Verbindung prüfen',
          onPressed: checking || !client.isConfigured ? null : _check,
          icon: const Icon(Icons.refresh),
        ),
      ]),
      Text(
        client.isConfigured
            ? 'API-Adresse ist in dieser App-Version hinterlegt.'
            : 'Die API-Adresse wird nach dem Hosting des Backends gesetzt.',
        style: const TextStyle(color: muted, fontSize: 10),
      ),
    ]),
  );
}


class PaperBotCard extends StatefulWidget {
  const PaperBotCard({super.key});

  @override
  State<PaperBotCard> createState() => _PaperBotCardState();
}

class _PaperBotCardState extends State<PaperBotCard> {
  final HencroApiClient api = HencroApiClient();
  bool busy = false;
  bool running = false;
  String status = 'Bot noch nicht abgefragt.';
  String lastSignal = 'hold';
  int orders = 0;
  DateTime? lastCheckAt;
  DateTime? nextCheckAt;
  List<Map<String, dynamic>> activity = [];
  Timer? refreshTimer;
  double? livePrice;
  String liveDataStatus = 'Warte auf Kursdaten';
  String liveDecision = 'Noch keine Auswertung';
  List<Map<String, dynamic>> leveragedVariants = [];
  String persistence = 'unbekannt';
  bool statusUnavailable = true;
  Map<String, dynamic> warmup = {};
  Map<String, dynamic> indicators = {};

  String _formatTime(dynamic value) {
    if (value == null) return 'Noch keine';
    final parsed = DateTime.tryParse(value.toString())?.toLocal();
    if (parsed == null) return 'Noch keine';
    return '${parsed.day.toString().padLeft(2, '0')}.${parsed.month.toString().padLeft(2, '0')}. ${parsed.hour.toString().padLeft(2, '0')}:${parsed.minute.toString().padLeft(2, '0')}';
  }

  @override
  void initState() {
    super.initState();
    if (api.isConfigured) {
      _loadStatus();
      refreshTimer = Timer.periodic(const Duration(seconds: 3), (_) => _loadStatus());
    }
  }

  Future<void> _loadStatus() async {
    if (!api.isConfigured || busy) return;
    setState(() => busy = true);
    try {
      final data = await api.botStatus();
      final live = await api.liveMarketStatus();
      final quote = live['last_quote'] as Map<String, dynamic>?;
      final decision = live['last_decision'] as Map<String, dynamic>?;
      final leveraged = live['leveraged_paper'] as Map<String, dynamic>?;
      if (!mounted) return;
      setState(() {
        running = data['running'] == true;
        lastSignal = decision?['signal']?.toString() ?? data['last_signal']?.toString() ?? 'hold';
        statusUnavailable = false;
        warmup = Map<String, dynamic>.from(live['warmup'] as Map? ?? {});
        indicators = Map<String, dynamic>.from(live['indicators'] as Map? ?? {});
        livePrice = double.tryParse(quote?['last']?.toString() ?? '');
        leveragedVariants = (leveraged?['variants'] as List? ?? []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
        persistence = leveraged?['persistence']?.toString() ?? 'unbekannt';
        liveDataStatus = quote == null
            ? 'Warte auf Kraken-WebSocket'
            : live['connected'] != true ? 'NICHT AKTUELL' : (quote['status']?.toString() ?? 'unbekannt').toUpperCase();
        liveDecision = paperMessage(decision?['rationale'] ?? 'Noch keine Tick-Auswertung');
        orders = (data['simulated_orders'] as num?)?.toInt() ?? 0;
        lastCheckAt = DateTime.tryParse(data['last_check_at']?.toString() ?? '');
        nextCheckAt = DateTime.tryParse(data['next_check_at']?.toString() ?? '');
        activity = (data['activity'] as List? ?? []).whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList().reversed.take(5).toList();
        status = paperMessage(data['last_message'] ?? 'Status geladen.');
      });
    } catch (e) {
      if (mounted) setState(() {
        statusUnavailable = true;
        liveDataStatus = 'NICHT VERFÜGBAR';
        status = e.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _start() async {
    if (!api.isConfigured || busy) return;
    setState(() => busy = true);
    try {
      await api.setAutomaticMode();
      final data = await api.startBot();
      if (!mounted) return;
      setState(() {
        running = data['running'] == true;
        nextCheckAt = DateTime.tryParse(data['next_check_at']?.toString() ?? '');
        status = paperMessage(data['last_message'] ?? 'Paper-Bot gestartet.');
      });
    } catch (e) {
      if (mounted) setState(() => status = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _stop() async {
    if (!api.isConfigured || busy) return;
    setState(() => busy = true);
    try {
      final data = await api.stopBot();
      if (!mounted) return;
      setState(() {
        running = data['running'] == true;
        nextCheckAt = DateTime.tryParse(data['next_check_at']?.toString() ?? '');
        status = paperMessage(data['last_message'] ?? 'Paper-Bot gestoppt.');
      });
    } catch (e) {
      if (mounted) setState(() => status = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    refreshTimer?.cancel();
    api.close();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(15),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(16)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        const Expanded(child: Text('PAPER-BOT · BTC/EUR', style: TextStyle(fontWeight: FontWeight.w700))),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
          decoration: BoxDecoration(
            color: (running ? green : muted).withValues(alpha: .13),
            borderRadius: BorderRadius.circular(20),
          ),
          child: Text(statusUnavailable ? 'UNBEKANNT' : running ? 'GESTARTET' : 'GESTOPPT',
              style: TextStyle(color: running ? green : muted, fontSize: 9, fontWeight: FontWeight.w800)),
        ),
      ]),
      const SizedBox(height: 8),
      const Text('BTC/EUR · Kraken-Live-Kurse · Nur virtueller Handel',
          style: TextStyle(color: muted, fontSize: 11)),
      const SizedBox(height: 6),
      Text('Kurs: ${livePrice == null ? '—' : paperFormat(livePrice, suffix: ' €')} · Daten: ${liveDataStatus == 'LIVE' ? 'AKTUELL' : liveDataStatus}',
          style: const TextStyle(color: muted, fontSize: 11)),
      Text('Tick-Signal: ${paperSignal(lastSignal)} · $liveDecision',
          style: const TextStyle(color: muted, fontSize: 10)),
      const SizedBox(height: 8),
      Text('Letztes Signal: ${paperSignal(lastSignal)} · Simulierte Ausführungen: $orders',
          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
      const SizedBox(height: 6),
      Text(status, style: const TextStyle(color: muted, fontSize: 11)),
      const SizedBox(height: 8),
      Text('Letzte Prüfung: ${_formatTime(lastCheckAt?.toIso8601String())}', style: const TextStyle(color: muted, fontSize: 10)),
      StrategyDetails(warmup: warmup, indicators: indicators, active: running && !statusUnavailable && liveDataStatus == 'LIVE'),
      const SizedBox(height: 10),
      const Text('HEBEL-VERGLEICH · VIRTUELLE KONTEN', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 11)),
      if (leveragedVariants.isEmpty)
        const Text('Keine Hebel-Kontodaten vom Backend verfügbar.', style: TextStyle(color: muted, fontSize: 11)),
      if (statusUnavailable && leveragedVariants.isNotEmpty)
        const Text('Letzter bekannter Stand – nicht aktuell.', style: TextStyle(color: muted, fontSize: 11)),
      ...leveragedVariants.map((v) => PaperAccountCard(account: v, fresh: !statusUnavailable && liveDataStatus == 'LIVE')),
      Text('Speicherung: ${persistence == 'sqlite_checkpoint' ? 'SQLite (dauerhafter Datenträger separat erforderlich)' : persistence}', style: const TextStyle(color: muted, fontSize: 10)),
      if (activity.isNotEmpty) ...[
        const SizedBox(height: 8),
        const Text('LETZTE AKTIVITÄTEN', style: TextStyle(color: muted, fontSize: 9, letterSpacing: 1, fontWeight: FontWeight.w700)),
        ...activity.map((entry) => Padding(
          padding: const EdgeInsets.only(top: 3),
          child: Text('${_formatTime(entry['timestamp'])} · ${paperMessage(entry['message'] ?? entry['event'])}', style: const TextStyle(color: muted, fontSize: 10)),
        )),
      ],
      const SizedBox(height: 10),
      Wrap(spacing: 8, runSpacing: 8, children: [
        OutlinedButton(
          onPressed: busy || !api.isConfigured ? null : _loadStatus,
          child: const Text('Status'),
        ),
        FilledButton.tonal(
          onPressed: busy || !api.isConfigured || running ? null : _start,
          child: const Text('Bot starten'),
        ),
        OutlinedButton(
          onPressed: busy || !api.isConfigured || !running ? null : _stop,
          child: const Text('Stoppen'),
        ),
      ]),
      if (busy) const Padding(
        padding: EdgeInsets.only(top: 8),
        child: LinearProgressIndicator(),
      ),
      const SizedBox(height: 5),
      const Text('Live-Tick-Auswertung, solange der Server verbunden ist. Der kostenlose Render-Server kann bei Inaktivität schlafen. Bei einem Stopp werden auch simulierte Schutzorders nicht mehr ausgewertet. Nur Paper-Trading; keine echten Orders.',
          style: TextStyle(color: muted, fontSize: 10)),
    ]),
  );
}
