// Packs the page, the results and the lettering into one file: node headlines/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const here = (p) => new URL(p, import.meta.url), text = (p) => readFileSync(here(p), 'utf8').replaceAll('\r\n', '\n');
const font = (n) => readFileSync(here(`fonts/${n}.woff2`)).toString('base64');

export function page() {
  const r = JSON.parse(text('results.json')), n = (x) => x.toLocaleString('en-CA'), h = r.habits, lift = (k) => String(Math.round(Math.abs(h[k].lift)));
  const put = {
    FAT: font('passion-one-latin-700-normal'), TEXT: font('asap-latin-500-normal'), BOLD: font('asap-latin-700-normal'),
    CODE: (text('headlines.js') + text('page/page.js')).replaceAll('export ', ''), RESULTS: JSON.stringify(r), PAIRS: JSON.stringify(JSON.parse(text('pairs.json')).map((p) => [p.won, p.lost])).replaceAll('<', '\\u003c'),
    TESTS: n(r.tests), HEADLINES: n(r.headlines), SHOWN: String(Math.round(r.shown / 1e6)), QUESTION: lift('question'), EXCLAIM: lift('exclaim'), PERSON: lift('person'), PROMISED: r.curse.promised, DELIVERED: r.curse.delivered, AGAIN: r.curse.again,
  };
  return text('page/source.html').replace(/@@([A-Z]+)@@/g, (_, k) => { if (!(k in put)) throw new Error(k); return put[k]; });
}

if (process.argv[1]?.endsWith('build.mjs')) writeFileSync(here('index.html'), page());
