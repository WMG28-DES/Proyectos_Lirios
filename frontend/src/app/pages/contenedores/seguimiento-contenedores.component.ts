import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ColDef } from 'ag-grid-community';
import { ContainersService, SeguimientoItem } from '../../core/containers.service';
import { errorText } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { AppTableComponent } from '../../shared/app-table.component';
import { usNum } from '../../shared/grid-format';
import { UsNumberPipe } from '../../shared/format.pipes';
import { CONTENEDORES_STYLES } from './contenedores.styles';

const MAX_OBS = 250; // lineamientos: observaciones hasta 250 caracteres

/** Insignia de estado. Va con estilos en línea porque AG Grid inserta el HTML fuera del alcance de los estilos del componente. */
const badge = (estado: string) => {
  const color = estado === 'Llegó' ? '#57A641' : estado === 'En tránsito' ? '#55B3D9' : '#C4D0D9';
  const text = estado === 'Programado' ? '#263940' : '#fff';
  return '<span style="background:' + color + ';color:' + text + ';border-radius:10px;padding:.1rem .65rem;font-size:.78rem;font-weight:600">' + estado + '</span>';
};
const diffStyle = (p: any) => (p.value != null && p.value !== 0 ? { color: '#D73D32', fontWeight: '700' } : null);

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, AppTableComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Procesos</span><h1>Seguimiento de contenedores</h1>
        <p>Compara lo programado contra lo que realmente llega y registra cada llegada.</p></div>
      <div class="actions"><button class="btn outline" (click)="cargar()" [disabled]="loading">↻ Actualizar</button></div>
    </header>

    <div class="loading" *ngIf="loading"><span class="spinner"></span>Cargando…</div>

    <ng-container *ngIf="rows.length; else vacio">
      <div class="kpis">
        <div class="kpi"><small>Contenedores</small><strong>{{ rows.length | usNumber }}</strong></div>
        <div class="kpi"><small>Llegaron</small><strong>{{ llegaron | usNumber }}</strong></div>
        <div class="kpi"><small>Pendientes</small><strong>{{ rows.length - llegaron | usNumber }}</strong></div>
        <div class="kpi"><small>Con diferencias</small><strong [style.color]="conDiferencia ? '#D73D32' : '#1CA5B8'">{{ conDiferencia | usNumber }}</strong></div>
      </div>
    </ng-container>

    <article class="card" *ngIf="showForm">
      <h2>Registrar llegada real · Contenedor {{ form.numero }}</h2>
      <form (ngSubmit)="guardar()" novalidate>
        <div class="form-grid">
          <label class="field" [class.invalid]="submitted && !form.semana_llegada_real">
            <span>Semana llegada real (AAAASS)<b>*</b></span>
            <input type="number" name="semana" [(ngModel)]="form.semana_llegada_real" placeholder="Ejemplo: 202726" />
            <small class="field-error" *ngIf="submitted && !form.semana_llegada_real">La semana es obligatoria</small>
          </label>
          <label class="field" [class.invalid]="submitted && (form.canastillas_reales == null || form.canastillas_reales < 0)">
            <span>Canastillas reales<b>*</b></span>
            <input type="number" name="canastillas" min="0" [(ngModel)]="form.canastillas_reales" />
            <small class="field-error" *ngIf="submitted && form.canastillas_reales == null">Las canastillas son obligatorias</small>
            <small class="field-error" *ngIf="submitted && form.canastillas_reales != null && form.canastillas_reales < 0">El campo es numérico y no puede ser negativo</small>
          </label>
          <label class="field" [class.invalid]="submitted && (form.bulbos_reales ?? 0) < 0">
            <span>Bulbos reales</span>
            <input type="number" name="bulbos" min="0" [(ngModel)]="form.bulbos_reales" />
            <small class="field-error" *ngIf="submitted && (form.bulbos_reales ?? 0) < 0">El campo es numérico y no puede ser negativo</small>
          </label>
          <label class="field"><span>Estado</span>
            <select name="estado" [(ngModel)]="form.estado">
              <option>Llegó</option><option>En tránsito</option><option>Programado</option>
            </select></label>
          <label class="field" style="grid-column:1/-1"><span>Observaciones</span>
            <textarea name="obs" [(ngModel)]="form.observaciones" [maxlength]="maxObs" placeholder="Máximo 250 caracteres"></textarea>
            <div class="counter">{{ (form.observaciones || '').length }} / {{ maxObs }}</div></label>
        </div>
        <small class="field-error" *ngIf="errorMsg" style="margin-top:.6rem">{{ errorMsg }}</small>
        <div class="actions" style="margin-top:1rem;justify-content:flex-end">
          <button type="button" class="btn outline" (click)="showForm=false">⊗ Cancelar</button>
          <button type="submit" class="btn" [disabled]="saving">💾 Guardar</button>
        </div>
      </form>
    </article>

    <app-table *ngIf="rows.length; else vacio" [rows]="rows" [colDefs]="colDefs" (editRow)="abrirReal($any($event))"></app-table>
    <ng-template #vacio>
      <div class="card empty" *ngIf="!loading">
        <strong>No Existen Datos</strong><br />
        <span class="note">Sin contenedores. Genere primero la solicitud en Reportes › Solicitud de contenedores.</span>
      </div>
    </ng-template>

    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [CONTENEDORES_STYLES],
})
export class SeguimientoContenedoresComponent implements OnInit {
  readonly maxObs = MAX_OBS;
  rows: SeguimientoItem[] = [];
  loading = false;
  saving = false;
  showForm = false;
  submitted = false;
  errorMsg = '';
  llegaron = 0;
  conDiferencia = 0;
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  form = {
    numero: 0,
    semana_llegada_real: null as number | null,
    canastillas_reales: null as number | null,
    bulbos_reales: null as number | null,
    estado: 'Llegó',
    observaciones: '',
  };

