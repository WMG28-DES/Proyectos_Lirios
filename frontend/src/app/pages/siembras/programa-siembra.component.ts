import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ColDef } from 'ag-grid-community';
import { errorText, PlanService, Siembra } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { AppTableComponent } from '../../shared/app-table.component';
import { UsNumberPipe } from '../../shared/format.pipes';
import { SIEMBRAS_STYLES } from './siembras.styles';

const usNum = (decimals = 0) => (p: any) =>
  p.value == null ? '' : new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(p.value);
const usDate = (p: any) => {
  if (!p.value) return '';
  const [y, m, d] = String(p.value).slice(0, 10).split('-');
  return `${m}/${d}/${y}`;
};

type FilterKey = 'flor' | 'finca' | 'color' | 'variedad' | 'proveedor' | 'calibre' | 'estado';

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, AppTableComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Reportes</span><h1>Programa de siembra</h1>
        <p>Siembras por fecha, finca y lote de bulbos. Combine los filtros para analizar el programa.</p></div>
      <div class="actions">
        <button class="btn outline" (click)="load()" [disabled]="loading">↻ Consultar</button>
        <button class="btn" (click)="exportExcel()" [disabled]="!rows.length || exporting">⬇ Exportar Excel</button>
      </div>
    </header>

    <div class="loading" *ngIf="loading"><span class="spinner"></span>Cargando…</div>

    <ng-container *ngIf="rows.length; else vacio">
      <article class="card">
        <h2>Filtros</h2>
        <div class="filters">
          <label class="field"><span>Flor</span>
            <select [(ngModel)]="f.flor" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.flor" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Finca</span>
            <select [(ngModel)]="f.finca" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.finca" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Color</span>
            <select [(ngModel)]="f.color" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.color" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Variedad</span>
            <select [(ngModel)]="f.variedad" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.variedad" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Proveedor</span>
            <select [(ngModel)]="f.proveedor" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.proveedor" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Calibre</span>
            <select [(ngModel)]="f.calibre" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option *ngFor="let o of opts.calibre" [value]="o">{{ o }}</option></select></label>
          <label class="field"><span>Estado</span>
            <select [(ngModel)]="f.estado" (ngModelChange)="apply()"><option value="">Seleccione</option>
              <option value="congelada">Congelada</option><option value="nueva">Nueva</option></select></label>
          <label class="field"><span>Semana desde</span>
            <input type="number" [(ngModel)]="desde" (ngModelChange)="apply()" placeholder="AAAASS" /></label>
          <label class="field"><span>Semana hasta</span>
            <input type="number" [(ngModel)]="hasta" (ngModelChange)="apply()" placeholder="AAAASS" /></label>
          <div><button class="btn outline" (click)="clear()">✕ Limpiar filtros</button></div>
        </div>
      </article>

      <div class="kpis">
        <div class="kpi"><small>Siembras</small><strong>{{ filtered.length | usNumber }}</strong></div>
        <div class="kpi"><small>Bulbos</small><strong>{{ bulbos | usNumber }}</strong></div>
        <div class="kpi"><small>Camas</small><strong>{{ camas | usNumber:1 }}</strong></div>
        <div class="kpi"><small>Tallos proyectados</small><strong>{{ tallos | usNumber }}</strong></div>
      </div>

      <app-table [rows]="filtered" [colDefs]="colDefs"></app-table>
      <p class="note" *ngIf="!filtered.length" style="text-align:center">No Existen Datos con los filtros seleccionados.</p>
    </ng-container>
    <ng-template #vacio>
      <div class="card empty" *ngIf="!loading">
        <strong>No Existen Datos</strong><br />
        <span class="note">Ejecute la programación en Procesos › Programación para generar el programa de siembra.</span>
      </div>
    </ng-template>

    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [SIEMBRAS_STYLES],
})
export class ProgramaSiembraComponent implements OnInit {
  rows: Siembra[] = [];
  filtered: Siembra[] = [];
  loading = false;
  exporting = false;
  f: Record<FilterKey, string> = { flor: '', finca: '', color: '', variedad: '', proveedor: '', calibre: '', estado: '' };
  desde: number | null = null;
  hasta: number | null = null;
  opts: Record<Exclude<FilterKey, 'estado'>, string[]> = { flor: [], finca: [], color: [], variedad: [], proveedor: [], calibre: [] };
  bulbos = 0; camas = 0; tallos = 0;
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  readonly colDefs: ColDef[] = [
    { field: 'Fecha Siembra', valueFormatter: usDate, filter: 'agTextColumnFilter', minWidth: 160 },
    { field: 'Semana Siembra', filter: 'agNumberColumnFilter', type: 'rightAligned', minWidth: 165 },
    { field: 'LIRIO', headerName: 'Flor', minWidth: 190 },
    { field: 'Grupo Color', headerName: 'Color' },
    { field: 'VARIEDAD', headerName: 'Variedad' },
    { field: 'PROVEEDOR', headerName: 'Proveedor', minWidth: 135 },
    { field: 'CALIBRES', headerName: 'Calibre', minWidth: 100 },
    { field: 'Asignacion Bulbos', headerName: 'Bulbos', valueFormatter: usNum(), filter: 'agNumberColumnFilter', type: 'rightAligned', minWidth: 110 },
    { field: 'Finca', minWidth: 120 },
    { field: 'Camas', valueFormatter: usNum(2), filter: 'agNumberColumnFilter', type: 'rightAligned', minWidth: 100 },
    { field: 'Tipo Curva', minWidth: 110 },
    { field: 'Curva Usada', minWidth: 260 },
    { field: 'Congelada', valueFormatter: (p: any) => (p.value ? 'Sí' : 'No'), minWidth: 110 },
  ].map((c: ColDef) => ({ filter: 'agTextColumnFilter', ...c }));

