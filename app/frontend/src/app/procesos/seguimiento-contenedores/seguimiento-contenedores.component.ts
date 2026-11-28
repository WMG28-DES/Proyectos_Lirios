import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ContainersService, SeguimientoItem } from '../../core/containers.service';
import { NumColibriPipe } from '../../shared/number-format.pipe';

@Component({
  selector: 'app-seguimiento-contenedores',
  standalone: true,
  imports: [CommonModule, FormsModule, NumColibriPipe],
  templateUrl: './seguimiento-contenedores.component.html',
  styleUrl: './seguimiento-contenedores.component.css',
})
export class SeguimientoContenedoresComponent implements OnInit {
  private readonly api = inject(ContainersService);

  rows: SeguimientoItem[] = [];
  loading = false;
  showForm = false;
  showOk = false;
  errorMsg = '';

  form = {
    numero: 0,
    semana_llegada_real: null as number | null,
    canastillas_reales: null as number | null,
    bulbos_reales: null as number | null,
    estado: 'Llegó',
    observaciones: '',
  };

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.api.seguimiento().subscribe({
      next: (data) => {
        this.rows = data;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
        this.errorMsg = 'No se pudo cargar el seguimiento.';
      },
    });
  }

  abrirReal(row: SeguimientoItem): void {
    this.form = {
      numero: row['Numero de contenedor'],
      semana_llegada_real: row['Semana Llegada Real'] ?? row['Semana Llegada'],
      canastillas_reales: row['Canastillas Reales'] ?? row.Canastillas,
      bulbos_reales: row['Bulbos Reales'] ?? row.Bulbos,
      estado: 'Llegó',
      observaciones: row.Observaciones || '',
    };
    this.showForm = true;
    this.errorMsg = '';
  }

  guardar(): void {
    if (!this.form.semana_llegada_real || this.form.canastillas_reales == null) {
      this.errorMsg = 'Semana y canastillas reales son obligatorias.';
      return;
    }
    if (this.form.canastillas_reales < 0 || (this.form.bulbos_reales ?? 0) < 0) {
      this.errorMsg = 'Los valores reales no pueden ser negativos.';
      return;
    }
    this.api.registrarReal(this.form).subscribe({
      next: () => {
        this.showForm = false;
        this.showOk = true;
        this.cargar();
      },
      error: (err) => {
        this.errorMsg = err?.error?.detail || 'No se pudo guardar el registro real.';
      },
    });
  }

  cerrarOk(): void {
    this.showOk = false;
  }
}
