import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ContainersService, ReglaItem } from '../../core/containers.service';

@Component({
  selector: 'app-cumplimiento-reglas',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './cumplimiento-reglas.component.html',
  styleUrl: './cumplimiento-reglas.component.css',
})
export class CumplimientoReglasComponent implements OnInit {
  private readonly api = inject(ContainersService);

  reglas: ReglaItem[] = [];
  loading = false;

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.api.cumplimientoReglas().subscribe({
      next: (data) => {
        this.reglas = data;
        this.loading = false;
      },
      error: () => {
        this.loading = false;
      },
    });
  }

  badgeClass(estado: string): string {
    if (estado === 'CUMPLE') return 'badge-ok';
    if (estado === 'ALERTA') return 'badge-alerta';
    return 'badge-error';
  }
}
