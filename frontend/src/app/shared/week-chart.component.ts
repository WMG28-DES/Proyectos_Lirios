import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';

export interface WeekPoint {
  week: number;
  required: number;
  projected: number;
}

/** Gráfico semanal en SVG puro (sin dependencias): barras = requerido, línea = proyectado. */
@Component({
  selector: 'app-week-chart',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="chart-wrap" *ngIf="points.length; else empty">
      <svg [attr.viewBox]="'0 0 ' + W + ' ' + H" role="img" aria-label="Requerido contra proyectado por semana">
        <g *ngFor="let t of yTicks">
          <line [attr.x1]="L" [attr.x2]="W - R" [attr.y1]="t.y" [attr.y2]="t.y" stroke="#e3eaee" />
          <text [attr.x]="L - 6" [attr.y]="t.y + 4" text-anchor="end">{{ t.label }}</text>
        </g>
        <rect *ngFor="let b of bars" [attr.x]="b.x" [attr.y]="b.y" [attr.width]="b.w" [attr.height]="b.h" fill="#C4D0D9">
          <title>{{ b.tip }}</title>
        </rect>
        <polyline [attr.points]="line" fill="none" stroke="#1CA5B8" stroke-width="2" />
        <circle *ngFor="let d of dots" [attr.cx]="d.x" [attr.cy]="d.y" r="2.6" fill="#1CA5B8"><title>{{ d.tip }}</title></circle>
        <text *ngFor="let x of xTicks" [attr.x]="x.x" [attr.y]="H - 8" text-anchor="middle">{{ x.label }}</text>
      </svg>
      <div class="legend"><span><i class="sq"></i>Requerido</span><span><i class="ln"></i>Proyectado</span></div>
    </div>
    <ng-template #empty><div class="empty">No Existen Datos</div></ng-template>`,
  styles: [`
    .chart-wrap{width:100%} svg{width:100%;height:auto;display:block} text{font-size:11px;fill:#65777f}
    .legend{display:flex;gap:1.2rem;justify-content:center;font-size:.85rem;color:#4a5b63;margin-top:.3rem}
    .legend i{display:inline-block;margin-right:.35rem;vertical-align:middle}
    .sq{width:12px;height:12px;background:#C4D0D9}.ln{width:16px;height:3px;background:#1CA5B8}
    .empty{padding:2rem;text-align:center;color:#1CA5B8}
  `],
})
export class WeekChartComponent {
  readonly W = 900; readonly H = 280; readonly L = 62; readonly R = 12; readonly T = 12; readonly B = 30;
  points: WeekPoint[] = [];
  bars: { x: number; y: number; w: number; h: number; tip: string }[] = [];
  dots: { x: number; y: number; tip: string }[] = [];
  yTicks: { y: number; label: string }[] = [];
  xTicks: { x: number; label: string }[] = [];
  line = '';

  @Input() set data(value: WeekPoint[] | null) {
    this.points = [...(value ?? [])].sort((a, b) => a.week - b.week);
    this.build();
  }

  private build(): void {
    const n = this.points.length;
    if (!n) return;
    const max = Math.max(...this.points.map((p) => Math.max(p.required, p.projected)), 1);
    const step = this.niceStep(max / 4);
    const top = Math.ceil(max / step) * step;
    const plotW = this.W - this.L - this.R, plotH = this.H - this.T - this.B;
    const slot = plotW / n;
    const y = (v: number) => this.T + plotH - (v / top) * plotH;
    const x = (i: number) => this.L + slot * i + slot / 2;
    const fmt = (v: number) => new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(v);

    this.yTicks = [];
    for (let v = 0; v <= top + 1e-9; v += step) this.yTicks.push({ y: y(v), label: fmt(v) });
    this.bars = this.points.map((p, i) => ({
      x: this.L + slot * i + slot * 0.15, y: y(p.required), w: slot * 0.7,
      h: Math.max(0, this.T + plotH - y(p.required)),
      tip: `Semana ${p.week}: requerido ${fmt(p.required)}`,
    }));
    this.dots = this.points.map((p, i) => ({ x: x(i), y: y(p.projected), tip: `Semana ${p.week}: proyectado ${fmt(p.projected)}` }));
    this.line = this.dots.map((d) => `${d.x},${d.y}`).join(' ');
    const every = Math.max(1, Math.ceil(n / 12));
    this.xTicks = this.points.map((p, i) => ({ x: x(i), label: String(p.week) })).filter((_, i) => i % every === 0);
  }

  private niceStep(raw: number): number {
    const mag = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    const norm = raw / mag;
    return (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10) * mag;
  }
}
