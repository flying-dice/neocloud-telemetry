import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const read = path => readFile(new URL(path, import.meta.url), 'utf8');

export default defineConfig({
  base: './',
  publicDir: false,
  plugins: [
    svelte(),
    {
      name: 'telemetry-release-notices',
      apply: 'build',
      transformIndexHtml: {
        order: 'post',
        handler(html) {
          // Wait for the mount to have a trailing slash before the browser preloads relative assets.
          const tags = [];
          const entry = html.replace(/^ *<(?:script type="module"[^>]+><\/script|link rel="stylesheet"[^>]+)>/gm, tag => {
            tags.push(tag);
            return '';
          });
          if (tags.length !== 2) throw new Error('Expected the Telemetry module and stylesheet');
          const page = entry.replace('</body>', `  <template id="telemetry-assets">${tags.join('\n')}</template>
  <script>document.head.append(document.getElementById('telemetry-assets').content);</script>
</body>`);
          // Allow only the page's own inline scripts, by hash, and same-origin assets.
          const hashes = [...page.matchAll(/<script>([\s\S]*?)<\/script>/g)]
            .map(([, code]) => `'sha256-${createHash('sha256').update(code).digest('base64')}'`);
          const policy = `default-src 'self'; script-src 'self' ${hashes.join(' ')}; img-src 'self' data:; style-src 'self' 'unsafe-inline'; `
            + "font-src 'self' data:; form-action 'self'; object-src 'none'; base-uri 'none'";
          return page.replace('<meta name="referrer"', `<meta http-equiv="Content-Security-Policy" content="${policy}">\n  <meta name="referrer"`);
        },
      },
      async generateBundle() {
        const kit = './node_modules/uikit-lit/';
        const manifest = JSON.parse(await read('./package.json'));
        const fonts = (await readdir(new URL(kit + 'src/assets/fonts/', import.meta.url)))
          .filter(name => name.startsWith('OFL-')).sort();
        const files = [
          kit + 'THIRD_PARTY_NOTICES.md',
          ...fonts.map(name => kit + 'src/assets/fonts/' + name),
          ...['lit', 'lit-html', 'lit-element', '@lit/reactive-element', '@lit/context'].map(name => './node_modules/' + name + '/LICENSE'),
          './node_modules/kiwi.js/COPYING.txt',
          './node_modules/svelte/LICENSE.md',
        ];
        const texts = await Promise.all(files.map(async file => file.split('/').slice(2).join('/') + '\n\n' + await read(file)));
        this.emitFile({ type: 'asset', fileName: 'notices.txt',
          source: ['Fleet uikit-lit (MIT)\nSource: ' + manifest.devDependencies['uikit-lit'], ...texts,
            'The Telemetry window uses glyphs from @phosphor-icons/core 2.1.1 under the Phosphor Icons license above.']
            .join('\n\n') });
      },
    },
  ],
  build: {
    outDir: 'app/public',
    emptyOutDir: true,
    target: 'es2022',
    // Keep light-dark() native so each element resolves Kit tokens in its own color-scheme.
    cssTarget: ['chrome123', 'edge123', 'firefox120', 'safari17.5'],
    // NeoCloud's app source storage preserves UTF-8 assets. Inline binary font files into the build.
    assetsInlineLimit: file => file.endsWith('.woff2'),
  },
  server: {
    ...(process.env.TELEMETRY_API_ORIGIN && {
      proxy: { '/api': { target: process.env.TELEMETRY_API_ORIGIN, changeOrigin: true } },
    }),
  },
});
