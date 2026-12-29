import { rejectReason } from './evidence';
import { incidentActions } from './incident-actions';
import { Incident, IncidentStatus } from './models';

const incident = (status: IncidentStatus) =>
  ({ id: 'inc-1', status, owner_org_id: 'org-renta', workshop_org_id: 'org-taller' }) as Incident;

describe('incidentActions', () => {
  const targets = (
    status: IncidentStatus,
    org: string,
    role: 'ADMIN' | 'TECHNICIAN' | 'OPERATOR',
  ) => incidentActions(incident(status), org, role).map((action) => action.to);

  it('deja al taller revisar y resolver, pero no cerrar ni descartar', () => {
    expect(targets('REPORTED', 'org-taller', 'TECHNICIAN')).toEqual(['IN_REVIEW']);
    expect(targets('IN_REVIEW', 'org-taller', 'ADMIN')).toEqual(['RESOLVED']);
    expect(targets('RESOLVED', 'org-taller', 'ADMIN')).toEqual([]);
  });

  it('deja a la dueña cerrar, reabrir y descartar', () => {
    expect(targets('REPORTED', 'org-renta', 'ADMIN')).toEqual(['IN_REVIEW', 'DISMISSED']);
    expect(targets('RESOLVED', 'org-renta', 'ADMIN')).toEqual(['CLOSED', 'IN_REVIEW']);
    expect(targets('CLOSED', 'org-renta', 'ADMIN')).toEqual([]);
  });

  it('no ofrece nada a un operador', () => {
    expect(targets('IN_REVIEW', 'org-renta', 'OPERATOR')).toEqual([]);
  });
});

describe('rejectReason', () => {
  beforeEach(() => vi.stubGlobal('isSecureContext', true));
  afterEach(() => vi.unstubAllGlobals());

  it('acepta por la extensión aunque falte el tipo', () => {
    expect(rejectReason(new File(['x'], 'golpe.HEIC'))).toBe('');
  });

  it('explica por qué rechaza un archivo', () => {
    expect(rejectReason(new File(['x'], 'informe.pdf'))).toContain('Solo se admiten');
    expect(rejectReason(new File([], 'golpe.jpg'))).toContain('vacío');
  });

  it('avisa si el navegador no permite calcular la huella', () => {
    vi.stubGlobal('isSecureContext', false);
    expect(rejectReason(new File(['x'], 'golpe.jpg'))).toContain('localhost');
  });
});
