import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ColDef } from 'ag-grid-community';
import { ContainersService, ContenedorLinea } from '../../core/containers.service';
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
      <div><span class="kicker">Reportes</span><h1>Solicitud de contenedores</h1>
        <p>Contenedores por semana de llegada, finca de destino, proveedor y calibre.</p></div>
      <div class="actions">
        <button class="btn outline" (click)="recalcular()" [disabled]="loading">⟳ Recalcular</button>
        <button class="btn" (click)="exportar()" [disabled]="!rows.length">⬇ Exportar Excel</button>
      </div>
    </header>

    <article class="card">
      <h2>Filtros</h2>
      <div class="filters">
        <label class="field"><span>Finca llegada</span><input [(ngModel)]="finca" placeholder="Ej. El Recuerdo" (keyup.enter)="cargar()" /></label>
        <label class="field"><span>Proveedor</span><input [(ngModel)]="proveedor" placeholder="Ej. BOT" (keyup.enter)="cargar()" /></label>
        <label class="field"><span>Semana llegada</span><input type="number" [(ngModel)]="semana" placeholder="AAAASS" (keyup.enter)="cargar()" /></label>
        <label class="field"><span>Calibre</span><input [(ngModel)]="calibre" placeholder="Ej. 12-14" (keyup.enter)="cargar()" /></label>
        <div class="actions">
          <button class="btn" (click)="cargar()" [disabled]="loading">🔍 Consultar</button>
          <button class="btn outline" (click)="limpiar()">✕ Limpiar</button>
        </div>
      </div>
    </article>

    <div class="loading" *ngIf="loading"><span class="spinner"></span>Procesando…</div>

    <ng-container *ngIf="rows.length; else vacio">
      <div class="kpis">
        <div class="kpi"><small>Contenedores</small><strong>{{ contenedores | usNumber }}</strong></div>
        <div class="kpi"><small>Líneas</small><strong>{{ rows.length | usNumber }}</strong></div>
        <div class="kpi"><small>Canastillas</small><strong>{{ canastillas | usNumber }}</strong></div>
        <div class="kpi"><small>Bulbos</small><strong>{{ bulbos | usNumber }}</strong></div>
      </div>
      <app-table [rows]="rows" [colDefs]="colDefs"></app-table>
    </ng-container>
    <ng-template #vacio>
      <div class="card empty" *ngIf="!loading">
        <strong>No Existen Datos</strong><br />
        <span class="note">Pulse «Recalcular» para programar los contenedores con el programa de siembra actual.</span>
      </div>
    </ng-template>

    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [CONTENEDORES_STYLES],
})
export class SolicitudContenedoresComponent implements OnInit {
  rows: ContenedorLinea[] = [];
  loading = false;
  finca = '';
  proveedor = '';
  semana: number | null = null;
  calibre = '';
  contenedores = 0; canastillas = 0; bulbos = 0;
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  readonly colDefs: ColDef[] = [
    { field: 'Numero de contenedor', headerName: 'Nº contenedor', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 140 },
    { field: 'Semana Llegada', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 140 },
    { field: 'Finca llegada', minWidth: 140 },
    { field: 'PROVEEDOR', headerName: 'Proveedor', minWidth: 120 },
    { field: 'VARIEDAD', headerName: 'Variedad', minWidth: 160 },
    { field: 'CALIBRES', headerName: 'Calibre', minWidth: 100 },
    { field: 'LIRIO', headerName: 'Flor', minWidth: 190 },
    { field: 'Semana Siembra', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 150 },
    { field: 'Canastillas', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 130 },
    { field: 'Asignacion Bulbos', headerName: 'Bulbos', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 120 },
  ].map((c: ColDef) => ({ filter: 'agTextColumnFilter', ...c }));

  constructor(private api: ContainersService) {}

  ngOnInit(): void { this.cargar(); }

  cargar(): void {
    this.loading = true;
    this.api.solicitud({ finca: this.finca || undefined, proveedor: this.proveedor || undefined,
      semana: this.semana, calibre: this.calibre || undefined }).subscribe({
      next: (data) => {
        this.loading = false;
        this.rows = data;
        this.contenedores = new Set(data.map((r) => r['Numero de contenedor'])).size;
        this.canastillas = data.reduce((a, r) => a + (r.Canastillas || 0), 0);
        this.bulbos = data.reduce((a, r) => a + (r['Asignacion Bulbos'] || 0), 0);
      },
      error: (e) => { this.loading = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  limpiar(): void {
    this.finca = this.proveedor = this.calibre = '';
    this.semana = null;
    this.cargar();
  }

  recalcular(): void {
    this.loading = true;
    this.api.programar().subscribe({
      next: (res) => {
        const n = (v: number) => v.toLocaleString('en-US');
        this.show('success', 'Exitoso', 'Programación lista: ' + n(res.total_contenedores) + ' contenedores y ' + n(res.total_canastillas) + ' canastillas.', '✔');
        this.cargar();
      },
      error: (e) => { this.loading = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  exportar(): void {
    this.api.exportar().subscribe({
      next: (blob) => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'Solicitud de contenedores.xlsx';
        a.click();
        URL.revokeObjectURL(a.href);
      },
      error: (e) => this.show('error', 'Error', errorText(e), '✖'),
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
