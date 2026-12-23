import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after, test } from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import ts from 'typescript';
import { createServer } from 'vite';

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({
  root,
  configFile: join(root, 'vite.config.ts'),
  server: { middlewareMode: true },
  appType: 'custom',
});
after(() => vite.close());
const { LocaleProvider, translate } = await vite.ssrLoadModule('/src/i18n.tsx');
const { LanguageGate } = await vite.ssrLoadModule('/src/components/LanguageGate.tsx');
const { english } = await vite.ssrLoadModule('/src/locales/en.ts');
const constants = await vite.ssrLoadModule('/src/lib/constants.ts');

test('translates labels and interpolates values in both languages', () => {
  assert.equal(translate('en-US', '原始文本'), 'Original text');
  assert.equal(translate('zh-CN', '原始文本'), '原始文本');
  const message = '共处理 {count} 处敏感信息，耗时 {ms} ms。';
  assert.equal(translate('en-US', message, { count: 3, ms: 12 }), 'Processed 3 sensitive items in 12 ms.');
  assert.equal(translate('zh-CN', message, { count: 3, ms: 12 }), '共处理 3 处敏感信息，耗时 12 ms。');
  assert.equal(translate('en-US', 'Unrecognized message'), 'Unrecognized message');
});

test('translated messages preserve interpolation parameters', () => {
  const parameters = (message) => [...message.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();
  for (const [source, translated] of Object.entries(english)) {
    assert.deepEqual(parameters(translated), parameters(source), source);
  }
});

test('all static interface messages and entity labels have English translations', async () => {
  const messages = new Set();
  async function collect(directory) {
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name);
      if (entry.isDirectory()) await collect(path);
      else if (entry.name.endsWith('.tsx')) {
        const source = ts.createSourceFile(path, await readFile(path, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
        function visit(node) {
          if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 't'
            && node.arguments[0] && ts.isStringLiteral(node.arguments[0]) && /\p{Script=Han}/u.test(node.arguments[0].text)) {
            messages.add(node.arguments[0].text);
          }
          ts.forEachChild(node, visit);
        }
        visit(source);
      }
    }
  }
  await collect(join(root, 'src'));
  for (const meta of Object.values(constants.ENTITY_META)) messages.add(meta.label);
  messages.add(constants.DEFAULT_ENTITY_META.label);
  for (const label of Object.values(constants.KEY_SOURCE_LABEL)) messages.add(label);
  const missing = [...messages].filter((message) => !english[message]);
  assert.deepEqual(missing, []);
});

test('first run shows the chooser and a saved language opens the application', () => {
  const previous = globalThis.window;
  const render = (saved) => {
    globalThis.window = { localStorage: { getItem: () => saved } };
    return renderToStaticMarkup(React.createElement(LocaleProvider, null,
      React.createElement(LanguageGate, null, React.createElement('p', null, 'Application content'))));
  };
  try {
    assert.match(render(null), /Choose a language/);
    assert.match(render('invalid'), /Choose a language/);
    assert.match(render('en-US'), /Application content/);
    assert.match(render('zh-CN'), /Application content/);
  } finally {
    if (previous === undefined) delete globalThis.window;
    else globalThis.window = previous;
  }
});
