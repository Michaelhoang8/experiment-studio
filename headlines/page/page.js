
const $ = (id) => document.getElementById(id), n = (x) => x.toLocaleString('en-CA');
$('star').setAttribute('d', Array.from({ length: 36 }, (_, i) => { const a = (i * Math.PI) / 18, r = i % 2 ? 98 : 124; return `${i ? 'L' : 'M'}${(Math.cos(a) * r).toFixed(1)} ${(Math.sin(a) * r).toFixed(1)}`; }).join('') + 'Z');

let deck = [], now = null, asked = 0, right = 0;
function next() {
  if (!deck.length) deck = PAIRS.map((_, i) => i).sort(() => Math.random() - 0.5);
  const [won, lost] = PAIRS[deck.pop()], flip = Math.random() < 0.5;
  now = flip ? [lost, won] : [won, lost]; now.win = flip ? 1 : 0;
  ['a', 'b'].forEach((id, i) => { const b = $(id); b.className = 'head'; b.disabled = false; b.textContent = now[i][0]; });
  $('next').hidden = true; $('say').textContent = asked ? `${right} right out of ${asked}. Pick one.` : 'Pick one.';
}
function choose(i) {
  asked++; const good = i === now.win; if (good) right++;
  ['a', 'b'].forEach((id, k) => { const b = $(id), s = document.createElement('span'); b.disabled = true; b.classList.add(k === now.win ? 'won' : 'lost'); if (k === i) b.classList.add('mine'); s.textContent = `${percent(rate(now[k]))} of ${n(now[k][1])} readers clicked`; b.append(s); });
  const times = rate(now[now.win]) / rate(now[1 - now.win]);
  $('say').textContent = `${good ? 'Yes!' : 'No!'} It got ${times.toFixed(1)} times the clicks. You're ${right} for ${asked}.`;
  $('next').hidden = false; $('next').focus({ preventScroll: true, focusVisible: false });
}
$('a').onclick = () => choose(0); $('b').onclick = () => choose(1); $('next').onclick = next;

const SPAN = 28, at = (x) => 50 + (x / SPAN) * 50;
for (const h of Object.values(RESULTS.habits)) {
  const row = document.createElement('div'), up = h.lift > 0, name = document.createElement('span'), t = document.createElement('div'); row.className = 'bar'; t.className = 'track'; name.textContent = h.name;
  t.innerHTML = `<i class="${up ? 'up' : 'down'}" style="left:${Math.min(50, at(h.lift))}%;width:${Math.abs(h.lift / SPAN) * 50}%"></i><u style="left:${at(h.low)}%;width:${((h.high - h.low) / SPAN) * 50}%"></u><b style="${up ? `left:calc(${at(h.high)}% + 10px)` : `right:calc(${100 - at(h.low)}% + 10px)`}">${up ? '+' : '−'}${Math.abs(h.lift).toFixed(0)}%</b>`;
  row.append(name, t); $('chart').append(row);
}
$('z').style.setProperty('--h', `${Math.max(200, (RESULTS.curse.delivered / RESULTS.curse.promised) * 380)}px`);

function mine() {
  const found = spot($('mine').value), box = $('found'); box.replaceChildren();
  for (const k of found.sort((a, b) => RESULTS.habits[b].lift - RESULTS.habits[a].lift)) { const h = RESULTS.habits[k], li = document.createElement('li'), a = document.createElement('span'), b = document.createElement('span'); li.className = Math.abs(h.lift) < 2 ? '' : h.lift > 0 ? 'up' : 'down'; a.textContent = h.name; b.textContent = says(h.lift); li.append(a, b); box.append(li); }
  if (!found.length) { const li = document.createElement('li'); li.textContent = $('mine').value.trim() ? 'None of the habits I measured are in this one.' : 'Type a headline and I’ll look for the habits above.'; box.append(li); }
}
$('mine').oninput = mine; mine(); next();