  constructor(private plan: PlanService) {}

  ngOnInit(): void { this.load(); }

  load(): void {
    this.loading = true;
    this.plan.siembras().subscribe({
      next: (rows) => {
        this.loading = false;
        this.rows = rows;
        const uniq = (k: keyof Siembra) => [...new Set(rows.map((r) => String(r[k])))].sort();
        this.opts = { flor: uniq('LIRIO'), finca: uniq('Finca'), color: uniq('Grupo Color'),
          variedad: uniq('VARIEDAD'), proveedor: uniq('PROVEEDOR'), calibre: uniq('CALIBRES') };
        this.apply();
      },
      error: (e) => { this.loading = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  apply(): void {
    const f = this.f;
    this.filtered = this.rows.filter((r) =>
      (!f.flor || r.LIRIO === f.flor) && (!f.finca || r.Finca === f.finca) &&
      (!f.color || r['Grupo Color'] === f.color) && (!f.variedad || r.VARIEDAD === f.variedad) &&
      (!f.proveedor || r.PROVEEDOR === f.proveedor) && (!f.calibre || r.CALIBRES === f.calibre) &&
      (!f.estado || (f.estado === 'congelada') === !!r.Congelada) &&
      (!this.desde || r['Semana Siembra'] >= this.desde) && (!this.hasta || r['Semana Siembra'] <= this.hasta));
    this.bulbos = this.filtered.reduce((a, r) => a + r['Asignacion Bulbos'], 0);
    this.camas = this.filtered.reduce((a, r) => a + r.Camas, 0);
    this.tallos = this.filtered.reduce((a, r) => a + r['Tallos Proyectados'], 0);
  }

  clear(): void {
    this.f = { flor: '', finca: '', color: '', variedad: '', proveedor: '', calibre: '', estado: '' };
    this.desde = this.hasta = null;
    this.apply();
  }

  exportExcel(): void {
    this.exporting = true;
    this.plan.excel().subscribe({
      next: (blob) => {
        this.exporting = false;
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'Programa Siembra.xlsx';
        a.click();
        URL.revokeObjectURL(a.href);
        this.show('success', 'Exitoso', 'Se descargó «Programa Siembra.xlsx».', '✔');
      },
      error: (e) => { this.exporting = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
