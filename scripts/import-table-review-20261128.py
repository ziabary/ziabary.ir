"""Apply the reviewed November 28 snapshots; offline, repeatable, no weight downloads."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
import re
from llm_repository import load_repository, write_repository

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/llm'
SOURCES = DATA / 'sources/tables-2026-11-28'
DATE = '2026-11-28'
read = lambda p: json.loads(p.read_text())
r = load_repository(DATA / 'v0.3.0/repository.json')
bindings = read(DATA / 'locales/record-bindings.json')
texts = {lang: read(DATA / f'locales/records.{lang}.json') for lang in ['fa', 'en', 'es']}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def upsert(collection, row):
    for index, old in enumerate(r[collection]):
        if old['id'] == row['id']:
            r[collection][index] = row
            return row
    r[collection].append(row)
    return row


def tr(collection, row, path, fa, en, es):
    obj = row
    parts = path.split('/')
    for part in parts[:-1]:
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    obj[int(parts[-1]) if isinstance(obj, list) else parts[-1]] = fa
    entity = f'repository.{collection}/{row["id"]}'
    key = 'review1128.' + hashlib.sha256((entity + '/' + path).encode()).hexdigest()[:14]
    bindings.setdefault(entity, {})[path] = key
    for lang, value in zip(['fa', 'en', 'es'], [fa, en, es]):
        texts[lang][key] = value


def evidence(key, url, title, org, revision=None):
    row = dict(id='evidence:review1128-' + key, url=url, title=title, organization=org,
               accessedOn=DATE, locator=title, kind='documented-specification',
               sourceKind='primary', scope=title, limitations=[], presentationNotes=[])
    if revision:
        row['versionRevisionOrCommit'] = revision
    return upsert('evidence', row)['id']


def known(value, eid, unit=None):
    return dict(state='known', value=value, evidenceIds=[eid], **({'unit': unit} if unit else {}))


# Reviewed release notes remain distinct from stable defaults.
release_copy = {
    'ollama-v0-40-19': (
        ('Ollama 0.40.19؛ تاریخچهٔ کوتاه Inkling و فشرده‌سازی Engram', 'Ollama 0.40.19: short Inkling histories and Engram compaction', 'Ollama 0.40.19: historiales cortos de Inkling y compactación Engram'),
        ('اصلاح‌های runner و ارتقای llama-server؛ بهبودهای مدل‌محور، بدون ضریب عمومی سرعت یا حافظه.', 'Runner changes and a llama-server bump; model-specific improvements establish no universal speed or memory factor.', 'Cambios del ejecutor y actualización de llama-server; no implican un factor universal de velocidad o memoria.')),
    'llama-cpp-b12823': (
        ('llama.cpp b12823؛ اصلاح ADD_ID برای بیش از ۶۵٬۵۳۵ توکن', 'llama.cpp b12823: ADD_ID fix above 65,535 tokens', 'llama.cpp b12823: corrección ADD_ID por encima de 65.535 tokens'),
        ('پیش‌انتشار؛ خطای ابعاد grid در CUDA و HIP اصلاح شده است. نسخهٔ پایدار 1.0.0 حفظ می‌شود.', 'Prerelease; fixes CUDA and HIP grid dimensions. Stable 1.0.0 is retained.', 'Prelanzamiento; corrige dimensiones de grid en CUDA y HIP. Se conserva 1.0.0 estable.')),
    'llama-cpp-b12819': (
        ('llama.cpp b12819؛ کش نوع دستگاه CUDA', 'llama.cpp b12819: cache CUDA device type', 'llama.cpp b12819: caché del tipo de dispositivo CUDA'),
        ('پیش‌انتشار؛ پرس‌وجوی تکراری ویژگی دستگاه در تقسیم tensor کاهش یافته است؛ نتیجهٔ سرعت عمومی ثبت نشده است.', 'Prerelease; avoids repeated device-property queries with tensor overrides; no general speed result is recorded.', 'Prelanzamiento; evita consultas repetidas de propiedades con tensor overrides; sin resultado general de velocidad.')),
    'llama-cpp-b12818': (
        ('llama.cpp b12818؛ مقیاس‌گذاری FP8 و NVFP4', 'llama.cpp b12818: FP8 and NVFP4 scaling', 'llama.cpp b12818: escalado FP8 y NVFP4'),
        ('پیش‌انتشار؛ پشتیبانی scaleهای tensor و activation، تأیید اجرای هر فایل کم‌دقت روی هر GPU نیست.', 'Prerelease; tensor and activation scales do not certify every low-precision file on every GPU.', 'Prelanzamiento; las escalas de tensor y activación no certifican cada archivo en todas las GPU.')),
    'llama-cpp-b12815': (
        ('llama.cpp b12815؛ اصلاح خواندن بیش‌ازحد NVFP4 در CUDA', 'llama.cpp b12815: CUDA NVFP4 over-read fix', 'llama.cpp b12815: corrección de sobrelectura NVFP4 en CUDA'),
        ('پیش‌انتشار؛ اصلاح y_scale در MMQ و stream-k؛ شرط سخت‌افزاری NVFP4 همچنان برقرار است.', 'Prerelease; fixes MMQ y_scale in stream-k; NVFP4 hardware requirements still apply.', 'Prelanzamiento; corrige y_scale de MMQ en stream-k; se mantienen los requisitos NVFP4.')),
    'llama-cpp-b12812': (
        ('llama.cpp b12812؛ اصلاح هم‌زمانی fusion در Metal', 'llama.cpp b12812: Metal fusion concurrency fix', 'llama.cpp b12812: corrección de concurrencia de fusión Metal'),
        ('پیش‌انتشار؛ جلوگیری از مسیریابی نامعین expert با بررسی همهٔ گره‌های fused؛ تأیید CUDA از این اصلاح نتیجه نمی‌شود.', 'Prerelease; checks every fused node to prevent nondeterministic expert routing; this Metal fix does not certify CUDA.', 'Prelanzamiento; comprueba todos los nodos fusionados para evitar enrutamiento indeterminado; no certifica CUDA.')),
}
for slug, (description, caveat) in release_copy.items():
    meta = read(SOURCES / (slug + '.json'))
    product = 'ollama' if slug.startswith('ollama') else 'llama-cpp'
    eid = evidence(slug, meta['html_url'], description[1], 'Ollama' if product == 'ollama' else 'ggml-org', meta['tag_name'])
    template = next(x for x in r['softwareReleases'] if x['id'] == ('software-release:ollama-v0-40-18' if product == 'ollama' else 'software-release:llama-cpp-b12675'))
    row = deepcopy(template)
    row.update(id='software-release:' + slug, version=meta['tag_name'], releasedOn=meta['published_at'][:10], lastReviewedOn=DATE,
               releaseChannel='prerelease' if meta['prerelease'] else 'stable', isLatest=not meta['prerelease'], evidenceIds=[eid])
    bindings.setdefault('repository.softwareReleases/' + row['id'], deepcopy(bindings.get('repository.softwareReleases/' + template['id'], {})))
    row['targetScenario'] = known('', eid)
    row['backendSummary'] = known('Ollama / MLX' if product == 'ollama' else 'llama.cpp', eid)
    upsert('softwareReleases', row)
    tr('softwareReleases', row, 'targetScenario/value', *description)
    tr('softwareReleases', row, 'backendSummary/value', *([row['backendSummary']['value']] * 3))
    tr('softwareReleases', row, 'selectionCaveat', *caveat)
    if not meta['prerelease']:
        for other in r['softwareReleases']:
            if other['productId'] == row['productId']:
                other['isLatest'] = other['id'] == row['id']

# Fill missing inventories without silently replacing an existing pinned revision.
for source in sorted(SOURCES.glob('*-inventory.json')):
    meta = read(source)
    model = next((m for m in r['models'] if meta['id'] in m.get('aliases', [])), None)
    if not model or re.fullmatch('[a-f0-9]{40}', model['version']) and model['version'] != meta['sha']:
        continue
    files = [dict(path=f['rfilename'], bytes=f['size'], url=f'https://huggingface.co/{meta["id"]}/resolve/{meta["sha"]}/{f["rfilename"]}')
             for f in meta['siblings'] if f['rfilename'].endswith('.safetensors')]
    if not files or any(not f['bytes'] for f in files):
        continue
    eid = evidence(model['id'][6:] + '-inventory', f'https://huggingface.co/api/models/{meta["id"]}/revision/{meta["sha"]}?blobs=true', meta['id'] + ' pinned weight inventory', model['publisher'], meta['sha'])
    for listing in r['artifactListings']:
        if listing['modelVersionId'] == model['id'] and listing['format'] == 'safetensors' and not listing.get('totalBytes'):
            params = meta.get('safetensors', {}).get('parameters', {})
            listing.update(repositoryRevision=meta['sha'], filesUrl=f'https://huggingface.co/{meta["id"]}/tree/{meta["sha"]}',
                           files=files, totalBytes=sum(f['bytes'] for f in files), verifiedOn=DATE,
                           precision=listing.get('precision') or ('BF16' if set(params) == {'BF16'} else 'mixed'),
                           evidenceIds=list(dict.fromkeys(listing['evidenceIds'] + [eid])))
            listing.pop('inventoryStatus', None)
        if eid in listing['evidenceIds'] and listing.get('totalBytes'):
            tr('artifactListings', listing, 'sizeDescription',
               'اندازهٔ فایل‌های وزن در snapshot پین‌شده ثبت شده است؛ حافظهٔ اجرای کامل نیست.',
               'Weight-file sizes are recorded for the pinned snapshot; this is not full execution memory.',
               'Tamaños de pesos registrados para la revisión fijada; no es memoria de ejecución completa.')

# Model-specific cache geometry, using an explicit architecture allow-list.
# Sliding attention is conservatively budgeted as full attention. MLA, encoder-
# decoder, Engram, latent attention and unknown recurrent layouts are not guessed.
standard = {'llama', 'qwen2', 'qwen3', 'qwen3_moe', 'mistral', 'phi3', 'granite', 'hunyuan_v1_dense', 'smollm3', 'olmo3', 'qwen3_vl_text', 'ministral3', 'starcoder2', 'minimax_m2'}
gated = {'qwen3_5_text', 'qwen3_5_moe_text'}
state_source = evidence('qwen35-state-shapes', 'https://github.com/huggingface/transformers/blob/v5.20.2/src/transformers/models/qwen3_5/modeling_qwen3_5.py', 'Qwen3.5 reference recurrent and convolution cache shapes', 'Hugging Face', 'v5.20.2')
manifest = read(SOURCES / 'review.json')
source_map = {item['file']: item for item in manifest['files']}
for model in r['models']:
    filename = model['id'][6:] + '-config.json'
    if filename not in source_map:
        continue
    cfg = read(SOURCES / filename)
    c = cfg.get('text_config', cfg)
    arch = c.get('model_type')
    if model['kind'] not in ['generative', 'vision-language'] or arch not in standard | gated or c.get('is_encoder_decoder'):
        continue
    layers, heads, kv = c.get('num_hidden_layers'), c.get('num_attention_heads'), c.get('num_key_value_heads', c.get('num_attention_heads'))
    dim = c.get('head_dim') or ((c.get('hidden_size', 0) / heads) if heads else 0)
    limit = c.get('max_position_embeddings')
    types = c.get('layer_types', ['full_attention'] * (layers or 0))
    if not all(isinstance(v, (int, float)) and v > 0 and int(v) == v for v in [layers, kv, dim, limit]) or len(types) != layers:
        continue
    state_bytes = 0
    if arch in gated:
        if any(t not in ['full_attention', 'linear_attention'] for t in types):
            continue
        names = ['linear_num_key_heads', 'linear_num_value_heads', 'linear_key_head_dim', 'linear_value_head_dim', 'linear_conv_kernel_dim']
        if not all(isinstance(c.get(n), int) and c[n] > 0 for n in names):
            continue
        kh, vh, kd, vd, kernel = [c[n] for n in names]
        # FP32 recurrent state; conservative FP32 conv state including the full kernel.
        state_bytes = types.count('linear_attention') * (vh * kd * vd + (2 * kh * kd + vh * vd) * kernel) * 4
        layers = types.count('full_attention')
    elif any(t not in ['full_attention', 'sliding_attention'] for t in types):
        continue
    eid = evidence(model['id'][6:] + '-cache-config', source_map[filename]['url'], model['exactName'] + ' pinned cache geometry', model['publisher'], model['version'])
    profile = next(p for p in r['modelProfiles'] if p['modelVersionId'] == model['id'])
    profile['gpuMemory'] = dict(revision=model['version'], architecture=arch, contextLimitTokens=int(limit), attentionLayers=int(layers),
                                kvHeads=int(kv), headDim=int(dim), recurrentStateBytes=state_bytes,
                                evidenceIds=[eid] + ([state_source] if arch in gated else []))
    dtype = c.get('dtype') or c.get('torch_dtype') or cfg.get('dtype') or cfg.get('torch_dtype')
    if not cfg.get('quantization_config') and not c.get('quantization_config') and dtype in ['bfloat16', 'float16']:
        profile['gpuMemory']['nativeComputePrecision'] = 'BF16' if dtype == 'bfloat16' else 'FP16'

# Preserve the workload and hardware of publisher examples rather than inferring minima.
for slug, gpu, count, precision, context, active, engine, offload, url in [
    ('tencent-hy4-flash', 'nvidia-h200-sxm', 8, 'BF16', 8192, 4, 'vLLM / hy4-flash image', True, 'https://recipes.vllm.ai/tencent/Hy4-flash'),
    ('thinkingmachines-inkling-2-mini', 'nvidia-h100-sxm', 1, 'NVFP4 + MXFP8', 262144, 1, 'vLLM nightly', False, 'https://recipes.vllm.ai/thinkingmachines/Inkling-2-Mini'),
]:
    eid = evidence(slug + '-gpu-recipe', url, slug + ' publisher GPU configuration and workload', 'vLLM')
    p = next(p for p in r['modelProfiles'] if p['modelVersionId'] == 'model:' + slug)
    p['gpuConfigurations'] = [dict(gpuId=gpu, count=count, precision=precision, contextTokens=context, activeSequences=active,
                                    engine=engine, hostOffload=offload, href=url, evidenceIds=[eid])]

# Add exact new models; MLX exports remain packages of their native model, not
# extra model identities and not an inferred CUDA route.
def new_model(key, slug, name, family, kind, modalities, introduction, role, feature):
    meta = read(SOURCES / (key + '-metadata.json'))
    sha, repo = meta['sha'], meta['id']
    url = 'https://huggingface.co/' + repo
    card = evidence(slug + '-card', f'{url}/blob/{sha}/README.md', name + ' official model card', 'Tencent', sha)
    inv = evidence(slug + '-inventory', f'https://huggingface.co/api/models/{repo}/revision/{sha}?blobs=true', name + ' pinned inventory', 'Tencent', sha)
    lic = evidence(slug + '-license', f'{url}/blob/{sha}/LICENSE.txt', name + ' Apache 2.0 license', 'Tencent', sha)
    if not any(f['id'] == family for f in r['families']):
        upsert('families', dict(id=family, name='OmniEVIE' if kind == 'embedding' else 'WePocketModel', publisher='Tencent', evidenceIds=[card]))
    model = dict(id='model:' + slug, familyId=family, exactName=name, publisher='Tencent', version=sha, aliases=[repo], stage='other' if kind == 'embedding' else 'instruct',
                 architecture='dense', attentionArchitecture='hybrid', totalParametersB=known(meta['safetensors']['total'] / 1e9, inv, 'billion-parameters'),
                 activeParametersB={'state': 'not-applicable'}, kind=kind, inputModalities=modalities, outputModalities=['embedding'] if kind == 'embedding' else ['text', 'embedding', 'structured-data'],
                 applications=['enterprise-rag'] if kind == 'embedding' else ['text-work', 'document-vision', 'enterprise-rag'], languages=[], persianEvidenceStatus='not-evaluated',
                 declaredContext={'state': 'unknown'}, evaluatedContext={'state': 'not-measured'}, releaseStatus='available', lastReviewedOn=DATE, accessMode='public-weights', weightAccess='public',
                 license=dict(name=known('Apache-2.0', lic), url=known(f'{url}/blob/{sha}/LICENSE.txt', lic), commercialUse=known('allowed', lic), restrictions=[], evidenceIds=[lic]), evidenceIds=[card, inv, lic])
    upsert('models', model)
    p = dict(id='model-profile:' + slug, modelVersionId=model['id'], introduction='', roleSummary='', distinguishingFeatures=[''], officialUrl=url, runGuides=[], evidenceIds=[card, inv])
    upsert('modelProfiles', p)
    tr('modelProfiles', p, 'introduction', *introduction)
    tr('modelProfiles', p, 'roleSummary', *role)
    tr('modelProfiles', p, 'distinguishingFeatures/0', *feature)
    files = [dict(path=f['rfilename'], bytes=f['size'], url=f'{url}/resolve/{sha}/{f["rfilename"]}') for f in meta['siblings'] if f['rfilename'].endswith('.safetensors')]
    upsert('artifactListings', dict(id='artifact-listing:' + slug + '-native', modelVersionId=model['id'], baseModelRepository=repo, baseRevision=sha,
                                   publisher='Tencent', authority='official', format='safetensors', precision='BF16', variant='BF16', repositoryUrl=url, filesUrl=f'{url}/tree/{sha}',
                                   repositoryRevision=sha, files=files, totalBytes=sum(f['bytes'] for f in files), verifiedOn=DATE, evidenceIds=[card, inv]))
    return model, p, card

omni, op, oc = new_model('omnievie-4b', 'tencent-omnievie-4b', 'OmniEVIE-4B', 'family:omnievie', 'embedding', ['text', 'image', 'video'],
    ('مدل بازیابی چندوجهی و چندبرداری Tencent با ۴٫۵۴ میلیارد پارامتر؛ متن، تصویر و ویدئو را به بردارهای قابل بازیابی تبدیل می‌کند.',
     'Tencent multimodal, multi-vector retrieval model with 4.54B parameters, encoding text, images and video for retrieval.',
     'Modelo de recuperación multimodal y multivector de Tencent con 4,54B parámetros para texto, imágenes y vídeo.'),
    ('بازیابی چندبرداری متن و سند تصویری', 'Multi-vector text and visual-document retrieval', 'Recuperación multivector de texto y documentos visuales'),
    ('خروجی کامل ۲۰۴۸بُعدی و حالت فشردهٔ چندبرداری جدا هستند؛ اندازهٔ ایندکس سند، حافظهٔ GPU مدل نیست.',
     'Full 2,048-dimensional output and compressed multi-vector retrieval are distinct; document-index size is not model VRAM.',
     'La salida completa de 2.048 dimensiones y la recuperación comprimida son distintas; el tamaño del índice no es VRAM del modelo.'))
omni['specializedSpecs'] = dict(task=known('', oc), output=known('', oc), embeddingDimensions=known(2048, oc), embeddingRepresentation='multi-vector', poolingOrScoring=known('', oc), features=known('', oc), languages={'state': 'unknown'})
for path, values in {
    'task/value': ('بازیابی متن، تصویر، سند و ویدئو', 'Text, image, document and video retrieval', 'Recuperación de texto, imágenes, documentos y vídeo'),
    'output/value': ('دنبالهٔ بردارهای ۲۰۴۸بُعدی؛ Prefix-MRL از ۶۴ تا ۲۰۴۸', 'Sequences of 2,048-dimensional vectors; Prefix-MRL from 64 to 2,048', 'Secuencias de vectores de 2.048 dimensiones; Prefix-MRL de 64 a 2.048'),
    'poolingOrScoring/value': ('امتیازدهی late interaction؛ خروجی چندبرداری', 'Late-interaction scoring; multi-vector output', 'Puntuación late interaction; salida multivector'),
    'features/value': ('متن، تصویر و ویدئو؛ بدون مسیر صوت ثبت‌شده', 'Text, images and video; no recorded audio route', 'Texto, imágenes y vídeo; sin ruta de audio registrada'),
}.items():
    tr('models', omni, 'specializedSpecs/' + path, *values)
op['runGuides'] = [dict(label='Sentence Transformers', engine='Sentence Transformers', href=op['officialUrl'], conditions=[''], evidenceIds=[oc], codeLanguage='python',
    code='from sentence_transformers import MultiVectorEncoder\nmodel = MultiVectorEncoder("tencent/OmniEVIE-4B", device="cuda")\nqueries = model.encode_query(["Search query"], batch_size=1)\ndocuments = model.encode_document(["Document text"], batch_size=1)\nprint(model.similarity(queries, documents))')]
tr('modelProfiles', op, 'runGuides/0/conditions/0',
   'حداقل sentence-transformers 6.3.0 و transformers 5.13.1؛ برای تصویر و ویدئو extras مربوط را نصب کنید. خروجی چندبرداری و حالت فشرده را یکسان نگیرید؛ حافظهٔ activation و رسانه اندازه‌گیری نشده است.',
   'Requires sentence-transformers 6.3.0 and transformers 5.13.1 or newer; install image/video extras as needed. Multi-vector and compressed outputs differ; activation and media memory are unmeasured.',
   'Requiere sentence-transformers 6.3.0 y transformers 5.13.1 o posteriores; instale extras de imagen/vídeo. Las salidas multivector y comprimidas son distintas; memoria de activaciones y medios sin medir.')
workload = dict(id='workload:tencent-omnievie-4b-retrieval-pending', name='', applicationId='enterprise-rag', subapplicationId='retrieval',
    **{field: {'state': 'not-measured'} for field in ['inputLength', 'outputLength', 'contextLength', 'batchSize', 'concurrency', 'arrivalRate']},
    reasoningMode={'state': 'not-applicable'}, reasoningBudget={'state': 'not-applicable'})
upsert('workloads', workload)
tr('workloads', workload, 'name', 'بازیابی چندبرداری OmniEVIE؛ ارزیابی مستقل ثبت نشده', 'OmniEVIE multi-vector retrieval; independent evaluation pending', 'Recuperación multivector OmniEVIE; evaluación independiente pendiente')
assessment = dict(id='specialized-assessment:tencent-omnievie-4b', modelVersionId=omni['id'], modelRevision=omni['version'], kind='embedding', applicationId='enterprise-rag',
    metricName='nDCG@10 (planned evaluation; unmeasured)', metricValue={'state': 'not-measured'}, metricUnit='score', workloadId=workload['id'], limitations=[''], evidenceIds=[oc])
upsert('specializedAssessments', assessment)
tr('specializedAssessments', assessment, 'limitations/0',
   'خروجی چندبرداری است؛ حافظهٔ ایندکس به تعداد بردار هر سند و حالت فشرده‌سازی وابسته است، نه فقط بُعد ۲۰۴۸. کیفیت فارسی آزموده نشده است.',
   'Output is multi-vector; index memory depends on vectors per document and compression, not only the 2,048 dimensions. Persian quality is untested.',
   'La salida es multivector; la memoria del índice depende de vectores por documento y compresión, no solo de 2.048 dimensiones. Calidad persa sin probar.')

for size in [2, 4]:
    key, slug = f'wepocketmodel1.0-{size}b', f'tencent-wepocketmodel-1-0-{size}b'
    model, p, card = new_model(key, slug, f'WePocketModel 1.0 {size}B', 'family:wepocket', 'vision-language', ['text', 'image'],
       (f'مدل چندوجهی {size}B Tencent برای تولید متن، embedding و تصمیم ساختاریافته روی دستگاه؛ بستهٔ MLX مستقل با وزن اصلی یکی نیست.',
        f'Tencent {size}B on-device multimodal model for generation, embeddings and structured decisions; the MLX export is a distinct package.',
        f'Modelo multimodal Tencent {size}B para generación, embeddings y decisiones en el dispositivo; la exportación MLX es un paquete distinto.'),
       ('تولید، embedding و تصمیم روی دستگاه', 'On-device generation, embeddings and decisions', 'Generación, embeddings y decisiones en el dispositivo'),
       ('سه خانوادهٔ قابلیت در یک مدل؛ بستهٔ MLX شامل runtime اختصاصی Apple Silicon است.', 'Three capability families in one model; the MLX package includes its own Apple Silicon runtime.', 'Tres familias de capacidades; el paquete MLX incluye su propio entorno Apple Silicon.'))
    mlx = read(SOURCES / (key + '-mlx-metadata.json'))
    mxrepo, mxsha = mlx['id'], mlx['sha']
    mxurl = 'https://huggingface.co/' + mxrepo
    mxcard = evidence(slug + '-mlx', f'{mxurl}/blob/{mxsha}/README.md', model['exactName'] + ' official MLX package and runtime', 'Tencent', mxsha)
    files = [dict(path=f['rfilename'], bytes=f['size'], url=f'{mxurl}/resolve/{mxsha}/{f["rfilename"]}') for f in mlx['siblings'] if f['rfilename'].endswith('.safetensors')]
    upsert('artifactListings', dict(id='artifact-listing:' + slug + '-mlx', modelVersionId=model['id'], baseModelRepository=model['aliases'][0],
        publisher='Tencent', authority='official', format='safetensors', precision='BF16', variant='MLX BF16', runtimeEngines=['MLX'], repositoryUrl=mxurl, filesUrl=f'{mxurl}/tree/{mxsha}',
        repositoryRevision=mxsha, files=files, totalBytes=sum(f['bytes'] for f in files), verifiedOn=DATE, evidenceIds=[mxcard]))
    p['runGuides'] = [dict(label='MLX / Apple Silicon', engine='MLX', hardwareTarget='apple-silicon', href=f'{mxurl}/blob/{mxsha}/README.md', conditions=[''], evidenceIds=[mxcard]),
                      dict(label='WePM / Transformers / CUDA', engine='Transformers', href=p['officialUrl'], conditions=[''], evidenceIds=[card])]
    tr('modelProfiles', p, 'runGuides/0/conditions/0',
       'runtime همراه همین بسته را روی Apple Silicon اجرا کنید؛ این تبدیل MLX تأیید CUDA، Transformers عمومی یا حداقل RAM نیست. حالت generation، embedding و decision را مطابق راهنما انتخاب کنید.',
       'Use this package’s bundled runtime on Apple Silicon; the MLX conversion does not certify CUDA, generic Transformers or minimum RAM. Select generation, embedding or decision mode as documented.',
       'Use el entorno incluido en Apple Silicon; la conversión MLX no certifica CUDA, Transformers genérico ni RAM mínima. Seleccione generación, embedding o decisión según la guía.')
    tr('modelProfiles', p, 'runGuides/1/conditions/0',
       'کد inference اختصاصی Tencent/WePocketModel و نصب PyTorch 2.10.0 برای CUDA 12.8 را مطابق کارت مدل به کار ببرید؛ صرف بارگذاری با Transformers عمومی کافی نیست. برای 4B ناشر دست‌کم 16GB حافظهٔ GPU پیشنهاد می‌دهد؛ حافظهٔ واقعی به ورودی و طول تولید وابسته است.',
       'Use the Tencent/WePocketModel inference code and the card’s PyTorch 2.10.0 / CUDA 12.8 setup; generic Transformers loading is insufficient. For 4B the publisher recommends at least 16GB GPU memory; actual memory depends on inputs and generation length.',
       'Use el código de inferencia Tencent/WePocketModel y PyTorch 2.10.0 / CUDA 12.8 de la ficha; no basta con Transformers genérico. Para 4B el editor recomienda al menos 16GB de GPU; el uso real depende de entradas y generación.')
    if size == 4:
        p['gpuMemoryRecommendation'] = dict(perDeviceGB=16, evidenceIds=[card])

# Task guidance is explicit; new retrieval models do not become chat candidates.
for model in [omni] + [m for m in r['models'] if m['id'].startswith('model:tencent-wepocketmodel-1-0-')]:
    p = next(p for p in r['modelProfiles'] if p['modelVersionId'] == model['id'])
    app = dict(id='application-assessment:' + model['id'][6:] + '-enterprise-rag', modelVersionId=model['id'], modelRevision=model['version'], applicationId='enterprise-rag',
               basis='declared-capability', outcome={'state': 'not-measured'}, limitations=[''], evidenceIds=p['evidenceIds'], summary='', primaryPurpose=model['kind'] == 'embedding', rationale='')
    upsert('applicationAssessments', app)
    tr('applicationAssessments', app, 'summary', 'embedding و بازیابی سند', 'Embeddings and document retrieval', 'Embeddings y recuperación documental')
    tr('applicationAssessments', app, 'rationale', 'قابلیت embedding در کارت ناشر آمده است؛ کیفیت روی دادهٔ کاربر آزموده نشده است.', 'The publisher documents embeddings; quality on user data has not been tested.', 'El editor documenta embeddings; no se ha probado la calidad con datos del usuario.')
    tr('applicationAssessments', app, 'limitations/0', 'کیفیت فارسی و حافظهٔ اجرای کامل اندازه‌گیری نشده‌اند.', 'Persian quality and full execution memory are unmeasured.', 'Calidad en persa y memoria de ejecución completa sin medir.')
    use = dict(id='model-use:' + model['id'][6:] + ':enterprise-rag', modelVersionId=model['id'], applicationId='enterprise-rag', role='retrieval',
               summary='', description='', distinguishingFeature='', conditions=[''], basis='editorial-analysis', evidenceIds=p['evidenceIds'])
    upsert('modelUseGuidance', use)
    for field in ['summary', 'description', 'distinguishingFeature']:
        source_field = {'summary': 'roleSummary', 'description': 'introduction', 'distinguishingFeature': 'distinguishingFeatures/0'}[field]
        key = bindings['repository.modelProfiles/' + p['id']][source_field]
        tr('modelUseGuidance', use, field, *[texts[l][key] for l in ['fa', 'en', 'es']])
    tr('modelUseGuidance', use, 'conditions/0', 'قالب query/document و مسیر اختصاصی همین بسته را رعایت کنید.', 'Use this package’s documented query/document format and runtime.', 'Use el formato query/document y el entorno documentados para este paquete.')

# One stable announcement ID per editorial change, never generated during builds.
updates = read(ROOT / 'content/guides/updates.json')
def announce(id, kind, target, fa, en, es):
    row = dict(id=id, guide='llm', date=DATE, kind=kind, target=target, copy={l:dict(title=v[0], summary=v[1]) for l,v in zip(['fa','en','es'],[fa,en,es])})
    updates[:] = [x for x in updates if x['id'] != id]
    updates.insert(0,row)
announce('omnievie4b', 'model', omni['id'],
 ('OmniEVIE-4B برای بازیابی چندوجهی', 'مدل ۴٫۵۴ میلیاردی، خروجی چندبرداری و مسیر Sentence Transformers با فایل‌های پین‌شده اضافه شدند.'),
 ('OmniEVIE-4B for multimodal retrieval', 'Added the 4.54B model, multi-vector output and Sentence Transformers route with pinned files.'),
 ('OmniEVIE-4B para recuperación multimodal', 'Modelo de 4,54B, salida multivector y ruta Sentence Transformers con archivos fijados.'))
announce('wepmmlx', 'model', 'model:tencent-wepocketmodel-1-0-4b',
 ('WePocketModel؛ بسته‌های MLX روی Apple Silicon', 'مدل‌های ۲B و ۴B و بسته‌های مستقل MLX ثبت شدند؛ تبدیل MLX تأیید اجرای CUDA نیست.'),
 ('WePocketModel: MLX on Apple Silicon', 'Recorded the 2B and 4B models and separate MLX packages; MLX does not establish CUDA support.'),
 ('WePocketModel: MLX en Apple Silicon', 'Modelos 2B y 4B y paquetes MLX separados; MLX no confirma soporte CUDA.'))
announce('runtime1128', 'software', 'Ollama',
 ('Ollama 0.40.19 و اصلاح‌های llama.cpp', 'تاریخچهٔ Inkling، فشرده‌سازی Engram و اصلاح‌های CUDA، HIP و Metal ثبت شدند؛ پایدار و پیش‌انتشار جدا ماندند.'),
 ('Ollama 0.40.19 and llama.cpp fixes', 'Recorded Inkling history, Engram compaction and CUDA, HIP and Metal fixes; stable and prerelease remain distinct.'),
 ('Ollama 0.40.19 y correcciones llama.cpp', 'Historial Inkling, compactación Engram y correcciones CUDA, HIP y Metal; estable y prelanzamiento separados.'))
announce('gpufit1128', 'model', 'model:qwen-qwen3-8b',
 ('پیشنهاد GPU با هندسهٔ حافظهٔ هر مدل', 'پوشش مدل‌ها گسترش یافت؛ برآورد اجرای متن، ظرفیت صرف وزن و پیکربندی ناشر جدا و قابل فیلتر شدند.'),
 ('GPU advice from model-specific cache geometry', 'Expanded coverage with filterable text execution estimates, weight-capacity screens and publisher configurations.'),
 ('Recomendaciones GPU con geometría específica', 'Mayor cobertura con filtros para estimaciones textuales, capacidad de pesos y configuraciones del editor.'))
r['updatedOn'] = DATE
catalog_manifest = read(DATA / 'v0.3.0/manifest.json')
catalog_manifest['asOf'] = DATE
catalog_manifest['tables20261128'] = dict(modelsAdded=3, softwareReleasesAdded=len(release_copy), sourceDirectory='../sources/tables-2026-11-28',
    nativeCacheGeometries=sum('gpuMemory' in p for p in r['modelProfiles']), runtimeTested=False,
    scope='Per-model GPU advice; text-only KV and GDN state estimates, separate weight-capacity screens and publisher configurations; stable defaults retained.')
write(DATA / 'v0.3.0/manifest.json', catalog_manifest)
write_repository(DATA / 'v0.3.0/repository.json', r)
write(DATA / 'locales/record-bindings.json', bindings)
for lang, values in texts.items():
    used = {key for paths in bindings.values() for key in paths.values()}
    write(DATA / f'locales/records.{lang}.json', {key: value for key, value in values.items() if key in used})
write(ROOT / 'content/guides/updates.json', updates)
print('Applied November 28 review without changing manual article relationships or publication dates.')
