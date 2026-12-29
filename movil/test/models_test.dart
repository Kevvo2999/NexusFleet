import 'package:flutter_test/flutter_test.dart';
import 'package:nexus_movil/core/changes.dart';
import 'package:nexus_movil/core/models.dart';

import 'helpers.dart';

void main() {
  test('cada rol ve solo los cambios que puede hacer', () {
    User user(String org, String role) =>
        User(id: me, organizationId: org, fullName: '', role: role);
    Order order(String status) => Order.fromJson(orderJson(status: status));

    expect(order('PENDING').actionsFor(user(washOrg, 'TECHNICIAN')), [
      OrderStatus.accepted,
      OrderStatus.rejected,
    ]);
    expect(order('IN_PROGRESS').actionsFor(user(washOrg, 'OPERATOR')), [
      OrderStatus.completed,
    ]);
    expect(order('PENDING').actionsFor(user(rentalOrg, 'OPERATOR')), [
      OrderStatus.cancelled,
    ]);
    expect(order('PENDING').actionsFor(user(rentalOrg, 'TECHNICIAN')), isEmpty);
    expect(order('COMPLETED').actionsFor(user(washOrg, 'ADMIN')), isEmpty);
  });

  test('un cambio guardado por la primera versión todavía se lee', () {
    final change = PendingChange.fromJson({
      'order_id': 'ord-1',
      'plate': 'PDA-1042',
      'to_status': 'ACCEPTED',
      'made_at': '2026-12-28T20:00:00Z',
      'comment': null,
    });
    expect(change, isA<StatusChange>());
  });
}
