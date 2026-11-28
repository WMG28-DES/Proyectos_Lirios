import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header class="shell-header">
      <div>
        <strong>Sunshine Bouquet — Colibrí</strong>
        <div style="opacity:.9;font-size:12px">Planeador de contenedores y siembras</div>
      </div>
      <span>Porción C · Contenedores</span>
    </header>
    <nav class="shell-nav">
      <a routerLink="/reportes/solicitud-contenedores" routerLinkActive="active">
        <i class="bi bi-box-seam"></i> Solicitud de contenedores
      </a>
      <a routerLink="/procesos/seguimiento" routerLinkActive="active">
        <i class="bi bi-clipboard-check"></i> Seguimiento
      </a>
      <a routerLink="/reportes/saldo" routerLinkActive="active">
        <i class="bi bi-bar-chart"></i> Saldo de bulbos
      </a>
      <a routerLink="/reportes/reglas" routerLinkActive="active">
        <i class="bi bi-shield-check"></i> Cumplimiento de reglas
      </a>
    </nav>
    <router-outlet />
  `,
})
export class AppComponent {}
