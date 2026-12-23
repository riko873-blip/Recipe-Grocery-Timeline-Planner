import { svelte } from '@sveltejs/vite-plugin-svelte';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

const file = (path) => fileURLToPath(new URL(path, import.meta.url));

export default defineConfig(({ mode }) => {
  // The preview is one self-contained page with sample recipes and no server.
  const preview = mode === 'preview';
  return {
    plugins: [svelte(), ...(preview ? [viteSingleFile()] : [])],
    resolve: { alias: { '#api': file(preview ? './src/lib/api-preview.js' : './src/lib/api.js') } },
    build: { outDir: preview ? 'dist-preview' : 'dist' },
    server: { proxy: { '/api': 'http://127.0.0.1:9930' } },
  };
});
