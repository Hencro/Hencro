import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/main.dart';

void main() {
  testWidgets('dashboard sections fit a narrow phone', (tester) async {
    tester.view.physicalSize = const Size(320, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(const HencroApp());
    await tester.scrollUntilVisible(find.text('Handelshistorie ansehen'), 120, scrollable: find.byType(Scrollable).first);
    expect(tester.takeException(), isNull);
  });

  testWidgets('dashboard renders HENCRO paper trading overview', (tester) async {
    tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    expect(find.text('HENCRO'), findsOneWidget);
    expect(find.text('SERVER-PAPER-TRADING'), findsOneWidget);
    expect(find.text('LOKALER DEMO-PORTFOLIO-WERT'), findsNothing);
    expect(find.text('100,00 €'), findsNothing);
    expect(find.text('PAPER'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Handelshistorie ansehen'), 150, scrollable: find.byType(Scrollable).first);
    expect(find.text('Handelshistorie ansehen'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('markets tab shows demo instruments and buy actions', (tester) async {
    tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    await tester.tap(find.text('Märkte').last);
    await tester.pumpAndSettle();
    expect(find.text('MANUELLES DEMO-KONTO'), findsOneWidget);
    expect(find.textContaining('Lokaler Kontowert: 100,00 €'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Apple'), 180, scrollable: find.byType(Scrollable).first);
    expect(find.text('Apple'), findsOneWidget);
    expect(find.text('Kaufen'), findsWidgets);
  });

  testWidgets('settings show paper mode and backend connection state', (tester) async {
    tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    await tester.tap(find.text('Einstellungen'));
    await tester.pumpAndSettle();
    expect(find.text('Backend-Verbindung'), findsOneWidget);
    // The expanded strategy details move the mode controls below the fold.
    await tester.scrollUntilVisible(find.text('Handelsmodus'), 180, scrollable: find.byType(Scrollable).first);
    expect(find.text('Handelsmodus'), findsOneWidget);
    expect(find.text('Unterstützt'), findsOneWidget);
    expect(find.text('Automatisch'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
