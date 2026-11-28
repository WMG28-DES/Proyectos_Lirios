import { Pipe, PipeTransform } from '@angular/core';

/** Formato Colibrí: 1,213,390.00 */
@Pipe({ name: 'numColibri', standalone: true })
export class NumColibriPipe implements PipeTransform {
  transform(value: number | null | undefined, decimals = 0): string {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
      return '';
    }
    return Number(value).toLocaleString('en-US', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }
}
