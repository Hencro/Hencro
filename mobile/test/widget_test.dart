import 'package:flutter_test/flutter_test.dart';
import 'package:hencro_mobile/main.dart';

void main() {
  testWidgets('dashboard renders HENCRO paper trading overview', (tester) async {
    await tester.pumpWidget(const HencroApp());
    expect(find.text('HENCRO'), findsOneWidget);
    expect(find.text('10.000,00 €'), findsOneWidget);
    expect(find.text('PAPER'), findsOneWidget);
    expect(find.text('Assisted'), findsOneWidget);
    expect(find.text('Automatic'), findsOneWidget);
  });

  testWidgets('mode selector can switch to automatic', (tester) async {
    await tester.pumpWidget(const HencroApp());
    await tester.tap(find.text('Automatic'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Automatic · Signale'), findsOneWidget);
  });
}
