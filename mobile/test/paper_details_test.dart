import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/paper_details.dart';

void main() {
  test('status translations and decimal parsing', () {
    expect(paperMessage('Collecting completed minute bars (3/30).'), 'Sammle Minutenkerzen (3/30).');
    expect(paperMessage('Paper 5x: stop_loss'), '5x · Stop-Loss');
    expect(paperNumber('47177.2'), 47177.2);
    expect(paperNumber('NaN'), isNull);
  });

  testWidgets('warmup and paper details fit narrow phone', (tester) async {
    tester.view.physicalSize = const Size(320, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: ListView(children: [
      const StrategyDetails(warmup: {'completed': 3, 'required': 30, 'ready': false}, indicators: {}, active: true),
      const PaperAccountCard(account: {
        'leverage': 3, 'balance_eur': '100', 'equity_eur': '99.8',
        'net_pnl_eur': '-0.2', 'return_pct': '-0.2',
        'balance_history': [{'balance_eur': '99'}, {'balance_eur': '100'}],
        'position': {'side': 'long', 'margin_eur': '15', 'notional_eur': '45'},
      }, fresh: true),
      const PaperTradeHistory(accounts: []),
    ]))));
    expect(find.text('3 / 30 Minutenkerzen'), findsOneWidget);
    expect(tester.widget<LinearProgressIndicator>(find.byType(LinearProgressIndicator)).value, 0.1);
    expect(find.text('3x · Virtuelles Konto'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
  testWidgets('strategy accounts have distinct labels and translated events', (tester) async {
    expect(paperMessage('Strategielabor Konservativ: stop_loss'), 'Konservativ · Stop-Loss');
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: SingleChildScrollView(
      child: PaperAccountCard(account: {
        'strategy_label': 'Konservativ', 'leverage': 2, 'balance_eur': '100',
        'equity_eur': '100', 'profile': {'cooldown': 300, 'confirm_exit': 2},
        'decision': {'signal': 'hold', 'reason': 'Aufwärmphase'},
      }),
    ))));
    expect(find.text('Konservativ · max. 2x'), findsOneWidget);
    expect(find.textContaining('Handelspause: 300 Sek.'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

}
