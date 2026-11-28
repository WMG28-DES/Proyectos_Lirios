import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ContainersService, SaldoItem } from '../../core/containers.service';
import { NumColibriPipe } from '../../shared/number-format.pipe';

@Component({
  selector: 'app-saldo-bulbos',
  standalone: true,
  imports: [CommonModule, FormsModule, NumColibriPipe],
  templateUrl: './saldo-bulbos.component.html',
  styleUrl: './saldo-bulbos.component.css',
})
export class SaldoBulbosComponent implements OnInit {
  private readonly api = inject(ContainersService);

  rows: SaldoItem[] = [];
  loading = false;
  variedad = '';
  proveedor = '';
  calibre = '';

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.loading = true;
    this.api
      .saldoBulbos({
        variedad: this.variedad || undefined,
        proveedor: this.proveedor || undefined,
        calibre: this.calibre || undefined,
      })
      .subscribe({
        next: (data) => {
          this.rows = data;
          this.loading = false;
        },
        error: () => {
          this.loading = false;
        },
      });
  }
}
