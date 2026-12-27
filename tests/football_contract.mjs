// Offline grid for api/football.js: no network, no key, zero cost.
// Usage: node tests/football_contract.mjs ./api/football.js
import path from 'node:path'; import { pathToFileURL } from 'node:url';
process.env.API_FOOTBALL_KEY = 'test'; process.env.KV_REST_API_URL = 'https://kv.test'; process.env.KV_REST_API_TOKEN = 'test';
const handler = (await import(pathToFileURL(path.resolve(process.argv[2] || './api/football.js')).href)).default;
const DAY = 864e5, day = new Date().toISOString().slice(0, 10), at = n => new Date(Date.now() + n * DAY).toISOString();
const ev = (id, date, name, state, h, a, hs, as, clock) => ({ id: String(id), date, status: { displayClock: clock || "0'", type: { name, state } }, competitions: [{ competitors: [
  { homeAway: 'home', score: String(hs), team: { displayName: h, logo: 'h.png' } }, { homeAway: 'away', score: String(as), team: { displayName: a, logo: 'a.png' } }] }] });
const noon = day + 'T12:00Z';
let espn, old, kv, hits;
const J = (o, status = 200) => new Response(JSON.stringify(o), { status });
globalThis.fetch = async (u, o) => {
  u = String(u);
  if (u.startsWith('https://kv.test/get/')) return J({ result: kv.get(decodeURIComponent(u.slice(20))) ?? null });
  if (u.startsWith('https://kv.test')) { const c = JSON.parse(o.body); if (c[0] === 'SET') kv.set(c[1], c[2]); return J({ result: 'OK' }); }
  if (u.includes('espn.com')) { hits.espn++; if (espn === 'down') return J({}, 503);
    if (u.includes('/standings')) return J({ children: [{ standings: { entries: [[2, 'Al Nassr', 40], [1, 'Al Hilal', 43]].map(([r, n, p]) => ({ team: { displayName: n, logos: [{ href: 'l.png' }] }, stats: [{ name: 'rank', value: r }, { name: 'points', value: p }, { name: 'gamesPlayed', value: 16 }] })) } }] });
    if (u.includes('/statistics')) return J({ stats: [{ name: 'goalsLeaders', leaders: [{ value: 20, shortDisplayValue: 'M: 14, G: 20: A: 4', athlete: { displayName: 'Ivan Toney', team: { displayName: 'Al Ahli' } } }] }] });
    const m = /dates=(\d+)/.exec(u)[1]; return J({ events: espn.filter(e => e.date.replace(/-/g, '').startsWith(m)) }); }
  if (u.includes('api-sports.io')) { hits.old++; return J(old === 'refused' ? { errors: { access: 'suspended' }, response: [] } : { errors: [], response: [{ fixture: { id: 9, date: noon, status: { short: 'NS', elapsed: null } }, league: { id: 39 }, teams: { home: { name: 'Old A' }, away: { name: 'Old B' } }, goals: { home: null, away: null } }] }); }
  throw new Error('unexpected address ' + u);
};
const ask = async query => { const r = { code: 200, h: {}, setHeader(k, v) { this.h[k] = v; }, status(c) { this.code = c; return this; }, json(o) { this.body = o; return this; } }; await handler({ query }, r); return r; };
const set = (e, o) => { espn = e; old = o; kv = new Map(); hits = { espn: 0, old: 0 }; };
let bad = 0; const ok = (n, c) => { console.log((c ? 'ok   ' : 'FAIL ') + n); if (!c) bad++; };
const world = [ev(1, noon, 'STATUS_SECOND_HALF', 'in', 'Al Hilal', 'Al Nassr', 2, 1, "90'+3'"), ev(2, noon, 'STATUS_FULL_TIME', 'post', 'A', 'B', 0, 0), ev(3, noon, 'STATUS_POSTPONED', 'post', 'C', 'D', 0, 0),
  ...Array.from({ length: 12 }, (_, i) => ev(100 + i, at(3 + i * 4), 'STATUS_SCHEDULED', 'pre', 'H' + i, 'Al Hilal', 0, 0))];

set(world, 'refused'); let r = await ask({ league: 'spl' }), f = r.body.fixtures || [], u = r.body.upcoming || [], one = id => f.find(x => x.id === id) || {};
ok('old source refuses: matches still come', r.code === 200 && f.length === 3 && u.length === 10);
ok('live match: score, minute, Al-Hilal spelled as the app looks for it', one(1).status === '2H' && one(1).elapsed === 90 && one(1).homeScore === 2 && one(1).home === 'Al-Hilal');
ok('finished 0-0 keeps its score', one(2).status === 'FT' && one(2).homeScore === 0);
ok('postponed has no score', one(3).status === 'PST' && one(3).homeScore === null);
ok('next matches: in order, no score, none in the past', u.length > 0 && u.every((x, i) => x.homeScore === null && Date.parse(x.time) > Date.now() && (!i || u[i - 1].time <= x.time)));
const n = hits.espn; await ask({ league: 'spl' }); ok('second ask comes from the cache', hits.espn === n && n > 0);
r = await ask({ type: 'live' }); ok('live list', r.code === 200 && r.body.live.length > 0 && r.body.today.length > 0);
r = await ask({ league: 'spl', type: 'standings' }); ok('table sorted, Al-Hilal first', (r.body.standings[0] || {}).team === 'Al-Hilal' && r.body.standings[0].points === 43);
r = await ask({ league: 'spl', type: 'topscorers' }); ok('scorers', (r.body.scorers[0] || {}).goals === 20 && r.body.scorers[0].assists === 4);
ok('old source not asked while the new one works', hits.old === 0);
set([], 'refused'); r = await ask({ league: 'nations' }); ok('a real break: empty, no error, stops after 4 months', r.code === 200 && r.body.upcoming.length === 0 && hits.espn === 4);
set('down', 'fine'); r = await ask({ league: 'epl' }); ok('new source down: the old one answers', r.code === 200 && r.body.fixtures[0].home === 'Old A');
set('down', 'refused'); r = await ask({ league: 'epl' }); ok('both down: says so, and saves nothing', r.code === 500 && /refused/.test(r.body.error) && kv.size === 0);
r = await ask({ league: 'nope' }); ok('unknown league: 400', r.code === 400);
console.log(bad ? `${bad} FAILED` : 'all passed'); process.exit(bad ? 1 : 0);
