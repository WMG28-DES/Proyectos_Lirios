import { HttpClient } from '@angular/common/http';
import { Injectable } from '@angular/core';

/** Una fila del programa de siembra (ver CONTRATO.md). */
export interface Siembra {
  id: number;
  LIRIO: string;
  'Fecha Siembra': string;
  'Semana Siembra': number;
  'Grupo Color': string;
  VARIEDAD: string;
  PROVEEDOR: string;
  CALIBRES: string;
  Crops: number;
  'Asignacion Bulbos': number;
  Finca: string;
  Camas: number;
  'Tipo Curva': string;
  'Curva Usada': string;
  'Semana Objetivo': number;
  'Tallos Proyectados': number;
  Congelada: boolean;
}

export interface Floracion {
  Flor: string;
  Color: string;
  Semana: number;
  Requerido: number;
  Proyectado: number;
  Diferencia: number;
}

export interface PlanRun {
  id: number;
  fecha: string;
  semana_corte: number | null;
  cumplimiento_pct: number;
  requerido: number;
  proyectado: number;
  total_siembras: number;
  bulbos_programados: number;
  total_contenedores: number;
  alertas: number;
}

export interface PlanAlert {
  nivel: 'error' | 'alerta' | 'info';
  insumo: string;
  mensaje: string;
  detalle: string;
}

/** Variedad con bulbos asignados que no tiene curva propia ni equivalencia. */
export interface CurvePending {
  flor: string;
  variedad: string;
  bulbos: number;
  cobertura: 'FAMILIA' | 'PROMEDIO' | 'OTRA_FLOR';
  sugerencia: string | null;
  similitud: number | null;
}

@Injectable({ providedIn: 'root' })
export class PlanService {
  private readonly base = '/api/plan';

  constructor(private http: HttpClient) {}

  run(semanaCorte: number | null) {
    return this.http.post<PlanRun>(`${this.base}/run`, { semana_corte: semanaCorte });
  }
  siembras() { return this.http.get<Siembra[]>(`${this.base}/siembras`); }
  floracion() { return this.http.get<Floracion[]>(`${this.base}/floracion`); }
  alerts() { return this.http.get<PlanAlert[]>(`${this.base}/alertas-siembra`); }
  last() { return this.http.get<PlanRun | null>(`${this.base}/ultimo`); }
  pendingCurves() { return this.http.get<CurvePending[]>(`${this.base}/curvas/pendientes`); }
  curveVarieties() { return this.http.get<string[]>(`${this.base}/curvas/variedades`); }
  excel() { return this.http.get(`${this.base}/siembras/excel`, { responseType: 'blob' }); }
}

/** Mensaje legible a partir de un error HTTP de FastAPI. */
export function errorText(err: any): string {
  const d = err?.error?.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) return d.map((x) => x.msg ?? JSON.stringify(x)).join(' · ');
  if (err?.status === 0) return 'No hay conexión con el servidor. Verifique que el backend esté en ejecución.';
  return err?.message ?? 'Ocurrió un error inesperado.';
}

/** Barra de color según el porcentaje (lineamientos de diseño, 7.4). */
export function pctColor(pct: number): string {
  if (pct >= 100) return '#1CA5B8';
  if (pct >= 75) return '#ED50E7';
  if (pct >= 50) return '#2BD3E9';
  return '#F198E1';
}
