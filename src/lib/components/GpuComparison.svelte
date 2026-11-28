<script lang="ts">
  import LlmHardwareReturn from './LlmHardwareReturn.svelte';
  import { onMount, tick } from 'svelte';
  import { imageAttributes } from '$lib/images';
  import { hardwareText, hardwareGpus, type HardwareLocale } from '$lib/i18n/gpu';


  export let locale: HardwareLocale = 'fa';
  $: t = (value: unknown) => hardwareText(value, locale);
  $: gpuRecords = hardwareGpus(locale);
  import {
    gpuLastReviewed,
    gpuWorkloads,
    type GpuClass,
    type GpuComputeRate,
    type GpuRecord,
    type GpuStatus,
    type GpuVendor,
    type GpuWorkload
  } from '$lib/gpu-data';

  type GpuSegment = 'مصرفی' | 'حرفه‌ای' | 'مرکز داده' | 'مقیاس رک';
  type Precision = 'fp4' | 'fp8' | 'bf16' | 'fp16' | 'fp32' | 'fp64' | 'int8' | 'int4';
  type SortKey = 'model' | 'segment' | 'status' | 'year' | 'architecture' | 'memoryGB' | 'memoryType' | 'bandwidthTBs' | 'powerW' | 'software' | 'formFactor' | 'interconnect' | 'generalCoreCount' | 'matrixCoreCount' | Precision;
  type SortRule = { key: SortKey; direction: 'asc' | 'desc' };
  type ColumnKey = 'kind' | 'segment' | 'status' | 'memory' | 'bandwidth' | 'power' | 'generalCore' | 'matrixCore' | Precision | 'workloads' | 'architecture' | 'formFactor' | 'hostInterface' | 'interconnect' | 'cooling' | 'software' | 'partitioning';

  $: numbers = new Intl.NumberFormat(locale === 'fa' ? 'fa-IR' : locale === 'es' ? 'es-ES' : 'en-US', { maximumFractionDigits: 1 });
  const vendors: GpuVendor[] = ['NVIDIA', 'AMD', 'Intel', 'Huawei', 'Google', 'AWS', 'Tenstorrent', 'Qualcomm', 'Cerebras', 'Groq'];
  const productKinds: NonNullable<GpuRecord['productKind']>[] = ['کارت', 'ماژول', 'پردازنده', 'سامانه', 'ابر'];
  const segments: GpuSegment[] = ['مصرفی', 'حرفه‌ای', 'مرکز داده', 'مقیاس رک'];
  const statuses: GpuStatus[] = ['current', 'system-only', 'announced', 'legacy', 'unofficial', 'unverified'];
  const statusLabel: Record<GpuStatus, string> = { current: 'نسل جاری', 'system-only': 'فقط سیستم', announced: 'مشخصات اولیه', legacy: 'نسل قبل', unofficial: 'برد اصلاح‌شدهٔ غیررسمی', unverified: 'تأییدنشده' };
  const segmentLabel: Record<GpuClass, GpuSegment> = { consumer: 'مصرفی', workstation: 'حرفه‌ای', datacenter: 'مرکز داده', 'server-pcie': 'مقیاس رک', frontier: 'مقیاس رک' };
  const columnLabel: Record<ColumnKey, string> = {
    kind: 'نوع', segment: 'رده', status: 'وضعیت', memory: 'حافظه', bandwidth: 'پهنای‌باند', power: 'توان',
    generalCore: 'هستهٔ عمومی', matrixCore: 'هسته/موتور ماتریسی', fp4: 'FP4 / MXFP4', fp8: 'FP8', bf16: 'BF16', fp16: 'FP16', fp32: 'FP32', fp64: 'FP64', int8: 'INT8', int4: 'INT4',
    workloads: 'کاربردها', architecture: 'معماری / سال', formFactor: 'فرم‌فکتور', hostInterface: 'رابط میزبان', interconnect: 'اتصال چندشتاب‌دهنده', cooling: 'خنک‌کاری', software: 'پشته', partitioning: 'تقسیم‌پذیری / اشتراک'
  };
  const baseColumns: ColumnKey[] = ['kind', 'segment', 'status', 'memory', 'bandwidth', 'power', 'workloads'];
  const computeColumns: ColumnKey[] = ['generalCore', 'matrixCore', 'fp8', 'fp16', 'fp32', 'fp64'];
  const extendedComputeColumns: ColumnKey[] = ['fp4', 'bf16', 'int8', 'int4'];
  const infraColumns: ColumnKey[] = ['architecture', 'formFactor', 'hostInterface', 'interconnect', 'cooling', 'software', 'partitioning'];
  const sortableColumn: Partial<Record<ColumnKey, SortKey>> = {
    segment: 'segment', status: 'status', memory: 'memoryGB', bandwidth: 'bandwidthTBs', power: 'powerW',
    generalCore: 'generalCoreCount', matrixCore: 'matrixCoreCount', fp4: 'fp4', fp8: 'fp8', bf16: 'bf16', fp16: 'fp16', fp32: 'fp32', fp64: 'fp64', int8: 'int8', int4: 'int4',
    architecture: 'architecture', formFactor: 'formFactor', interconnect: 'interconnect', software: 'software'
  };
  const columnUnit: Partial<Record<ColumnKey, string>> = {
    memory: 'GB', bandwidth: 'TB/s', power: 'W', fp4: 'TFLOPS', fp8: 'TFLOPS', bf16: 'TFLOPS', fp16: 'TFLOPS', fp32: 'TFLOPS', fp64: 'TFLOPS', int8: 'TOPS', int4: 'TOPS'
  };

  let query = '';
  let selectedVendors: GpuVendor[] = [];
  let selectedKinds: NonNullable<GpuRecord['productKind']>[] = [];
  let selectedSegments: GpuSegment[] = [];
  let selectedStatuses: GpuStatus[] = [];
  let useCase: GpuWorkload | '' = '';
  let precision: Precision | '' = '';
  let minMemory = 0;
  let maxPower = 0;
  let preset = 'all';
  let showCompute = false;
  let showExtendedCompute = false;
  let showInfra = false;
  let sorts: SortRule[] = [{ key: 'memoryGB', direction: 'desc' }];
  let compared: string[] = [];
  let expanded: string[] = [];
  let hiddenColumns: ColumnKey[] = [];
  let focusedGpu = '';
  let explorer: HTMLElement;

  async function revealGpu(fragment: string) {
    const id = fragment.startsWith('#gpu-') ? fragment.slice(5) : '';
    if (!gpuRecords.some(gpu => gpu.id === id)) return;
    // A direct link must also work when the reader has filtered this card out.
    query = ''; selectedVendors = []; selectedKinds = []; selectedSegments = []; selectedStatuses = [];
    useCase = ''; precision = ''; minMemory = 0; maxPower = 0; preset = 'all';
    focusedGpu = id;
    await tick();
    const row = document.getElementById(`gpu-${id}`);
    if (!row || !explorer.contains(row)) return;
    row.querySelector<HTMLElement>('.model')?.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
    row.querySelector<HTMLButtonElement>('.detail-cell button')?.focus({ preventScroll: true });
  }
  onMount(() => {
    const requestedMemory = Number(new URLSearchParams(location.search).get("gpu-min-memory"));
    if (Number.isFinite(requestedMemory) && requestedMemory > 0 && requestedMemory <= 100000) { minMemory = requestedMemory; preset = "custom"; }
    const fromHash = () => { void revealGpu(location.hash); };
    const repeatLink = (event: MouseEvent) => {
      const anchor = event.target instanceof Element ? event.target.closest('a') : null;
      if (anchor?.getAttribute('href') === location.hash) fromHash();
    };
    fromHash();
    window.addEventListener('hashchange', fromHash);
    document.addEventListener('click', repeatLink);
    return () => {
      window.removeEventListener('hashchange', fromHash);
      document.removeEventListener('click', repeatLink);
    };
  });

  const toggle = <T,>(items: T[], value: T) => items.includes(value) ? items.filter((item) => item !== value) : [...items, value];
  const format = (value: number | null, suffix = '') => value == null ? '—' : `${numbers.format(value)}${suffix}`;
  const brandLogo = (gpu: GpuRecord) => `/images/brands/${gpu.vendor.toLowerCase()}.svg`;
  const brandName = (gpu: GpuRecord) => gpu.vendor === 'AMD' && gpu.model.includes('Instinct') ? 'INSTINCT' : gpu.vendor;
  const hideColumn = (key: ColumnKey) => { if (!hiddenColumns.includes(key)) hiddenColumns = [...hiddenColumns, key]; };
  const restoreColumn = (key: ColumnKey) => { hiddenColumns = hiddenColumns.filter((item) => item !== key); };
  const showAllColumns = () => { hiddenColumns = []; showCompute = true; showExtendedCompute = true; showInfra = true; };
  const disclosureLabel = {
    published: 'رسمی', derived: 'استخراج از سامانه', 'supplier-claimed': 'اعلام فروشنده', 'not-published': 'سازنده منتشر نکرده',
    'not-supported': 'پشتیبانی نمی‌شود', 'not-applicable': 'قابل‌اعمال نیست'
  } as const;

  const productKind = (gpu: GpuRecord) => gpu.productKind ?? (gpu.formFactor.includes('PCIe') ? 'کارت' : gpu.gpuClass === 'frontier' ? 'ماژول' : 'پردازنده');
  const disclosureText = (gpu: GpuRecord, key: keyof NonNullable<GpuRecord['disclosure']>) => disclosureLabel[gpu.disclosure?.[key] ?? 'not-published'];
  const baseDisclosureText = (gpu: GpuRecord, key: keyof NonNullable<GpuRecord['dataDisclosure']>) => disclosureLabel[gpu.dataDisclosure?.[key] ?? 'published'];
  const scalarText = (gpu: GpuRecord, key: 'generalCoreCount' | 'matrixCoreCount' | 'fp32' | 'fp64') => {
    const value = gpu[key];
    return value == null ? disclosureText(gpu, key) : format(value);
  };
  const rateText = (gpu: GpuRecord, key: 'fp4' | 'fp8' | 'bf16' | 'fp16' | 'int8' | 'int4') => {
    const rate = gpu[key];
    return rate?.dense == null ? disclosureText(gpu, key) : format(rate.dense);
  };
  const measuredText = (gpu: GpuRecord, key: 'memoryGB' | 'bandwidthTBs' | 'powerW') => {
    const value = gpu[key];
    if (gpu.dataDisclosure?.[key] && !['published', 'derived', 'supplier-claimed'].includes(gpu.dataDisclosure[key] ?? 'published')) return baseDisclosureText(gpu, key);
    return value == null ? disclosureLabel['not-published'] : format(value);
  };
  const measuredWithUnit = (gpu: GpuRecord, key: 'memoryGB' | 'bandwidthTBs' | 'powerW', unit: string) => {
    const text = measuredText(gpu, key);
    const state = gpu.dataDisclosure?.[key] ?? 'published';
    return typeof gpu[key] === 'number' && (state === 'published' || state === 'derived' || state === 'supplier-claimed') ? `${text} ${unit}` : text;
  };
  const fullRateText = (gpu: GpuRecord, key: 'fp4' | 'fp8' | 'bf16' | 'fp16' | 'int8' | 'int4') => {
    const rate = gpu[key];
    if (rate?.dense == null) return disclosureText(gpu, key);
    return `${format(rate.dense)} ${t('dense')}${rate.sparse != null ? ` / ${format(rate.sparse)} ${t('sparse')}` : ''}`;
  };
  const coreText = (gpu: GpuRecord, key: 'generalCoreCount' | 'matrixCoreCount', label: string) => `${t(scalarText(gpu, key))} — ${t(label)}`;

  const specGroups = ['تراشه', 'محاسبات', 'حافظه', 'ارتباط و شبکه', 'توان و مکانیک', 'نرم‌افزار و مجازی‌سازی', 'رسانه', 'عرضه و منبع'] as const;
  function fullSpecs(gpu: GpuRecord) {
    return [
      { group: 'تراشه', label: 'سازنده', value: gpu.vendor },
      { group: 'تراشه', label: 'مدل', value: gpu.model },
      { group: 'تراشه', label: 'نوع محصول', value: productKind(gpu) },
      { group: 'تراشه', label: 'معماری', value: gpu.architecture },
      { group: 'تراشه', label: 'سال معرفی', value: String(gpu.year) },
      { group: 'تراشه', label: 'هستهٔ عمومی', value: coreText(gpu, 'generalCoreCount', gpu.generalCoreLabel) },
      { group: 'تراشه', label: 'هسته/موتور ماتریسی', value: coreText(gpu, 'matrixCoreCount', gpu.matrixCoreLabel) },
      { group: 'محاسبات', label: 'FP4 / MXFP4', value: fullRateText(gpu, 'fp4') },
      { group: 'محاسبات', label: 'FP8', value: fullRateText(gpu, 'fp8') },
      { group: 'محاسبات', label: 'BF16', value: fullRateText(gpu, 'bf16') },
      { group: 'محاسبات', label: 'FP16', value: fullRateText(gpu, 'fp16') },
      { group: 'محاسبات', label: 'FP32 برداری', value: scalarText(gpu, 'fp32') },
      { group: 'محاسبات', label: 'FP64 برداری', value: scalarText(gpu, 'fp64') },
      { group: 'محاسبات', label: 'INT8', value: fullRateText(gpu, 'int8') },
      { group: 'محاسبات', label: 'INT4', value: fullRateText(gpu, 'int4') },
      { group: 'محاسبات', label: 'تعریف و مبنای محاسبات', value: gpu.computeFootnote ?? gpu.compute },
      { group: 'حافظه', label: 'ظرفیت', value: gpu.memoryDisplay ? `${gpu.memoryDisplay} GB` : measuredWithUnit(gpu, 'memoryGB', 'GB') },
      { group: 'حافظه', label: 'نوع / ECC', value: gpu.memoryType },
      { group: 'حافظه', label: 'پهنای‌باند', value: measuredWithUnit(gpu, 'bandwidthTBs', 'TB/s') },
      { group: 'ارتباط و شبکه', label: 'رابط میزبان', value: gpu.hostInterface },
      { group: 'ارتباط و شبکه', label: 'اتصال شتاب‌دهنده‌ها', value: gpu.interconnect },
      { group: 'توان و مکانیک', label: 'توان', value: measuredWithUnit(gpu, 'powerW', 'W') },
      { group: 'توان و مکانیک', label: 'فرم‌فکتور', value: gpu.formFactor },
      { group: 'توان و مکانیک', label: 'خنک‌کاری', value: gpu.cooling },
      { group: 'نرم‌افزار و مجازی‌سازی', label: 'پشته', value: gpu.software },
      { group: 'نرم‌افزار و مجازی‌سازی', label: 'تقسیم‌پذیری / مجازی‌سازی بومی سازنده', value: gpu.partitioning },
      ...(gpu.sharedService ? [{ group: 'نرم‌افزار و مجازی‌سازی', label: 'ارائهٔ اشتراکی روی سکوی دماوند', value: gpu.sharedService }] : []),
      { group: 'عرضه و منبع', label: 'کاربردهای ثبت‌شده', value: gpu.workloads.map(t).join(locale === 'fa' ? '، ' : ', ') },
      { group: 'عرضه و منبع', label: 'مناسب برای', value: gpu.bestFit },
      { group: 'عرضه و منبع', label: 'ملاحظهٔ خرید', value: gpu.caution },
      { group: 'عرضه و منبع', label: 'وضعیت', value: statusLabel[gpu.status] },
      { group: 'عرضه و منبع', label: 'سطح منبع', value: gpu.sourceTier ?? 'سازنده' },
      { group: 'عرضه و منبع', label: 'منبع', value: gpu.sourceLabel },
      ...(gpu.matrixSourceLabel ? [{ group: 'عرضه و منبع', label: 'منبع تکمیلی Matrix Performance', value: gpu.matrixSourceLabel }] : []),
      ...(gpu.extraSpecs ?? [])
    ];
  }
  const specsFor = (gpu: GpuRecord, group: typeof specGroups[number]) => fullSpecs(gpu).filter((item) => item.group === group);

  function reset() {
    query = ''; selectedVendors = []; selectedKinds = []; selectedSegments = []; selectedStatuses = [];
    useCase = ''; precision = ''; minMemory = 0; maxPower = 0; preset = 'all';
    showCompute = false; showExtendedCompute = false; showInfra = false; hiddenColumns = [];
    sorts = [{ key: 'memoryGB', direction: 'desc' }]; compared = []; expanded = [];
  }

  function usePreset(value: string) {
    reset(); preset = value;
    if (value === 'current') selectedStatuses = ['current', 'system-only'];
    if (value === 'local') { selectedSegments = ['مصرفی', 'حرفه‌ای']; useCase = 'هوش مصنوعی محلی'; minMemory = 24; }
    if (value === 'efficient') { useCase = 'استنتاج سازمانی'; maxPower = 200; }
    if (value === 'enterprise') useCase = 'استنتاج سازمانی';
    if (value === 'frontier') selectedSegments = ['مقیاس رک'];
  }

  function toggleSort(key: SortKey) {
    const rule = sorts.find((item) => item.key === key);
    if (!rule) { sorts = [...sorts, { key, direction: 'desc' }].slice(-3) as SortRule[]; return; }
    if (rule.direction === 'desc') sorts = sorts.map((item): SortRule => item.key === key ? { ...item, direction: 'asc' } : item);
    else sorts = sorts.filter((item) => item.key !== key);
  }

  $: sortMarks = new Map(sorts.map((rule, index) => [rule.key, `${numbers.format(index + 1)} ${rule.direction === 'desc' ? '↓' : '↑'}`]));

  function sortMark(key: SortKey, currentSorts: SortRule[]) {
    const index = currentSorts.findIndex((rule) => rule.key === key);
    if (index < 0) return '—';
    return `${numbers.format(index + 1)} ${currentSorts[index].direction === 'desc' ? '↓' : '↑'}`;
  }

  function sortValue(record: GpuRecord, key: SortKey): string | number | null {
    if (key === 'segment') return t(segmentLabel[record.gpuClass]);
    if (record.status === 'unverified' && ['memoryGB', 'bandwidthTBs', 'powerW', 'generalCoreCount', 'matrixCoreCount', 'fp4', 'fp8', 'bf16', 'fp16', 'fp32', 'fp64', 'int8', 'int4'].includes(key)) return null;
    if (['fp4', 'fp8', 'bf16', 'fp16', 'int8', 'int4'].includes(key)) return record[key as 'fp4' | 'fp8' | 'bf16' | 'fp16' | 'int8' | 'int4']?.dense ?? null;
    return record[key as keyof GpuRecord] as string | number | null;
  }

  function compareRows(a: GpuRecord, b: GpuRecord, rule: SortRule) {
    const av = sortValue(a, rule.key);
    const bv = sortValue(b, rule.key);
    if (av == null && bv == null) return 0;
    if (av == null) return 1;
    if (bv == null) return -1;
    const result = typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv), locale);
    return rule.direction === 'asc' ? result : -result;
  }

  function supportsPrecision(gpu: GpuRecord, value: Precision | '') {
    if (!value) return true;
    if (['fp4', 'fp8', 'bf16', 'fp16', 'int8', 'int4'].includes(value)) return gpu[value as 'fp4' | 'fp8' | 'bf16' | 'fp16' | 'int8' | 'int4']?.dense != null;
    return gpu[value as 'fp32' | 'fp64'] != null;
  }

  function toggleCompare(id: string) {
    if (gpuRecords.find((gpu) => gpu.id === id)?.status === 'unverified') return;
    if (compared.includes(id)) compared = compared.filter((item) => item !== id);
    else if (compared.length < 4) compared = [...compared, id];
  }

  function toggleExpanded(id: string) { expanded = toggle(expanded, id); }
  function csvCell(value: string | number | null | undefined) { return `"${t(value).replaceAll('"', '""')}"`; }
  function rateCsv(rate?: GpuComputeRate) { return rate?.dense == null ? '' : `${rate.dense}${rate.sparse != null ? ` / ${rate.sparse}` : ''}`; }

  function exportCsv() {
    const head = ['سازنده','مدل','نوع محصول','رده','وضعیت','سال','معماری','حافظه GB','وضعیت حافظه','نوع حافظه','پهنای‌باند TB/s','وضعیت پهنای‌باند','توان W','وضعیت توان','هسته عمومی','نوع هسته عمومی','هسته ماتریسی','نوع هسته ماتریسی','FP4','FP8','BF16','FP16','FP32','FP64','INT8','INT4','فرم‌فکتور','رابط','خنک‌کاری','ارتباط','نرم‌افزار','مجازی‌سازی بومی','ارائه اشتراکی سکوی دماوند','کاربردها','مناسب برای','ملاحظه','سطح منبع','منبع اصلی','منبع Matrix Performance','تمام مشخصات تکمیلی'];
    const body = visible.map((g) => [g.vendor,g.model,productKind(g),segmentLabel[g.gpuClass],statusLabel[g.status],g.year,g.architecture,g.status === 'unverified' ? null : g.memoryGB,baseDisclosureText(g,'memoryGB'),g.memoryType,g.status === 'unverified' ? null : g.bandwidthTBs,baseDisclosureText(g,'bandwidthTBs'),g.status === 'unverified' ? null : g.powerW,baseDisclosureText(g,'powerW'),g.generalCoreCount,g.generalCoreLabel,g.matrixCoreCount,g.matrixCoreLabel,rateCsv(g.fp4),rateCsv(g.fp8),rateCsv(g.bf16),rateCsv(g.fp16),g.fp32,g.fp64,rateCsv(g.int8),rateCsv(g.int4),g.formFactor,g.hostInterface,g.cooling,g.interconnect,g.software,g.partitioning,g.sharedService ?? '',g.workloads.map(t).join(' | '),g.bestFit,g.caution,g.sourceTier ?? 'سازنده',g.sourceUrl,g.matrixSourceUrl ?? '',(g.extraSpecs ?? []).map((s) => `${t(s.group)} / ${t(s.label)}: ${t(s.value)}${s.basis ? ` [${t(s.basis)}]` : ''}`).join(' | ')]);
    const content = '\ufeff' + [head, ...body].map((row) => row.map(csvCell).join(',')).join('\n');
    const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a'); link.href = url; link.download = `gpu-comparison-${gpuLastReviewed.iso}.csv`; link.click(); URL.revokeObjectURL(url);
  }

  $: needle = query.trim().toLocaleLowerCase(locale);
  $: filtered = gpuRecords.filter((g) => {
    const text = `${g.vendor} ${g.model} ${g.architecture} ${g.memoryType} ${g.software} ${g.formFactor} ${g.compute} ${g.sharedService ?? ''} ${(g.extraSpecs ?? []).map((s) => `${s.label} ${s.value}`).join(' ')}`.toLocaleLowerCase(locale);
    return (g.status !== 'unverified' || selectedStatuses.includes('unverified') || focusedGpu === g.id)
      && (!needle || text.includes(needle))
      && (!selectedVendors.length || selectedVendors.includes(g.vendor))
      && (!selectedKinds.length || selectedKinds.includes(productKind(g)))
      && (!selectedSegments.length || selectedSegments.includes(segmentLabel[g.gpuClass]))
      && (!selectedStatuses.length || selectedStatuses.includes(g.status))
      && (!useCase || g.workloads.includes(useCase))
      && supportsPrecision(g, precision)
      && g.memoryGB >= minMemory
      && (!maxPower || (g.powerW != null && g.powerW <= maxPower));
  });
  $: visible = [...filtered].sort((a, b) => {
    for (const rule of sorts) { const result = compareRows(a, b, rule); if (result) return result; }
    return a.model.localeCompare(b.model, 'en');
  });
  $: comparison = compared.map((id) => gpuRecords.find((g) => g.id === id)).filter(Boolean) as GpuRecord[];
  $: comparisonGroups = specGroups.map((group) => ({
    group,
    rows: Array.from(new Set(comparison.flatMap((gpu) => specsFor(gpu, group).map((spec) => spec.label)))).map((label) => ({
      label,
      values: comparison.map((gpu) => specsFor(gpu, group).filter((spec) => spec.label === label))
    }))
  })).filter((group) => group.rows.length);
  $: maxMemory = Math.max(0, ...visible.filter((g) => g.status !== 'unverified' && g.dataDisclosure?.memoryGB !== 'not-published').map((g) => g.memoryGB));
  $: maxBandwidth = Math.max(0, ...visible.filter((g) => g.status !== 'unverified' && g.dataDisclosure?.bandwidthTBs !== 'not-published').map((g) => g.bandwidthTBs));
  $: lowestPower = visible.filter((g) => g.status !== 'unverified' && g.powerW != null).sort((a,b) => (a.powerW ?? Infinity) - (b.powerW ?? Infinity))[0];
  $: activeColumns = [
    ...baseColumns,
    ...(showCompute ? computeColumns : []),
    ...(showExtendedCompute ? extendedComputeColumns : []),
    ...(showInfra ? infraColumns : [])
  ].filter((column) => !hiddenColumns.includes(column));
  $: totalColumns = 3 + activeColumns.length;
