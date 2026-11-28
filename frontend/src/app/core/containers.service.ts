import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface ContenedorLinea {
  LIRIO: string;
  'Semana Siembra': number;
  'Grupo Color': string;
  VARIEDAD: string;
  PROVEEDOR: string;
  CALIBRES: string;
  Crops: number;
  'Asignacion Bulbos': number;
  'Numero de contenedor': number;
  'Semana Llegada': number;
  'Finca llegada': string;
  Canastillas: number;
}

export interface SeguimientoItem {
  'Numero de contenedor': number;
  'Semana Llegada': number;
  'Finca llegada': string;
  Canastillas: number;
  Bulbos: number;
  Proveedores: string;
  'Semana Llegada Real': number | null;
  'Canastillas Reales': number | null;
  'Bulbos Reales': number | null;
  Estado: string;
  'Diferencia Semanas': number | null;
  'Diferencia Canastillas': number | null;
  'Diferencia Bulbos': number | null;
  Observaciones: string;
}

export interface SaldoItem {
  LIRIO: string;
  VARIEDAD: string;
  PROVEEDOR: string;
  CALIBRES: string;
  'Asignacion Inicial': number;
  Programado: number;
  Real: number;
  Saldo: number;
}

export interface ReglaItem {
  id: string;
  codigo: string;
  regla: string;
  nombre: string;
  descripcion: string;
  estado: 'CUMPLE' | 'ALERTA' | 'INCUMPLE';
  cumple: boolean;
  total_evaluados: number;
  total_incumplimientos: number;
  violaciones: number;
  alertas?: number;
  detalle: string[];
}

export interface ProgramarResult {
  total_lineas: number;
  total_contenedores: number;
  total_canastillas: number;
  total_bulbos: number;
  reglas_ok: number;
  reglas_alerta: number;
  reglas_incumple: number;
}

export interface RealPayload {
  numero: number;
  semana_llegada_real?: number | null;
  canastillas_reales?: number | null;
  bulbos_reales?: number | null;
  estado?: string;
  observaciones?: string;
}

@Injectable({ providedIn: 'root' })
export class ContainersService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  programar(): Observable<ProgramarResult> {
    return this.http.post<ProgramarResult>(`${this.base}/contenedores/programar`, { forzar: true });
  }

  solicitud(filtros: {
    finca?: string;
    proveedor?: string;
    semana?: number | null;
    calibre?: string;
  } = {}): Observable<ContenedorLinea[]> {
    let params = new HttpParams();
    if (filtros.finca) params = params.set('finca', filtros.finca);
    if (filtros.proveedor) params = params.set('proveedor', filtros.proveedor);
    if (filtros.semana != null && filtros.semana !== undefined) {
      params = params.set('semana', String(filtros.semana));
    }
    if (filtros.calibre) params = params.set('calibre', filtros.calibre);
    return this.http.get<ContenedorLinea[]>(`${this.base}/contenedores/solicitud`, { params });
  }

  seguimiento(): Observable<SeguimientoItem[]> {
    return this.http.get<SeguimientoItem[]>(`${this.base}/contenedores/seguimiento`);
  }

  registrarReal(body: RealPayload): Observable<SeguimientoItem> {
    return this.http.post<SeguimientoItem>(`${this.base}/contenedores/real`, body);
  }

  saldoBulbos(filtros: {
    variedad?: string;
    proveedor?: string;
    calibre?: string;
  } = {}): Observable<SaldoItem[]> {
    let params = new HttpParams();
    if (filtros.variedad) params = params.set('variedad', filtros.variedad);
    if (filtros.proveedor) params = params.set('proveedor', filtros.proveedor);
    if (filtros.calibre) params = params.set('calibre', filtros.calibre);
    return this.http.get<SaldoItem[]>(`${this.base}/contenedores/saldo-bulbos`, { params });
  }

  cumplimientoReglas(): Observable<ReglaItem[]> {
    return this.http.get<ReglaItem[]>(`${this.base}/reglas/cumplimiento`);
  }

  /** Descarga el plan de contenedores como Excel (blob). */
  exportar(): Observable<Blob> {
    return this.http.get(this.base + '/contenedores/exportar', { responseType: 'blob' });
  }
}
