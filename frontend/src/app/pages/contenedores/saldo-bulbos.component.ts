import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ColDef } from 'ag-grid-community';
import { ContainersService, SaldoItem } from '../../core/containers.service';
import { errorText } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { AppTableComponent } from '../../shared/app-table.component';
import { usNum } from '../../shared/grid-format';
import { UsNumberPipe } from '../../shared/format.pipes';
import { CONTENEDORES_STYLES } from './contenedores.styles';

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, AppTableComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Reportes</span><h1>Saldo de bulbos</h1>
        <p>Saldo = asignación inicial − contenedores (reales si ya llegaron; programados si aún no).</p></div>
      <div class="actions"><button class="btn outline" (click)="cargar()" [disabled]="loading">↻ Actualizar</button></div>
    </header>

    <article class="card">
      <h2>Filtros</h2>
      <div class="filters">
        <label class="field"><span>Variedad</span><input [(ngModel)]="variedad" placeholder="Filtrar variedad" (keyup.enter)="cargar()" /></label>
        <label class="field"><span>Proveedor</span><input [(ngModel)]="proveedor" placeholder="Filtrar proveedor" (keyup.enter)="cargar()" /></label>
        <label class="field"><span>Calibre</span><input [(ngModel)]="calibre" placeholder="Filtrar calibre" (keyup.enter)="cargar()" /></label>
        <div class="actions">
          <button class="btn" (click)="cargar()" [disabled]="loading">🔍 Consultar</button>
          <button class="btn outline" (click)="limpiar()">✕ Limpiar</button>
        </div>
      </div>
    </article>

    <div class="loading" *ngIf="loading"><span class="spinner"></span>Cargando…</div>

    <ng-container *ngIf="rows.length; else vacio">
      <div class="kpis">
        <div class="kpi"><small>Asignación inicial</small><strong>{{ inicial | usNumber }}</strong></div>
        <div class="kpi"><small>Real / comprometido</small><strong>{{ real | usNumber }}</strong></div>
        <div class="kpi"><small>Programado</small><strong>{{ programado | usNumber }}</strong></div>
        <div class="kpi"><small>Saldo</small><strong [style.color]="saldo < 0 ? '#D73D32' : '#1CA5B8'">{{ saldo | usNumber }}</strong></div>
      </div>
      <app-table [rows]="rows" [colDefs]="colDefs"></app-table>
    </ng-container>
    <ng-template #vacio><div class="card empty" *ngIf="!loading"><strong>No Existen Datos</strong></div></ng-template>

    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [CONTENEDORES_STYLES],
})
export class SaldoBulbosComponent implements OnInit {
  rows: SaldoItem[] = [];
  loading = false;
  variedad = '';
  proveedor = '';
  calibre = '';
  inicial = 0; real = 0; programado = 0; saldo = 0;
  modal = { open: false, type: 'error' as any, title: '', message: '', icon: '✖' };

  readonly colDefs: ColDef[] = [
    { field: 'LIRIO', headerName: 'Flor', minWidth: 190 },
    { field: 'VARIEDAD', headerName: 'Variedad', minWidth: 160 },
    { field: 'PROVEEDOR', headerName: 'Proveedor', minWidth: 120 },
    { field: 'CALIBRES', headerName: 'Calibre', minWidth: 100 },
    { field: 'Asignacion Inicial', headerName: 'Asignación inicial', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 160 },
    { field: 'Real', headerName: 'Real / comprometido', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 170 },
    { field: 'Programado', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 130 },
    {
      field: 'Saldo', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 120, width: 130, flex: 0, pinned: 'right' as const,
      cellStyle: (p: any) => (p.value < 0 ? { color: '#D73D32', fontWeight: '700' } : p.value === 0 ? { color: '#F29F05', fontWeight: '600' } : null),
    },
  ].map((c: ColDef) => ({ filter: 'agTextColumnFilter', ...c }));

  constructor(private api: ContainersService) {}

  ngOnInit(): void { this.cargar(); }

  cargar(): void {
    this.loading = true;
    this.api.saldoBulbos({ variedad: this.variedad || undefined, proveedor: this.proveedor || undefined,
      calibre: this.calibre || undefined }).subscribe({
      next: (data) => {
        this.loading = false;
        this.rows = data;
        this.inicial = data.reduce((a, r) => a + r['Asignacion Inicial'], 0);
        this.real = data.reduce((a, r) => a + r.Real, 0);
        this.programado = data.reduce((a, r) => a + r.Programado, 0);
        this.saldo = data.reduce((a, r) => a + r.Saldo, 0);
      },
      error: (e) => {
        this.loading = false;
        this.modal = { open: true, type: 'error', title: 'Error', message: errorText(e), icon: '✖' };
      },
    });
  }

  limpiar(): void {
    this.variedad = this.proveedor = this.calibre = '';
    this.cargar();
  }
}
