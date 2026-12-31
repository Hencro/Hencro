import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/strategy_comparison.dart';

void main() {
  testWidgets('research controls fit narrow phone and show independent assumptions', (tester) async {
    tester.view.physicalSize = const Size(320, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(const MaterialApp(home: Scaffold(body: SingleChildScrollView(child: ResearchComparisonCard()))));
    expect(find.text('STRATEGIEFORSCHUNG'), findsOneWidget);
    expect(find.text('Forschungstest starten'), findsOneWidget);
    expect(find.text('0,26 % (bisher)'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
