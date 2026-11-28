import { Component, EventEmitter, Input, Output } from '@angular/core';
import { AgGridAngular } from 'ag-grid-angular';
import { CellClickedEvent, ColDef, themeQuartz } from 'ag-grid-community';

// Con el paquete completo `ag-grid-community` no se registran módulos: hacerlo provoca
// «You are mixing modules» y la rejilla no dibuja las filas.

@Component({
  selector: 'app-table',
  standalone: true,
  imports: [AgGridAngular],
  template: `
    <ag-grid-angular class="ag-theme-quartz table-grid"
      [rowData]="rows"
      [columnDefs]="columnDefs"
      [defaultColDef]="defaultColDef"
      domLayout="autoHeight"
      [pagination]="true"
      [paginationPageSize]="10"
      [paginationPageSizeSelector]="[10, 25, 50]"
      [theme]="theme"
      (cellClicked)="onCellClicked($event)">
    </ag-grid-angular>`,
  styleUrl: './app-table.component.scss',
})
export class AppTableComponent {
  @Input() rows: any[] = [];
  @Input() columns: string[] = [];
  /** Opcional: definiciones de columna propias (formatos de fecha/número). Si se pasa, reemplaza a `columns`. */
  @Input() colDefs: ColDef[] | null = null;
  @Input() actions = false;
  @Input() canEdit = true;
  @Output() editRow = new EventEmitter<any>();
  @Output() deleteRow = new EventEmitter<any>();

  readonly theme = themeQuartz.withParams({
    accentColor: '#1ca5b8',
    headerBackgroundColor: '#1ca5b8',
    headerTextColor: '#ffffff',
    oddRowBackgroundColor: '#e2f6f6',
    fontFamily: '"Open Sans", "Segoe UI", sans-serif',
  });
  readonly defaultColDef: ColDef = { sortable: true, filter: true, resizable: true, flex: 1, minWidth: 130 };

  get columnDefs(): ColDef[] {
    if (this.colDefs) return this.colDefs;
    const data: ColDef[] = this.columns.map((field) => ({
      field,
      headerName: this.label(field),
      filter: 'agTextColumnFilter',
    }));
    if (this.actions) {
      data.push({
        headerName: 'Acciones', field: '__actions', sortable: false, filter: false,
        minWidth: 165, flex: 0,
        cellRenderer: () => `${this.canEdit ? '<button class="grid-action" data-action="edit">Editar</button>' : ''}<button class="grid-action delete" data-action="delete">Eliminar</button>`,
      });
    }
    return data;
  }

  onCellClicked(event: CellClickedEvent): void {
    if (event.colDef.field !== '__actions' || !event.data) return;
    const target = event.event?.target as HTMLElement | null;
    const action = target?.closest<HTMLElement>('[data-action]')?.dataset['action'];
    if (action === 'edit') this.editRow.emit(event.data);
    if (action === 'delete') this.deleteRow.emit(event.data);
  }

  private label(column: string): string {
    return column.replaceAll('_', ' ').replace(/\b\w/g, (char) => char.toUpperCase());
  }
}
