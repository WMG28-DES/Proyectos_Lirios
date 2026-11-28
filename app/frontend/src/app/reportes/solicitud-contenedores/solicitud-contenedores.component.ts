import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  ContainersService,
  ContenedorLinea,
} from '../../core/containers.service';
import { NumColibriPipe } from '../../shared/number-format.pipe';

@Component({
  selector: 'app-solicitud-contenedores',
  standalone: true,
  imports: [CommonModule, FormsModule, NumColibriPipe],
  templateUrl: './solicitud-contenedores.component.html',
  styleUrl: './solicitud-contenedores.component.css',
})
export class SolicitudContenedoresComponent implements OnInit {
  private readonly api = inject(ContainersService);

  rows: ContenedorLinea[] = [];
  loading = false;
  message = '';
  messageType: 'ok' | 'error' | 'info' = 'info';

  finca = '';
  proveedor = '';
  semana: number | null = null;
  calibre = '';

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.api
      .solicitud({
        finca: this.finca || undefined,
        proveedor: this.proveedor || undefined,
        semana: this.semana,
        calibre: this.calibre || undefined,
      })
      .subscribe({
        next: (data) => {
          this.rows = data;
          this.loading = false;
        },
        error: (err) => {
          this.loading = false;
          this.messageType = 'error';
          this.message = err?.error?.detail || 'No se pudo cargar la solicitud.';
        },
      });
  }

  recalcular(): void {
    this.loading = true;
    this.api.programar().subscribe({
      next: (res) => {
        this.messageType = 'ok';
        this.message =
          `Programación lista: ${res.total_contenedores.toLocaleString('en-US')} contenedores, ` +
          `${res.total_canastillas.toLocaleString('en-US')} canastillas.`;
        this.cargar();
      },
      error: (err) => {
        this.loading = false;
        this.messageType = 'error';
        this.message = err?.error?.detail || 'Error al programar contenedores.';
      },
    });
  }

  exportar(): void {
    window.open(this.api.exportarUrl(), '_blank');
  }

  cerrarMensaje(): void {
    this.message = '';
  }
}
