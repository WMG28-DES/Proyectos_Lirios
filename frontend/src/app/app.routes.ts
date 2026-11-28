import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'inicio' },
  { path: 'inicio', loadComponent: () => import('./pages/home.component').then((m) => m.HomeComponent) },
  { path: 'configuracion/insumos', loadComponent: () => import('./pages/inputs.component').then((m) => m.InputsComponent) },
  { path: 'configuracion/alertas', loadComponent: () => import('./pages/alerts.component').then((m) => m.AlertsComponent) },
  { path: 'maestros/:entity', loadComponent: () => import('./pages/masters.component').then((m) => m.MastersComponent) },
  { path: 'reportes/dashboard', loadComponent: () => import('./pages/dashboard.component').then((m) => m.DashboardComponent) },
  { path: '**', redirectTo: 'inicio' },
];
