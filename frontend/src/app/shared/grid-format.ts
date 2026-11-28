/** Formateadores de columnas AG Grid según los lineamientos: miles con coma, decimales con punto, fecha MM/DD/YYYY. */
export const usNum = (decimals = 0) => (p: any) =>
  p.value == null || p.value === '' ? '' : new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(p.value);

export const usDate = (p: any) => {
  if (!p.value) return '';
  const [y, m, d] = String(p.value).slice(0, 10).split('-');
  return m + '/' + d + '/' + y;
};
