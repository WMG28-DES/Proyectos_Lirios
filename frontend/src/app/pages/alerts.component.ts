import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { ApiService } from '../core/api.service';

@Component({
  standalone: true,
  imports: [CommonModule],
  template: `
    <header class="heading"><div><span>Configuración</span><h1>Alertas de parámetros</h1>
      <p>Inconsistencias que deben revisarse antes de programar.</p></div>
      <button (click)="load()">Actualizar</button></header>
    <div class="summary"><strong>{{ alerts.length }}</strong><span>alertas activas</span></div>
    <article class="alert" *ngFor="let alert of alerts" [class.error]="alert.severity==='error'">
      <div class="icon">{{ alert.severity === 'error' ? '!' : '⚠' }}</div>
      <div><strong>{{ alert.message }}</strong><small>{{ alert.source }} · {{ alert.code }}</small></div>
      <span class="badge">{{ alert.severity === 'error' ? 'Error' : 'Revisar' }}</span>
    </article>
    <div class="empty" *ngIf="!alerts.length">✓ No se encontraron alertas en los parámetros revisados.</div>`,
  styles: [`
    .heading{display:flex;justify-content:space-between;align-items:center}.heading h1{margin:.25rem 0}.heading p{color:#65777f;margin:0}
    .heading span{color:#1ca5b8;text-transform:uppercase;font-size:.75rem}button{background:#1ca5b8;color:white;border:0;border-radius:6px;padding:.65rem 1rem}
    .summary{display:flex;align-items:baseline;gap:.5rem;margin:1.2rem 0}.summary strong{font-size:1.5rem;color:#1ca5b8}
    .alert{display:flex;align-items:center;gap:.8rem;background:#fff9ed;border:1px solid #f6dda9;border-left:4px solid #f29f05;border-radius:7px;margin:.7rem 0;padding:1rem}
    .alert.error{background:#fff5f4;border-color:#f2cfcc;border-left-color:#d73d32}.icon{font-size:1.4rem;color:#b87900}.error .icon{color:#d73d32}
    .alert div:nth-child(2){flex:1}.alert small{display:block;color:#65777f;margin-top:.35rem}.badge{font-size:.8rem;background:#fff0c8;padding:.25rem .55rem;border-radius:20px}
    .error .badge{background:#ffe0dd}.empty{padding:2rem;background:#e9f7e8;border-radius:8px;color:#31733a}
  `],
})
export class AlertsComponent implements OnInit {
  alerts: any[] = [];
  constructor(private api: ApiService) {}
  ngOnInit() { this.load(); }
  load() { this.api.alerts().subscribe({ next: (rows) => this.alerts = rows }); }
}
