import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';

@Component({
  selector: 'app-button',
  standalone: true,
  imports: [CommonModule],
  template: `<button [type]="type" [class.outline]="outline" [disabled]="disabled">
    <span *ngIf="icon" aria-hidden="true">{{ icon }}</span><ng-content />
  </button>`,
  styles: [`
    button{border:1px solid #1ca5b8;background:#1ca5b8;color:white;padding:.65rem 1rem;border-radius:6px;font:inherit;font-weight:600;cursor:pointer}
    button.outline{background:white;color:#1ca5b8} button:disabled{opacity:.5;cursor:not-allowed}
  `],
})
export class AppButtonComponent {
  @Input() icon = '';
  @Input() outline = false;
  @Input() disabled = false;
  @Input() type: 'button' | 'submit' = 'button';
}
