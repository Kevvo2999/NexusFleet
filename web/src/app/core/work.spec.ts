import { Order } from './models';
import { workSteps } from './work';

describe('workSteps', () => {
  const order = (changes: Partial<Order>) =>
    ({
      status: 'COMPLETED',
      provider_org_id: 'org-lavadero',
      worker_id: null,
      delivered_at: null,
      ...changes,
    }) as Order;
  const provider = (changes: Partial<Order>) =>
    workSteps(order(changes), 'org-lavadero', 'OPERATOR');

  it('pide registrar el trabajo antes de entregar', () => {
    expect(provider({ status: 'PENDING' })).toEqual([]);
    expect(provider({ status: 'IN_PROGRESS', worker_id: 'wrk-1' })).toEqual(['register']);
    expect(provider({})).toEqual(['register']);
    expect(provider({ worker_id: 'wrk-1' })).toEqual(['deliver', 'register']);
  });

  it('después de la firma solo deja corregir a un administrador o supervisor', () => {
    const delivered = { worker_id: 'wrk-1', delivered_at: '2027-01-01T00:00:00Z' };
    expect(provider(delivered)).toEqual([]);
    expect(workSteps(order(delivered), 'org-lavadero', 'SUPERVISOR')).toEqual(['correct']);
  });

  it('no ofrece nada a la empresa que pidió el servicio', () => {
    expect(workSteps(order({ worker_id: 'wrk-1' }), 'org-renta', 'ADMIN')).toEqual([]);
  });
});
