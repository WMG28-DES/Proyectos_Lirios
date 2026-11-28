import { SIEMBRAS_STYLES } from '../siembras/siembras.styles';

/** Estilos de las pantallas de contenedores: base compartida + insignias de estado y tarjetas de reglas. */
export const CONTENEDORES_STYLES = SIEMBRAS_STYLES + `
  .badge{display:inline-block;border-radius:10px;padding:.1rem .65rem;font-size:.78rem;font-weight:600;color:#fff}
  .badge.ok{background:#57A641}.badge.warn{background:#F29F05}.badge.err{background:#D73D32}.badge.info{background:#55B3D9}
  .legend{display:flex;gap:.5rem;align-items:center;flex-wrap:wrap}
  .rules-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:1rem}
  .rule{background:#fff;border:1px solid #dbe5e9;border-left:5px solid #C4D0D9;border-radius:8px;padding:1rem 1.2rem}
  .rule.ok{border-left-color:#57A641}.rule.warn{border-left-color:#F29F05}.rule.err{border-left-color:#D73D32}
  .rule h3{margin:0 0 .4rem;font-size:.95rem;display:flex;justify-content:space-between;gap:.6rem;align-items:flex-start}
  .rule ul{margin:.6rem 0 0;padding-left:1.1rem;color:#4a5b63;font-size:.85rem;max-height:9rem;overflow:auto}
  .rule li{margin:.2rem 0;word-break:break-word}
  .counter{font-size:.75rem;color:#7b8a96;text-align:right}
  label.field textarea{width:100%;padding:.55rem .7rem;border:1px solid #c4d0d9;border-radius:6px;font:inherit;resize:vertical;min-height:70px}
`;
