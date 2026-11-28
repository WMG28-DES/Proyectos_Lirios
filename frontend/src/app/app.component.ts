import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { ApiService } from './core/api.service';

@Component({
  selector: 'app-root',
  imports: [CommonModule, RouterOutlet, RouterLink],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss',
})
export class AppComponent implements OnInit {
  section = 'Inicio';
  breadcrumb = 'Principal';
  changes: any[] = [];
  alertCount = 0;

  constructor(private router: Router, private api: ApiService) {}

  ngOnInit(): void {
    this.updateBreadcrumb(this.router.url);
    this.router.events.pipe(filter((event) => event instanceof NavigationEnd))
      .subscribe((event) => {
        this.updateBreadcrumb((event as NavigationEnd).urlAfterRedirects);
        this.api.alerts().subscribe({ next: (items) => this.alertCount = items.length });
      });
    this.api.summary().subscribe({
      next: (summary) => this.changes = summary.latest_changes ?? [],
    });
    this.api.alerts().subscribe({ next: (items) => this.alertCount = items.length });
  }

  private updateBreadcrumb(url: string): void {
    const labels: Record<string, string> = {
      '/inicio': 'Bienvenida',
      '/configuracion/insumos': 'Configuración > Carga de insumos',
      '/configuracion/alertas': 'Configuración > Alertas',
      '/maestros/flowers': 'Maestros > Flores',
      '/maestros/farms': 'Maestros > Fincas',
      '/maestros/suppliers': 'Maestros > Proveedores',
      '/maestros/basket-capacity': 'Maestros > Canastillas por calibre',
      '/maestros/bulbs-per-bed': 'Maestros > Bulbos por cama',
      '/maestros/farm-priorities': 'Maestros > Orden de fincas',
      '/maestros/equivalencias-curva': 'Maestros > Equivalencias de curva',
      '/procesos/programacion': 'Procesos > Programación de siembras',
      '/procesos/reprogramacion': 'Procesos > Reprogramación con empalme',
      '/reportes/dashboard': 'Reportes > Validación de KPIs',
      '/reportes/programa-siembra': 'Reportes > Programa de siembra',
      '/procesos/seguimiento': 'Procesos > Seguimiento de contenedores',
      '/reportes/solicitud-contenedores': 'Reportes > Solicitud de contenedores',
      '/reportes/saldo': 'Reportes > Saldo de bulbos',
      '/reportes/reglas': 'Reportes > Cumplimiento de reglas',
    };
    this.breadcrumb = labels[url.split('?')[0]] ?? 'Maestros';
  }
}
