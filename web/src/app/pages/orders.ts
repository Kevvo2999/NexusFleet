import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { LucideSearch, LucidePlus } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { Clock, dateTime } from '../core/clock';
import { Fleet } from '../core/fleet';
import { ORDER_TYPE_LABELS, Order, isActiveOrder } from '../core/models';
import { MAX_ANIMATED, Motion } from '../core/motion';
import { matches } from '../core/text';
import { Workspace } from '../core/workspace';
import { orderState } from '../core/order-state';
import { awaitsDelivery } from '../core/work';

type View = 'active' | 'delivery' | 'finished' | 'all';

const isoDay = (date: Date) =>
  [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0'))
    .join('-');

@Component({
  selector: 'app-orders',
  imports: [LucideSearch, LucidePlus, RouterLink],
  templateUrl: './orders.html',
  styleUrl: './orders.css',
})
export class Orders {
  private readonly http = inject(HttpClient);
  private readonly motion = inject(Motion);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);
  protected readonly clock = inject(Clock);

  protected readonly orders = this.fleet.orders;
  protected readonly types = ORDER_TYPE_LABELS;
  protected readonly dateTime = dateTime;
  protected readonly orderState = orderState;
  protected readonly views: { id: View; label: string }[] = [
    { id: 'active', label: 'En curso' },
    { id: 'delivery', label: 'Por entregar' },
    { id: 'finished', label: 'Terminadas' },
    { id: 'all', label: 'Todas' },
  ];

  protected readonly view = signal<View>('active');
  protected readonly search = signal('');

  protected readonly rows = computed(() =>
    this.orders
      .all()
      .filter(
        (order) =>
          this.shows(order) &&
          matches(
            `${order.vehicle_plate} ${order.vehicle_model} ${this.counterpart(order)} ${ORDER_TYPE_LABELS[order.type]}`,
            this.search(),
          ),
      )
      .sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
  );

  protected readonly today = isoDay(new Date());
  protected readonly monthStart = this.today.slice(0, 8) + '01';
  protected readonly downloading = signal(false);
  protected readonly reportError = signal('');

  private shows(order: Order): boolean {
    switch (this.view()) {
      case 'active':
        return isActiveOrder(order);
      case 'delivery':
        return awaitsDelivery(order);
      case 'finished':
        return !isActiveOrder(order);
      default:
        return true;
    }
  }

  protected counterpart(order: Order): string {
    const own = this.workspace.organization()?.id;
    return this.workspace.organizationName(
      order.requester_org_id === own ? order.provider_org_id : order.requester_org_id,
    );
  }

  protected pick(view: View): void {
    this.motion.run(() => this.view.set(view));
  }

  protected transitionName(order: Order): string | null {
    return this.rows().length <= MAX_ANIMATED ? order.id : null;
  }

  protected download(from: string, to: string): void {
    if (this.downloading()) return;
    this.downloading.set(true);
    this.reportError.set('');
    this.http
      .get('/v1/reportes/ordenes.xlsx', { params: { from, to }, responseType: 'blob' })
      .subscribe({
        next: (file) => {
          const url = URL.createObjectURL(file);
          const link = document.createElement('a');
          link.href = url;
          link.download = `Reporte_${from}_${to}.xlsx`;
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 10_000);
          this.downloading.set(false);
        },
        error: () => {
          this.reportError.set(
            'No se pudo generar. Revisa las fechas: admite hasta un año y 500 órdenes.',
          );
          this.downloading.set(false);
        },
      });
  }
}
