import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { Realtime } from './realtime';
import { Session } from './session';

class FakeSocket {
  static readonly OPEN = 1;
  static opened: FakeSocket[] = [];
  readyState = 1;
  sent: string[] = [];
  onmessage?: (event: { data: string }) => void;
  onclose?: () => void;

  constructor(readonly url: string) {
    FakeSocket.opened.push(this);
  }
  send(text: string): void {
    this.sent.push(text);
  }
  close(): void {
    this.onclose?.();
  }
  receive(message: object): void {
    this.onmessage?.({ data: JSON.stringify(message) });
  }
}

describe('Realtime', () => {
  let realtime: Realtime;
  let seen: string[];
  let resyncs: number;

  const change = (seq: number) => ({ type: 'change', seq, event: { id: `evt-${seq}` } });
  const last = () => FakeSocket.opened.at(-1)!;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('WebSocket', FakeSocket);
    FakeSocket.opened = [];
    TestBed.configureTestingModule({
      providers: [
        Realtime,
        { provide: Session, useValue: { freshToken: () => of('t'), active: () => true } },
      ],
    });
    realtime = TestBed.inject(Realtime);
    seen = [];
    resyncs = 0;
    realtime.changes.subscribe((event) => seen.push(event.id));
    realtime.resync.subscribe(() => resyncs++);
    realtime.start();
    last().receive({ type: 'hello', last_seq: 10 });
  });

  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('pide leer todo al conectar por primera vez y descarta repetidos', () => {
    expect(realtime.live()).toBe(true);
    expect(resyncs).toBe(1);
    for (const seq of [11, 11, 12]) last().receive(change(seq));
    expect(seen).toEqual(['evt-11', 'evt-12']);
  });

  it('al reconectar continúa desde el último cambio visto', () => {
    last().receive(change(15));
    last().close();
    expect(realtime.live()).toBe(false);
    vi.advanceTimersByTime(1000);
    expect(FakeSocket.opened).toHaveLength(2);
    expect(last().url).toContain('since=15');
    last().receive({ type: 'hello', last_seq: 15 });
    expect(resyncs).toBe(1);
  });

  it('reconecta si el servidor deja de responder a los pings', () => {
    vi.advanceTimersByTime(25_000);
    expect(FakeSocket.opened[0].sent).toEqual(['ping']);
    vi.advanceTimersByTime(26_000);
    expect(FakeSocket.opened).toHaveLength(2);
  });

  it('no reconecta después de salir', () => {
    TestBed.resetTestingModule();
    vi.advanceTimersByTime(60_000);
    expect(FakeSocket.opened).toHaveLength(1);
  });
});
