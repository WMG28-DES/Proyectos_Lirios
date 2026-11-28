import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorText, Floracion, PlanAlert, PlanRun, PlanService, pctColor } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { UsNumberPipe } from '../../shared/format.pipes';
import { WeekChartComponent, WeekPoint } from '../../shared/week-chart.component';
import { SIEMBRAS_STYLES } from './siembras.styles';

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, WeekChartComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Procesos</span><h1>Programación de siembras</h1>
        <p>Convierte el requerimiento de ventas en siembras por finca y semana, con la floración proyectada.</p></div>
      <div class="actions">
        <button class="btn" (click)="run()" [disabled]="running">▶ Programar siembras</button>
      </div>
    </header>

    <div class="loading" *ngIf="running"><span class="spinner"></span>Procesando la programación…</div>

    <article class="card" *ngIf="last as r">
      <h2>Última programación</h2>
      <span class="note">{{ r.fecha | date:'MM/dd/yyyy hh:mm:ss a' }}
        <span *ngIf="r.semana_corte"> · empalme desde la semana {{ r.semana_corte }}</span></span>
    </article>

    <ng-container *ngIf="rows.length; else vacio">
      <div class="card" style="padding:.7rem 1.2rem">
        <label class="field" style="max-width:320px"><span>Flor</span>
          <select [(ngModel)]="flor" (ngModelChange)="refresh()">
            <option value="">Todas</option>
            <option *ngFor="let f of flores" [value]="f">{{ f }}</option>
          </select></label>
      </div>

      <div class="kpis">
        <div class="kpi"><small>Cumplimiento de floración</small><strong>{{ cumplimiento | usNumber:1 }} %</strong>
          <div class="bar"><div [style.width.%]="cumplimiento" [style.background]="color">{{ cumplimiento | usNumber:1 }}%</div></div></div>
        <div class="kpi"><small>Tallos requeridos</small><strong>{{ requerido | usNumber }}</strong></div>
        <div class="kpi"><small>Tallos proyectados</small><strong>{{ proyectado | usNumber }}</strong></div>
        <div class="kpi" *ngIf="last"><small>Siembras</small><strong>{{ last.total_siembras | usNumber }}</strong></div>
        <div class="kpi" *ngIf="last"><small>Bulbos programados</small><strong>{{ last.bulbos_programados | usNumber }}</strong></div>
        <div class="kpi" *ngIf="last && last.total_contenedores"><small>Contenedores</small><strong>{{ last.total_contenedores | usNumber }}</strong></div>
      </div>

      <article class="card"><h2>Floración semanal: requerido vs proyectado</h2>
        <app-week-chart [data]="points"></app-week-chart></article>
    </ng-container>
    <ng-template #vacio>
      <div class="card empty" *ngIf="!running">
        <strong>Aún no hay una programación.</strong><br />
        <span class="note">Pulse «Programar siembras» para generarla con los insumos cargados.</span>
      </div>
    </ng-template>

    <article class="card" *ngIf="alerts.length">
      <h2>Alertas de la programación ({{ alerts.length }})</h2>
      <div class="alert" *ngFor="let a of alerts" [class.error]="a.nivel==='error'" [class.info]="a.nivel==='info'">
        <div><strong>{{ a.mensaje }}</strong><small *ngIf="a.detalle">{{ a.insumo }} · {{ a.detalle }}</small></div>
      </div>
    </article>

    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [SIEMBRAS_STYLES],
})
export class ProgramacionComponent implements OnInit {
  running = false;
  last: PlanRun | null = null;
  floracion: Floracion[] = [];
  alerts: PlanAlert[] = [];
  flor = '';
  rows: Floracion[] = [];
  flores: string[] = [];
  points: WeekPoint[] = [];
  requerido = 0; proyectado = 0; cumplimiento = 0; color = '#1CA5B8';
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  constructor(private plan: PlanService) {}

  ngOnInit(): void { this.load(); }

  private load(): void {
    this.plan.last().subscribe({ next: (r) => (this.last = r), error: () => (this.last = null) });
    this.plan.floracion().subscribe({
      next: (rows) => { this.floracion = rows; this.flores = [...new Set(rows.map((r) => r.Flor))].sort(); this.refresh(); },
      error: () => (this.floracion = []),
    });
    this.plan.alerts().subscribe({ next: (a) => (this.alerts = a), error: () => (this.alerts = []) });
  }

  refresh(): void {
    this.rows = this.floracion.filter((r) => !this.flor || r.Flor === this.flor);
    this.requerido = this.rows.reduce((a, r) => a + r.Requerido, 0);
    this.proyectado = this.rows.reduce((a, r) => a + r.Proyectado, 0);
    const dif = this.rows.reduce((a, r) => a + Math.abs(r.Diferencia), 0);
    this.cumplimiento = this.requerido ? Math.max(0, 100 * (1 - dif / this.requerido)) : 0;
    this.color = pctColor(this.cumplimiento);
    const byWeek = new Map<number, WeekPoint>();
    for (const r of this.rows) {
      const p = byWeek.get(r.Semana) ?? { week: r.Semana, required: 0, projected: 0 };
      p.required += r.Requerido; p.projected += r.Proyectado;
      byWeek.set(r.Semana, p);
    }
    this.points = [...byWeek.values()];
  }

  run(): void {
    this.running = true;
    this.plan.run(null).subscribe({
      next: (r) => {
        this.running = false;
        this.load();
        this.show('success', 'Exitoso', `Se programaron ${r.total_siembras.toLocaleString('en-US')} siembras con un cumplimiento del ${r.cumplimiento_pct} %.`, '✔');
      },
      error: (e) => { this.running = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
