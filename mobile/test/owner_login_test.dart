import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/owner_login.dart';

void main() {
  testWidgets('login masks key and rejects short keys without network', (tester) async {
    tester.view.physicalSize = const Size(320, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(const MaterialApp(home: OwnerLogin()));
    expect(find.text('Privater Zugang · Virtueller Handel'), findsOneWidget);
    expect(tester.widget<TextField>(find.byType(TextField)).obscureText, isTrue);
    await tester.enterText(find.byType(TextField), 'short');
    await tester.tap(find.text('Anmelden'));
    await tester.pumpAndSettle();
    expect(find.textContaining('32–128 Zeichen'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
