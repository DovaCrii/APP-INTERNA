// Verdades del FIXTURE para el navegador. Deben coincidir con datos.mjs (medir.mjs lo comprueba).
const PASO = 2 ** -17;
export const CONOCIDOS = [[8.123456, 8.25, 6.5], [20.000125, 8.25, 6.5]].map((p) => p.map((v) => Math.round(v / PASO) * PASO));
export const VERTICES_IFC = [[0, 0], [10, 0]].flatMap(([x, y]) =>
  [0, 4].flatMap((z) => [[x, y, z], [x + 2, y, z], [x + 2, y + 2, z], [x, y + 2, z]]));
