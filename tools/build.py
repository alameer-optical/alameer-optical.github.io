#!/usr/bin/env python3
"""Build the two separate pages from src/site.html.

  index.html           retail (قطاعي)  — no wholesale code, no wholesale prices
  gomla/index.html     wholesale (جملة) — also copied to gomla/new, gomla/today and wholesale/*

Edit src/site.html, then run:  python3 tools/build.py
Wholesale-only parts of the source sit between <!--WS{--> … <!--}WS--> (HTML)
and /*WS{*/ … /*}WS*/ (JS).  Wholesale prices live in data/ws.json, which only
the wholesale page, the admin page and the staff prep page load.
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, 'src/site.html'), encoding='utf-8').read()
HEAD_NOTE = '<!-- generated from src/site.html by tools/build.py — edit the source, not this file -->\n'

# ---------- retail ----------
RETAIL_STUBS = ("const wsPrice=()=>0;"
                "function setWS(){}function wsDraw(){}")
REDIRECT = ("<script>(()=>{const p=location.pathname,h=location.hash,"
            "m=p.match(/\\/(?:gomla|wholesale)(?:\\/(new|today))?\\/?$/),"
            "w=h.match(/^#(?:gomla|ws)(?:-(new|today))?/);"
            "if(m||w)location.replace('/gomla/'+((m&&m[1])||(w&&w[1])?((m&&m[1])||w[1])+'/':''))})()</script>")


def strip_css(css, keep_text):
    """Drop CSS rules that can never match in this build: any selector that needs
    body.wsmode, or whose classes/ids appear nowhere in the page's HTML/JS."""
    out, i, n = [], 0, len(css)

    def alive(sel):
        sel = sel.strip()
        if not sel or sel.startswith('@') or sel in ('from', 'to') or re.fullmatch(r'[\d.]+%', sel):
            return True
        if 'wsmode' in sel and ':not(' not in sel.split('wsmode')[0][-6:]:
            return False
        for tok in re.findall(r'[.#]([A-Za-z_][\w-]*)', re.sub(r':not\([^)]*\)', '', sel)):
            if tok not in keep_text:
                return False
        return True

    while i < n:
        j = css.find('{', i)
        if j < 0:
            out.append(css[i:]); break
        pre = css[i:j]
        # comments before a selector
        lead = ''
        while True:
            s = pre.lstrip()
            if s.startswith('/*') and '*/' in s:
                k = pre.index('*/') + 2; lead += pre[:k]; pre = pre[k:]
            else:
                break
        sel = pre
        # find matching }
        d, k = 0, j
        while k < n:
            if css[k] == '{': d += 1
            elif css[k] == '}':
                d -= 1
                if d == 0: break
            k += 1
        body = css[j + 1:k]
        s = sel.strip()
        if s.startswith('@media') or s.startswith('@supports'):
            inner = strip_css(body, keep_text)
            if inner.strip():
                out.append(lead + sel + '{' + inner + '}')
            else:
                out.append(lead)
        elif s.startswith('@'):
            out.append(lead + sel + '{' + body + '}')
        else:
            sels = [x for x in sel.split(',') if alive(x)]
            if sels:
                out.append(lead + ','.join(sels) + '{' + body + '}')
            else:
                out.append(lead)
        i = k + 1
    return ''.join(out)


def retail():
    h = re.sub(r'<!--WS\{-->.*?<!--\}WS-->\n?', '', SRC, flags=re.S)
    h = re.sub(r'/\*WS\{\*/.*?/\*\}WS\*/\n?', '', h, flags=re.S)
    h = h.replace('/* الحركات: الاختيار', RETAIL_STUBS + '\n/* الحركات: الاختيار', 1)
    # the first inline script decided wholesale vs retail from the URL; retail sends those visitors away
    h = re.sub(r'<script>window\.WSH=location\.hash;.*?</script>', '<script>window.WSH=\'\';</script>' + REDIRECT, h, count=1, flags=re.S)
    h = h.replace("if(/^#(gomla|ws)/.test(WSH)){document.body.classList.add('wsmode','wslink');document.getElementById('wsload').hidden=false}", '')
    # CSS: keep only rules that can match the retail page
    text = re.sub(r'<style>.*?</style>', '', h, flags=re.S)
    h = re.sub(r'<style>(.*?)</style>', lambda m: '<style>' + strip_css(m.group(1), text) + '</style>', h, flags=re.S)
    return h


def wholesale():
    h = re.sub(r'<!--WS\{-->\n?|<!--\}WS-->\n?|/\*WS\{\*/\n?|/\*\}WS\*/\n?', '', SRC)
    h = h.replace('<head>', '<head><base href="/">', 1)
    h = re.sub(r'<meta name="robots"[^>]*>', '', h)
    h = h.replace('<base href="/">', '<base href="/"><meta name="robots" content="noindex">', 1)
    # always wholesale on these pages
    h = re.sub(r'<script>window\.WSH=location\.hash;.*?</script>',
               "<script>window.WSH=(()=>{const h=location.hash;if(/^#(gomla|ws|o=)/.test(h))return h;const m=location.pathname.match(/\\/(new|today)\\/?$/);return '#gomla'+(m?'-'+m[1]:'')})();</script>",
               h, count=1, flags=re.S)
    # prices come from data/ws.json (never from site.json)
    h = h.replace("Promise.all([fresh('data/site.json'),fresh('data/catalog.json')]).then(([s,c])=>{",
                  "Promise.all([fresh('data/site.json'),fresh('data/catalog.json'),fresh('data/ws.json').catch(()=>({}))]).then(([s,c,wx])=>{Object.assign(s,wx);")
    assert "fresh('data/ws.json')" in h
    # old order links were on the retail page: keep /#o= links working from here
    h = h.replace("const link=location.origin+location.pathname+'#o='", "const link=location.origin+'/gomla/#o='")
    return h


def write(path, text):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, 'w', encoding='utf-8').write(text)


if __name__ == '__main__':
    r, w = retail(), wholesale()
    r = r.replace('<html', HEAD_NOTE + '<html', 1) if not r.startswith('<!') else r.replace('\n', '\n' + HEAD_NOTE, 1)
    w = w.replace('\n', '\n' + HEAD_NOTE, 1)
    write('index.html', r)
    for p in ('gomla', 'gomla/new', 'gomla/today', 'wholesale', 'wholesale/new', 'wholesale/today'):
        write(p + '/index.html', w)
    print('retail', len(r), 'bytes · wholesale', len(w), 'bytes')
