import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/main.dart';

void main() {
  testWidgets('dashboard renders HENCRO paper trading overview', (tester) async {
    await tester.pumpWidget(const HencroApp());

    expect(find.text('HENCRO'), findsOneWidget);
    expect(find.text('10.000,00 €'), findsNWidgets(2));
    expect(find.text('PAPER'), findsOneWidget);
    expect(find.text('Assisted'), findsOneWidget);
    expect(find.text('Automatic'), findsOneWidget);
  });

  testWidgets('mode selector can switch to automatic', (tester) async {
    tester.view.physicalSize = const Size(430, 1100);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const HencroApp());
    await tester.ensureVisible(find.text('Automatic'));
    await tester.tap(find.text('Automatic'));
    await tester.pumpAndSettle();

    expect(find.textContaining('Automatic · Signale'), findsOneWidget);
  });
}
