#!/usr/bin/env python3
"""Build the public reading edition from the unchanged bilingual Markdown source."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import html, json, os, posixpath, re, shutil, subprocess, sys
from urllib.parse import urlsplit, urlunsplit, quote, unquote
from xml.etree.ElementTree import Element, SubElement, ElementTree, register_namespace

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else '_site').resolve()
BASE = os.environ.get('SITE_URL', 'https://carocean.github.io/cj.studio.self-manifestation').rstrip('/')
REPO = 'https://github.com/carocean/cj.studio.self-manifestation'
DOI = 'https://doi.org/10.5281/zenodo.25441104'
CSS = """
:root{color-scheme:light dark;--paper:#fdfcf9;--ink:#252820;--muted:#62665d;--line:#dcded6;--accent:#275d57;--panel:#f1f1eb}
@media(prefers-color-scheme:dark){:root{--paper:#1c211f;--ink:#e5e9e2;--muted:#abb4ad;--line:#405049;--accent:#8bd0c4;--panel:#292f2c}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:18px/1.75 system-ui,sans-serif}
header,footer{border-bottom:1px solid var(--line);padding:12px 24px;color:var(--muted);font-size:14px}
nav{max-width:1000px;margin:auto;display:flex;gap:18px;flex-wrap:wrap;align-items:center}
.brand{font-weight:700;color:var(--ink);margin-right:auto}a{color:var(--accent);text-underline-offset:3px}
main{max-width:900px;margin:0 auto;padding:32px 24px 60px;overflow-wrap:anywhere}
h1,h2,h3,h4{line-height:1.35;letter-spacing:-.02em}h1{font-size:2.1em}h2{margin-top:2em;border-bottom:1px solid var(--line);padding-bottom:.3em}h3{margin-top:1.5em}
img{max-width:100%;height:auto}pre{background:var(--panel);padding:16px;border-radius:5px;overflow:auto;font-size:13px;line-height:1.55}code{font-family:ui-monospace,monospace}
blockquote{margin-left:0;padding-left:20px;border-left:3px solid var(--line)}table{display:block;overflow-x:auto;border-collapse:collapse;margin:1em 0}td,th{padding:8px 12px;border:1px solid var(--line)}math[display=block]{overflow:auto;max-width:100%}footer{border-top:1px solid var(--line);border-bottom:0}footer p{max-width:1000px;margin:8px auto}.meta{font-size:14px;color:var(--muted);margin-bottom:24px}.math{white-space:pre-wrap}
"""
esc = html.escape
def path_url(p): return quote(p, safe='/')
def target(p): return p[:-3] + '.html' if not p.endswith('README.md') else p[:-9] + 'index.html'
def absolute(p): return BASE + '/' + path_url(p)
def relative(src, dst): return path_url(posixpath.relpath(dst, posixpath.dirname(src) or '.'))
def plain(s): return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', '', html.unescape(s))).strip()

files = sorted([ROOT/'README.md'] + [p for lang in ('zh','en') for p in (ROOT/lang).rglob('*.md') if not any(i.startswith('.') for i in p.relative_to(ROOT).parts)])
sources = {p.relative_to(ROOT).as_posix(): p for p in files}
assert len(sources)>2 and all(f'{lang}/README.md' in sources for lang in ('zh','en'))
OUT.mkdir(parents=True, exist_ok=True)
for p in (ROOT/'images').rglob('*'):
    if p.is_file() and not any(x.startswith('.') for x in p.relative_to(ROOT).parts):
        d=OUT/p.relative_to(ROOT);d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
(OUT/'style.css').write_text(CSS,encoding='utf-8')
(OUT/'.nojekyll').touch()

def build(item):
    name,source=item; dest=target(name); lang='zh-CN' if name.startswith('zh/') else 'en'; zh=lang=='zh-CN'
    raw=source.read_text(encoding='utf-8-sig')
    process=subprocess.run(['pandoc','--from=gfm-raw_html','--to=html5','--mathml','--wrap=none','--no-highlight'],input=raw,text=True,capture_output=True,check=True)
    body=process.stdout
    if process.stderr: print(f'{name}: {process.stderr.strip()[:250]}',file=sys.stderr)
    def rewrite(m):
        value=html.unescape(m.group(2)); u=urlsplit(value)
        if u.scheme or u.netloc or not u.path: return m.group(0)
        resolved=posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(u.path)))
        if resolved not in sources: return m.group(0)
        return m.group(1)+esc(urlunsplit(('', '', relative(dest,target(resolved)),u.query,u.fragment)),quote=True)+'"'
    body=re.sub(r'(href=")([^"]*)"',rewrite,body)
    match=re.search(r'<h1\b[^>]*>(.*?)</h1>',body,re.S)
    title=plain(match.group(1)) if match else source.stem
    prefix=raw.splitlines()[0].strip()
    if not prefix.startswith('#') and len(prefix)<150 and ('自显论' in prefix or 'Self-Manifestation' in prefix):
        title=f'{title} — {prefix}'
    if name=='README.md':title='On Self-Manifestation · 自显论'
    if not ('自显论' in title or 'Self-Manifestation' in title):title += ' | '+('自显论' if zh else 'On Self-Manifestation')
    paragraphs=re.findall(r'<p\b[^>]*>(.*?)</p>',body,re.S)
    description=next((plain(x) for x in paragraphs if len(plain(x))>65),title)[:240]
    canonical=absolute(dest)
    altname=('en/'+name[3:] if zh else 'zh/'+name[3:]) if name.startswith(('zh/','en/')) else None
    alt=target(altname) if altname in sources else None
    links=[(relative(dest,'index.html'),'自显论 · On Self-Manifestation'),(relative(dest,'en/index.html'),'English'),(relative(dest,'zh/index.html'),'中文')]
    if alt and not name.endswith('README.md'):links.append((relative(dest,alt),'English chapter' if zh else '中文篇章'))
    links.append((DOI,'Zenodo DOI'))
    nav=''.join(f'<a{" class=brand" if i==0 else ""} href="{esc(u)}">{esc(t)}</a>' for i,(u,t) in enumerate(links))
    hreflang=(f'<link rel="alternate" hreflang="{lang}" href="{canonical}"><link rel="alternate" hreflang="{"en" if zh else "zh-CN"}" href="{absolute(alt)}">' if alt else '')
    schema={'@context':'https://schema.org','@type':'Book' if name.endswith('README.md') else 'Chapter','name':title,'url':canonical,'description':description,'inLanguage':lang,'author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'isPartOf':{'@type':'Book','name':'On Self-Manifestation / 自显论','sameAs':DOI},'bookEdition':'0.8.2','license':'https://creativecommons.org/licenses/by/4.0/'}
    schema_text=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
    original=REPO+'/blob/main/'+path_url(name)
    page=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="index,follow"><title>{esc(title)}</title><meta name="description" content="{esc(description,quote=True)}"><meta name="author" content="Xiangbin Zhao"><link rel="canonical" href="{canonical}">{hreflang}<meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}"><link rel="stylesheet" href="{relative(dest,'style.css')}"><script type="application/ld+json">{schema_text}</script></head><body><header><nav aria-label="Navigation">{nav}</nav></header><main><div class="meta">{"赵向彬 著" if zh else "Xiangbin Zhao"} · v0.8.2 · <a href="{original}">{"原始 Markdown" if zh else "Source Markdown"}</a></div><article>{body}</article></main><footer><p>© Xiangbin Zhao · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · <a href="{DOI}">DOI 10.5281/zenodo.25441104</a> · <a href="{REPO}">GitHub</a></p></footer></body></html>'''
    p=OUT/dest;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(page,encoding='utf-8')
    return dest

with ThreadPoolExecutor(max_workers=min(6,os.cpu_count() or 2)) as pool: pages=list(pool.map(build,sources.items()))
ns='http://www.sitemaps.org/schemas/sitemap/0.9';register_namespace('',ns);root=Element('{'+ns+'}urlset')
for p in pages: SubElement(SubElement(root,'{'+ns+'}url'),'{'+ns+'}loc').text=absolute(p)
ElementTree(root).write(OUT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
(OUT/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+BASE+'/sitemap.xml\n',encoding='utf-8')
print(f'Built {len(pages)} HTML pages; sitemap contains {len(pages)} URLs.')
