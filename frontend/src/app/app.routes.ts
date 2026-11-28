import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'inicio' },
  { path: 'inicio', loadComponent: () => import('./pages/home.component').then((m) => m.HomeComponent) },
  { path: 'configuracion/insumos', loadComponent: () => import('./pages/inputs.component').then((m) => m.InputsComponent) },
  { path: 'configuracion/alertas', loadComponent: () => import('./pages/alerts.component').then((m) => m.AlertsComponent) },
  { path: 'maestros/equivalencias-curva', loadComponent: () => import('./pages/siembras/equivalencias.component').then((m) => m.EquivalenciasComponent) },
  { path: 'maestros/:entity', loadComponent: () => import('./pages/masters.component').then((m) => m.MastersComponent) },
  { path: 'procesos/programacion', loadComponent: () => import('./pages/siembras/programacion.component').then((m) => m.ProgramacionComponent) },
  { path: 'procesos/reprogramacion', loadComponent: () => import('./pages/siembras/reprogramacion.component').then((m) => m.ReprogramacionComponent) },
  { path: 'reportes/dashboard', loadComponent: () => import('./pages/dashboard.component').then((m) => m.DashboardComponent) },
  { path: 'reportes/programa-siembra', loadComponent: () => import('./pages/siembras/programa-siembra.component').then((m) => m.ProgramaSiembraComponent) },
  { path: '**', redirectTo: 'inicio' },
];
