// The same habits headlines/measure.py looked for, so the page can spot them in a headline of yours.
export const HABITS = {
  exclaim: /!/, question: /\?/, how: /^(why|how|what)\b/i,
  cheer: /\b(best|love|amazing|awesome|beautiful|great|wonderful|brilliant|perfect|happy|incredible|hilarious)\b/i,
  you: /\byou(r|'re|’re)?\b/i,
  gloom: /\b(worst|never|hate|wrong|awful|terrible|bad|sad|angry|scary|horrible|nothing|dead|death)\b/i,
  number: /\d/, this: /\b(this|these)\b/i, person: /\b(he|she|his|her|him)\b/i,
};
export const spot = (headline) => Object.keys(HABITS).filter((k) => HABITS[k].test(headline.trim()));
export const rate = ([, shown, clicked]) => clicked / shown;
export const percent = (x) => `${(x * 100).toFixed(1)}%`;
export const says = (lift) => (Math.abs(lift) < 2 ? 'made hardly any difference' : `got ${Math.round(Math.abs(lift))}% ${lift > 0 ? 'more' : 'fewer'} clicks`);
