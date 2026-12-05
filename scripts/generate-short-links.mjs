import { createServer } from 'vite';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { allocateShortLinks } from '../src/lib/short-links.mjs';

const server = await createServer({ optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true, hmr: false }, appType: 'custom', logLevel: 'error' });
try {
  const { articles } = await server.ssrLoadModule('/src/lib/content/index.ts');
  const { guideCollections } = await server.ssrLoadModule('/src/lib/guides.ts');
  const { getLocalizedGuideCollections } = await server.ssrLoadModule('/src/lib/localized-guide-collections.ts');
  const { presentations } = await server.ssrLoadModule('/src/lib/presentations.ts');
  const targets = [];
  for (const locale of ['fa', 'en', 'es']) {
    const base = locale === 'fa' ? '' : `/${locale}`;
    targets.push(...['articles', 'guides', 'slides', 'media', 'resume', 'thought'].map(section => `${base}/${section}/`));
    for (const article of articles.filter(article => article.lang === locale)) targets.push(`${base}/articles/${article.slug}/`);
    for (const collection of (locale === 'fa' ? guideCollections : getLocalizedGuideCollections(locale)).filter(item => item.status === 'published')) {
      const path = `${base}/guides/${collection.slug}/`;
      if(collection.slug==='llm')targets.push(...['models','gpu','deployment','benchmarks','notes'].map(section=>`${path}${section}/`));
      targets.push(path, ...collection.items.map(item => `${path}#${item.id}`));
    }
    for (const presentation of presentations) targets.push(`${base}/slides/${presentation.slug}/`);
  }
  const previous = JSON.parse(await readFile('config/short-links.json', 'utf8'));
  const { reservations, active } = allocateShortLinks(targets, previous);
  await mkdir('.build/generated', { recursive: true });
  await writeFile('config/short-links.json', JSON.stringify(reservations, null, 2) + '\n');
  await writeFile('.build/generated/short-links.json', JSON.stringify(active, null, 2) + '\n');
  await writeFile('.build/public/short-links.json', JSON.stringify(active) + '\n');
  // Keep the old module working for cached HTML; new HTML embeds the resolver.
  await writeFile('.build/public/short-link-core.js', await readFile('src/lib/short-links.mjs', 'utf8'));
  await mkdir('.build/deployment', { recursive: true });
  const rules = Object.entries(active).map(([code, target]) => ({
    source: `https://ziabary.ir/?t=${code}`,
    destination: `https://ziabary.ir${target}`,
    status: 301,
    preserveQueryString: false
  }));
  await writeFile('.build/deployment/short-link-redirects.json', JSON.stringify(rules, null, 2) + '\n');
  console.log(`Short links: ${Object.keys(active).length} published destinations; ${Object.keys(reservations).length} reserved codes.`);
} finally { await server.close(); }
