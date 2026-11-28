/** Estilos compartidos por las pantallas de siembras (colores de los lineamientos de diseño). */
export const SIEMBRAS_STYLES = `
  .heading{display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap;margin-bottom:1rem}
  .heading h1{margin:.25rem 0}.heading p{color:#65777f;margin:0}
  .heading span.kicker{color:#1ca5b8;text-transform:uppercase;font-size:.75rem;font-weight:600}
  .card{background:#fff;border:1px solid #dbe5e9;border-radius:8px;padding:1rem 1.2rem;margin-bottom:1rem}
  .card h2{margin:0 0 .6rem;font-size:1rem;color:#1ca5b8}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.8rem;margin-bottom:1rem}
  .kpi{background:#fff;border:1px solid #dbe5e9;border-radius:8px;padding:.8rem 1rem}
  .kpi small{display:block;color:#65777f}.kpi strong{display:block;font-size:1.45rem;color:#1ca5b8;margin-top:.2rem}
  .bar{height:18px;background:#e6ecef;border-radius:9px;overflow:hidden;margin-top:.45rem}
  .bar div{height:100%;color:#fff;font-size:.72rem;font-weight:600;display:flex;align-items:center;justify-content:center;min-width:2.6rem;transition:width .4s}
  .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.8rem 1.2rem}
  @media (max-width:700px){.form-grid{grid-template-columns:1fr}}
  label.field{display:block}
  label.field>span{display:block;color:#7b8a96;margin-bottom:.25rem;font-size:.85rem}
  label.field>span b{color:#d73d32;margin-left:.15rem}
  label.field input,label.field select{width:100%;padding:.55rem .7rem;border:1px solid #c4d0d9;border-radius:6px;background:#fff}
  label.field input:focus,label.field select:focus{outline:2px solid #1ca5b866;border-color:#1ca5b8}
  label.field.invalid input{border-color:#d73d32}
  .field-error{display:inline-block;margin-top:.3rem;background:#d73d32;color:#fff;border-radius:10px;padding:.1rem .6rem;font-size:.75rem}
  .btn{display:inline-flex;align-items:center;gap:.45rem;border:1px solid #1ca5b8;background:#1ca5b8;color:#fff;padding:.6rem 1.1rem;border-radius:6px;font-weight:600;cursor:pointer}
  .btn.outline{background:#fff;color:#1ca5b8}.btn:disabled{opacity:.5;cursor:not-allowed}
  .actions{display:flex;gap:.7rem;flex-wrap:wrap;align-items:center}
  .loading{display:flex;align-items:center;gap:.7rem;color:#1ca5b8;padding:.6rem 0}
  .spinner{width:22px;height:22px;border:3px solid #cfeef2;border-top-color:#1ca5b8;border-radius:50%;animation:spin .8s linear infinite}
  @keyframes spin{to{transform:rotate(360deg)}}
  .alert{display:flex;gap:.7rem;align-items:flex-start;border-radius:7px;margin:.5rem 0;padding:.7rem .9rem;background:#fff9ed;border:1px solid #f6dda9;border-left:4px solid #f29f05}
  .alert.error{background:#fff5f4;border-color:#f2cfcc;border-left-color:#d73d32}
  .alert.info{background:#eef8fc;border-color:#cbe6f2;border-left-color:#55b3d9}
  .alert small{display:block;color:#65777f;margin-top:.25rem;word-break:break-word;max-height:6.5rem;overflow:auto}
  .empty{padding:2rem;text-align:center;color:#1ca5b8}
  .note{color:#65777f;font-size:.9rem}
  .steps{margin:.2rem 0 0;padding-left:1.2rem;color:#4a5b63}.steps li{margin:.25rem 0}
  .tag{display:inline-block;border-radius:10px;padding:.05rem .55rem;font-size:.78rem;background:#e2f6f6;color:#16889a}
  .tag.warn{background:#fff0c8;color:#8a5a00}
  .filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.7rem;align-items:end}
  table.compare{width:100%;border-collapse:collapse}
  table.compare th{background:#1ca5b8;color:#fff;padding:.5rem .7rem;text-align:center}
  table.compare td{padding:.5rem .7rem}table.compare td.n{text-align:right}
  table.compare tr:nth-child(even) td{background:#e2f6f6}
`;
