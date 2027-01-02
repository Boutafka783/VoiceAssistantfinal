'use strict';
// Zevorix Agent Browser - small linear HTML parser and information extraction. No dependencies.
const VOID = new Set('area base br col embed hr img input link meta source track wbr'.split(' '));
const RAW = new Set(['script', 'style', 'textarea', 'title']);
const DROP = new Set('script style noscript template svg canvas iframe textarea select button'.split(' '));
const BLOCK = new Set('p div li h1 h2 h3 h4 h5 h6 tr section article blockquote pre table ul ol dl dt dd header main br hr'.split(' '));
const CLOSES = { li: ['li'], tr: ['tr', 'td', 'th'], td: ['td', 'th'], th: ['td', 'th'], p: ['p'], dt: ['dt', 'dd'], dd: ['dt', 'dd'], option: ['option'] };
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', euro: '€', pound: '£', yen: '¥', deg: '°', micro: 'µ', ohm: 'Ω', Omega: 'Ω', plusmn: '±', times: '×', ndash: '–', mdash: '—' };

const decode = (s) => s.replace(/&(#x[0-9a-f]{1,6}|#\d{1,7}|[a-z]{2,8});/gi, (m, e) => {
    if (e[0] !== '#') return Object.hasOwn(ENT, e) ? ENT[e] : m;
    const n = /x/i.test(e[1]) ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
    return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : m;
});

function parse(html) {
    const root = { tag: '#root', attrs: {}, kids: [] };
    const stack = [root];
    const tagRe = /<(\/?)([a-zA-Z][^\s/>]{0,40})/y;
    const attrRe = /[\s/]*([^\s/>=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/y;
    const lower = html.toLowerCase();
    let i = 0, nodes = 0;
    const text = (t) => { if (t) stack[stack.length - 1].kids.push(decode(t)); };
    while (i < html.length && nodes < 60000) {
        const lt = html.indexOf('<', i);
        if (lt < 0) { text(html.slice(i)); break; }
        text(html.slice(i, lt));
        if (html.startsWith('<!--', lt)) { const e = html.indexOf('-->', lt + 4); i = e < 0 ? html.length : e + 3; continue; }
        if (html[lt + 1] === '!' || html[lt + 1] === '?') { const e = html.indexOf('>', lt); i = e < 0 ? html.length : e + 1; continue; }
        tagRe.lastIndex = lt;
        const m = tagRe.exec(html);
        if (!m) { text('<'); i = lt + 1; continue; }
        const tag = m[2].toLowerCase();
        const attrs = Object.create(null);
        let p = tagRe.lastIndex, a;
        for (attrRe.lastIndex = p; (a = attrRe.exec(html)); p = attrRe.lastIndex) attrs[a[1].toLowerCase()] = decode(a[2] ?? a[3] ?? a[4] ?? '');
        const gt = html.indexOf('>', p);
        i = gt < 0 ? html.length : gt + 1;
        if (m[1]) {
            for (let k = stack.length - 1; k > 0; k--) if (stack[k].tag === tag) { stack.length = k; break; }
            continue;
        }
        if (CLOSES[tag]) while (stack.length > 1 && CLOSES[tag].includes(stack[stack.length - 1].tag)) stack.pop();
        const el = { tag, attrs, kids: [] };
        nodes++;
        stack[stack.length - 1].kids.push(el);
        if (RAW.has(tag)) {
            let e = lower.indexOf('</' + tag, i);
            if (e < 0) e = html.length;
            el.kids.push(tag === 'title' ? decode(html.slice(i, e)) : html.slice(i, e));
            const close = html.indexOf('>', e);
            i = close < 0 ? html.length : close + 1;
        } else if (!VOID.has(tag) && html[gt - 1] !== '/' && stack.length < 200) stack.push(el);
    }
    return root;
}

// Text a visitor cannot see is a common place to hide instructions for agents: skip it.
const hidden = (n) => 'hidden' in n.attrs || n.attrs['aria-hidden'] === 'true' ||
    /display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])/i.test(n.attrs.style || '');

function find(node, pred, out = []) {
    for (const k of node.kids) if (typeof k !== 'string') { if (pred(k)) out.push(k); find(k, pred, out); }
    return out;
}
function textOf(node) {
    let s = '';
    for (const k of node.kids) {
        if (typeof k === 'string') s += k.replace(/\s+/g, ' ');
        else if (!DROP.has(k.tag) && !hidden(k)) { const t = textOf(k); s += BLOCK.has(k.tag) ? '\n' + t + '\n' : (k.tag === 'td' || k.tag === 'th' ? t + ' ' : t); }
    }
    return s;
}
const clean = (s) => s.replace(/[ \t\u00a0]+/g, ' ').replace(/ *\n */g, '\n').replace(/\n{3,}/g, '\n\n').trim();
const line = (n, max = 200) => clean(textOf(n)).replace(/\n+/g, ' ').slice(0, max);

