import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../core/api.service';
import { AppModalComponent } from '../shared/app-modal.component';
import { AppTableComponent } from '../shared/app-table.component';

const MASTER_INFO: Record<string, { title: string; fields: { key: string; label: string; type?: string }[] }> = {
  flowers: { title: 'Flores', fields: [{ key: 'flower_name', label: 'Nombre de flor' }] },
  farms: { title: 'Fincas', fields: [{ key: 'farm_name', label: 'Nombre de finca' }] },
  suppliers: { title: 'Proveedores', fields: [{ key: 'supplier_name', label: 'Nombre del proveedor' }] },
  'basket-capacity': { title: 'Bulbos por canastilla', fields: [
    { key: 'size_label', label: 'Calibre' }, { key: 'bulbs_per_basket', label: 'Bulbos por canastilla', type: 'number' },
  ] },
  'bulbs-per-bed': { title: 'Bulbos por cama', fields: [
    { key: 'flower_name', label: 'Flor' }, { key: 'bulbs_per_bed', label: 'Bulbos por cama', type: 'number' },
  ] },
  'farm-priorities': { title: 'Orden de fincas', fields: [
    { key: 'flower_name', label: 'Flor' }, { key: 'farm_name', label: 'Finca' },
    { key: 'priority', label: 'Prioridad', type: 'number' },
  ] },
};

@Component({
  standalone: true,
  imports: [CommonModule, FormsModule, AppTableComponent, AppModalComponent],
  template: `
    <header class="heading"><div><span>Maestros</span><h1>{{ title }}</h1>
      <p>Consulta y administra parámetros de la aplicación.</p></div>
      <button class="export" (click)="download()">↓ Exportar Excel</button></header>
    <section class="panel">
      <div class="toolbar"><input [(ngModel)]="query" (ngModelChange)="load()" placeholder="Buscar">
        <button (click)="newRecord()">+ Nuevo</button></div>
      <app-table [rows]="rows" [columns]="columns" [actions]="true"
        [canEdit]="entity === 'basket-capacity' || entity === 'farm-priorities'"
        (editRow)="edit($event)" (deleteRow)="remove($event)"></app-table>
    </section>
    <section class="panel form-panel" *ngIf="showForm">
      <h2>{{ editing ? 'Editar registro' : 'Nuevo registro' }}</h2>
      <form (ngSubmit)="save()">
        <label *ngFor="let field of fields">{{ field.label }}
          <input [type]="field.type || 'text'" [(ngModel)]="form[field.key]" [name]="field.key" required>
        </label>
        <p class="error" *ngIf="errorMessage">{{ errorMessage }}</p>
        <div class="actions"><button type="button" class="cancel" (click)="showForm=false">Cancelar</button>
          <button type="submit">Guardar</button></div>
      </form>
    </section>
    <app-modal [open]="confirmOpen" type="confirm" title="Confirmar eliminación"
      [message]="'¿Deseas eliminar ' + pendingKey + '?'"
      (close)="confirmOpen=false" (accept)="confirmDelete()"></app-modal>`,
  styles: [`
    .heading{display:flex;align-items:center;justify-content:space-between;margin-bottom:1rem}.heading h1{margin:.25rem 0}
    .heading span{color:#1ca5b8;text-transform:uppercase;font-size:.75rem}.heading p{margin:0;color:#65777f}
    button{border:0;background:#1ca5b8;color:white;border-radius:6px;padding:.6rem .9rem;cursor:pointer;font:inherit;font-weight:600}
    .export{background:#fff;color:#1ca5b8;border:1px solid #1ca5b8}.panel{background:white;border:1px solid #e0e8eb;border-radius:9px;padding:1rem;margin-bottom:1rem}
    .toolbar{display:flex;justify-content:space-between;gap:1rem;margin-bottom:.8rem}.toolbar input{max-width:350px}
    input{width:100%;padding:.65rem;border:1px solid #c9d5da;border-radius:5px;font:inherit;box-sizing:border-box}
    .link{background:transparent;color:#16889a;padding:.2rem .4rem}.danger{color:#bd362f}
    .form-panel{max-width:650px}.form-panel h2{margin-top:0}form{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1rem}
    form label{display:grid;gap:.4rem;color:#53636b;font-size:.9rem}.actions{grid-column:1/-1;display:flex;justify-content:flex-end;gap:.6rem}
    .cancel{background:#eef4f5;color:#43545c}.error{color:#bd362f;grid-column:1/-1}
    @media(max-width:600px){.heading{align-items:flex-start;flex-direction:column}.toolbar{flex-direction:column}}
  `],
})
export class MastersComponent implements OnInit {
  entity = '';
  title = '';
  fields: { key: string; label: string; type?: string }[] = [];
  rows: any[] = [];
  columns: string[] = [];
  query = '';
  showForm = false;
  editing = false;
  form: Record<string, any> = {};
  errorMessage = '';
  confirmOpen = false;
  pendingRow: any = null;
  pendingKey = '';

  constructor(private route: ActivatedRoute, private api: ApiService) {}
  ngOnInit() {
    this.route.paramMap.subscribe((params) => {
      this.entity = params.get('entity') ?? 'flowers';
      const config = MASTER_INFO[this.entity];
      this.title = config?.title ?? 'Maestros';
      this.fields = config?.fields ?? [];
      this.columns = this.fields.map((field) => field.key);
      this.load();
    });
  }
  load() {
    if (!this.entity) return;
    this.api.masters(this.entity, this.query).subscribe({
      next: (rows) => { this.rows = rows; this.columns = rows[0] ? Object.keys(rows[0]) : this.fields.map((f) => f.key); },
      error: (error) => this.errorMessage = error.error?.detail ?? 'No se pudieron consultar los registros.',
    });
  }
  newRecord() { this.form = {}; this.editing = false; this.showForm = true; this.errorMessage = ''; }
  edit(row: any) {
    this.form = { ...row }; this.editing = true; this.showForm = true;
  }
  save() {
    const request = this.editing
      ? this.api.updateMaster(this.entity, this.form)
      : this.api.createMaster(this.entity, this.form);
    request.subscribe({
      next: () => { this.showForm = false; this.load(); },
      error: (error) => this.errorMessage = error.error?.detail ?? 'No fue posible guardar.',
    });
  }
  remove(row: any) {
    const key = this.entity === 'farm-priorities'
      ? `${row.flower_name}||${row.farm_name}`
      : String(row[this.fields[0]?.key]);
    this.pendingRow = row;
    this.pendingKey = key;
    this.confirmOpen = true;
  }
  confirmDelete() {
    if (!this.pendingRow) return;
    this.confirmOpen = false;
    this.api.deleteMaster(this.entity, this.pendingKey).subscribe({
      next: () => { this.pendingRow = null; this.load(); },
      error: (error) => { this.pendingRow = null; this.errorMessage = error.error?.detail ?? 'No fue posible eliminar.'; },
    });
  }
  download() {
    this.api.export(this.entity).subscribe((blob) => {
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${this.entity}.xlsx`; anchor.click();
      URL.revokeObjectURL(url);
    });
  }
}
