import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../core/api.service';

@Component({
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <header class="welcome"><span>Sunshine Bouquet · IDEA</span><h1>Bienvenido</h1>
      <p>Programación de contenedores y siembras de lirios</p>
      <small>{{ today | date:'MM/dd/yyyy · EEEE' }} · {{ now | date:'h:mm:ss a' }}</small>
    </header>
    <section class="cards">
      <article *ngFor="let item of cards"><span>{{ item.label }}</span><strong>{{ counts[item.key] ?? '—' }}</strong></article>
    </section>
    <section class="panel">
      <div class="panel-title"><div><h2>Últimos cambios</h2><p>Actividad reciente en la aplicación</p></div>
        <a routerLink="/configuracion/insumos">Cargar insumos →</a></div>
      <div class="change" *ngFor="let change of changes"><b>{{ change.category }}</b>
        <span>{{ change.description }}</span><time>{{ change.changed_at }}</time></div>
      <p class="muted" *ngIf="!changes.length">Todavía no hay cambios registrados.</p>
    </section>
    <section class="shortcuts"><a routerLink="/configuracion/alertas">Ver alertas de parámetros</a>
      <a routerLink="/maestros/basket-capacity">Administrar maestros</a>
      <a routerLink="/reportes/dashboard">Validar KPIs</a></section>`,
  styles: [`
    .welcome{background:linear-gradient(115deg,#e8f8f8,#fff);border-left:5px solid #1ca5b8;padding:1.5rem 2rem;border-radius:10px}
    .welcome>span{color:#1ca5b8;text-transform:uppercase;font-size:.75rem;letter-spacing:.1em}
    h1{margin:.5rem 0;font-size:2rem}.welcome p{margin:.3rem 0;color:#5a6c73}.welcome small{color:#1ca5b8}
    .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:1rem;margin:1.2rem 0}
    .cards article,.panel{background:#fff;border:1px solid #e0e8eb;border-radius:10px;padding:1rem 1.2rem}
    .cards span{display:block;color:#667780;font-size:.85rem}.cards strong{display:block;margin-top:.5rem;font-size:1.7rem;color:#1ca5b8}
    .panel-title{display:flex;justify-content:space-between;align-items:center}.panel-title h2{margin:0}.panel-title p,.muted{color:#667780}
    a{color:#16889a;text-decoration:none;font-weight:600}.change{display:grid;grid-template-columns:120px 1fr auto;gap:.8rem;padding:.8rem 0;border-top:1px solid #eef2f3}
    time{color:#65777f;font-size:.85rem}.shortcuts{display:flex;gap:1rem;margin-top:1rem}
    .shortcuts a{background:white;padding:1rem;border:1px solid #c8dde1;border-radius:8px}
    @media(max-width:650px){.change{grid-template-columns:1fr}.shortcuts{flex-direction:column}}
  `],
})
export class HomeComponent implements OnInit {
  counts: Partial<Record<string, number>> = {};
  changes: any[] = [];
  today = new Date();
  now = new Date();
  cards = [
    { key: 'flower', label: 'Flores' }, { key: 'farm', label: 'Fincas' },
    { key: 'demand', label: 'Líneas de demanda' },
    { key: 'bulb_allocation', label: 'Asignaciones de bulbos' },
  ];
  constructor(private api: ApiService) {}
  ngOnInit() {
    this.api.summary().subscribe((data) => { this.counts = data.counts; this.changes = data.latest_changes; });
  }
}
