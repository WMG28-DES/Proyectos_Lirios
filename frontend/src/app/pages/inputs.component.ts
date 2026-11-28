import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ApiService, InputFile } from '../core/api.service';

@Component({
  standalone: true,
  imports: [CommonModule],
  template: `
    <section class="page-heading"><div><span class="eyebrow">Configuración</span><h1>Carga de insumos</h1>
      <p>Sube un Excel para validarlo y reconstruir la base con todos los insumos.</p></div>
      <button (click)="refresh()">Actualizar estado</button></section>
    <div class="notice"><b>Importante</b><span>La carga solo se confirma si todos los archivos fuente están presentes y sus encabezados son compatibles. Los archivos originales permanecen intactos.</span></div>
    <div class="file-list">
      <article class="file-card" *ngFor="let item of files">
        <div class="file-icon">X</div><div class="file-info"><strong>{{ item.name }}</strong>
          <small>{{ item.present ? (item.size | number) + ' bytes · disponible' : 'No encontrado' }}</small></div>
        <label class="upload-button" [class.disabled]="busy">
          {{ busy && selectedName === item.name ? 'Procesando…' : 'Reemplazar Excel' }}
          <input type="file" accept=".xlsx" [disabled]="busy" (change)="upload(item, $event)">
        </label>
      </article>
    </div>
    <div class="result" *ngIf="message" [class.error]="error">{{ message }}</div>
    <ul class="issues" *ngIf="issues.length"><li *ngFor="let issue of issues">{{ issue }}</li></ul>`,
  styles: [`
    .page-heading{display:flex;align-items:center;justify-content:space-between;gap:1rem;margin-bottom:1.2rem}
    h1{margin:.25rem 0}.page-heading p{margin:0;color:#65777f}.eyebrow{font-size:.75rem;text-transform:uppercase;letter-spacing:.08em;color:#1ca5b8}
    button,.upload-button{background:#1ca5b8;border:1px solid #1ca5b8;color:white;border-radius:6px;padding:.65rem 1rem;font:inherit;font-weight:600;cursor:pointer}
    .notice{display:flex;gap:.8rem;background:#fff7e9;border-left:4px solid #f29f05;padding:1rem;margin-bottom:1rem;color:#4d5960}
    .file-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:.75rem}
    .file-card{display:flex;align-items:center;gap:.8rem;background:white;border:1px solid #e0e8eb;border-radius:8px;padding:.85rem}
    .file-icon{width:35px;height:35px;border-radius:7px;background:#e2f6f6;color:#16889a;display:grid;place-items:center;font-weight:700}
    .file-info{min-width:0;flex:1}.file-info strong,.file-info small{display:block}.file-info strong{overflow-wrap:anywhere}
    .file-info small{color:#667780;margin-top:.2rem}.upload-button{white-space:nowrap;font-size:.85rem}.upload-button input{display:none}
    .disabled{opacity:.6}.result{margin:1rem 0;padding:.85rem;background:#e9f7e8;border-radius:6px;color:#31733a}
    .result.error{background:#fff0ef;color:#ae2c27}.issues{color:#8b4d00}
    @media(max-width:600px){.page-heading{align-items:flex-start;flex-direction:column}.file-list{grid-template-columns:1fr}.upload-button{font-size:.75rem}}
  `],
})
export class InputsComponent implements OnInit {
  files: InputFile[] = [];
  busy = false;
  selectedName = '';
  message = '';
  error = false;
  issues: string[] = [];
  constructor(private api: ApiService) {}
  ngOnInit() { this.refresh(); }
  refresh() { this.api.inputs().subscribe({ next: (files) => this.files = files }); }
  upload(item: InputFile, event: Event) {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (!file) return;
    this.busy = true; this.selectedName = item.name; this.message = ''; this.issues = [];
    this.api.upload(item.name, file).subscribe({
      next: (result) => {
        this.message = `${item.name} validado y cargado correctamente.`;
        this.issues = result.issues ?? [];
        this.busy = false; this.refresh();
      },
      error: (response) => {
        this.error = true;
        const detail = response.error?.detail;
        this.message = Array.isArray(detail) ? detail.join(' · ') : (detail ?? 'No fue posible cargar el archivo.');
        this.busy = false;
      },
    });
  }
}
