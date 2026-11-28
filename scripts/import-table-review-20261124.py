"""Apply the November 24 review without replacing previous editorial records."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
from llm_repository import load_repository, write_repository

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/llm'
SOURCES = DATA / 'sources/tables-2026-11-24'
DATE = '2026-11-24'
read = lambda p: json.loads(p.read_text())


def write(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n')


r = load_repository(DATA / 'v0.3.0/repository.json')
bindings = read(DATA / 'locales/record-bindings.json')
texts = {l: read(DATA / f'locales/records.{l}.json') for l in ['fa', 'en', 'es']}


def upsert(collection, row):
    old = next((i for i, x in enumerate(r[collection]) if x['id'] == row['id']), None)
    if old is None:
        r[collection].append(row)
    else:
        r[collection][old] = row
    return row


def tr(collection, row, path, fa, en, es):
    obj = row
    parts = path.split('/')
    for part in parts[:-1]:
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    obj[int(parts[-1]) if isinstance(obj, list) else parts[-1]] = fa
    entity = f'repository.{collection}/{row["id"]}'
    key = 'review1124.' + hashlib.sha256((entity + '/' + path).encode()).hexdigest()[:14]
    bindings.setdefault(entity, {})[path] = key
    for lang, value in zip(['fa', 'en', 'es'], [fa, en, es]):
        texts[lang][key] = value


def evidence(key, url, title, org, revision=None):
    row = dict(id='evidence:review1124-' + key, url=url, title=title,
               organization=org, accessedOn=DATE, locator=title,
               kind='documented-specification', sourceKind='primary', scope=title,
               limitations=[], presentationNotes=[])
    if revision:
        row['versionRevisionOrCommit'] = revision
    return upsert('evidence', row)['id']


def known(value, eid, unit=None):
    return dict(state='known', value=value, evidenceIds=[eid], **({'unit': unit} if unit else {}))


# Keep all old releases. A rolling llama.cpp build is never the latest stable.
for source, slug, product, description in [
    ('ollama-release', 'ollama-v0-40-18', 'ollama',
     ('Ollama 0.40.18؛ بهبود Inkling روی Metal و حذف JetPack 5',
      'Ollama 0.40.18: Inkling Metal improvements; JetPack 5 removed',
      'Ollama 0.40.18: mejoras de Inkling en Metal; retirada de JetPack 5')),
    ('llama-release', 'llama-cpp-b12675', 'llama-cpp',
     ('llama.cpp b12675؛ حفظ کش prompt تا موفقیت بازیابی',
      'llama.cpp b12675: retain prompt cache until restoration succeeds',
      'llama.cpp b12675: conservar la caché hasta restaurarla correctamente'))]:
    meta = read(SOURCES / (source + '.json'))
    eid = evidence(slug, meta['html_url'], description[1], 'Ollama' if product == 'ollama' else 'ggml-org', meta['tag_name'])
    template = next(x for x in r['softwareReleases'] if x['productId'] == 'software-product:' + product and x.get('releaseChannel') == 'stable')
    row = deepcopy(template)
    entity = 'repository.softwareReleases/software-release:' + slug
    for key in bindings.pop(entity, {}).values():
        if key.startswith('review1124.'):
            for values in texts.values():
                values.pop(key, None)
    bindings[entity] = deepcopy(bindings.get('repository.softwareReleases/' + template['id'], {}))
    # Copied prose receives bindings at its new identity, rather than Persian fallback.
    row.update(id='software-release:' + slug, version=meta['tag_name'], releasedOn=meta['published_at'][:10],
               lastReviewedOn=DATE, releaseChannel='prerelease' if meta['prerelease'] else 'stable',
               isLatest=not meta['prerelease'], evidenceIds=[eid], documentedBackends=['Ollama runtime', 'MLX'] if product == 'ollama' else ['llama.cpp'])
    row['targetScenario'] = known('', eid)
    row['backendSummary'] = known('', eid)
    row['selectionCaveat'] = ''
    # The license is recorded from the existing reviewed product release, with its original evidence.
    upsert('softwareReleases', row)
    tr('softwareReleases', row, 'targetScenario/value', *description)
    tr('softwareReleases', row, 'backendSummary/value',
       *(['Ollama / MLX', 'Ollama / MLX', 'Ollama / MLX'] if product == 'ollama' else ['llama.cpp / CUDA', 'llama.cpp / CUDA', 'llama.cpp / CUDA']))
    tr('softwareReleases', row, 'selectionCaveat',
       *(['ساخت داخلی llama.cpp به b12651 رسیده است؛ پشتیبانی JetPack 5 حذف شد. بهبود Metal به مدل Inkling مربوط است.',
          'Bundles llama.cpp b12651 and removes JetPack 5 support. Metal improvements concern Inkling.',
          'Incluye llama.cpp b12651 y elimina JetPack 5. Las mejoras de Metal corresponden a Inkling.'] if product == 'ollama' else
         ['پیش‌انتشار؛ نسخهٔ پایدار 1.0.0 حفظ شده است. این اصلاح به بازیابی کش مربوط است و نتیجهٔ سرعت عمومی ندارد.',
          'Prerelease; stable 1.0.0 is retained. This cache-restoration fix establishes no general speed gain.',
          'Prelanzamiento; se conserva 1.0.0 estable. La corrección de caché no demuestra una mejora general de velocidad.']))
    if not meta['prerelease']:
        for other in r['softwareReleases']:
            if other['productId'] == row['productId']:
                other['isLatest'] = other['id'] == row['id']


def model(key, slug, family, publisher, name, total, active, precision, license_name):
    meta = read(SOURCES / (key + '-api.json'))
    repo, sha = meta['id'], meta['sha']
    url = 'https://huggingface.co/' + repo
    card = evidence(slug, url + '/blob/' + sha + '/README.md', name + ' official model card', publisher, sha)
    inv = evidence(slug + '-inventory', 'https://huggingface.co/api/models/' + repo + '/revision/' + sha + '?blobs=true', name + ' pinned file inventory', publisher, sha)
    lid = evidence(slug + '-license', 'https://www.apache.org/licenses/LICENSE-2.0' if key == 'inkling' else url + '/blob/' + sha + '/LICENSE', name + ' license', publisher, sha)
    if not any(x['id'] == family for x in r['families']):
        upsert('families', dict(id=family, name='Inkling' if key == 'inkling' else 'Hunyuan', publisher=publisher, evidenceIds=[card]))
    row = upsert('models', dict(id='model:' + slug, familyId=family, exactName=name, publisher=publisher, version=sha,
        aliases=[repo], stage='reasoning', thinkingMode='thinking-only', architecture='moe', attentionArchitecture='hybrid',
        totalParametersB=known(total, card, 'billion-parameters'), activeParametersB=known(active, card, 'billion-parameters'),
        kind='vision-language', inputModalities=['text', 'image'], outputModalities=['text'],
        applications=['coding-assistant', 'agents-tools', 'document-vision', 'reasoning-analysis'],
        languages=[], persianEvidenceStatus='not-evaluated', declaredContext=known(1048576, card, 'token'),
        evaluatedContext={'state': 'not-measured'}, releaseStatus='available', lastReviewedOn=DATE,
        accessMode='public-weights', weightAccess='public',
        license=dict(name=known(license_name, lid), url=known('https://www.apache.org/licenses/LICENSE-2.0' if key == 'inkling' else url + '/blob/' + sha + '/LICENSE', lid),
                     commercialUse=known('allowed' if key == 'inkling' else 'restricted', lid), restrictions=[], evidenceIds=[lid]), evidenceIds=[card, inv, lid]))
    if key == 'inkling':
        row['releasedOn'] = '2026-11-20'
    files = [dict(path=f['rfilename'], bytes=f['size'], url=url + '/resolve/' + sha + '/' + f['rfilename'])
             for f in meta['siblings'] if f['rfilename'].endswith('.safetensors')]
    assert files and all(f['bytes'] > 0 for f in files)
    upsert('artifactListings', dict(id='artifact-listing:' + slug + '-native', modelVersionId=row['id'], baseModelRepository=repo,
        baseRevision=sha, publisher=publisher, authority='official', format='safetensors', precision=precision, variant=precision,
        repositoryUrl=url, filesUrl=url + '/tree/' + sha, repositoryRevision=sha, files=files,
        totalBytes=sum(f['bytes'] for f in files), verifiedOn=DATE, evidenceIds=[inv]))
    profile = upsert('modelProfiles', dict(id='model-profile:' + slug, modelVersionId=row['id'], introduction='', roleSummary='',
        distinguishingFeatures=[''], officialUrl=url, runGuides=[dict(engine='vLLM', label='vLLM', href=url + '#deployment', conditions=[''], evidenceIds=[card])], evidenceIds=[card]))
    return row, profile


ink, ip = model('inkling', 'thinkingmachines-inkling-2-mini', 'family:inkling', 'Thinking Machines Lab', 'Inkling 2 Mini', 26.4, 3.4, 'NVFP4 + MXFP8', 'Apache-2.0')
tr('modelProfiles', ip, 'introduction',
   'مدل چندوجهی MoE با ۲۶٫۴ میلیارد پارامتر ذخیره‌شده؛ لایه‌های میانی سه بار با وزن مشترک اجرا می‌شوند.',
   'Multimodal MoE with 26.4 billion stored parameters; middle layers run three passes with shared weights.',
   'MoE multimodal con 26,4 mil millones de parámetros almacenados; las capas centrales realizan tres pasadas con pesos compartidos.')
tr('modelProfiles', ip, 'roleSummary', 'کدنویسی، ابزار و بینایی', 'Coding, tools and vision', 'Programación, herramientas y visión')
tr('modelProfiles', ip, 'distinguishingFeatures/0',
   '۳٫۴ میلیارد پارامتر فعال؛ با تکرار لایه‌ها، محاسبهٔ مؤثر فعال ۵٫۴ میلیارد است. وزن اصلی مخلوط NVFP4 و MXFP8 است، نه BF16.',
   '3.4 billion active parameters; looped execution gives 5.4 billion effective active computation. Native weights mix NVFP4 and MXFP8, rather than BF16.',
   '3,4 mil millones de parámetros activos; los bucles equivalen a 5,4 mil millones de cómputo activo efectivo. Los pesos originales mezclan NVFP4 y MXFP8, no BF16.')
ip['runGuides'][0]['href'] = 'https://recipes.vllm.ai/thinkingmachines/Inkling-2-Mini'
tr('modelProfiles', ip, 'runGuides/0/conditions/0',
   'ناشر DGX Spark و Apple Silicon با حداقل ۳۲GB را پشتیبانی می‌کند و برای GPUهای دیگر ۳۲GB VRAM یا بیشتر پیشنهاد می‌دهد؛ این مقدار حداقل اندازه‌گیری‌شده برای همهٔ زمینه‌ها نیست. از recipe مدل استفاده کنید؛ پشتیبانی نسخهٔ پایدار به‌صورت خودکار فرض نشده است.',
   'The publisher supports DGX Spark and Apple Silicon with at least 32 GB, and recommends 32 GB or more VRAM for other GPUs. This is not a measured minimum for every context. Use the model recipe; stable-release support is not inferred.',
   'El editor admite DGX Spark y Apple Silicon desde 32 GB y recomienda al menos 32 GB de VRAM para otras GPU. No es un mínimo medido para cualquier contexto. Use la receta del modelo; no se presupone soporte estable.')

hy, hp = model('hy4', 'tencent-hy4-flash', 'family:hunyuan', 'Tencent', 'Hy4-flash', 220, 12, 'BF16', 'Tencent Hy License 1.0')
hy['thinkingMode'] = 'switchable'
tr('modelProfiles', hp, 'introduction',
   'مدل چندوجهی با ۲۲۰ میلیارد پارامتر کل، شامل حدود ۶۴ میلیارد پارامتر Engram، و حدود ۱۲ میلیارد فعال در هر توکن.',
   'Multimodal model with 220 billion total parameters, including about 64 billion Engram parameters, and about 12 billion active per token.',
   'Modelo multimodal con 220 mil millones de parámetros totales, incluidos unos 64 mil millones de Engram, y unos 12 mil millones activos por token.')
tr('modelProfiles', hp, 'roleSummary', 'استدلال و عامل‌های چندوجهی', 'Reasoning and multimodal agents', 'Razonamiento y agentes multimodales')
tr('modelProfiles', hp, 'distinguishingFeatures/0',
   'نسخهٔ اصلی BF16 و نسخهٔ FP8 جدا هستند؛ نمونه‌های ناشر برای FP8 از تقسیم مدل روی هشت GPU استفاده می‌کنند.',
   'Native BF16 and FP8 are separate distributions; publisher FP8 examples shard the model across eight GPUs.',
   'BF16 original y FP8 son distribuciones distintas; los ejemplos FP8 del editor reparten el modelo entre ocho GPU.')
hp['runGuides'][0]['href'] = 'https://recipes.vllm.ai/tencent/Hy4-flash'
tr('modelProfiles', hp, 'runGuides/0/conditions/0',
   'تصویر اختصاصی vllm/vllm-openai:hy4-flash، وزن tencent/Hy4-flash-FP8 و tensor-parallel-size 8 در نمونهٔ ناشر آمده‌اند. این نمونه حداقل یا GPU پیشنهادی را تعیین نمی‌کند؛ ۱۲ میلیارد فعال جای ۲۲۰ میلیارد وزن کل را نمی‌گیرد.',
   'The publisher example uses vllm/vllm-openai:hy4-flash, tencent/Hy4-flash-FP8 and tensor-parallel-size 8. It establishes neither a minimum nor a preferred GPU; 12 billion active parameters do not replace 220 billion total weights.',
   'El ejemplo usa vllm/vllm-openai:hy4-flash, tencent/Hy4-flash-FP8 y tensor-parallel-size 8. No establece GPU mínima ni preferida; 12 mil millones activos no sustituyen los 220 mil millones de pesos totales.')
hy['license']['restrictions'] = ['']
tr('models', hy, 'license/restrictions/0',
   'مجوز اختصاصی Tencent Hy؛ بند ۱۰ برای برخی کسب‌وکارهای بزرگ MaaS مجوز جداگانه می‌خواهد. شرایط کامل و استثنای استفادهٔ داخلی را بخوانید.',
   'Custom Tencent Hy license; section 10 requires a separate license for some large MaaS businesses. Review the full terms and internal-use exception.',
   'Licencia propia Tencent Hy; la sección 10 exige licencia independiente a ciertos grandes negocios MaaS. Revise las condiciones y la excepción de uso interno.')

# Link publisher-declared uses into the table without inventing evaluations.
for m, profile in [(ink, ip), (hy, hp)]:
    for app in m['applications']:
        assessment = upsert('applicationAssessments', dict(id='application-assessment:review1124-' + m['id'][6:] + '-' + app,
            modelVersionId=m['id'], modelRevision=m['version'], applicationId=app, basis='declared-capability',
            outcome={'state': 'not-measured'}, summary='', evidenceIds=profile['evidenceIds']))
        tr('applicationAssessments', assessment, 'summary',
           'کاربرد اعلامی ناشر؛ ارزیابی مستقل این کاربرد ثبت نشده است.',
           'Publisher-declared use; no independent evaluation of this use is recorded.',
           'Uso declarado por el editor; no se registra evaluación independiente de este uso.')
        guidance = upsert('modelUseGuidance', dict(id='model-use:' + m['id'][6:] + ':' + app,
            modelVersionId=m['id'], applicationId=app,
            role={'coding-assistant': 'coding', 'agents-tools': 'tool-use', 'document-vision': 'vision', 'reasoning-analysis': 'reasoning'}[app],
            summary='', description='', distinguishingFeature='', conditions=[], basis='publisher-summary', evidenceIds=profile['evidenceIds']))
        # Share the same translated editorial text, keyed by this guidance identity.
        profile_bindings = bindings['repository.modelProfiles/' + profile['id']]
        for dest, source in [('summary', 'roleSummary'), ('description', 'introduction'), ('distinguishingFeature', 'distinguishingFeatures/0')]:
            field_key = profile_bindings[source]
            tr('modelUseGuidance', guidance, dest, *(texts[l][field_key] for l in ['fa', 'en', 'es']))

r['updatedOn'] = DATE
write_repository(DATA / 'v0.3.0/repository.json', r)
manifest = read(DATA / 'v0.3.0/manifest.json')
manifest['asOf'] = DATE
write(DATA / 'v0.3.0/manifest.json', manifest)
write(DATA / 'locales/record-bindings.json', bindings)
for lang, values in texts.items():
    write(DATA / f'locales/records.{lang}.json', values)
print('Reviewed releases, added Inkling 2 Mini and Hy4-flash with pinned inventories and three-edition copy.')

# Hardware copy uses the existing exact-text translation dictionary.
hardware_locales = {l: read(ROOT / f'data/gpu/locales/{l}.json') for l in ['en', 'es']}


def hw(fa, en, es):
    for lang, value in [('en', en), ('es', es)]:
        hardware_locales[lang][fa] = value
    return fa


gpus = read(ROOT / 'data/gpu/records.json')
hpc = dict(id='nvidia-rubin-hpc', vendor='NVIDIA', model='Rubin HPC', status='announced', gpuClass='frontier',
    architecture='Rubin HPC', year=2028, memoryGB=0, memoryType=hw('نوع و ظرفیت حافظه هنوز منتشر نشده', 'Memory type and capacity not yet published', 'Tipo y capacidad de memoria aún no publicados'),
    bandwidthTBs=0, powerW=None, formFactor=hw('شتاب‌دهندهٔ HPC؛ فرم نهایی منتشر نشده', 'HPC accelerator; final form factor unpublished', 'Acelerador HPC; formato final sin publicar'),
    hostInterface=hw('رابط میزبان منتشر نشده', 'Host interface unpublished', 'Interfaz con el host sin publicar'),
    cooling=hw('خنک‌کاری منتشر نشده', 'Cooling unpublished', 'Refrigeración sin publicar'),
    compute=hw('بیش از ۵۰٬۰۰۰ هستهٔ CUDA؛ نرخ محاسباتی دقیق منتشر نشده است.', 'More than 50,000 CUDA cores; exact compute rates unpublished.', 'Más de 50.000 núcleos CUDA; tasas exactas de cómputo sin publicar.'),
    interconnect='NVLink 7', partitioning=hw('جزئیات تقسیم‌بندی منتشر نشده', 'Partitioning details unpublished', 'Detalles de particionado sin publicar'),
    software='CUDA / CUDA-X', workloads=['HPC'],
    bestFit=hw('رصد شبیه‌سازی علمی، مهندسی و تحلیل داده برای سامانه‌های آینده.', 'A future option to watch for scientific simulation, engineering and analytics.', 'Opción futura para simulación científica, ingeniería y análisis.'),
    caution=hw('معرفی در ۱۶ نوامبر ۲۰۲۶؛ عرضه برای ۲۰۲۸ پیش‌بینی شده است. حافظه، توان و نرخ‌های محاسباتی اعلام نشده‌اند؛ برای پیشنهاد اجرای مدل استفاده نمی‌شود.', 'Announced 16 November 2026; expected in 2028. Memory, power and compute rates are unpublished; excluded from model deployment recommendations.', 'Anunciada el 16 de noviembre de 2026; prevista para 2028. Memoria, potencia y tasas de cómputo sin publicar; excluida de recomendaciones de ejecución.'),
    serverReady=False, sourceUrl='https://blogs.nvidia.com/blog/rubin-hpc/', sourceLabel='NVIDIA — Rubin HPC announcement, 2026-11-16',
    productKind='ماژول', sourceTier='سازنده', dataDisclosure={k: 'not-published' for k in ['memoryGB', 'bandwidthTBs', 'powerW']})
idx = next((i for i, x in enumerate(gpus) if x['id'] == hpc['id']), None)
if idx is None:
    gpus.insert(0, hpc)
else:
    gpus[idx] = hpc
rubin = next(x for x in gpus if x['id'] == 'nvidia-rubin')
scope = hw('در صفحهٔ فعلی HGX، مشخصات کل NVL8 برابر ۲TB HBM4 و ۱۳۰TB/s است؛ جدول تک‌GPU همان صفحه ۲۸۸GB و ۲۲TB/s درج می‌کند. اعداد تک‌GPU را برای ظرفیت سامانه ضرب نکنید؛ پیکربندی OEM را جداگانه بررسی کنید.',
           'The current HGX page lists NVL8 system totals of 2 TB HBM4 and 130 TB/s, while its individual-GPU table lists 288 GB and 22 TB/s. Do not multiply the per-GPU figures into system capacity; check the OEM configuration separately.',
           'La página HGX actual indica 2 TB HBM4 y 130 TB/s para NVL8, mientras su tabla por GPU indica 288 GB y 22 TB/s. No multiplique las cifras por GPU para obtener la capacidad del sistema; compruebe la configuración OEM.')
rubin['extraSpecs'] = [x for x in rubin.get('extraSpecs', []) if x['label'] != 'HGX NVL8 specification scope']
rubin['extraSpecs'].append(dict(group='حافظه', label='HGX NVL8 specification scope', value=scope, basis='رسمی'))
write(ROOT / 'data/gpu/records.json', gpus)

servers = read(ROOT / 'data/servers/records.json')
nvl8 = next(x for x in servers if x['id'] == 'lenovo-hgx-rubin-nvl8')
nvl8['additionalSources'] = [x for x in nvl8.get('additionalSources', []) if x['url'] != 'https://www.nvidia.com/en-us/data-center/hgx/']
nvl8['additionalSources'].append(dict(label='NVIDIA HGX — platform specification scope (2026-11-24)', url='https://www.nvidia.com/en-us/data-center/hgx/'))
nvl8['caution'] = hw('شناسهٔ سفارش 7DQLCTO1WW است؛ هشت GPU مربوط به هر سرور است. صفحهٔ فعلی پلتفرم NVIDIA برای NVL8 مجموع ۲TB HBM4 و ۱۳۰TB/s می‌دهد؛ این عدد حافظهٔ GPU است و با DDR5 میزبان در ستون حافظه تفاوت دارد. ظرفیت دقیق SKU را از Lenovo تأیید کنید.',
    'Ordering ID 7DQLCTO1WW; eight GPUs per server. NVIDIA now lists NVL8 platform totals of 2 TB HBM4 and 130 TB/s. This is GPU memory, distinct from the host DDR5 in the memory column. Confirm the exact SKU capacity with Lenovo.',
    'Referencia 7DQLCTO1WW; ocho GPU por servidor. NVIDIA indica ahora 2 TB HBM4 y 130 TB/s para NVL8. Es memoria GPU, distinta de DDR5 del host en la columna de memoria. Confirme la capacidad exacta del SKU con Lenovo.')
write(ROOT / 'data/servers/records.json', servers)
for path in ['data/gpu/reviewed.json', 'data/servers/reviewed.json']:
    write(ROOT / path, dict(iso=DATE, fa='۳ آذر ۱۴۰۵', gregorian='24 November 2026'))
for lang, values in hardware_locales.items():
    write(ROOT / f'data/gpu/locales/{lang}.json', values)

updates = read(ROOT / 'content/guides/updates.json')


def announce(uid, guide, kind, target, fa, en, es):
    row = dict(id=uid, guide=guide, date=DATE, kind=kind, target=target,
               copy={lang: dict(title=copy[0], summary=copy[1]) for lang, copy in zip(['fa', 'en', 'es'], [fa, en, es])})
    index = next((i for i, x in enumerate(updates) if x['id'] == uid), None)
    if index is None:
        updates.insert(0, row)
    else:
        updates[index] = row


announce('inkling2m', 'llm', 'model', ink['id'],
    ('Inkling 2 Mini اضافه شد', 'وزن مخلوط NVFP4/MXFP8، معماری حلقه‌ای و شرایط اجرای ناشر ثبت شدند.'),
    ('Inkling 2 Mini added', 'Recorded mixed NVFP4/MXFP8 weights, looped architecture and publisher deployment conditions.'),
    ('Inkling 2 Mini añadido', 'Pesos mixtos NVFP4/MXFP8, arquitectura con bucles y condiciones de ejecución del editor.'))
announce('hy4flash', 'llm', 'model', hy['id'],
    ('Hy4-flash اضافه شد', 'مدل چندوجهی ۲۲۰ میلیاردی، وزن BF16 و مسیر اختصاصی FP8 با شرایط مجوز ثبت شدند.'),
    ('Hy4-flash added', 'Recorded the 220B multimodal model, BF16 weights and dedicated FP8 route with license conditions.'),
    ('Hy4-flash añadido', 'Modelo multimodal de 220B, pesos BF16 y ruta FP8 específica con condiciones de licencia.'))
announce('ollama4018', 'llm', 'software', 'Ollama',
    ('Ollama 0.40.18 و ساخت تازهٔ llama.cpp', 'بهبود Inkling روی Metal، حذف JetPack 5 و اصلاح کش در b12675؛ نسخهٔ پایدار llama.cpp حفظ شد.'),
    ('Ollama 0.40.18 and a new llama.cpp build', 'Inkling Metal improvements, JetPack 5 removal and the b12675 cache fix; stable llama.cpp retained.'),
    ('Ollama 0.40.18 y nueva compilación de llama.cpp', 'Mejoras de Inkling en Metal, retirada de JetPack 5 y corrección de caché b12675; se conserva llama.cpp estable.'))
announce('rubinhpc', 'gpu-selection', 'gpu', hpc['id'],
    ('Rubin HPC؛ عرضهٔ پیش‌بینی‌شده در ۲۰۲۸', 'معرفی SC26 با مشخصات نامعلوم حافظه و توان؛ از پیشنهاد اجرای مدل کنار گذاشته شده است.'),
    ('Rubin HPC: expected in 2028', 'SC26 announcement with memory and power unpublished; excluded from model deployment recommendations.'),
    ('Rubin HPC: prevista para 2028', 'Anuncio SC26 sin memoria ni potencia publicadas; excluida de recomendaciones de ejecución.'))
announce('nvl8scope', 'gpu-selection', 'server', nvl8['id'],
    ('تفکیک مشخصات حافظهٔ NVL8', 'مجموع فعلی پلتفرم NVIDIA و حافظهٔ DDR5 میزبان Lenovo جدا شدند؛ مشخصات SKU نیازمند تأیید سازنده است.'),
    ('NVL8 memory specification scope clarified', 'Separated current NVIDIA platform totals from Lenovo host DDR5; exact SKU capacity needs OEM confirmation.'),
    ('Aclarado el alcance de memoria NVL8', 'Separados los totales de NVIDIA y DDR5 del host Lenovo; confirme la capacidad del SKU con el fabricante.'))
announce('llmgpufit', 'llm', 'model', 'model:qwen-qwen3-8b',
    ('GPU حداقلی و پیشنهادی در جدول مدل‌ها', 'پیشنهاد GPU و کوانتیزه با فرض بار مشخص و فایل‌های بررسی‌شده؛ موارد فاقد شواهد صریحاً نامعلوم می‌مانند.'),
    ('Minimum and preferred GPUs in the model table', 'GPU and quantization advice uses explicit workload assumptions and reviewed files; unsupported cases remain unknown.'),
    ('GPU mínimas y preferidas en la tabla de modelos', 'Las recomendaciones usan una carga explícita y archivos revisados; los casos sin evidencia quedan sin verificar.'))
write(ROOT / 'content/guides/updates.json', updates)
