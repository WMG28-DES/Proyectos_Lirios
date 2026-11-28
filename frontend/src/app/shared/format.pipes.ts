import { Pipe, PipeTransform } from '@angular/core';

@Pipe({ name: 'usDate', standalone: true })
export class UsDatePipe implements PipeTransform {
  transform(value: string | Date | null | undefined): string {
    if (!value) return '';
    const date = value instanceof Date ? value : new Date(`${value}T00:00:00`);
    return Number.isNaN(date.getTime()) ? String(value) :
      `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}/${date.getFullYear()}`;
  }
}

@Pipe({ name: 'usNumber', standalone: true })
export class UsNumberPipe implements PipeTransform {
  transform(value: number | null | undefined, decimals = 0): string {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return '';
    return new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value);
  }
}
