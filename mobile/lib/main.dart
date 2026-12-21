import 'package:flutter/material.dart';

void main() => runApp(const HencroApp());

const bg = Color(0xFF090B0F);
const panel = Color(0xFF131820);
const panel2 = Color(0xFF1A222C);
const green = Color(0xFF43D6A0);
const muted = Color(0xFF8995A3);

class HencroApp extends StatelessWidget {
  const HencroApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'HENCRO',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      brightness: Brightness.dark,
      scaffoldBackgroundColor: bg,
      colorScheme: const ColorScheme.dark(primary: green, surface: panel, secondary: Color(0xFF79A9FF)),
      useMaterial3: true,
      fontFamily: 'Roboto',
    ),
    home: const DashboardScreen(),
  );
}

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});
  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  bool automatic = false;
  bool botEnabled = false;
  int tab = 0;

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: IndexedStack(index: tab, children: [_dashboard(), _simplePage('Märkte', 'Die Kraken-Marktdatenanbindung folgt als nächster Entwicklungsschritt.', Icons.show_chart_rounded), _simplePage('Aktivität', 'Hier erscheinen später simulierte und bestätigte Trades inklusive Gebühren.', Icons.receipt_long_rounded), _simplePage('Einstellungen', 'Risikogrenzen, Benachrichtigungen und Sicherheitsfunktionen werden hier verwaltet.', Icons.tune_rounded)]),
    ),
    bottomNavigationBar: NavigationBar(
      backgroundColor: panel,
      indicatorColor: green.withValues(alpha: .13),
      selectedIndex: tab,
      onDestinationSelected: (value) => setState(() => tab = value),
      destinations: const [
        NavigationDestination(icon: Icon(Icons.grid_view_rounded), label: 'Übersicht'),
        NavigationDestination(icon: Icon(Icons.show_chart_rounded), label: 'Märkte'),
        NavigationDestination(icon: Icon(Icons.receipt_long_rounded), label: 'Aktivität'),
        NavigationDestination(icon: Icon(Icons.tune_rounded), label: 'Einstellungen'),
      ],
    ),
  );

  Widget _dashboard() => ListView(
    padding: const EdgeInsets.fromLTRB(20, 14, 20, 28),
    children: [
      Row(children: [
        Container(width: 42, height: 42, decoration: BoxDecoration(color: green.withValues(alpha: .13), borderRadius: BorderRadius.circular(13)), child: const Icon(Icons.bolt_rounded, color: green, size: 25)),
        const SizedBox(width: 11),
        const Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('HENCRO', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, letterSpacing: 2)),
          Text('TRADING TERMINAL', style: TextStyle(fontSize: 9, color: muted, letterSpacing: 1.7)),
        ]),
        const Spacer(),
        _pill('PAPER', green),
      ]),
      const SizedBox(height: 27),
      const Text('PORTFOLIO-WERT', style: TextStyle(color: muted, fontSize: 11, letterSpacing: 1.4, fontWeight: FontWeight.w600)),
      const SizedBox(height: 7),
      const Text('10.000,00 €', style: TextStyle(fontSize: 34, fontWeight: FontWeight.w700, letterSpacing: -.8)),
      const SizedBox(height: 5),
      const Row(children: [
        Icon(Icons.shield_outlined, size: 14, color: green),
        SizedBox(width: 6),
        Expanded(child: Text(
          'Virtuelles Guthaben · Noch keine Trades',
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: TextStyle(color: muted, fontSize: 12),
        )),
      ]),
      const SizedBox(height: 22),
      Container(
        height: 128,
        padding: const EdgeInsets.all(15),
        decoration: BoxDecoration(gradient: const LinearGradient(colors: [Color(0xFF172A29), Color(0xFF111923)], begin: Alignment.topLeft, end: Alignment.bottomRight), borderRadius: BorderRadius.circular(18), border: Border.all(color: green.withValues(alpha: .18))),
        child: CustomPaint(painter: _SparklinePainter(), child: const Align(alignment: Alignment.topLeft, child: Text('PAPER PERFORMANCE', style: TextStyle(color: Color(0xFFB4C7C4), fontSize: 10, letterSpacing: 1.1)))),
      ),
      const SizedBox(height: 17),
      Row(children: [_metric('Guthaben', '10.000,00 €', Icons.account_balance_wallet_outlined), const SizedBox(width: 11), _metric('Offene Positionen', '0,00 €', Icons.pie_chart_outline_rounded)]),
      const SizedBox(height: 22),
      _section('BOT-STEUERUNG', 'Modus wählen'),
      const SizedBox(height: 10),
      Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(18), border: Border.all(color: Colors.white.withValues(alpha: .05))),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [const Icon(Icons.smart_toy_outlined, color: green), const SizedBox(width: 9), const Expanded(child: Text('Handelsmodus', style: TextStyle(fontWeight: FontWeight.w600))), Switch(value: automatic, onChanged: (v) => setState(() { automatic = v; botEnabled = false; }))]),
          Text(automatic ? 'Automatic · Signale werden nach Risikoprüfung simuliert ausgeführt.' : 'Assisted · Jeder Trade benötigt deine Bestätigung.', style: const TextStyle(color: muted, fontSize: 12, height: 1.4)),
          const SizedBox(height: 12),
          SegmentedButton<bool>(showSelectedIcon: false, segments: const [ButtonSegment(value: false, label: Text('Assisted'), icon: Icon(Icons.pan_tool_alt_outlined, size: 16)), ButtonSegment(value: true, label: Text('Automatic'), icon: Icon(Icons.bolt_rounded, size: 16))], selected: {automatic}, onSelectionChanged: (v) => setState(() { automatic = v.first; botEnabled = false; })),
          const SizedBox(height: 12),
          SizedBox(width: double.infinity, child: FilledButton.icon(onPressed: () => setState(() => botEnabled = !botEnabled), icon: Icon(botEnabled ? Icons.pause_rounded : Icons.play_arrow_rounded), label: Text(botEnabled ? 'Bot pausieren' : 'Paper-Bot starten'), style: FilledButton.styleFrom(backgroundColor: botEnabled ? panel2 : green, foregroundColor: botEnabled ? Colors.white : const Color(0xFF06110D), padding: const EdgeInsets.symmetric(vertical: 13)))),
          const SizedBox(height: 7),
          Text(botEnabled ? 'Demo-Status: Bot-Schalter aktiviert. Noch keine Markt- oder Orderverbindung.' : 'Der Bot bleibt standardmäßig pausiert.', style: const TextStyle(color: muted, fontSize: 10)),
        ]),
      ),
      const SizedBox(height: 22),
      _section('MARKTÜBERSICHT', 'Demo-Kurse'),
      const SizedBox(height: 10),
      _asset('₿', 'Bitcoin', 'BTC / EUR'),
      _asset('Ξ', 'Ethereum', 'ETH / EUR'),
      _asset('◎', 'Solana', 'SOL / EUR'),
      const SizedBox(height: 16),
      const Text('Demo-Oberfläche · Keine Live-Kurse · Keine echten Orders', textAlign: TextAlign.center, style: TextStyle(color: muted, fontSize: 10)),
    ],
  );

  Widget _simplePage(String title, String subtitle, IconData icon) => Padding(
    padding: const EdgeInsets.all(22),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const SizedBox(height: 12),
      const Text('HENCRO', style: TextStyle(color: green, letterSpacing: 2, fontWeight: FontWeight.w800)),
      const SizedBox(height: 30),
      Icon(icon, size: 34, color: green),
      const SizedBox(height: 12),
      Text(title, style: const TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
      const SizedBox(height: 8),
      Text(subtitle, style: const TextStyle(color: muted, height: 1.5)),
      const SizedBox(height: 22),
      _pill('PAPER TRADING', green),
    ]),
  );

  Widget _metric(String label, String value, IconData icon) => Expanded(child: Container(
    padding: const EdgeInsets.all(13),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(15)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Icon(icon, color: green, size: 18), const SizedBox(height: 12),
      Text(value, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700)),
      const SizedBox(height: 3), Text(label, style: const TextStyle(color: muted, fontSize: 10)),
    ]),
  ));

  Widget _section(String title, String trailing) => Row(children: [Text(title, style: const TextStyle(fontSize: 11, color: muted, letterSpacing: 1.2, fontWeight: FontWeight.w700)), const Spacer(), Text(trailing, style: const TextStyle(fontSize: 10, color: green))]);

  Widget _asset(String symbol, String name, String pair) => Container(
    margin: const EdgeInsets.only(bottom: 8),
    padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 12),
    decoration: BoxDecoration(color: panel, borderRadius: BorderRadius.circular(13)),
    child: Row(children: [
      CircleAvatar(radius: 17, backgroundColor: panel2, child: Text(symbol, style: const TextStyle(color: green, fontWeight: FontWeight.bold))),
      const SizedBox(width: 10),
      Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(name, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)), Text(pair, style: const TextStyle(color: muted, fontSize: 10))])),
      const Column(crossAxisAlignment: CrossAxisAlignment.end, children: [Text('—', style: TextStyle(fontWeight: FontWeight.w600, fontSize: 12)), Text('Wird verbunden', style: TextStyle(color: muted, fontSize: 9))]),
    ]),
  );

  Widget _pill(String text, Color color) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
    decoration: BoxDecoration(color: color.withValues(alpha: .12), borderRadius: BorderRadius.circular(30), border: Border.all(color: color.withValues(alpha: .25))),
    child: Text(text, style: TextStyle(color: color, fontSize: 9, fontWeight: FontWeight.w800, letterSpacing: 1)),
  );
}

class _SparklinePainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final path = Path()
      ..moveTo(0, size.height * .76)
      ..cubicTo(size.width * .15, size.height * .70, size.width * .19, size.height * .38, size.width * .34, size.height * .51)
      ..cubicTo(size.width * .48, size.height * .65, size.width * .54, size.height * .26, size.width * .68, size.height * .39)
      ..cubicTo(size.width * .80, size.height * .48, size.width * .87, size.height * .18, size.width, size.height * .23);
    final paint = Paint()..color = green..style = PaintingStyle.stroke..strokeWidth = 2.2..strokeCap = StrokeCap.round;
    canvas.drawPath(path, paint);
  }
  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
