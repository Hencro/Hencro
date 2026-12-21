import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/main.dart';

void main() {
  testWidgets('dashboard renders HENCRO paper trading overview', (tester) async {
    await tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    expect(find.text('HENCRO'), findsOneWidget);
    expect(find.text('PORTFOLIO-WERT'), findsOneWidget);
    expect(find.text('PAPER'), findsOneWidget);
    expect(find.text('SCHNELLSTART'), findsOneWidget);
  });

  testWidgets('markets tab shows demo instruments and buy actions', (tester) async {
    await tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    await tester.tap(find.text('Märkte').last);
    await tester.pumpAndSettle();
    expect(find.text('Bitcoin'), findsOneWidget);
    expect(find.text('Apple'), findsOneWidget);
    expect(find.text('Kaufen').first, findsOneWidget);
  });

  testWidgets('settings show paper mode and backend connection state', (tester) async {
    await tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    await tester.tap(find.text('Einstellungen'));
    await tester.pumpAndSettle();
    expect(find.text('Handelsmodus'), findsOneWidget);
    expect(find.text('Assisted'), findsOneWidget);
    expect(find.text('Automatic'), findsOneWidget);
    expect(find.text('Backend-Verbindung'), findsOneWidget);
  });
}
