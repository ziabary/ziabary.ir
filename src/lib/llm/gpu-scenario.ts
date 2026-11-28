/** URL is the shared source of truth for catalog, model dialog and browser history. */
export interface GpuScenario { context: number; active: number; gpu: string; count: number; }
export const referenceScenario: GpuScenario = { context: 4096, active: 1, gpu: '', count: 1 };
const keys = { context: 'llm-context', active: 'llm-active', gpu: 'llm-gpu', count: 'llm-count' } as const;
export function readGpuScenario(params: URLSearchParams, allowedGpus: readonly { id: string }[]): GpuScenario {
  const integer = (key: string, fallback: number, max: number) => {
    const raw = params.get(key) ?? '';
    const n = /^\d+$/.test(raw) ? Number(raw) : NaN;
    return Number.isSafeInteger(n) && n > 0 && n <= max ? n : fallback;
  };
  return { context: integer(keys.context, 4096, 2 ** 21), active: integer(keys.active, 1, 128),
    gpu: allowedGpus.find(g => g.id === params.get(keys.gpu))?.id ?? '', count: [1, 2, 4, 8].includes(Number(params.get(keys.count))) ? Number(params.get(keys.count)) : 1 };
}
export function gpuScenarioUrl(current: URL, changes: Partial<GpuScenario>) {
  const url = new URL(current);
  for (const [key, value] of Object.entries(changes)) {
    const name = keys[key as keyof GpuScenario];
    if (value === '' || value === referenceScenario[key as keyof GpuScenario]) url.searchParams.delete(name);
    else url.searchParams.set(name, String(value));
  }
  return url;
}

/** Exact card variants only. SXM modules and unlisted consumer boards have no PCIe profile. */
export function serverProfileForGpu(id: string): string | undefined {
  return ({
    'nvidia-h200-nvl': 'h200-nvl', 'nvidia-h100-nvl': 'h100-nvl', 'nvidia-h100-pcie-80': 'h100-pcie',
    'nvidia-rtx5090': 'rtx-5090', 'nvidia-rtx4090': 'rtx-4090', 'nvidia-l40s': 'l40s', 'nvidia-l4': 'l4'
  } as Record<string,string>)[id];
}

/** Accept Persian, Arabic and Latin digits in editable scenario fields. */
export function parseScenarioInteger(text: string, maximum: number): number | undefined {
  const normalized = text.trim().replace(/[۰-۹]/g, d => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d))).replace(/[,٬]/g, '');
  const value = /^\d+$/.test(normalized) ? Number(normalized) : NaN;
  return Number.isSafeInteger(value) && value > 0 && value <= maximum ? value : undefined;
}
