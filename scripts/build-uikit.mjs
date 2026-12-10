import { cp, readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const modules = join(root, 'node_modules');
const runtime = join(root, 'app', 'public');
const kit = join(modules, 'uikit-lit');

// Compile with the upstream tsconfig first. Its class fields assign through
// Lit's reactive setters. Browser-native field definitions would shadow them.
await cp(join(kit, 'src/assets'), join(kit, 'dist/assets'), { recursive: true });

// Library mode embeds the kit's new URL(...woff2, import.meta.url) assets.
// NeoCloud source imports retain UTF-8 files, so the WOFF2 bytes travel as data URLs.
const result = await build({
  root,
  configFile: false,
  publicDir: false,
  base: './',
  build: {
    target: 'es2022',
    minify: true,
    write: false,
    lib: { entry: join(root, 'scripts/uikit-entry.js'), formats: ['es'], fileName: () => 'uikit.js' },
    rolldownOptions: { output: { codeSplitting: false } },
  },
});

const output = (Array.isArray(result) ? result : [result]).flatMap(build => build.output);
const [bundle] = output;
if (output.length !== 1 || bundle.type !== 'chunk' || bundle.fileName !== 'uikit.js' ||
    bundle.imports.length || bundle.dynamicImports.length) {
  throw new Error('Expected one self-contained Fleet UIKit module');
}

const manifest = JSON.parse(await readFile(join(root, 'package.json'), 'utf8'));
const notices = [
  `Fleet uikit-lit (MIT)\nSource: ${manifest.devDependencies['uikit-lit']}`,
  await readFile(join(kit, 'THIRD_PARTY_NOTICES.md'), 'utf8'),
  'The Telemetry window uses glyphs from @phosphor-icons/core 2.1.1 under the Phosphor Icons license above.',
];
const fonts = join(kit, 'src/assets/fonts');
for (const file of (await readdir(fonts)).filter(name => name.startsWith('OFL-')).sort()) {
  notices.push(`${file}\n\n${await readFile(join(fonts, file), 'utf8')}`);
}
for (const [name, file] of [
  ['lit', 'LICENSE'], ['lit-html', 'LICENSE'], ['lit-element', 'LICENSE'],
  ['@lit/reactive-element', 'LICENSE'], ['@lit/context', 'LICENSE'], ['kiwi.js', 'COPYING.txt'],
]) {
  notices.push(`${name}\n\n${await readFile(join(modules, name, file), 'utf8')}`);
}

await writeFile(join(runtime, 'uikit.js'), bundle.code);
await writeFile(join(runtime, 'uikit-notices.txt'),
  notices.map(text => text.trim().replace(/[ \t]+$/gm, '')).join('\n\n') + '\n');
