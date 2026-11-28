import { CommonModule } from '@angular/common';
import { Component, EventEmitter, Input, Output } from '@angular/core';

@Component({
  selector: 'app-modal',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="backdrop" *ngIf="open" (click)="close.emit()">
      <section class="dialog" [class]="type" role="dialog" aria-modal="true" [attr.aria-label]="title"
        (click)="$event.stopPropagation()">
        <div class="symbol">{{ icon }}</div>
        <h2>{{ title }}</h2><p>{{ message }}</p>
        <div class="actions">
          <button class="secondary" *ngIf="type === 'confirm'" (click)="close.emit()">Cancelar</button>
          <button (click)="accept.emit()">{{ type === 'confirm' ? 'Aceptar' : 'Entendido' }}</button>
        </div>
      </section>
    </div>`,
  styles: [`
    .backdrop{position:fixed;inset:0;background:#102a3a66;display:grid;place-items:center;z-index:1000}
    .dialog{width:min(440px,calc(100vw - 2rem));background:#fff;border:1px solid #becbd2;border-radius:12px;padding:1.5rem;text-align:center;box-shadow:0 16px 50px #102a3a33}
    .symbol{font-size:2rem;color:#1ca5b8}.dialog.warning .symbol{color:#f29f05}.dialog.error .symbol{color:#d73d32}.dialog.success .symbol{color:#57a641}
    h2{margin:.4rem 0}.actions{display:flex;justify-content:center;gap:.7rem;margin-top:1.3rem}
    button{border:0;border-radius:6px;background:#1ca5b8;color:#fff;padding:.65rem 1.1rem;font:inherit;cursor:pointer}.secondary{background:#eef4f5;color:#34444c}
  `],
})
export class AppModalComponent {
  @Input() open = false;
  @Input() type: 'confirm' | 'warning' | 'error' | 'success' | 'info' = 'info';
  @Input() title = '';
  @Input() message = '';
  @Input() icon = '●';
  @Output() close = new EventEmitter<void>();
  @Output() accept = new EventEmitter<void>();
}
