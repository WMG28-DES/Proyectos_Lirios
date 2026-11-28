import { Routes } from '@angular/router';
import { SeguimientoContenedoresComponent } from './procesos/seguimiento-contenedores/seguimiento-contenedores.component';
import { SolicitudContenedoresComponent } from './reportes/solicitud-contenedores/solicitud-contenedores.component';
import { SaldoBulbosComponent } from './reportes/saldo-bulbos/saldo-bulbos.component';
import { CumplimientoReglasComponent } from './reportes/cumplimiento-reglas/cumplimiento-reglas.component';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'reportes/solicitud-contenedores' },
  { path: 'procesos/seguimiento', component: SeguimientoContenedoresComponent },
  { path: 'reportes/solicitud-contenedores', component: SolicitudContenedoresComponent },
  { path: 'reportes/saldo', component: SaldoBulbosComponent },
  { path: 'reportes/reglas', component: CumplimientoReglasComponent },
  { path: '**', redirectTo: 'reportes/solicitud-contenedores' },
];
