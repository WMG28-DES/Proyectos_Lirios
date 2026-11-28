import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ColDef } from 'ag-grid-community';
import { ApiService } from '../../core/api.service';
import { CurvePending, errorText, PlanService } from '../../core/plan.service';
import { AppModalComponent } from '../../shared/app-modal.component';
import { AppTableComponent } from '../../shared/app-table.component';
import { UsNumberPipe } from '../../shared/format.pipes';
import { SIEMBRAS_STYLES } from './siembras.styles';

const ENTITY = 'variety-curve-alias';

interface Alias { flower_name: string; variety_name: string; curve_variety_name: string; }

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppModalComponent, AppTableComponent, UsNumberPipe],
  template: `
    <header class="heading">
      <div><span class="kicker">Maestros</span><h1>Equivalencias de curva</h1>
        <p>Indica qué curva de cosecha usar para las variedades que no tienen una propia.</p></div>
      <div class="actions">
        <button class="btn outline" (click)="download()">⬇ Exportar Excel</button>
        <button class="btn" (click)="openForm()">+ Nuevo</button>
      </div>
    </header>

    <article class="card" *ngIf="pending.length">
      <h2>Variedades sin curva ni equivalencia ({{ pending.length }})</h2>
      <p class="note" style="margin:0 0 .7rem">Hoy se programan con una curva aproximada. Confirme una equivalencia para que quede
        registrada y la programación la use. Una curva ajena puede adelantar o atrasar la cosecha varias semanas.</p>
      <div style="overflow:auto">
        <table class="compare">
          <thead><tr><th>Flor</th><th>Variedad</th><th>Bulbos</th><th>Curva que se usa hoy</th><th>Sugerencia</th><th>Acción</th></tr></thead>
          <tbody>
            <tr *ngFor="let p of pending">
              <td>{{ p.flor }}</td><td><b>{{ p.variedad }}</b></td><td class="n">{{ p.bulbos | usNumber }}</td>
              <td><span class="tag warn">{{ hoy(p) }}</span></td>
              <td><span *ngIf="p.sugerencia; else ninguna">{{ p.sugerencia }}
                <small class="note">({{ pct(p) }}% parecido)</small></span>
                <ng-template #ninguna><span class="note">Sin sugerencia</span></ng-template></td>
              <td style="text-align:center">
                <button class="btn" style="padding:.3rem .7rem" *ngIf="p.sugerencia" (click)="useSuggestion(p)">Usar sugerencia</button>
                <button class="btn outline" style="padding:.3rem .7rem" (click)="openForm(p)">Elegir…</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </article>
    <article class="card" *ngIf="loaded && !pending.length">
      <div class="alert info"><div><strong>Todas las variedades con bulbos tienen curva o equivalencia.</strong></div></div>
    </article>

    <article class="card" *ngIf="showForm">
      <h2>{{ editing ? 'Editar equivalencia' : 'Nueva equivalencia' }}</h2>
      <form (ngSubmit)="save()" novalidate>
        <div class="form-grid">
          <label class="field" [class.invalid]="submitted && !form.flower_name">
            <span>Flor<b>*</b></span>
            <select name="flower" [(ngModel)]="form.flower_name" [disabled]="editing">
              <option value="">Seleccione</option>
              <option *ngFor="let f of flowers" [value]="f">{{ f }}</option>
            </select>
            <small class="field-error" *ngIf="submitted && !form.flower_name">La flor es obligatoria</small>
          </label>
          <label class="field" [class.invalid]="submitted && !form.variety_name">
            <span>Variedad sin curva<b>*</b></span>
            <input name="variety" [(ngModel)]="form.variety_name" [readOnly]="editing" maxlength="50" placeholder="Máximo 50 caracteres" />
            <small class="field-error" *ngIf="submitted && !form.variety_name">La variedad es obligatoria</small>
          </label>
          <label class="field" [class.invalid]="(submitted && !form.curve_variety_name) || !!formError">
            <span>Usar la curva de<b>*</b></span>
            <input name="curve" [(ngModel)]="form.curve_variety_name" list="curve-varieties" maxlength="50" placeholder="Variedad que sí tiene curva" />
            <datalist id="curve-varieties"><option *ngFor="let v of varieties" [value]="v"></option></datalist>
            <small class="field-error" *ngIf="submitted && !form.curve_variety_name">La variedad destino es obligatoria</small>
            <small class="field-error" *ngIf="formError">{{ formError }}</small>
          </label>
        </div>
        <div class="actions" style="margin-top:1rem;justify-content:flex-end">
          <button type="button" class="btn outline" (click)="showForm=false">⊗ Cancelar</button>
          <button type="submit" class="btn">💾 Guardar</button>
        </div>
      </form>
    </article>

    <article class="card">
      <h2>Equivalencias configuradas ({{ rows.length }})</h2>
      <app-table *ngIf="rows.length; else vacio" [rows]="rows" [colDefs]="colDefs" (editRow)="edit($any($event))"
        (deleteRow)="askDelete($any($event))"></app-table>
      <ng-template #vacio><div class="empty">No Existen Datos</div></ng-template>
    </article>

    <app-modal [open]="confirmOpen" type="confirm" title="Confirmar eliminación" icon="?"
      [message]="'¿Desea eliminar la equivalencia de ' + (toDelete?.variety_name ?? '') + '?'"
      (close)="confirmOpen=false" (accept)="confirmDelete()"></app-modal>
    <app-modal [open]="modal.open" [type]="modal.type" [title]="modal.title" [message]="modal.message" [icon]="modal.icon"
      (close)="modal.open=false" (accept)="modal.open=false"></app-modal>`,
  styles: [SIEMBRAS_STYLES],
})
export class EquivalenciasComponent implements OnInit {
  rows: Alias[] = [];
  pending: CurvePending[] = [];
  flowers: string[] = [];
  varieties: string[] = [];
  loaded = false;
  showForm = false;
  editing = false;
  submitted = false;
  formError = '';
  form: Alias = { flower_name: '', variety_name: '', curve_variety_name: '' };
  confirmOpen = false;
  toDelete: Alias | null = null;
  modal = { open: false, type: 'info' as any, title: '', message: '', icon: 'ℹ' };