  readonly colDefs: ColDef[] = [
    { field: 'Numero de contenedor', headerName: 'Nº', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 90 },
    { field: 'Finca llegada', headerName: 'Finca', minWidth: 130 },
    { field: 'Proveedores', minWidth: 160 },
    { field: 'Semana Llegada', headerName: 'Sem. prog.', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 120 },
    { field: 'Semana Llegada Real', headerName: 'Sem. real', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 120, valueFormatter: (p: any) => (p.value == null ? '—' : String(p.value)) },
    { field: 'Diferencia Semanas', headerName: 'Dif. sem.', type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 115, valueFormatter: (p: any) => (p.value == null ? '—' : String(p.value)), cellStyle: diffStyle },
    { field: 'Canastillas', headerName: 'Canast. prog.', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 135 },
    { field: 'Canastillas Reales', headerName: 'Canast. real', valueFormatter: (p: any) => (p.value == null ? '—' : usNum()(p)), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 130 },
    { field: 'Diferencia Canastillas', headerName: 'Dif. canast.', valueFormatter: (p: any) => (p.value == null ? '—' : usNum()(p)), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 125, cellStyle: diffStyle },
    { field: 'Bulbos', headerName: 'Bulbos prog.', valueFormatter: usNum(), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 135 },
    { field: 'Bulbos Reales', headerName: 'Bulbos real', valueFormatter: (p: any) => (p.value == null ? '—' : usNum()(p)), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 130 },
    { field: 'Diferencia Bulbos', headerName: 'Dif. bulbos', valueFormatter: (p: any) => (p.value == null ? '—' : usNum()(p)), type: 'rightAligned', filter: 'agNumberColumnFilter', minWidth: 125, cellStyle: diffStyle },
    { field: 'Estado', minWidth: 130, width: 130, flex: 0, pinned: 'right' as const, cellRenderer: (p: any) => badge(p.value) },
    {
      headerName: 'Acciones', field: '__actions', sortable: false, filter: false, minWidth: 170, width: 170, flex: 0, pinned: 'right' as const,
      cellRenderer: () => '<button class="grid-action" data-action="edit">Registrar real</button>',
    },
  ].map((c: ColDef) => ({ filter: 'agTextColumnFilter', ...c }));

  constructor(private api: ContainersService) {}

  ngOnInit(): void { this.cargar(); }

  cargar(): void {
    this.loading = true;
    this.api.seguimiento().subscribe({
      next: (data) => {
        this.loading = false;
        this.rows = data;
        this.llegaron = data.filter((r) => r.Estado === 'Llegó').length;
        this.conDiferencia = data.filter((r) => [r['Diferencia Semanas'], r['Diferencia Canastillas'], r['Diferencia Bulbos']]
          .some((d) => d != null && d !== 0)).length;
      },
      error: (e) => { this.loading = false; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  abrirReal(row: SeguimientoItem): void {
    this.form = {
      numero: row['Numero de contenedor'],
      semana_llegada_real: row['Semana Llegada Real'] ?? row['Semana Llegada'],
      canastillas_reales: row['Canastillas Reales'] ?? row.Canastillas,
      bulbos_reales: row['Bulbos Reales'] ?? row.Bulbos,
      estado: 'Llegó',
      observaciones: row.Observaciones || '',
    };
    this.submitted = false; this.errorMsg = ''; this.showForm = true;
  }

  guardar(): void {
    this.submitted = true; this.errorMsg = '';
    const f = this.form;
    if (!f.semana_llegada_real || f.canastillas_reales == null || f.canastillas_reales < 0 || (f.bulbos_reales ?? 0) < 0) return;
    this.saving = true;
    this.api.registrarReal({ ...f, observaciones: (f.observaciones || '').slice(0, MAX_OBS) }).subscribe({
      next: () => {
        this.saving = false; this.showForm = false;
        this.show('success', 'Exitoso', 'La llegada real se registró. Las diferencias y el saldo de bulbos se actualizaron.', '✔');
        this.cargar();
      },
      error: (e) => { this.saving = false; this.errorMsg = errorText(e); },
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