</script>

<LlmHardwareReturn {locale} />

<section class="explorer" bind:this={explorer} dir={locale === 'fa' ? 'rtl' : 'ltr'} aria-labelledby="gpu-table-title">
  <header class="heading">
    <div><small>{t("دانشنامهٔ زندهٔ شتاب‌دهنده‌های هوش مصنوعی")}</small><h2 id="gpu-table-title">{t("انتخاب GPU یک انتخاب ساده نیست. با دانش انتخاب کنیم.")}</h2><p> {t("این جدول انواع مختلف کارت، ماژول، پردازنده و سامانهٔ شتاب‌دهنده مناسب برای هوش مصنوعی را ارایه می‌دهد.")} </p></div>
    <div class="stamp"><span>{t("آخرین بازبینی داده‌ها")}</span><b>{locale === 'fa' ? gpuLastReviewed.fa : gpuLastReviewed.gregorian}</b>{#if locale === 'fa'}<small>{gpuLastReviewed.gregorian}</small>{/if}</div>
  </header>

  <div class="rules"><article><span>{t("۰۱")}</span><b>{t("حافظه تعیین می‌کند مدل جا می‌شود یا نه")}</b></article><article><span>{t("۰۲")}</span><b>{t("پهنای‌باند برای LLM اغلب حیاتی است")}</b></article><article><span>{t("۰۳")}</span><b>{t("هسته و FLOPS فقط روی مبنای هم‌سنخ معنا دارند")}</b></article></div>
  <div class="scope"><b>{t("قاعدهٔ جدول")}</b><span>{t("«نوع محصول» در هر ردیف مشخص می‌کند که با کارت گرافیک، ماژول، پردازنده، سامانه کامل یا سرویس ابری روبه‌رو هستیم. در ستون‌های FP8 و FP16، عدد نخست توان پردازشی عادی و عدد دوم، در صورت درج، توان پردازشی با استفاده از محاسبات تنک (Sparse) است. اعداد FP32 و FP64 نیز توان پردازش عمومی را نشان می‌دهند و مستقیماً با توان محاسبات هوش مصنوعی در واحدهای Tensor/Matrix قابل مقایسه نیستند؛ به همین دلیل، این شاخص‌ها در ستون‌های جداگانه آمده‌اند.")}</span></div>

  <div class="presets" role="navigation" aria-label={t("فیلترهای سریع")}>
    <button aria-pressed={preset === 'all'} class:active={preset === 'all'} on:click={() => usePreset('all')}>{t("همه")}</button><button aria-pressed={preset === 'current'} class:active={preset === 'current'} on:click={() => usePreset('current')}>{t("نسل جاری")}</button><button aria-pressed={preset === 'local'} class:active={preset === 'local'} on:click={() => usePreset('local')}>{t("مدل محلی ۲۴GB+")}</button><button aria-pressed={preset === 'efficient'} class:active={preset === 'efficient'} on:click={() => usePreset('efficient')}>{t("استنتاج تا ۲۰۰ وات")}</button><button aria-pressed={preset === 'enterprise'} class:active={preset === 'enterprise'} on:click={() => usePreset('enterprise')}>{t("استقرار سازمانی")}</button><button aria-pressed={preset === 'frontier'} class:active={preset === 'frontier'} on:click={() => usePreset('frontier')}>{t("مدل‌های مرزی")}</button>
  </div>

  <details class="filters">
    <summary>{t("فیلتر دقیق")} <span>{t(numbers.format(visible.length))} {t("نتیجه")}</span></summary>
    <div class="filter-grid">
      <label class="search"><span>{t("مدل، معماری یا پشته")}</span><input bind:value={query} type="search" placeholder={t("مثلاً H200، Blackwell یا ROCm")} /></label>
      <fieldset><legend>{t("سازنده")}</legend><div class="checks">{#each vendors as item}<label><input type="checkbox" checked={selectedVendors.includes(item)} on:change={() => { selectedVendors = toggle(selectedVendors, item); preset = 'custom'; }} /><span dir="ltr">{t(item)}</span></label>{/each}</div></fieldset>
      <fieldset><legend>{t("نوع محصول")}</legend><div class="checks">{#each productKinds as item}<label><input type="checkbox" checked={selectedKinds.includes(item)} on:change={() => { selectedKinds = toggle(selectedKinds, item); preset = 'custom'; }} /><span>{t(item)}</span></label>{/each}</div></fieldset>
      <fieldset><legend>{t("ردهٔ استقرار")}</legend><div class="checks">{#each segments as item}<label><input type="checkbox" checked={selectedSegments.includes(item)} on:change={() => { selectedSegments = toggle(selectedSegments, item); preset = 'custom'; }} /><span>{t(item)}</span></label>{/each}</div></fieldset>
      <fieldset><legend>{t("وضعیت")}</legend><div class="checks">{#each statuses as item}<label><input type="checkbox" checked={selectedStatuses.includes(item)} on:change={() => { selectedStatuses = toggle(selectedStatuses, item); preset = 'custom'; }} /><span>{t(statusLabel[item])}</span></label>{/each}</div></fieldset>
      <label><span>{t("کاربرد غالب")}</span><select bind:value={useCase} on:change={() => preset = 'custom'}><option value="">{t("همهٔ کاربردها")}</option>{#each gpuWorkloads as item}<option value={item}>{t(item)}</option>{/each}</select></label>
      <label><span>{t("دقت محاسباتی")}</span><select bind:value={precision} on:change={() => preset = 'custom'}><option value="">{t("همهٔ دقت‌ها")}</option><option value="fp4">FP4 / MXFP4</option><option value="fp8">FP8</option><option value="bf16">BF16</option><option value="fp16">FP16</option><option value="fp32">FP32</option><option value="fp64">FP64</option><option value="int8">INT8</option><option value="int4">INT4</option></select></label>
      <label><span>{t("حداقل حافظه")}</span><select bind:value={minMemory} on:change={() => preset = 'custom'}><option value={0}>{t("بدون محدودیت")}</option><option value={16}>{t("۱۶ GB")}</option><option value={24}>{t("۲۴ GB")}</option><option value={48}>{t("۴۸ GB")}</option><option value={80}>{t("۸۰ GB")}</option><option value={128}>{t("۱۲۸ GB")}</option><option value={192}>{t("۱۹۲ GB")}</option><option value={256}>{t("۲۵۶ GB")}</option></select></label>
      <label><span>{t("حداکثر توان")}</span><select bind:value={maxPower} on:change={() => preset = 'custom'}><option value={0}>{t("بدون محدودیت")}</option><option value={100}>{t("۱۰۰ W")}</option><option value={200}>{t("۲۰۰ W")}</option><option value={350}>{t("۳۵۰ W")}</option><option value={600}>{t("۶۰۰ W")}</option><option value={1000}>{t("۱۰۰۰ W")}</option></select></label>
    </div>
    <div class="filter-actions"><button on:click={reset}>{locale === 'fa' ? 'بازنشانی کامل' : locale === 'en' ? 'Reset all' : 'Restablecer todo'}</button><div><span>{t("گروه ستون‌ها:")}</span><label><input type="checkbox" bind:checked={showCompute} /> {t("محاسبات پایه")}</label><label><input type="checkbox" bind:checked={showExtendedCompute} /> {t("دقت‌های تکمیلی")}</label><label><input type="checkbox" bind:checked={showInfra} /> {t("زیرساخت و نرم‌افزار")}</label><button class="show-all" on:click={showAllColumns}>{t("نمایش همهٔ ستون‌ها")}</button></div></div>
  </details>

  <div class="summary" aria-live="polite"><div><small>{t("نتیجه")}</small><b>{t(numbers.format(visible.length))}</b><span>{t("از")} {t(numbers.format(gpuRecords.length))} {locale === 'en' ? 'models' : locale === 'es' ? 'modelos' : t("مدل")}</span></div><div><small>{t("بیشترین حافظه")}</small><b>{t(format(maxMemory))}</b><span>GB</span></div><div><small>{t("بیشترین پهنای‌باند")}</small><b>{t(format(maxBandwidth))}</b><span>{t("TB/s؛ با حفظ نوع حافظه")}</span></div><div><small>{t("کم‌مصرف‌ترین")}</small><b>{t(lowestPower ? format(lowestPower.powerW) : 'ثبت نشده')}</b><span>{t(lowestPower?.model ?? 'توان رسمی در این فیلتر وجود ندارد')}</span></div></div>

  {#if comparison.length}
    <section class="compare">
      <header><div><small>{t("مقایسهٔ کامل رو در رو")}</small><b>{t(numbers.format(comparison.length))} {t("از ۴ مدل؛ همهٔ مشخصات ثبت‌شده")}</b></div><button type="button" on:click={() => compared = []}>{t("حذف همه")}</button></header>
      <div class="compare-shell" role="region" aria-label={t("مقایسهٔ کامل مشخصات شتاب‌دهنده‌های انتخاب‌شده")}>
        <table class="compare-matrix">
          <thead><tr><th class="compare-label">{t("مشخصه")}</th>{#each comparison as gpu}<th><button class="remove" type="button" aria-label={`${t("حذف")} ${gpu.model}`} on:click={() => toggleCompare(gpu.id)}>×</button><div class="brand-mark"><img {...imageAttributes(brandLogo(gpu), '(min-width: 1200px) 740px, calc(100vw - 32px)')} alt="" /><span>{t(brandName(gpu))}</span></div><b dir="ltr">{t(gpu.model)}</b><a href={gpu.sourceUrl} target="_blank" rel="noreferrer">{t("منبع اصلی ↗")}</a></th>{/each}</tr></thead>
          <tbody>{#each comparisonGroups as group}<tr class="compare-group"><th colspan={comparison.length + 1}>{t(group.group)}</th></tr>{#each group.rows as row}<tr><th class="compare-label">{t(row.label)}</th>{#each row.values as specs}<td>{#if specs.length}{#each specs as spec, index}{#if index}<hr />{/if}<span>{t(spec.value)}</span>{#if 'basis' in spec && spec.basis}<small>{t(spec.basis)}</small>{/if}{/each}{:else}<span class="not-recorded">{t("ثبت نشده")}</span>{/if}</td>{/each}</tr>{/each}{/each}</tbody>
        </table>
      </div>
    </section>
  {/if}

  <div class="toolbar"><div class="toolbar-copy"><p>{t("عنوان هر ستون را بزنید: نزولی، صعودی، خاموش. علامت — یعنی ستون در مرتب‌سازی دخیل نیست؛ ↑ و ↓ جهت و عدد کنار آن اولویت مرتب‌سازی چندمعیاره را نشان می‌دهد.")}</p>{#if hiddenColumns.length}<div class="hidden-columns"><span>{t("ستون‌های پنهان:")}</span>{#each hiddenColumns as key}<button on:click={() => restoreColumn(key)}>+ {t(columnLabel[key])}</button>{/each}<button class="restore-all" on:click={showAllColumns}>{t("بازگردانی همه")}</button></div>{/if}</div><div><button on:click={() => sorts = []}>{t("حذف مرتب‌سازی")}</button><button class="export" on:click={exportCsv}>{t("دریافت CSV کامل")}</button></div></div>

  <!-- svelte-ignore a11y_no_noninteractive_tabindex (Scrollable data region needs keyboard focus for horizontal navigation.) -->
  <div class="table-shell" role="region" tabindex="0" aria-label={t("جدول مقایسه GPU؛ افقی پیمایش کنید")}>
    <table><thead><tr>
      <th class="pick">{t("مقایسه")}</th>
      <th class="detail-head">{t("جزئیات")}</th>
      <th class="model"><button class="sort-button" class:active={sortMarks.has('model')} on:click={() => toggleSort('model')}>{t("مدل")} <i>{t(sortMark('model', sorts))}</i></button></th>
      {#each activeColumns as column}
        {@const sortKey = sortableColumn[column]}
        <th class="hideable" class:cores={column === 'generalCore' || column === 'matrixCore'} class:precision={['fp4','fp8','bf16','fp16','int8','int4'].includes(column)}>
          <div class="th-inner">
            {#if sortKey}<button class="sort-button" class:active={sortMarks.has(sortKey)} type="button" on:click={() => toggleSort(sortKey)}>{t(columnLabel[column])} {#if columnUnit[column]}<small>{t(columnUnit[column])}</small>{/if}<i>{t(sortMark(sortKey, sorts))}</i></button>{:else}<span>{t(columnLabel[column])}</span>{/if}
            <button class="hide-column" type="button" on:click|stopPropagation={() => hideColumn(column)} aria-label={`${t("پنهان‌کردن ستون")} ${t(columnLabel[column])}`}>×</button>
          </div>
        </th>
      {/each}
    </tr></thead><tbody>
      {#each visible as gpu}
        <tr id={`gpu-${gpu.id}`} data-preserve-reading-fragment class:linked-row={focusedGpu === gpu.id} class:roadmap={gpu.status === 'announced'} class:selected={compared.includes(gpu.id)}>
          <td class="pick"><input type="checkbox" checked={compared.includes(gpu.id)} disabled={gpu.status === 'unverified' || (!compared.includes(gpu.id) && compared.length >= 4)} on:change={() => toggleCompare(gpu.id)} aria-label={`${t("مقایسه")} ${gpu.model}`} /></td>
          <td class="detail-cell"><button class:open={expanded.includes(gpu.id)} on:click={() => toggleExpanded(gpu.id)} aria-label={`${t("جزئیات")} ${gpu.model}`} aria-expanded={expanded.includes(gpu.id)}>⌄</button></td>
          <td class="model"><div class="model-cell"><div class="brand-mark"><img {...imageAttributes(brandLogo(gpu), '(min-width: 1200px) 740px, calc(100vw - 32px)')} alt="" /><span>{t(brandName(gpu))}</span></div><b dir="ltr">{t(gpu.model)}</b><small class:preliminary={gpu.status === 'announced' || gpu.status === 'unofficial'}>{t(statusLabel[gpu.status])}</small><a href={gpu.sourceUrl} target="_blank" rel="noreferrer">{t(gpu.status === 'unofficial' ? 'نمونهٔ فروشنده ↗' : gpu.status === 'unverified' ? 'ارجاع ناکافی ↗' : 'منبع رسمی ↗')}</a></div></td>
          {#each activeColumns as column}
            {#if column === 'kind'}<td><span class="kind">{t(productKind(gpu))}</span></td>
            {:else if column === 'segment'}<td><span class="segment">{t(segmentLabel[gpu.gpuClass])}</span></td>
            {:else if column === 'status'}<td class="text"><b>{t(statusLabel[gpu.status])}</b><small>{t(gpu.sourceTier ?? 'سازنده')}</small></td>
            {:else if column === 'memory'}<td class="num"><b>{t(gpu.memoryDisplay ?? measuredText(gpu, 'memoryGB'))}</b><small>{t(gpu.memoryType.replace(' ECC',''))}</small></td>
            {:else if column === 'bandwidth'}<td class="num"><b>{t(measuredText(gpu, 'bandwidthTBs'))}</b><small>{t(gpu.dataDisclosure?.bandwidthTBs === 'not-published' ? 'مقدار عمومی ندارد' : 'TB/s')}</small></td>
            {:else if column === 'power'}<td class="num"><b>{t(measuredText(gpu, 'powerW'))}</b><small>{t(gpu.dataDisclosure?.powerW === 'not-published' || gpu.powerW == null ? 'مقدار مستقل ندارد' : 'W')}</small></td>
            {:else if column === 'generalCore'}<td class="core-cell"><b>{t(scalarText(gpu, 'generalCoreCount'))}</b><small>{t(gpu.generalCoreLabel)}</small></td>
            {:else if column === 'matrixCore'}<td class="core-cell"><b>{t(scalarText(gpu, 'matrixCoreCount'))}</b><small>{t(gpu.matrixCoreLabel)}</small></td>
            {:else if column === 'fp8'}<td class="rate"><b>{t(rateText(gpu, 'fp8'))}</b>{#if gpu.fp8.dense != null}<small>{t("dense")}</small>{/if}{#if gpu.fp8.sparse != null}<span>{t(format(gpu.fp8.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'fp16'}<td class="rate"><b>{t(rateText(gpu, 'fp16'))}</b>{#if gpu.fp16.dense != null}<small>{t("dense")}</small>{/if}{#if gpu.fp16.sparse != null}<span>{t(format(gpu.fp16.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'fp32'}<td class="num"><b>{t(scalarText(gpu, 'fp32'))}</b><small>{t(gpu.fp32 == null ? disclosureText(gpu, 'fp32') : 'vector')}</small></td>
            {:else if column === 'fp64'}<td class="num"><b>{t(scalarText(gpu, 'fp64'))}</b><small>{t(gpu.fp64 == null ? disclosureText(gpu, 'fp64') : 'vector')}</small></td>
            {:else if column === 'fp4'}<td class="rate"><b>{t(rateText(gpu, 'fp4'))}</b>{#if gpu.fp4?.dense != null}<small>{t("dense / قالب سازنده")}</small>{/if}{#if gpu.fp4?.sparse != null}<span>{t(format(gpu.fp4.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'bf16'}<td class="rate"><b>{t(rateText(gpu, 'bf16'))}</b>{#if gpu.bf16?.dense != null}<small>{t("dense")}</small>{/if}{#if gpu.bf16?.sparse != null}<span>{t(format(gpu.bf16.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'int8'}<td class="rate"><b>{t(rateText(gpu, 'int8'))}</b>{#if gpu.int8?.dense != null}<small>{t("dense")}</small>{/if}{#if gpu.int8?.sparse != null}<span>{t(format(gpu.int8.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'int4'}<td class="rate"><b>{t(rateText(gpu, 'int4'))}</b>{#if gpu.int4?.dense != null}<small>{t("dense")}</small>{/if}{#if gpu.int4?.sparse != null}<span>{t(format(gpu.int4.sparse))} {t("sparse")}</span>{/if}</td>
            {:else if column === 'workloads'}<td class="uses">{#each gpu.workloads as item}<span>{t(item)}</span>{/each}</td>
            {:else if column === 'architecture'}<td class="text"><b>{t(gpu.architecture)}</b><small>{t(numbers.format(gpu.year))}</small></td>
            {:else if column === 'formFactor'}<td class="text">{t(gpu.formFactor)}</td>
            {:else if column === 'hostInterface'}<td class="text">{t(gpu.hostInterface)}</td>
            {:else if column === 'interconnect'}<td class="text">{t(gpu.interconnect)}</td>
            {:else if column === 'cooling'}<td class="text">{t(gpu.cooling)}</td>
            {:else if column === 'software'}<td class="text" dir="ltr">{t(gpu.software)}</td>
            {:else if column === 'partitioning'}<td class="text"><b>{t(gpu.partitioning)}</b>{#if gpu.sharedService}<small class="damavand">{t(gpu.sharedService)}</small>{/if}</td>
            {/if}
          {/each}
        </tr>
        {#if expanded.includes(gpu.id)}<tr class="detail-row"><td colspan={totalColumns}><div class="detail-wrap"><div class="detail-summary"><article><small>{t("مناسب برای")}</small><p>{t(gpu.bestFit)}</p></article><article class="caution"><small>{t("ملاحظهٔ خرید")}</small><p>{t(gpu.caution)}</p></article><article><small>{t("تعریف محاسبات")}</small><p>{t(gpu.computeFootnote ?? gpu.compute)}</p></article><article><small>{t("اصل داده")}</small><p>{t("«اعلام‌نشده» با صفر یا عدم پشتیبانی یکی نیست. اعداد استخراج‌شده از سامانه یا محاسبهٔ مستقل صریحاً با منبع نمایش داده می‌شوند.")}</p></article></div><div class="spec-groups">{#each specGroups as group}{#if specsFor(gpu, group).length}<section><h4>{t(group)}</h4><dl>{#each specsFor(gpu, group) as spec}<div><dt>{t(spec.label)}</dt><dd>{t(spec.value)}{#if 'basis' in spec && spec.basis}<small class:derived={spec.basis === 'استخراج‌شده از سامانه'}>{t(spec.basis)}</small>{/if}</dd></div>{/each}</dl></section>{/if}{/each}</div><div class="detail-sources"><a class="detail-source" href={gpu.sourceUrl} target="_blank" rel="noreferrer">{t(gpu.sourceLabel)} {t("— منبع اصلی ↗")}</a>{#if gpu.matrixSourceUrl}<a class="detail-source secondary" href={gpu.matrixSourceUrl} target="_blank" rel="noreferrer">{t(gpu.matrixSourceLabel)} — {t("Matrix Performance")} ↗</a>{/if}</div></div></td></tr>{/if}
      {:else}<tr class="empty"><td colspan={totalColumns}>{t("با این ترکیب فیلتر، مدلی پیدا نشد. محدودیت حافظه، توان، دقت یا کاربرد را تغییر دهید.")}</td></tr>{/each}
    </tbody></table>
  </div>

</section>

<style>
  tr.linked-row td{background:var(--soft);box-shadow:inset 0 2px var(--teal),inset 0 -2px var(--teal)}
  tr[id]{scroll-margin-top:100px}
  .table-shell{scroll-margin-top:110px}
  .explorer{min-width:0;margin-top:0;border-top:1px solid var(--line);padding-top:34px}.heading{display:grid;grid-template-columns:minmax(0,1fr) 190px;gap:38px}.heading>div>small{color:var(--teal);font-size:12px;font-weight:800}.heading h2{margin:7px 0 10px;font-size:clamp(28px,3vw,38px);line-height:1.45;letter-spacing:-1px}.heading p{max-width:1050px;margin:0;color:var(--muted);font-size:14px;line-height:2}.stamp{border:1px solid var(--line);border-top:3px solid var(--teal);padding:15px;display:grid;align-content:center;gap:4px}.stamp span,.stamp small{color:var(--muted);font-size:11px}.stamp b{font-size:16px}.rules{margin:20px 0 0;display:grid;grid-template-columns:repeat(3,1fr);border:1px solid var(--line)}.rules article{min-height:64px;padding:12px 14px;display:grid;grid-template-columns:28px 1fr;gap:7px;align-items:center}.rules article+article{border-inline-start:1px solid var(--line)}.rules span{color:var(--teal);font-size:13px}.rules b{font-size:13px;line-height:1.7}.scope{box-sizing:border-box;padding:12px 16px;display:grid;grid-template-columns:110px 1fr;gap:14px;background:color-mix(in srgb,var(--teal) 5%,var(--paper));border:1px solid color-mix(in srgb,var(--teal) 35%,var(--line));border-top:0}.scope b{color:var(--teal);font-size:12px}.scope span{color:var(--muted);font-size:12px;line-height:1.85}
  .presets{display:flex;gap:7px;overflow-x:auto;padding:17px 0 9px}.presets button,.filter-actions button,.toolbar button,.compare button{border:1px solid var(--line);background:var(--paper);color:var(--muted);font:inherit;cursor:pointer}.presets button{flex:0 0 auto;border-radius:99px;padding:7px 13px;font-size:12px}.presets button:hover,.presets button.active{border-color:var(--teal);color:var(--teal);background:color-mix(in srgb,var(--teal) 7%,var(--paper))}
  .filters{border:1px solid var(--line);background:color-mix(in srgb,var(--paper) 94%,var(--soft))}.filters summary{display:flex;justify-content:space-between;padding:12px 15px;font-size:14px;font-weight:800;cursor:pointer}.filters summary span{color:var(--teal);font-weight:600}.filter-grid{padding:14px 15px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px;border-top:1px solid var(--line)}.filter-grid label,.filter-grid fieldset{min-width:0;margin:0;padding:0;border:0}.filter-grid label>span,.filter-grid legend{display:block;margin-bottom:5px;color:var(--muted);font-size:12px}.filter-grid input[type=search],.filter-grid select{box-sizing:border-box;width:100%;height:38px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);padding:0 10px;font:inherit;font-size:13px}.search{grid-column:auto}.checks{display:flex;flex-wrap:wrap;gap:5px}.checks label{position:relative}.checks input{position:absolute;opacity:0}.checks label span{display:block;margin:0;border:1px solid var(--line);border-radius:5px;padding:6px 9px;color:var(--muted);font-size:11px;cursor:pointer}.checks input:checked+span{border-color:var(--teal);color:var(--teal);background:color-mix(in srgb,var(--teal) 8%,var(--paper))}.filter-actions{display:flex;justify-content:space-between;align-items:center;padding:10px 15px;border-top:1px solid var(--line)}.filter-actions>button{border:0;color:var(--teal);font-size:12px}.filter-actions>div{display:flex;align-items:center;flex-wrap:wrap;gap:14px}.filter-actions>div>span{color:var(--muted);font-size:11px}.filter-actions label{display:flex;align-items:center;gap:7px;color:var(--muted);font-size:12px}.filter-actions .show-all{border:1px solid var(--teal);border-radius:99px;padding:4px 9px;color:var(--teal);font-size:11px}
  .summary{margin:16px 0;display:grid;grid-template-columns:repeat(4,1fr);border:1px solid var(--line)}.summary>div{padding:11px 14px;display:grid;grid-template-columns:auto 1fr;gap:2px 9px;align-items:baseline}.summary>div+div{border-inline-start:1px solid var(--line)}.summary small{color:var(--muted);font-size:12px}.summary b{justify-self:end;color:var(--teal);font-size:21px}.summary span{grid-column:1/-1;color:var(--muted);font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .compare{margin:16px 0;border:1px solid color-mix(in srgb,var(--teal) 45%,var(--line));background:color-mix(in srgb,var(--teal) 4%,var(--paper))}.compare>header{padding:10px 14px;display:flex;justify-content:space-between;border-bottom:1px solid var(--line)}.compare header div{display:flex;gap:8px}.compare header small{color:var(--teal);font-size:11px}.compare header b{font-size:13px}.compare header button{border:0;font-size:11px}.compare>.compare-shell{display:block;max-height:72vh;overflow:auto}.compare-matrix{width:100%;min-width:max-content;border-collapse:separate;border-spacing:0;table-layout:auto}.compare-matrix th,.compare-matrix td{box-sizing:border-box;min-width:240px;max-width:360px;height:auto;padding:10px 12px;border-inline-end:1px solid var(--line);border-bottom:1px solid var(--line);background:var(--paper);color:var(--ink);text-align:start;vertical-align:top;white-space:normal}.compare-matrix thead th{position:sticky;top:0;z-index:3;height:92px;background:var(--navy);color:#d7e7e5}.compare-matrix thead th:not(.compare-label){position:sticky}.compare-matrix thead th>b{display:block;margin-top:8px;font-size:13px;text-align:left}.compare-matrix thead th>a{display:block;margin-top:5px;color:#78d6cd;font-size:9px}.compare-matrix .compare-label{position:sticky;inset-inline-start:0;z-index:2;min-width:180px;width:180px;max-width:180px;color:var(--muted);font-size:11px}.compare-matrix thead .compare-label{z-index:5;display:grid;align-content:center;color:#d7e7e5}.compare-matrix tbody td{font-size:11px;line-height:1.75}.compare-matrix tbody td span{display:block}.compare-matrix tbody td small{display:block;margin-top:3px;color:#b77718;font-size:9px}.compare-matrix tbody td hr{margin:7px 0;border:0;border-top:1px dashed var(--line)}.compare-matrix .not-recorded{color:var(--muted)}.compare-matrix .compare-group th{position:relative;right:auto;z-index:1;min-width:0;width:auto;max-width:none;padding:7px 12px;background:color-mix(in srgb,var(--teal) 12%,var(--paper));color:var(--teal);font-size:11px}.remove{position:absolute;inset-inline-end:8px;top:8px;width:24px;height:24px;border-radius:50%}
  .brand-mark{display:flex;align-items:center;gap:7px;width:max-content;direction:ltr}.brand-mark img{width:26px;height:26px;object-fit:contain}.brand-mark span{font:800 10px/1.1 Arial,sans-serif;letter-spacing:.7px;color:var(--muted)}.kind{display:inline-flex;border:1px solid var(--line);border-radius:99px;padding:3px 8px;color:var(--ink);font-size:10px;white-space:nowrap}
  .toolbar{display:flex;justify-content:space-between;align-items:flex-start;gap:18px;margin:14px 0 8px}.toolbar-copy{display:grid;gap:7px}.toolbar p{max-width:760px;margin:0;color:var(--muted);font-size:12px;line-height:1.8}.toolbar>div:last-child{display:flex;gap:6px;flex:0 0 auto}.toolbar button{padding:7px 10px;font-size:11px}.toolbar .export{border-color:var(--teal);color:var(--teal)}.hidden-columns{display:flex;flex-wrap:wrap;align-items:center;gap:5px}.hidden-columns span{color:var(--muted);font-size:11px}.hidden-columns button{border-radius:99px;padding:4px 8px;color:var(--teal);font-size:10px}.hidden-columns .restore-all{border-color:var(--teal)}
  .table-shell{max-height:78vh;overflow:auto;border:1px solid var(--line);background:var(--paper)}table{width:max-content;min-width:100%;border-collapse:separate;border-spacing:0;font-size:13px}th,td{box-sizing:border-box;min-width:94px;max-width:210px;border-inline-end:1px solid var(--line);border-bottom:1px solid var(--line);padding:9px 8px;text-align:start;vertical-align:middle}th{position:sticky;top:0;z-index:4;height:52px;background:var(--navy);color:#d7e7e5;font-size:12px;white-space:nowrap}.th-inner{display:flex;align-items:center;justify-content:space-between;gap:6px}.sort-button{display:flex;align-items:center;gap:5px;min-width:0;flex:1;border:0;background:transparent;color:inherit;padding:0;font:inherit;cursor:pointer}.sort-button.active{color:var(--teal);font-weight:700}.sort-button.active i{color:var(--teal)}.hide-column{display:grid;place-items:center;flex:0 0 auto;width:19px;height:19px;border:1px solid rgba(255,255,255,.2);border-radius:50%;background:transparent;color:#91aaa7;padding:0;font:700 13px/1 Arial,sans-serif;cursor:pointer}.hide-column:hover,.hide-column:focus-visible{border-color:#78d6cd;color:#78d6cd}.sort-button i{min-width:20px;color:#78d6cd;font-style:normal;font-size:10px;text-align:center}.sort-button small{color:#91aaa7;font-size:10px}td{height:66px;background:var(--paper)}tr:hover td{background:color-mix(in srgb,var(--teal) 5%,var(--paper))}tr.selected td{background:color-mix(in srgb,var(--teal) 9%,var(--paper))}tr.roadmap td{background-image:linear-gradient(135deg,transparent 0 48%,color-mix(in srgb,var(--teal) 4%,transparent) 48% 52%,transparent 52%);background-size:9px 9px}.pick{position:sticky;inset-inline-start:0;z-index:7;min-width:54px;width:54px;max-width:54px;text-align:center;background:var(--paper)}th.pick{z-index:10;background:var(--navy)}.pick input{width:15px;height:15px;accent-color:var(--teal)}.detail-head,.detail-cell{position:sticky;inset-inline-start:54px;z-index:7;min-width:62px;width:62px;max-width:62px;text-align:center;background:var(--paper)}th.detail-head{z-index:10;background:var(--navy)}.model{position:sticky;inset-inline-start:116px;z-index:7;min-width:195px;max-width:195px;background:var(--paper);box-shadow:-8px 0 14px rgba(0,0,0,.06)}th.model{z-index:10;background:var(--navy)}.model-cell{display:grid;grid-template-columns:auto 1fr;gap:4px 8px;align-items:center}.model-cell b{grid-column:1/-1;font-size:14px;text-align:left}.model-cell>small{font-size:10px;color:var(--muted)}.model-cell>small.preliminary{color:#b77718}.model-cell a{justify-self:end;color:var(--teal);font-size:10px}.segment{color:var(--muted);font-size:11px}.num{text-align:center;direction:ltr}.num b,.core-cell b,.rate b{display:block;color:var(--ink);font-size:14px;line-height:1.35}.num b:only-child,.core-cell b:only-child,.rate b:only-child{font-size:11px;color:var(--muted)}.num small,.core-cell small,.rate small,.text small{display:block;margin-top:2px;color:var(--muted);font-size:10px}.text{color:var(--muted);font-size:11px;line-height:1.65}.text b{color:var(--ink)}.text small.damavand{margin-top:5px;color:var(--teal);line-height:1.55}.uses{min-width:165px}.uses span{display:inline-block;margin:2px;border:1px solid var(--line);border-radius:99px;padding:3px 7px;color:var(--muted);font-size:10px;white-space:nowrap}.cores{min-width:135px}.precision{min-width:125px}.core-cell{min-width:135px;text-align:center;direction:ltr}.core-cell small{white-space:normal}.rate{min-width:125px;text-align:center;direction:ltr}.rate span{display:block;margin-top:3px;color:var(--teal);font-size:10px}.detail-cell button{width:30px;height:30px;border:1px solid var(--line);border-radius:50%;background:transparent;color:var(--teal);cursor:pointer;transition:transform .2s,background .2s}.detail-cell button.open{transform:rotate(180deg);background:var(--soft)}.detail-row td{height:auto;padding:0;background:color-mix(in srgb,var(--soft) 40%,var(--paper))}.detail-wrap{position:sticky;inset-inline-start:0;box-sizing:border-box;width:var(--hardware-content-width,calc(100vw - 424px));padding:20px}.detail-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.detail-summary article{min-height:72px;border-top:1px solid var(--line);padding-top:8px}.detail-summary article.caution{border-top-color:#b76f5d}.detail-summary small{color:var(--teal);font-size:11px}.detail-summary .caution small{color:#b76f5d}.detail-summary p{margin:4px 0 0;color:var(--muted);font-size:11px;line-height:1.85}.spec-groups{margin-top:18px;column-count:4;column-gap:12px}.spec-groups section{display:inline-block;width:100%;margin:0 0 12px;border:1px solid var(--line);background:var(--paper);break-inside:avoid}.spec-groups h4{margin:0;padding:9px 11px;border-bottom:1px solid var(--line);color:var(--teal);font-size:12px}.spec-groups dl{margin:0}.spec-groups dl>div{display:grid;grid-template-columns:minmax(92px,.7fr) 1.3fr;gap:8px;padding:7px 10px;border-bottom:1px solid var(--line)}.spec-groups dl>div:last-child{border-bottom:0}.spec-groups dt{color:var(--muted);font-size:10px}.spec-groups dd{margin:0;color:var(--ink);font-size:11px;line-height:1.6}.spec-groups dd small{display:block;margin-top:2px;color:var(--muted);font-size:9px}.spec-groups dd small.derived{color:#b77718}.detail-sources{display:flex;flex-wrap:wrap;gap:14px}.detail-source{display:inline-flex;margin-top:14px;color:var(--teal);font-size:11px;font-weight:700}.detail-source.secondary{color:#b77718}.empty td{padding:36px;text-align:center;color:var(--muted)}
  .model{min-width:195px;max-width:195px}
  @media(max-width:1250px){.filter-grid{grid-template-columns:repeat(4,1fr)}.spec-groups{column-count:3}}
  @media(max-width:980px){.detail-wrap{width:var(--hardware-content-width,calc(100vw - 396px))}}
  @media(max-width:920px){.filter-grid{grid-template-columns:repeat(2,1fr)}.detail-summary{grid-template-columns:repeat(2,1fr)}.spec-groups{column-count:2}}
  @media(max-width:700px){.detail-wrap{width:var(--hardware-content-width,calc(100vw - 28px))}}
  @media(max-width:650px){.explorer{padding-top:28px}.heading{grid-template-columns:1fr;gap:18px}.stamp{max-width:240px}.rules{grid-template-columns:1fr}.rules article+article{border-inline-start:0;border-top:1px solid var(--line)}.scope{grid-template-columns:1fr;gap:4px}.filter-grid{grid-template-columns:1fr}.search{grid-column:auto}.filter-actions{align-items:flex-start;gap:10px;flex-direction:column}.filter-actions>div{display:grid;gap:5px}.summary{grid-template-columns:repeat(2,1fr)}.summary>div:nth-child(3){border-inline-start:0;border-top:1px solid var(--line)}.summary>div:nth-child(4){border-top:1px solid var(--line)}.compare>header{align-items:flex-start;gap:8px}.compare>header div{display:grid}.compare-matrix th,.compare-matrix td{min-width:220px}.compare-matrix .compare-label{min-width:140px;width:140px;max-width:140px}.detail-summary{grid-template-columns:1fr}.spec-groups{column-count:1}.toolbar{align-items:flex-start;flex-direction:column}.model{min-width:180px;max-width:180px}.table-shell{max-height:70vh}table{font-size:11px}}
</style>
