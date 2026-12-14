// Copia al portapapeles con respuesta explícita (verdadero si se copió). Lo que se copia lo decide quien llama (sin miles, punto decimal).
export async function copiarAlPortapapeles(texto: string): Promise<boolean> {
  try {
    if (!navigator.clipboard) return false;
    await navigator.clipboard.writeText(texto);
    return true;
  } catch {
    return false;
  }
}