  readonly colDefs: ColDef[] = [
    { field: 'flower_name', headerName: 'Flor', minWidth: 210 },
    { field: 'variety_name', headerName: 'Variedad sin curva' },
    { field: 'curve_variety_name', headerName: 'Usa la curva de' },
    {
      headerName: 'Acciones', field: '__actions', sortable: false, filter: false, minWidth: 165, flex: 0,
      cellRenderer: () => '<button class="grid-action" data-action="edit">Editar</button><button class="grid-action delete" data-action="delete">Eliminar</button>',
    },
  ];

  constructor(private api: ApiService, private plan: PlanService) {}

  ngOnInit(): void {
    this.load();
    this.api.masters('flowers').subscribe({ next: (r) => (this.flowers = r.map((x) => x.flower_name)) });
    this.plan.curveVarieties().subscribe({ next: (v) => (this.varieties = v), error: () => (this.varieties = []) });
  }

  load(): void {
    this.api.masters(ENTITY).subscribe({
      next: (r) => (this.rows = r),
      error: (e) => this.show('error', 'Error', errorText(e), '✖'),
    });
    this.plan.pendingCurves().subscribe({
      next: (p) => { this.pending = p; this.loaded = true; },
      error: () => { this.pending = []; this.loaded = false; },
    });
  }

  hoy(p: CurvePending): string {
    return { FAMILIA: 'Promedio de la familia', PROMEDIO: 'Promedio de la flor', OTRA_FLOR: 'Misma variedad de otra flor' }[p.cobertura];
  }

  pct(p: CurvePending): number { return Math.round((p.similitud ?? 0) * 100); }

  openForm(p?: CurvePending): void {
    this.form = { flower_name: p?.flor ?? '', variety_name: p?.variedad ?? '', curve_variety_name: p?.sugerencia ?? '' };
    this.editing = false; this.submitted = false; this.formError = ''; this.showForm = true;
  }

  edit(row: Alias): void {
    this.form = { ...row };
    this.editing = true; this.submitted = false; this.formError = ''; this.showForm = true;
  }

  useSuggestion(p: CurvePending): void {
    this.persist(false, { flower_name: p.flor, variety_name: p.variedad, curve_variety_name: p.sugerencia! });
  }

  save(): void {
    this.submitted = true; this.formError = '';
    const f = this.form;
    if (!f.flower_name || !f.variety_name?.trim() || !f.curve_variety_name?.trim()) return;
    this.persist(this.editing, {
      flower_name: f.flower_name,
      variety_name: f.variety_name.trim().toUpperCase(),
      curve_variety_name: f.curve_variety_name.trim().toUpperCase(),
    });
  }

  private persist(update: boolean, body: Alias): void {
    const request = update ? this.api.updateMaster(ENTITY, body) : this.api.createMaster(ENTITY, body);
    request.subscribe({
      next: () => {
        this.showForm = false; this.load();
        this.show('success', 'Exitoso', 'Equivalencia guardada. Vuelva a ejecutar la programación para que se aplique.', '✔');
      },
      error: (e) => {
        const msg = errorText(e);
        if (this.showForm) this.formError = msg; else this.show('error', 'Error', msg, '✖');
      },
    });
  }

  askDelete(row: Alias): void { this.toDelete = row; this.confirmOpen = true; }

  confirmDelete(): void {
    const r = this.toDelete;
    this.confirmOpen = false;
    if (!r) return;
    this.api.deleteMaster(ENTITY, r.flower_name + '||' + r.variety_name).subscribe({
      next: () => { this.toDelete = null; this.load(); },
      error: (e) => { this.toDelete = null; this.show('error', 'Error', errorText(e), '✖'); },
    });
  }

  download(): void {
    this.api.export(ENTITY).subscribe({
      next: (blob) => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob); a.download = 'equivalencias-curva.xlsx'; a.click();
        URL.revokeObjectURL(a.href);
      },
      error: (e) => this.show('error', 'Error', errorText(e), '✖'),
    });
  }

  private show(type: string, title: string, message: string, icon: string): void {
    this.modal = { open: true, type: type as any, title, message, icon };
  }
}
