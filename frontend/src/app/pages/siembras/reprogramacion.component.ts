import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorText, PlanRun, PlanService, Siembra } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { UsNumberPipe } from '../../shared/format.pipes';
import { SIEMBRAS_STYLES } from './siembras.styles';

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Procesos</span><h1>Reprogramación con empalme</h1>
        <p>Cuando cambia el requerimiento, conserva las siembras ya ejecutadas y reprograma solo lo que sigue.</p></div>
    </header>

    <article class="card">
      <h2>Cómo funciona</h2>
      <ol class="steps">
        <li>Las siembras hasta la <b>semana de corte</b> se congelan: no se mueven y siguen aportando floración.</li>
        <li>Se descuentan sus bulbos y camas, y se calcula lo que falta frente al requerimiento vigente.</li>
        <li>Solo se programan siembras <b>posteriores</b> al corte, con los bulbos y camas que quedan.</li>
      </ol>
    </article>

    <article class="card" *ngIf="!previous">
      <div class="alert info"><div><strong>No existe un programa de siembras previo.</strong>
        <small>Primero ejecute la programación en Procesos › Programación.</small></div></div>
    </article>

    <article class="card" *ngIf="previous">
      <h2>Programa actual</h2>
      <p class="note" style="margin:0 0 .8rem">{{ previous.total_siembras | usNumber }} siembras ·
        semanas de siembra {{ minWeek }} a {{ maxWeek }} · cumplimiento {{ previous.cumplimiento_pct | usNumber:1 }} %</p>
      <div class="form-grid">
        <label class="field" [class.invalid]="touched && !valid">
          <span>Semana de corte (AAAASS)<b>*</b></span>
          <input type="number" [(ngModel)]="corte" (ngModelChange)="touched=true" placeholder="Ejemplo: 202726" />
          <small class="field-error" *ngIf="touched && !valid">{{ error }}</small>
        </label>
        <div class="note" style="align-self:end">Las siembras con semana ≤ al corte quedan congeladas.</div>
      </div>
      <div class="actions" style="margin-top:1rem">
        <button class="btn" [disabled]="running" (click)="ask()">⟳ Reprogramar</button>
      </div>
    </article>

    <div class="loading" *ngIf="running"><span class="spinner"></span>Reprogramando…</div>

    <article class="card" *ngIf="after && previous">
      <h2>Resultado del empalme</h2>
      <table class="compare">
        <thead><tr><th></th><th>Antes</th><th>Después</th></tr></thead>
        <tbody>
          <tr><td>Cumplimiento de floración</td><td class="n">{{ before!.cumplimiento_pct | usNumber:1 }} %</td><td class="n">{{ after.cumplimiento_pct | usNumber:1 }} %</td></tr>
          <tr><td>Tallos requeridos</td><td class="n">{{ before!.requerido | usNumber }}</td><td class="n">{{ after.requerido | usNumber }}</td></tr>
          <tr><td>Tallos proyectados</td><td class="n">{{ before!.proyectado | usNumber }}</td><td class="n">{{ after.proyectado | usNumber }}</td></tr>
          <tr><td>Siembras totales</td><td class="n">{{ before!.total_siembras | usNumber }}</td><td class="n">{{ after.total_siembras | usNumber }}</td></tr>
          <tr><td>Bulbos programados</td><td class="n">{{ before!.bulbos_programados | usNumber }}</td><td class="n">{{ after.bulbos_programados | usNumber }}</td></tr>
        </tbody>
      </table>
      <p style="margin:.9rem 0 0">
        <span class="tag">{{ frozen | usNumber }} siembras congeladas</span>
        <span class="tag warn" style="margin-left:.5rem">{{ added | usNumber }} siembras nuevas</span>
        <span class="note" style="margin-left:.6rem">desde la semana {{ after.semana_corte! + 1 }}</span>
      </p>
    </article>

    <app-modal [open]="confirmOpen" type="confirm" title="Confirmar reprogramación" icon="?"
      [message]="'Se congelarán las siembras hasta la semana ' + corte + ' y se reprogramará el resto. ¿Desea continuar?'"
      (close)="confirmOpen=false" (accept)="run()"></app-modal>
    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [SIEMBRAS_STYLES],
})
export class ReprogramacionComponent implements OnInit {
  previous: PlanRun | null = null;
  before: PlanRun | null = null;
  after: PlanRun | null = null;
  corte: number | null = null;
  touched = false;
  running = false;
  confirmOpen = false;
  minWeek = 0; maxWeek = 0; frozen = 0; added = 0;
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  constructor(private plan: PlanService) {}

  ngOnInit(): void { this.loadPrevious(); }

  private loadPrevious(): void {
    this.plan.last().subscribe({ next: (r) => (this.previous = r), error: () => (this.previous = null) });
    this.plan.siembras().subscribe({
      next: (rows) => this.weeks(rows),
      error: () => undefined,
    });
  }

  private weeks(rows: Siembra[]): void {
    if (!rows.length) return;
    const w = rows.map((r) => r['Semana Siembra']);
    this.minWeek = Math.min(...w); this.maxWeek = Math.max(...w);
    if (this.corte === null) this.corte = this.suggest(w);
  }

  /** Sugiere un corte a mitad del periodo de siembra. */
  private suggest(weeks: number[]): number {
    const sorted = [...new Set(weeks)].sort((a, b) => a - b);
    return sorted[Math.floor(sorted.length / 2)];
  }

  get error(): string {
    const c = this.corte;
    if (c === null || c === undefined || (c as any) === '') return 'La semana de corte es obligatoria';
    if (!Number.isInteger(c) || String(c).length !== 6) return 'El campo es numérico de 6 dígitos (AAAASS)';
    const week = c % 100;
    if (week < 1 || week > 53) return 'La semana debe estar entre 01 y 53';
    if (this.minWeek && c < this.minWeek) return `El corte debe ser ≥ ${this.minWeek}`;
    return '';
  }
  get valid(): boolean { return this.error === ''; }

  ask(): void {
    this.touched = true;
    if (!this.valid) return;
    this.confirmOpen = true;
  }

  run(): void {
    this.confirmOpen = false;
    this.running = true;
    this.before = this.previous;
    this.plan.run(this.corte).subscribe({
      next: (r) => {
        this.after = r;
        this.plan.siembras().subscribe({
          next: (rows) => {
            this.running = false;
            this.frozen = rows.filter((x) => x.Congelada).length;
            this.added = rows.length - this.frozen;
            this.previous = r;
            this.weeks(rows);
            this.show('success', 'Exitoso', `Reprogramación lista. ${this.frozen} siembras congeladas y ${this.added} nuevas.`, '✔');
          },
          error: () => (this.running = false),
        });
      },
      error: (e) => { this.running = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
