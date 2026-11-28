import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../core/api.service';
import { UsNumberPipe } from '../shared/format.pipes';

@Component({
  standalone: true,
  selector: 'app-dashboard',
  imports: [CommonModule, FormsModule, UsNumberPipe],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  loading = true;
  error = '';
  data: any = null;

  flor = '';
  finca = '';
  semanaDesde: number | null = null;
  semanaHasta: number | null = null;

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.error = '';
    this.api.kpis({
      flor: this.flor || undefined,
      finca: this.finca || undefined,
      semana_desde: this.semanaDesde ?? undefined,
      semana_hasta: this.semanaHasta ?? undefined,
    }).subscribe({
      next: (res) => {
        this.data = res;
        this.loading = false;
      },
      error: (err) => {
        this.loading = false;
        this.error = err?.error?.detail || 'No se pudieron cargar los KPIs. Verifique que los insumos estén cargados.';
      },
    });
  }

  maxSerie(field: 'Requerido' | 'Proyectado'): number {
    const rows = this.data?.serie_semanal ?? [];
    if (!rows.length) return 1;
    return Math.max(1, ...rows.map((r: any) => Number(r[field] || 0)));
  }

  maxCamas(): number {
    const rows = this.data?.serie_camas ?? [];
    if (!rows.length) return 1;
    return Math.max(1, ...rows.map((r: any) => Number(r.Camas || 0)));
  }

  maxOferta(): number {
    const rows = this.data?.oferta_por_flor ?? [];
    if (!rows.length) return 1;
    return Math.max(1, ...rows.map((r: any) => Number(r.Bulbos || 0)));
  }

  barHeight(value: number, max: number): string {
    const pct = Math.max(2, Math.round((Number(value || 0) / max) * 100));
    return `${pct}%`;
  }

  metaPct(meta: any): number {
    const goal = Number(meta?.meta || 1);
    const actual = Number(meta?.actual || 0);
    return Math.min(100, Math.round((actual / goal) * 100));
  }

  estadoClass(estado: string): string {
    if (estado === 'ok') return 'ok';
    if (estado === 'alerta') return 'alerta';
    return 'bajo';
  }

  /** Muestra como máximo ~24 puntos para no saturar el gráfico. */
  serieVisible(): any[] {
    const rows = this.data?.serie_semanal ?? [];
    if (rows.length <= 28) return rows;
    const step = Math.ceil(rows.length / 24);
    return rows.filter((_: any, i: number) => i % step === 0);
  }

  camasVisible(): any[] {
    const rows = this.data?.serie_camas ?? [];
    if (rows.length <= 28) return rows;
    const step = Math.ceil(rows.length / 24);
    return rows.filter((_: any, i: number) => i % step === 0);
  }
}
