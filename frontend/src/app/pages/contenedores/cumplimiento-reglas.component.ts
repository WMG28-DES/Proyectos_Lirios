import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ContainersService, ReglaItem } from '../../core/containers.service';
import { errorText } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { UsNumberPipe } from '../../shared/format.pipes';
import { CONTENEDORES_STYLES } from './contenedores.styles';

@Component({
  standalone: true,
  imports: [CommonModule, AppModalComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Reportes</span><h1>Cumplimiento de reglas de negocio</h1>
        <p>Verifica R1–R8 sobre el programa de siembra y la solicitud de contenedores actuales.</p></div>
      <div class="actions">
        <span class="legend"><span class="badge ok">CUMPLE</span><span class="badge warn">ALERTA</span><span class="badge err">INCUMPLE</span></span>
        <button class="btn" (click)="cargar()" [disabled]="loading">↻ Verificar de nuevo</button>
      </div>
    </header>

    <div class="loading" *ngIf="loading"><span class="spinner"></span>Evaluando reglas con el plan actual…</div>

    <div class="kpis" *ngIf="reglas.length">
      <div class="kpi"><small>Cumplen</small><strong style="color:#57A641">{{ count('CUMPLE') | usNumber }}</strong></div>
      <div class="kpi"><small>En alerta</small><strong style="color:#F29F05">{{ count('ALERTA') | usNumber }}</strong></div>
      <div class="kpi"><small>Incumplen</small><strong [style.color]="count('INCUMPLE') ? '#D73D32' : '#1CA5B8'">{{ count('INCUMPLE') | usNumber }}</strong></div>
    </div>

    <div class="rules-grid">
      <article class="rule" *ngFor="let r of reglas" [ngClass]="cls(r.estado)">
        <h3><span>{{ r.codigo }} · {{ r.nombre }}</span><span class="badge" [ngClass]="cls(r.estado)">{{ r.estado }}</span></h3>
        <div class="note">{{ r.descripcion }}</div>
        <div style="margin-top:.5rem">
          Evaluados: <strong>{{ r.total_evaluados | usNumber }}</strong>
          · Incumplimientos: <strong>{{ r.total_incumplimientos | usNumber }}</strong>
          <span *ngIf="r.alertas"> · Alertas: <strong>{{ r.alertas | usNumber }}</strong></span>
        </div>
        <ul *ngIf="r.detalle && r.detalle.length"><li *ngFor="let d of r.detalle.slice(0, 8)">{{ d }}</li></ul>
      </article>
    </div>
    <div class="card empty" *ngIf="!loading && !reglas.length"><strong>No Existen Datos</strong></div>

    <app-modal [open]="modal.open" type="error" title="Error" icon="✖" [message]="modal.message"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [CONTENEDORES_STYLES],
})
export class CumplimientoReglasComponent implements OnInit {
  reglas: ReglaItem[] = [];
  loading = false;
  modal = { open: false, message: '' };

  constructor(private api: ContainersService) {}

  ngOnInit(): void { this.cargar(); }

  cargar(): void {
    this.loading = true;
    this.api.cumplimientoReglas().subscribe({
      next: (data) => { this.reglas = data; this.loading = false; },
      error: (e) => { this.loading = false; this.modal = { open: true, message: errorText(e) }; },
    });
  }

  count(estado: string): number { return this.reglas.filter((r) => r.estado === estado).length; }

  cls(estado: string): string { return estado === 'CUMPLE' ? 'ok' : estado === 'ALERTA' ? 'warn' : 'err'; }
}