const CUR = '(?:US\\$|\\$|€|£|¥|USD|EUR|GBP|TND|DZD|MAD|EGP|SAR|AED|DT|د\\.ت|دينار|د\\.إ|درهم|ر\\.س|ريال|ج\\.م|جنيه|دج|دولار|يورو)';
const NUM = '\\d{1,9}(?:[ ,.\\u00a0\\u202f]\\d{3}){0,4}(?:[.,]\\d{1,3})?';
const PRICE_RE = new RegExp(`(?<![\\p{L}\\d])(?:${CUR}\\s?${NUM}|${NUM}\\s?${CUR})(?![\\p{L}\\d])`, 'gu');

function fromJsonLd(doc) {
    const prices = [], specs = [];
    let seen = 0;
    const walk = (o, name, depth) => {
        if (!o || typeof o !== 'object' || depth > 8 || ++seen > 3000) return;
        if (Array.isArray(o)) return o.forEach(x => walk(x, name, depth + 1));
        const nm = typeof o.name === 'string' ? o.name.slice(0, 120) : name;
        const price = o.price ?? o.lowPrice;
        if (price !== undefined && price !== null && typeof price !== 'object') prices.push({ value: `${price} ${o.priceCurrency || ''}`.trim().slice(0, 40), context: nm || '' });
        if (o['@type'] === 'PropertyValue' && o.name && o.value !== undefined) specs.push({ name: String(o.name).slice(0, 80), value: `${o.value} ${o.unitText || ''}`.trim().slice(0, 160) });
        for (const v of Object.values(o)) walk(v, nm, depth + 1);
    };
    for (const s of find(doc, n => n.tag === 'script' && /ld\+json/i.test(n.attrs.type || ''))) {
        try { walk(JSON.parse(s.kids.join('')), '', 0); } catch (_) { /* invalid JSON-LD */ }
    }
    return { prices, specs };
}

const uniq = (list, key, max) => [...new Map(list.map(x => [key(x), x])).values()].slice(0, max);

function extract(html, baseUrl) {
    const doc = parse(html);
    const first = (tag) => find(doc, n => n.tag === tag)[0];
    const title = first('title') ? line(first('title')) : '';
    const meta = find(doc, n => n.tag === 'meta');
    const metaOf = (k) => (meta.find(n => (n.attrs.name || n.attrs.property || '').toLowerCase() === k) || { attrs: {} }).attrs.content || '';
    const ld = fromJsonLd(doc);
    const body = first('body') || doc;

    let base = baseUrl;
    const links = [];
    for (const a of find(body, n => n.tag === 'a' && n.attrs.href)) {
        try {
            const u = new URL(a.attrs.href, base);
            u.hash = '';
            if (u.protocol === 'http:' || u.protocol === 'https:') links.push({ url: u.href, text: line(a, 120) });
        } catch (_) { /* bad href */ }
    }
    // Main content: <main>/<article> when large enough; otherwise the body without navigation chrome.
    let main = [first('main'), first('article')].find(n => n && line(n, 600).length >= 500);
    const strip = (n) => ({ ...n, kids: n.kids.filter(k => typeof k === 'string' || !['nav', 'footer', 'aside'].includes(k.tag)).map(k => typeof k === 'string' ? k : strip(k)) });
    main = strip(main || body);
    const text = clean(textOf(main));

    const tables = [], specs = [...ld.specs];
    for (const t of find(main, n => n.tag === 'table' && !hidden(n)).slice(0, 15)) {
        const rows = find(t, n => n.tag === 'tr').slice(0, 60).map(tr => tr.kids.filter(c => c.tag === 'td' || c.tag === 'th').slice(0, 12).map(c => line(c, 160))).filter(r => r.some(Boolean));
        if (!rows.length) continue;
        tables.push(rows);
        for (const r of rows) if (r.length === 2 && r[0] && r[1] && r[0].length <= 80) specs.push({ name: r[0], value: r[1] });
    }
    for (const dl of find(main, n => n.tag === 'dl')) {
        let term = '';
        for (const c of find(dl, n => n.tag === 'dt' || n.tag === 'dd')) {
            if (c.tag === 'dt') term = line(c, 80);
            else if (term) specs.push({ name: term, value: line(c, 160) });
        }
    }
    const lines = text.split('\n');
    for (const l of lines) {
        const m = l.length <= 200 && l.match(/^([^:：]{2,60})[:：]\s*(.{1,140})$/);
        if (m && /\d/.test(m[2])) specs.push({ name: m[1].trim(), value: m[2].trim() });
    }
    const prices = [...ld.prices];
    const amount = metaOf('product:price:amount');
    if (amount) prices.push({ value: `${amount} ${metaOf('product:price:currency')}`.trim(), context: title });
    for (const l of lines) for (const m of l.slice(0, 500).match(PRICE_RE) || []) prices.push({ value: m, context: l.slice(0, 160) });

    return {
        title, description: metaOf('description').slice(0, 400), text,
        headings: find(main, n => /^h[1-3]$/.test(n.tag) && !hidden(n)).map(h => line(h, 160)).filter(Boolean).slice(0, 40),
        tables, specs: uniq(specs, s => s.name + '|' + s.value, 60), prices: uniq(prices, p => p.value + '|' + p.context, 30),
        links: uniq(links, l => l.url, 200),
        needsJs: text.length < 200 && find(doc, n => n.tag === 'script').length > 0
    };
}

module.exports = { extract, parse };
