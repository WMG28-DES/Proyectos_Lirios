import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../core/api.service';
import { UsNumberPipe } from '../shared/format.pipes';

const W = 900, H = 300, L = 62, R = 14, T = 14, B = 34;
const COLORES = ['#1CA5B8', '#E44E9D', '#55B3D9', '#F29F05', '#57A641'];
const ALFA = 0.6;

interface Area { flor: string; color: string; path: string }

@Component({
  standalone: true,
  selector: 'app-dashboard',
  imports: [CommonModule, FormsModule, UsNumberPipe],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  readonly W = W; readonly H = H; readonly L = L; readonly R = R; readonly alfa = ALFA;
  loading = true;
  error = '';
  data: any = null;

  flor = '';
  finca = '';
  semanaDesde: number | null = null;
  semanaHasta: number | null = null;

  // gráfico apilado: floración proyectada por flor + línea del requerido
  areas: Area[] = [];
  lineaReq = '';
  yTicks: { y: number; label: string }[] = [];
  xTicks: { x: number; label: string }[] = [];
  // gráfico de brecha: proyectado − requerido (verde sobra, rojo falta)
  brechaPos = '';
  brechaNeg = '';
  brechaCero = 0;
  brechaTicks: { y: number; label: string }[] = [];

  // cursor sobre los gráficos: muestra el dato de la semana más cercana
  tip: { chart: 'areas' | 'brecha'; x: number; left: number; top: number; semana: number; lineas: { color: string; texto: string }[] } | null = null;
  private serie: any = null;
  private xs: number[] = [];

  constructor(private api: ApiService) {}

  mover(ev: MouseEvent, chart: 'areas' | 'brecha'): void {
    const s = this.serie;
    if (!s || !this.xs.length) return;
    const svg = ev.currentTarget as SVGElement;
    const box = svg.getBoundingClientRect();
    const px = ((ev.clientX - box.left) / box.width) * W;
    let i = 0;
    this.xs.forEach((x, k) => { if (Math.abs(x - px) < Math.abs(this.xs[i] - px)) i = k; });
    const req = s.requerido[i];
    const total = s.flores.reduce((a: number, f: any) => a + f.proyectado[i], 0);
    const dif = total - req;
    const lineas = chart === 'areas'
      ? [...s.flores.map((f: any, k: number) => ({ color: COLORES[k % COLORES.length], texto: `${f.flor}: ${this.fmt(f.proyectado[i])}` })),
         { color: '#263940', texto: `Requerido: ${this.fmt(req)}` }]
      : [{ color: '#263940', texto: `Proyectado: ${this.fmt(total)}` }, { color: '#263940', texto: `Requerido: ${this.fmt(req)}` },
         { color: dif >= 0 ? '#57A641' : '#D73D32', texto: `${dif >= 0 ? 'Excedente' : 'Faltante'}: ${this.fmt(Math.abs(dif))}` }];
    const left = (this.xs[i] / W) * box.width;
    this.tip = { chart, x: this.xs[i], left, top: ev.clientY - box.top, semana: s.semanas[i], lineas };
  }

  salir(): void { this.tip = null; }

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.error = '';
    this.api.kpis({
      flor: this.flor || undefined,
      finca: this.finca || undefined,
      semana_desde: this.semanaDesde ?? undefined,
      semana_hasta: this.semanaHasta ?? undefined,
    }).subscribe({
      next: (res) => {
        this.data = res;
        this.loading = false;
        this.construir(res);
      },
      error: (err) => {
        this.loading = false;
        this.error = err?.error?.detail || 'No se pudieron cargar los KPIs. Verifique que los insumos estén cargados.';
      },
    });
  }

  estadoClass(estado: string): string {
    return estado === 'ok' ? 'ok' : estado === 'alerta' ? 'alerta' : estado === 'bajo' ? 'bajo' : 'neutro';
  }

  maxOferta(): number {
    const rows = this.data?.oferta_por_flor ?? [];
    return rows.length ? Math.max(1, ...rows.map((r: any) => Number(r.Bulbos || 0))) : 1;
  }

  private fmt(v: number): string {
    return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(v);
  }

  private paso(max: number): number {
    const raw = max / 4 || 1;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const n = raw / mag;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * mag;
  }

  private construir(res: any): void {
    const s = res?.serie_flor;
    this.tip = null; this.serie = null; this.xs = [];
    this.areas = []; this.lineaReq = ''; this.yTicks = []; this.xTicks = [];
    this.brechaPos = ''; this.brechaNeg = ''; this.brechaTicks = [];
    const n = s?.semanas?.length ?? 0;
    if (!n) return;

    const plotW = W - L - R, plotH = H - T - B;
    const x = (i: number) => L + (n === 1 ? plotW / 2 : (plotW * i) / (n - 1));
    this.serie = s;
    this.xs = Array.from({ length: n }, (_, i) => x(i));

    // --- áreas apiladas
    const acum = new Array(n).fill(0);
    const bases: number[][] = [];
    const topes: number[][] = [];
    for (const f of s.flores) {
      bases.push([...acum]);
      f.proyectado.forEach((v: number, i: number) => (acum[i] += v));
      topes.push([...acum]);
    }
    const max = Math.max(1, ...acum, ...s.requerido);
    const paso = this.paso(max);
    const techo = Math.ceil(max / paso) * paso;
    const y = (v: number) => T + plotH - (v / techo) * plotH;
    s.flores.forEach((f: any, k: number) => {
      const arriba = topes[k].map((v, i) => `${x(i)},${y(v)}`);
      const abajo = bases[k].map((v, i) => `${x(i)},${y(v)}`).reverse();
      this.areas.push({ flor: f.flor, color: COLORES[k % COLORES.length], path: `M${arriba.join(' L')} L${abajo.join(' L')} Z` });
    });
    this.lineaReq = s.requerido.map((v: number, i: number) => `${x(i)},${y(v)}`).join(' ');
    for (let v = 0; v <= techo + 1e-9; v += paso) this.yTicks.push({ y: y(v), label: this.fmt(v) });
    const cada = Math.max(1, Math.ceil(n / 12));
    this.xTicks = s.semanas.map((w: number, i: number) => ({ x: x(i), label: String(w) })).filter((_: any, i: number) => i % cada === 0);

    // --- brecha (proyectado − requerido), áreas con cruce en cero
    const dif: number[] = s.requerido.map((r: number, i: number) => acum[i] - r);
    const m = Math.max(1, ...dif.map((d) => Math.abs(d)));
    const pb = this.paso(m);
    const tb = Math.ceil(m / pb) * pb;
    const yb = (v: number) => T + plotH / 2 - (v / tb) * (plotH / 2);
    this.brechaCero = yb(0);
    const area = (signo: 1 | -1): string => {
      const pts = dif.map((d, i) => `${x(i)},${yb(signo * d > 0 ? d : 0)}`);
      return `M${x(0)},${yb(0)} L${pts.join(' L')} L${x(n - 1)},${yb(0)} Z`;
    };
    this.brechaPos = area(1);
    this.brechaNeg = area(-1);
    for (let v = -tb; v <= tb + 1e-9; v += pb) this.brechaTicks.push({ y: yb(v), label: this.fmt(v) });
  }
}
