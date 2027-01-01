#!/usr/bin/env python3
"""Build the public reading edition from the unchanged bilingual Markdown source."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import base64, html, json, os, posixpath, re, shutil, subprocess, sys
from urllib.parse import urlsplit, urlunsplit, quote, unquote, urljoin
from xml.etree.ElementTree import Element, SubElement, ElementTree, register_namespace
import discovery
import portal_layout
import isolation
import s1_song
import guidance_reproduction
from share_images import ShareImages

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else '_site').resolve()
BASE = os.environ.get('SITE_URL', 'https://carocean.github.io/cj.studio.self-manifestation').rstrip('/')
ROOT_SITE = BASE == 'https://carocean.github.io'
ZH_HOME = 'zh/index.html' if ROOT_SITE else 'zh/home.html'
ZH_TOC = 'zh/contents.html' if ROOT_SITE else 'zh/index.html'
REPO = 'https://github.com/carocean/cj.studio.self-manifestation'
DOI = 'https://doi.org/10.5281/zenodo.25671812'
# Significant homepage/news metadata revision, not the transient build date.
SEO_TOPIC_REVISION = '2026-12-22'
DISCOVERY_REVISION = '2026-12-26'
BRAND_SEO_REVISION = '2026-12-27'
SEO_LASTMOD = {}
# One shared, public and cookieless Flag Counter for all bilingual reading pages.
VISITOR_COUNTER = '<a href="https://info.flagcounter.com/UghP"><img src="https://s05.flagcounter.com/mini/UghP/bg_E9EDE5/txt_59665E/border_E9EDE5/flags_0/" alt="Flag Counter" border="0"></a>'

def visitor_stats(zh):
    label = '访问统计' if zh else 'Site statistics'
    privacy = '统计隐私说明' if zh else 'Statistics privacy'
    return f'<p class="visitor-stats"><span>{label}</span>{VISITOR_COUNTER}<a class="stats-privacy" href="https://www.flagcounter.com/privacy.html">{privacy}</a></p>'

CSS = """
:root{color-scheme:light dark;--paper:#fdfcf9;--ink:#252820;--muted:#62665d;--line:#dcded6;--accent:#275d57;--panel:#f1f1eb}
@media(prefers-color-scheme:dark){:root{--paper:#1c211f;--ink:#e5e9e2;--muted:#abb4ad;--line:#405049;--accent:#8bd0c4;--panel:#292f2c}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:18px/1.75 system-ui,sans-serif}
header,footer{border-bottom:1px solid var(--line);padding:12px 24px;color:var(--muted);font-size:14px}
nav{max-width:1000px;margin:auto;display:flex;gap:18px;flex-wrap:wrap;align-items:center}
.brand{font-weight:700;color:var(--ink);margin-right:auto}a{color:var(--accent);text-underline-offset:3px}.corpus-context{font-size:14px;color:var(--muted);margin:0 0 10px;line-height:1.6}
main{max-width:900px;margin:0 auto;padding:32px 24px 60px;overflow-wrap:anywhere}
h1,h2,h3,h4{line-height:1.35;letter-spacing:-.02em}h1{font-size:2.1em}h2{margin-top:2em;border-bottom:1px solid var(--line);padding-bottom:.3em}h3{margin-top:1.5em}
img{max-width:100%;height:auto}pre{background:var(--panel);padding:16px;border-radius:5px;overflow:auto;font-size:13px;line-height:1.55}code{font-family:ui-monospace,monospace}
blockquote{margin-left:0;padding-left:20px;border-left:3px solid var(--line)}table{display:block;overflow-x:auto;border-collapse:collapse;margin:1em 0}td,th{padding:8px 12px;border:1px solid var(--line)}math[display=block]{overflow:auto;max-width:100%}footer{border-top:1px solid var(--line);border-bottom:0}footer p{max-width:1000px;margin:8px auto}.meta{font-size:14px;color:var(--muted);margin-bottom:24px}.math{white-space:pre-wrap}
footer .visitor-stats{display:flex;justify-content:flex-end;align-items:center;flex-wrap:wrap;gap:9px;font-size:12px;line-height:1.5;color:var(--muted)}footer .visitor-stats img{display:block;height:auto;max-width:100%}footer .visitor-stats a{color:inherit}footer .visitor-stats .stats-privacy{font-size:11px}
"""
esc = html.escape
def path_url(p): return quote(p, safe='/')
def target(p):
    if p == 'zh/README.md': return ZH_TOC
    return p[:-3] + '.html' if not p.endswith('README.md') else p[:-9] + 'index.html'
def absolute(p):
    if p in (s1_song.PATH, 'zh/'+s1_song.PATH): return BASE+'/'+p.removesuffix('index.html')
    if p == 'index.html': return BASE+'/'
    if ROOT_SITE and p == ZH_HOME: return BASE+'/zh/'
    return BASE + '/' + path_url(p)
def relative(src, dst):
    base = posixpath.dirname(src) or '.'
    if ROOT_SITE and dst in ('index.html', ZH_HOME):
        return path_url(posixpath.relpath(posixpath.dirname(dst) or '.', base))+'/'
    return path_url(posixpath.relpath(dst, base))
def plain(s): return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', '', html.unescape(s))).strip()

files = sorted([ROOT/'README.md'] + [p for lang in ('zh','en') for p in (ROOT/lang).rglob('*.md') if not any(i.startswith('.') for i in p.relative_to(ROOT).parts)])
sources = {p.relative_to(ROOT).as_posix(): p for p in files}
assert len(sources)>2 and all(f'{lang}/README.md' in sources for lang in ('zh','en'))
BOOK_VERSION, CATALOG, SOURCE_CONTEXT = discovery.load_catalog(sources, absolute, target)
TERMS = discovery.term_records(sources, absolute, target)
PUBLIC_NEWS = {}
AUTHOR_ID = BASE+'/#author'
BOOK_ID = BASE+'/#book'
RESEARCH_ID = BASE+'/#research'
OUT.mkdir(parents=True, exist_ok=True)
for p in (ROOT/'images').rglob('*'):
    if p.is_file() and not any(x.startswith('.') for x in p.relative_to(ROOT).parts):
        d=OUT/p.relative_to(ROOT);d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d)
# The concept art is a website asset, not part of the research corpus.
art_src=ROOT/'website/assets/observer-field.webp.b64'
art_dst=OUT/'images/website/observer-field.webp'
art_dst.parent.mkdir(parents=True,exist_ok=True)
art_dst.write_bytes(base64.b64decode(art_src.read_text(encoding='ascii'),validate=True))
(OUT/'style.css').write_text(CSS,encoding='utf-8')
(OUT/'images/website/observer-field-share.jpg').write_bytes(base64.b64decode((ROOT/'website/assets/observer-field-share.jpg.b64').read_text(encoding='ascii'),validate=True))
(OUT/'.nojekyll').touch()

SHARE_CSS = """
.share-button{font:inherit;color:var(--accent,#17656c);background:transparent;border:0;border-radius:18px;padding:6px 10px;cursor:pointer;white-space:nowrap;font-weight:600;display:inline-flex;align-items:center;gap:5px;line-height:1.4;min-height:36px}
.share-button:hover{background:#e8eeed;color:#174e52}
.share-button:focus-visible{outline:2px solid #ae8c5a;outline-offset:3px}
.share-button .share-symbol{display:block;width:18px;height:18px;flex:none}
.home .site-header nav{position:relative}
.home .share-button{color:#354144;position:relative;flex:0 0 40px;width:40px;height:40px;min-height:40px;justify-content:center;padding:0;margin:0}
.home .share-button:hover{color:#17656c;background:#f0f3f3}
.home .share-symbol{width:21px;height:21px}
.home .share-label{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.home .share-button[aria-label="Share text copied"] .share-label,.home .share-button[aria-label="分享内容已复制"] .share-label{width:auto;height:auto;clip-path:none;overflow:visible;right:0;top:100%;z-index:2;color:#fff;background:#273a3d;border-radius:6px;padding:5px 9px;font-size:12px}
@media(max-width:1100px){.home .site-header nav .wordmark{flex:0 0 100%;padding-right:44px;min-width:0;margin-right:0}.home .site-header nav .wordmark span{min-width:0;overflow-wrap:normal}.home .site-header nav .wordmark img{flex-shrink:0}.home .site-header nav .share-button{position:absolute;top:0;right:0}}
@media(prefers-color-scheme:dark){body:not(.home) .share-button:hover{background:#405049;color:#e5e9e2}}
"""
SHARE_JS = r"""
document.querySelectorAll('[data-share]').forEach(button => {
  button.addEventListener('click', async () => {
    const zh = document.documentElement.lang.toLowerCase().startsWith('zh');
    const label = button.querySelector('.share-label');
    const title = document.title;
    const url = document.querySelector('link[rel="canonical"]')?.href || location.href;
    const text = ['meta[property="og:description"]', 'meta[name="description"]']
      .map(selector => document.querySelector(selector)?.content.trim())
      .find(value => value && value !== title) || '';
    const data = text ? { title, text, url } : { title, url };
    const message = [title, text, url].filter(Boolean).join('\n\n');
    if (typeof navigator.share === 'function') {
      try { await navigator.share(data); return; }
      catch (error) { if (error?.name === 'AbortError') return; }
    }
    try {
      if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable');
      await navigator.clipboard.writeText(message);
      label.textContent = zh ? '分享内容已复制' : 'Copied';
      button.setAttribute('aria-label', zh ? '分享内容已复制' : 'Share text copied');
      setTimeout(() => { label.textContent = zh ? '分享' : 'Share'; button.setAttribute('aria-label', zh ? '分享此页面' : 'Share this page'); }, 2200);
    } catch (_) {
      window.prompt(zh ? '复制分享内容' : 'Copy the text to share this page', message);
    }
  });
});
"""
def share_button(zh):
    label='分享' if zh else 'Share'
    aria='分享此页面' if zh else 'Share this page'
    return f'<button type="button" class="share-button" data-share aria-label="{aria}"><!-- Lucide share icon; license: /third-party-licenses/lucide.txt --><svg class="share-symbol" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v13"/><path d="m16 6-4-4-4 4"/><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/></svg><span class="share-label" aria-live="polite">{label}</span></button>'

def share_metadata(zh, title, description):
    image=absolute('images/website/observer-field-share.jpg')
    alt='点亮：场动力汇聚的概念艺术图' if zh else 'Lighting: conceptual illustration of converging field dynamics'
    return f'<meta property="og:locale" content="{"zh_CN" if zh else "en_US"}"><meta property="og:locale:alternate" content="{"en_US" if zh else "zh_CN"}"><meta property="og:image" content="{image}"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="800"><meta property="og:image:alt" content="{alt}"><meta name="twitter:title" content="{esc(title,quote=True)}"><meta name="twitter:description" content="{esc(description,quote=True)}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{image}">'

def chapter_summary(body, title, zh, contents):
    if contents:
        return ('赵向彬《自显论》中文版，收录理论、数理组式与工程研究。' if zh else
                'Explore the English edition of On Self-Manifestation by Xiangbin Zhao, including the theory, mathematical forms and engineering research.')
    # The series, chapter number and version often occupy a long paragraph before the heading.
    prose = body.partition('</h1>')[2] or body
    excerpts = []
    for paragraph in re.finditer(r'<p\b[^>]*>(.*?)</p>', prose, re.S):
        text = plain(paragraph[1])
        if not text or text in title or not re.search(r'\w', text):
            continue
        if len(text) > 65:
            excerpt = text
            break
        excerpts.append(text)
    else:
        excerpt = ' '.join(excerpts)
    if not excerpt:
        raise ValueError(f'No prose for the share summary of {title}')
    if len(excerpt) <= 240:
        return excerpt
    # Keep complete sentences when possible and never cut through an English word.
    ends = [m.end() for m in re.finditer(r'[。！？!?]|[.](?=\s)', excerpt[:240]) if m.end() >= 120]
    if ends:
        return excerpt[:ends[-1]]
    cut = excerpt[:239]
    if not zh and ' ' in cut:
        cut = cut.rsplit(' ', 1)[0]
    return cut.rstrip() + '…'

def verify_share(page, dest, script='share-v1.js?v=2'):
    head = page.split('</head>', 1)[0]
    title = html.unescape(re.search(r'<title>(.*?)</title>', head, re.S)[1]).strip()
    descriptions = []
    for key in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        values = re.findall(r'<meta ' + key + r' content="([^"]*)"', head)
        if len(values) != 1:
            raise ValueError(f'{dest}: missing or duplicate {key}')
        descriptions.append(html.unescape(values[0]).strip())
    if len(set(descriptions)) != 1 or descriptions[0] in title:
        raise ValueError(f'{dest}: inconsistent, empty or title-only share description')
    if page.count(' data-share ') != 1 or head.count(script) != 1:
        raise ValueError(f'{dest}: expected one share button and script')
    if f'<link rel="canonical" href="{absolute(dest)}">' not in head:
        raise ValueError(f'{dest}: missing share URL')

def build(item):
    name,source=item; dest=target(name); lang='zh-CN' if name.startswith('zh/') else 'en'; zh=lang=='zh-CN'
    raw=source.read_text(encoding='utf-8-sig')
    process=subprocess.run(['pandoc','--from=gfm-raw_html','--to=html5','--mathml','--wrap=none','--no-highlight'],input=raw,text=True,capture_output=True,check=True)
    body=process.stdout
    if name in ('zh/07-engineering/field-guidance/54.md','en/07-engineering/field-guidance/54.md'):
        import guidance_resources
        body=guidance_resources.publish(body,raw,source,OUT,zh)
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
    description=chapter_summary(body, title, zh, name.endswith('README.md'))
    if name in ('zh/07-engineering/field-guidance/54.md','en/07-engineering/field-guidance/54.md'):
        description = ('《场引组式》第五十四篇收录 395 项资源。下载八项承重程序一键复算工具，核对源码、运行结果与对应正文，查看双语复算报告。' if zh else
                       'Browse all 395 Field Guidance resources, reproduce the eight load-bearing programs with Python and compare outputs with the cited chapters.')
    # Distinguish the book's front matter and the two published Chapter 5 records.
    # This changes searchable metadata only; the sealed text and visible HTML body stay intact.
    if name in ('zh/00-front.md','en/00-front.md'):
        title = ('序言、导读与版本更新 | 自显论' if zh else 'Preface, Guide and Version Update | On Self-Manifestation')
        description = ('赵向彬《自显论》v0.9.0 的序言、导读与版本更新：自显世代、观者的生成条件、理论体系及工程研究路线。' if zh else
                       'Preface, reading guide and version update for Xiangbin Zhao’s On Self-Manifestation v0.9.0: the observer, the theoretical framework and engineering programme.')
    elif name in ('zh/03-form/05.md','zh/03-form/05-v2.md','en/03-form/05.md','en/03-form/05-v2.md'):
        collection_seal = name.endswith('/05.md')
        if zh:
            title = '观者极限式 v3.0（' + ('附合集封版声明' if collection_seal else '分篇文本') + '） | 自显论'
            description = '《自显论·式篇第五》观者极限式 v3.0，论述观者成立所需的成员构定、复合共同为一及对象侧同一条件。' + ('本文附观者组式合集封版声明。' if collection_seal else '本页为分篇文本。')
        else:
            title = 'Observer Limit Form v3.0 (' + ('Collection seal' if collection_seal else 'Standalone') + ') | Self-Manifestation'
            description = 'Forms Chapter 5 v3.0 examines observer membership, composite unity and object-side identity. ' + ('Includes the collection seal declaration.' if collection_seal else 'Standalone published chapter text.')
    canonical=absolute(dest)
    altname=('en/'+name[3:] if zh else 'zh/'+name[3:]) if name.startswith(('zh/','en/')) else None
    alt=target(altname) if altname in sources else None
    links=[(relative(dest,'index.html'),'自显论 · On Self-Manifestation'),(relative(dest,'en/index.html'),'English'),(relative(dest,ZH_TOC),'中文')]
    if alt and not name.endswith('README.md'):links.append((relative(dest,alt),'English chapter' if zh else '中文篇章'))
    links.insert(1,(relative(dest,discovery.overview_path(zh)),'自显论总述' if zh else 'Theory overview'))
    links.append((DOI,'Zenodo DOI'))
    nav=''.join(f'<a{" class=brand" if i==0 else ""} href="{esc(u)}">{esc(t)}</a>' for i,(u,t) in enumerate(links))
    hreflang=(f'<link rel="alternate" hreflang="{lang}" href="{canonical}"><link rel="alternate" hreflang="{"en" if zh else "zh-CN"}" href="{absolute(alt)}">' if alt else '')
    schema={'@context':'https://schema.org','@type':'Book' if name.endswith('README.md') else 'Chapter','name':title,'url':canonical,'description':description,'inLanguage':lang,'author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'isPartOf':{'@type':'Book','name':'On Self-Manifestation / 自显论','sameAs':DOI},'bookEdition':'0.9.0','license':'https://creativecommons.org/licenses/by/4.0/'}
    schema['author']={'@type':'Person','@id':AUTHOR_ID,'name':'Xiangbin Zhao','alternateName':'赵向彬','url':discovery.PHIL}
    schema['bookEdition']=BOOK_VERSION
    schema['isPartOf']={'@type':'Book','@id':BOOK_ID,'name':'On Self-Manifestation / 自显论','url':BASE+'/'}
    schema['about']={'@id':RESEARCH_ID}
    if name.endswith('README.md'):
        schema['@type']='CollectionPage'
        schema.pop('bookEdition',None)
    section,group=discovery.context(name,CATALOG,SOURCE_CONTEXT)
    overview=absolute(discovery.overview_path(zh))
    breadcrumb=f'<p class="corpus-context"><a href="{overview}">{"自显论总述" if zh else "Theory overview"}</a> · <a href="{CATALOG[lang]["contents_url"]}">{"主书目录" if zh else "Book contents"}</a>'
    if section:
        breadcrumb+=f' · <a href="{overview}#{section["id"]}">{esc(section["name"])}</a>'
        schema['keywords']=[section['name']]+([group['name']] if group else [])
    if group:
        breadcrumb+=f' · {esc(group["name"])}'
    breadcrumb+='</p>'
    schema_text=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
    original=REPO+'/blob/main/'+path_url(name)
    page=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="index,follow"><title>{esc(title)}</title><meta name="description" content="{esc(description,quote=True)}"><meta name="author" content="Xiangbin Zhao"><link rel="canonical" href="{canonical}">{hreflang}<meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}">{share_metadata(zh, title, description)}<link rel="stylesheet" href="{relative(dest,'style.css')}"><link rel="stylesheet" href="{relative(dest,'share-v3.css')}?v=2"><script defer src="{relative(dest,'share-v1.js')}?v=2"></script><script type="application/ld+json">{schema_text}</script></head><body><header><nav aria-label="Navigation">{nav}{share_button(zh)}</nav></header><main>{breadcrumb}<div class="meta">{"赵向彬 著" if zh else "Xiangbin Zhao"} · v0.9.0 · <a href="{original}">{"原始 Markdown" if zh else "Source Markdown"}</a></div><article>{body}</article></main><footer><p>© Xiangbin Zhao · CJ · 赵向彬 · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · <a href="{DOI}">DOI 10.5281/zenodo.25671812</a> · <a href="{REPO}">GitHub</a> · <a href="https://philpeople.org/profiles/xiangbin-zhao">PhilPeople</a></p>{visitor_stats(zh)}</footer></body></html>'''
    p=OUT/dest;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(page,encoding='utf-8')
    return dest

# The landing page is intentionally separate from the source-book reading pages.
HOME_CSS = """
/* Research portal: generous editorial scale, original research figure, restrained palette. */
:root{color-scheme:light;--ink:#182c32;--muted:#52656a;--paper:#fbfaf7;--line:#d9dedb;--accent:#1c625e;--panel:#f0f3ef;--gold:#dfb57b;--dark:#102629}
html{scroll-behavior:smooth}
body.home{margin:0;font:17px/1.72 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--paper);color:var(--ink)}
.home a{color:var(--accent);text-decoration:none;text-underline-offset:5px}.home a:hover{text-decoration:underline}.home a:focus-visible{outline:3px solid #b78b4c;outline-offset:4px}
.home .site-header{background:#fffefa;border-bottom:1px solid #dfe4df;padding:22px 40px}
.home .site-header nav{max-width:1360px;display:flex;gap:25px;align-items:center;flex-wrap:wrap}
.home .wordmark{display:flex;align-items:center;gap:13px;margin-right:auto;color:#182e32;font-size:18px;font-weight:750;line-height:1.3}
.home .wordmark img{width:44px;height:44px;object-fit:contain;background:#000;border-radius:8px;flex-shrink:0}.home .wordmark small{display:block;font-size:12px;color:#637370;font-weight:450;margin-top:3px}
.home .header-link{color:#253b3c;font-size:14px;font-weight:600}.home .language{border:1px solid #b8c6bf;padding:7px 12px;color:#205f55}
.home main{max-width:none;margin:0;padding:0;overflow-wrap:break-word}.home .wrap{max-width:1360px;margin:auto;padding:0 40px}
.home h1,.home h2,.home h3{line-height:1.23;color:var(--ink);letter-spacing:-.025em}
.home h1,.home h2{font-family:Georgia,"Noto Serif SC","Songti SC",serif;font-weight:500}
.home h1{font-size:clamp(3rem,5.3vw,5.4rem);margin:0 0 24px;line-height:1.04;letter-spacing:-.045em}
.home:lang(zh) h1{font-size:clamp(3.35rem,6.1vw,6rem);letter-spacing:.025em;font-weight:600}
.home h2{font-size:clamp(2rem,3.3vw,3.15rem);border:0;padding:0;margin:0 0 30px}.home h3{font-size:21px;margin:0 0 11px;font-weight:650}
.home .hero{background:radial-gradient(ellipse at 7% 90%,#234c49 0%,transparent 63%),linear-gradient(116deg,#122f32,#101f26 64%,#0b151b);border-bottom:4px solid #b59462;padding:92px 0 84px;color:#eef3ef}
.home .hero-grid{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:74px;align-items:center}
.home .hero h1{color:#fcfbf3}.home .subtitle{font-size:clamp(1.28rem,2.15vw,1.9rem);font-weight:470;line-height:1.4;margin:0 0 25px;color:#e9c38e}
.home .intro{font-size:17px;line-height:1.85;margin:0 0 25px;color:#e1e9e3;max-width:68ch}.home .author{font-size:14px;color:#bfcfca;margin:0 0 26px}
.home .hero-links{display:flex;flex-wrap:wrap;gap:12px 22px;font-size:14px;font-weight:650;margin:0}
.home .hero-links a{color:#f8e0c0;border-bottom:1px solid #987f5d;padding:8px 0}.home .hero-links a:first-child{background:#e8c38f;color:#172e30;padding:8px 18px;border:1px solid #e8c38f}
.home .research-figure{margin:0;min-width:0}.home .research-figure>a{display:block;background:#05090b;border:1px solid #4d6666;padding:8px;box-shadow:0 18px 50px #0004}
.home .research-figure img{display:block;width:100%;height:auto;max-height:490px;object-fit:contain}.home .research-figure figcaption{font-size:13px;line-height:1.6;color:#c0cfcb;margin-top:15px}.home .research-figure figcaption a{color:#f2d6af}
.home .current-work{background:#f1f2eb;padding:33px 0 38px;border-bottom:1px solid #d6ddd4}
.home .current h2{font-family:inherit;font-size:16px;font-weight:700;letter-spacing:.01em;margin:0 0 20px}
.home .current ul{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:34px;list-style:none;padding:0;margin:0}
.home .current li{padding:3px 0 3px 19px;border-left:2px solid #ad8c5b;font-size:17px;line-height:1.45}.home .current li a{font-weight:650;color:#1e5754}.home .current li span{display:block;color:#53635e;font-size:14px;margin:8px 0 0;line-height:1.6}
.home .section{padding:76px 0;border-bottom:1px solid var(--line)}.home .section.alt{background:#f0f3ef}.home .lead{color:var(--muted);font-size:17px;max-width:930px;margin:0 0 32px}
.home .research-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 64px}.home .research-item{padding:25px 0 30px;border-top:2px solid #83a39b}.home .research-item h3 a{color:var(--ink)}.home .research-item p{font-size:16px;color:var(--muted);margin:0 0 14px}.home .research-item .refs{font-size:14px;display:flex;flex-wrap:wrap;gap:8px 18px}.home .refs a{font-weight:600}
.home .theory-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;border-top:2px solid #6b9389;border-bottom:1px solid var(--line);background:#fffefa}.home .theory-step{padding:32px 28px;border-right:1px solid var(--line)}.home .theory-step:last-child{border-right:0}.home .theory-step p{color:var(--muted);font-size:16px;margin:0 0 14px}.home .theory-step h3{font-size:22px}.home .theory-step a{font-size:14px;font-weight:600}
.home .evidence-list{border-top:2px solid #759b90}.home .evidence-row{display:grid;grid-template-columns:1fr 2fr;gap:40px;padding:28px 0;border-bottom:1px solid var(--line)}.home .evidence-row h3{margin:0 0 6px}.home .evidence-row .type{font-size:14px;color:var(--muted)}.home .evidence-row p{margin:0 0 8px;font-size:16px}.home .evidence-row a{font-size:14px;font-weight:600}.home .evidence-row h3 a{font-size:inherit}.home .scope{border-left:3px solid #ad8c5b;background:#e9ede4;padding:20px 24px;margin:28px 0 0;color:#40534b;font-size:15px}
.home .cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 30px}.home .topic{display:flex;flex-direction:column;min-width:0;gap:12px;align-items:flex-start;padding:27px 0;border-top:1px solid #a8bcb1}.home .topic h3{font-family:Georgia,"Noto Serif SC","Songti SC",serif;font-size:27px;font-weight:550;margin:0 0 8px}.home .topic h3 a{color:var(--ink)}.home .topic .section-role{font-size:14px;font-weight:600;color:#38695e;margin:0}.home .topic p{font-size:15px;color:#465b58;margin:0}.home .topic .topic-links{font-size:14px;display:flex;flex-wrap:wrap;gap:4px 7px}.home .topic .topic-nav{margin-top:auto}.home .section-entry{display:inline-block;margin-top:12px;font-size:14px;font-weight:650}.home .actions{display:flex;flex-wrap:wrap;gap:14px 24px;margin-top:32px}.home .btn{font-weight:650;font-size:15px;border:1px solid #a0b8ad;padding:10px 17px}
.home #publications{background:#eef1ec}.home .archive-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 44px}.home .archive-card{border-top:1px solid #bbc9c0;padding:24px 0}.home .archive-card h3{font-size:18px}.home .archive-card p{margin:0 0 8px;color:var(--muted);font-size:15px}.home .archive-card a{font-size:15px;overflow-wrap:anywhere}.home .citation{margin:24px 0 0;padding:18px 24px;background:#fffefa;border-left:2px solid #ad8c5b;font-size:15px;overflow-wrap:anywhere}.home .site-footer{border:0;background:#132d30;color:#cbd9d0;padding:32px 0}.home .site-footer .wrap{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:13px}.home .site-footer p{margin:0}.home .site-footer a{color:#dbe8db}.home .site-footer .visitor-stats{flex:0 0 100%;justify-content:flex-end;color:#b9c5bf}
@media(max-width:1100px){.home .site-header nav{gap:14px 20px}.home .hero-grid{gap:46px}.home .wrap,.home .site-header{padding-left:30px;padding-right:30px}.home .hero{padding:68px 0}.home .cards{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:760px){.home .site-header{padding-top:16px;padding-bottom:16px}.home .wordmark{flex-basis:100%;font-size:17px}.home .wordmark img{width:38px;height:38px}.home .site-header nav{gap:10px 16px}.home .header-link{font-size:13px}.home .language{padding:3px 8px}.home .hero{padding:46px 0 40px}.home .hero-grid,.home .research-list,.home .theory-grid,.home .archive-grid,.home .current ul,.home .cards{grid-template-columns:1fr;gap:18px}.home .hero h1{font-size:clamp(2.9rem,9vw,4.2rem);margin-bottom:18px}.home:lang(zh) h1{font-size:clamp(3.1rem,11vw,4.4rem)}.home .research-figure>a{padding:5px}.home .research-figure img{max-height:350px}.home .current-work{padding:28px 0}.home .current li{padding-left:14px}.home .section{padding:46px 0}.home .wrap,.home .site-header{padding-left:22px;padding-right:22px}.home .theory-grid{gap:0}.home .theory-step{border-right:0;border-bottom:1px solid var(--line);padding:24px 18px}.home .evidence-row{grid-template-columns:1fr;gap:10px;padding:22px 0}.home .research-item{padding:22px 0}.home .subtitle{font-size:21px}.home .topic{padding:22px 0}.home .cards{gap:0}.home .intro{font-size:16px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}

/* Editorial visual system: spacious typography, centered research introduction,
   large-scale primary evidence, and neutral surfaces. */
:root{--ink:#192125;--muted:#515d62;--paper:#ffffff;--line:#dce1e3;--accent:#14676d;--panel:#f4f5f6;--dark:#111a1e;--gold:#cfab75}
body.home{background:#fff;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.home h1,.home h2{font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC",sans-serif;font-weight:700;letter-spacing:-.055em}
.home:lang(zh) h1{font-family:system-ui,-apple-system,"PingFang SC","Noto Sans SC",sans-serif;font-weight:750;letter-spacing:-.035em}
.home h2{font-size:clamp(2.2rem,4vw,3.6rem);line-height:1.12;letter-spacing:-.045em}
.home .site-header{background:#fff;border-bottom:1px solid #e9ebed;padding-top:15px;padding-bottom:15px}
.home .site-header nav{max-width:1260px;gap:22px}.home .wordmark{font-size:16px;letter-spacing:-.02em}.home .wordmark img{width:36px;height:36px}.home .wordmark small{font-size:11px;color:#677276}
.home .header-link{font-size:13px;font-weight:500;color:#2c3639}.home .language{border:0;border-left:1px solid #dce1e3;padding:6px 0 6px 15px;color:var(--accent)}
.home .wrap{max-width:1260px}
.home .hero{background:#fafbfb;border-bottom:0;color:var(--ink);padding:72px 0 0}
.home .hero-grid{grid-template-columns:minmax(0,1fr);gap:44px;text-align:center}
.home .hero-grid>div{max-width:980px;margin:0 auto}
.home .hero h1{font-size:clamp(3.4rem,6.2vw,6.4rem);line-height:1.05;letter-spacing:-.065em;color:#162125;margin:0 0 22px}
.home:lang(zh) .hero h1{font-size:clamp(3.5rem,7.4vw,6.8rem);letter-spacing:-.045em}
.home .subtitle{font-size:clamp(1.35rem,2.8vw,2.05rem);line-height:1.35;font-weight:550;letter-spacing:-.02em;color:#344d53;margin:0 auto 19px;max-width:900px}
.home .intro{font-size:17px;color:#536368;line-height:1.72;margin:0 auto 17px;max-width:820px}
.home .author{color:#637478;font-size:13px;letter-spacing:.01em;margin:0 0 13px}
.home .hero-links{justify-content:center;gap:12px 28px;font-size:16px}
.home .hero-links a,.home .hero-links a:first-child{color:var(--accent);background:none;border:0;padding:6px 0;font-weight:600}
.home .hero-links a:first-child{background:#17656c;color:white;padding:9px 20px;border-radius:24px}
.home .research-figure{width:100%;max-width:1120px;margin:0 auto;background:#111a1e;padding:26px 40px 23px;border-radius:24px 24px 0 0}
.home .research-figure>a{border:0;padding:0;margin:auto;max-width:820px;box-shadow:none;background:#000}
.home .research-figure img{max-height:420px;object-fit:contain;width:100%}
.home .research-figure figcaption{text-align:left;color:#c0ced0;margin:12px auto 0;max-width:820px;font-size:13px}
.home .research-figure figcaption a{color:#d4ba8e}
.home .current-work{background:#111a1e;color:#e8efef;border:0;padding:36px 0 42px}
.home .current h2{color:#aebfc1;font-size:15px;margin:0 0 19px}.home .current li{border-left:1px solid #59676a;padding-left:20px}
.home .current li a{color:#f4f8f8;font-size:19px}.home .current li span{color:#b9c8c9;font-size:14px}
.home .section{padding:92px 0;background:white;border-bottom:0}
.home .section.alt{background:#f4f5f6}
.home .section .lead{max-width:940px;font-size:17px;color:#506065}
.home .research-list{gap:18px 26px}
.home .research-item{padding:36px 32px;background:#f5f6f7;border-top:0;border-radius:16px}
.home .research-item h3{font-size:25px;line-height:1.3;letter-spacing:-.03em}
.home .research-item p{font-size:16px;color:#54636a}
.home .theory-grid{border:0;background:transparent;gap:18px}
.home .theory-step{border:0;background:#fff;border-radius:16px;padding:30px 27px}
.home .theory-step h3{font-size:24px;letter-spacing:-.035em}
.home #engineering{background:#fff}
.home #engineering .theory-step{background:#f4f5f6}
.home .evidence-list{border-top:1px solid #cbd4d7}.home .evidence-row{padding:32px 0;border-color:#dbe2e4}.home .evidence-row h3{font-size:22px}
.home .scope{background:#e8edef;border-color:#7a9095}
.home .cards{gap:18px 18px}
.home .topic{background:#f5f6f7;border:0;padding:29px 27px;border-radius:16px;gap:13px;min-height:242px}
.home .topic h3{font:650 26px/1.2 system-ui,-apple-system,"Noto Sans SC",sans-serif;letter-spacing:-.035em}
.home .topic .section-role{color:#38666a}.home .topic p{color:#526066}
.home .topic .topic-links{font-size:13px}
.home .btn{border-radius:24px;border-color:#b5c5c7;color:var(--accent)}
.home #publications{background:#f4f5f6}
.home .archive-card{border-color:#cfd8da}.home .citation{background:white;border-color:#7d9598}
.home .site-footer{background:#192528;color:#c7d1d3}
@media(max-width:1100px){.home .site-header nav{gap:13px 18px}.home .hero{padding-top:60px}.home .hero-grid{gap:35px}.home .research-figure{padding:22px 24px}.home .hero h1{font-size:clamp(3rem,6.5vw,5.5rem)}}
@media(max-width:760px){.home .site-header{padding-top:13px;padding-bottom:13px}.home .site-header nav{gap:9px 14px}.home .header-link{font-size:12px}.home .wordmark{font-size:16px}.home .hero{padding-top:44px}.home .hero .wrap{padding-left:17px;padding-right:17px}.home .hero-grid{gap:24px}.home .hero h1{font-size:clamp(2.55rem,9.6vw,4rem);margin-bottom:15px;letter-spacing:-.055em}.home:lang(zh) .hero h1{font-size:clamp(3rem,12vw,4.8rem)}.home .subtitle{font-size:20px;line-height:1.4;margin-bottom:16px}.home .intro{font-size:15px;line-height:1.75;text-align:left}.home .author{font-size:12px}.home .hero-links{gap:8px 15px;font-size:13px}.home .hero-links a:first-child{padding:7px 13px}.home .research-figure{border-radius:15px 15px 0 0;padding:13px 12px 18px}.home .research-figure img{max-height:280px}.home .research-figure figcaption{font-size:11px}.home .current-work{padding:27px 0 30px}.home .current li a{font-size:17px}.home .section{padding:58px 0}.home h2{font-size:clamp(2rem,8vw,2.8rem)}.home .research-item{padding:24px 20px}.home .research-item h3{font-size:22px}.home .theory-grid,.home .cards{gap:14px}.home .theory-step{padding:24px 20px}.home .topic{padding:24px 20px;min-height:0}.home .evidence-row{padding:22px 0}}

/* Open, borderless composition. The original scientific diagram is never squeezed
   into a fixed-height frame; its natural proportions determine the layout. */
.home .site-header,.home .language,.home .hero,.home .current-work,.home .section,.home .research-item,.home .theory-grid,.home .theory-step,.home .evidence-list,.home .evidence-row,.home .scope,.home .cards,.home .topic,.home .archive-card,.home .citation,.home .site-footer{border:0}
.home .language{padding-left:4px}
.home .hero-grid{display:block;text-align:center;padding-bottom:52px}
.home .research-figure{display:block;width:100%;max-width:none;margin:0;padding:42px 32px 35px;border:0;border-radius:0;background:#000}
.home .research-figure>a{width:100%;max-width:820px;margin:auto;padding:0;border:0;box-shadow:none;background:transparent}
.home .research-figure img{display:block;width:100%;max-width:100%;height:auto;max-height:none;object-fit:initial}
.home .research-figure figcaption{max-width:820px;margin:18px auto 0;color:#bfc4c6;font-size:14px;line-height:1.65;text-align:left}
.home .research-figure figcaption a{color:#e3c69d}
.home .current-work{background:#f3f5f5;color:var(--ink);padding:52px 0 58px}
.home .current h2{color:#26393b;font-size:clamp(1.5rem,2.3vw,2rem);margin:0 0 28px;line-height:1.2}
.home .current ul{gap:35px}
.home .current li{border:0;padding:0;font-size:19px}
.home .current li a{color:#182b2f;font-size:20px;line-height:1.35}
.home .current li span{color:#536266;line-height:1.65;font-size:15px;margin-top:10px}
.home .section{padding-top:85px;padding-bottom:85px}
.home .evidence-list{display:grid;gap:22px}
.home .evidence-row{background:#fff;padding:28px;border-radius:16px}
.home .scope{background:#e8edee;border-radius:14px;padding:22px 26px}
.home .archive-grid{gap:24px 40px}
.home .archive-card{padding:8px 0 22px}
.home .citation{border-radius:14px}
.home .btn{border:0;background:#e8eeed}
@media(max-width:760px){
 .home .hero-grid{padding-bottom:32px}
 .home .research-figure{padding:18px 0 25px}
 .home .research-figure>a{width:100%;max-width:none}
 .home .research-figure img{width:100%;height:auto;max-height:none}
 .home .research-figure figcaption{font-size:12px;margin:13px 22px 0;max-width:none}
 .home .current-work{padding:38px 0 44px}
 .home .current h2{font-size:23px;margin-bottom:26px}
 .home .current ul{gap:30px}
 .home .current li{padding:0}
 .home .current li a{font-size:19px;line-height:1.35}
 .home .current li span{font-size:15px;margin-top:8px}
 .home .section{padding:56px 0}
 .home .evidence-row{padding:22px 20px}
 .home .scope{padding:19px 20px}
 .home .archive-grid{gap:16px}
}

/* Scale the original diagram by both available width and viewport height.
   The backdrop may be wide, but the graphic must remain a bounded focal point. */
.home .research-figure{
  background:#f1f3f3;
  padding:44px 24px 36px;
}
.home .research-figure>a{
  width:min(100%,620px,85vh);
  width:min(100%,620px,85svh);
  max-width:none;
  margin:0 auto;
  border:0;
  background:#000;
  border-radius:10px;
  overflow:hidden;
}
.home .research-figure img{
  width:100%;
  height:auto;
  max-height:none;
  object-fit:contain;
  display:block;
}
.home .research-figure figcaption{
  max-width:700px;
  margin:16px auto 0;
  color:#536367;
  text-align:center;
  font-size:13px;
  line-height:1.6;
}
.home .research-figure figcaption a{color:var(--accent)}
.home .current-work{background:#fff}
@media(max-width:760px){
  .home .research-figure{padding:30px 22px 26px}
  .home .research-figure>a{width:min(100%,620px,85vh);width:min(100%,620px,85svh);border-radius:8px}
  .home .research-figure figcaption{margin:14px auto 0;max-width:100%;font-size:12px}
}
@media(orientation:landscape) and (max-height:520px){
  .home .research-figure{padding:18px 24px 20px}
  .home .research-figure>a{width:min(100%,620px,78vh);width:min(100%,620px,78svh)}
  .home .research-figure figcaption{margin:10px auto 0;font-size:12px;line-height:1.45}
}

/* Research narrative: concept art is clearly illustrative; original evidence
   remains alongside the scientific topic it actually documents. */
.home .hero{background:#080b0c;color:#f7f9f8;padding:0}
.home .hero-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.03fr);align-items:center;gap:0;max-width:1360px;text-align:left;padding:70px 40px 58px}
.home .hero-grid>div{margin:0;max-width:720px;position:relative;z-index:1}
.home .hero h1,.home:lang(zh) .hero h1{font-size:clamp(3rem,5.8vw,5.9rem);line-height:1.05;font-weight:700;letter-spacing:-.045em;color:#f7f8f6;margin:0 0 20px}
.home .hero .subtitle{font-size:clamp(1.3rem,2.25vw,1.85rem);font-weight:550;color:#e6c590;line-height:1.4;margin:0 0 19px}
.home .hero .intro{font-size:16px;line-height:1.8;color:#c4cccb;margin:0 0 20px;max-width:66ch;text-align:left}
.home .hero .author{color:#a4b1b1;margin:0 0 18px}
.home .hero-links{justify-content:flex-start;gap:12px 21px}
.home .hero-links a,.home .hero-links a:first-child{color:#d8e8e5}
.home .hero-links a:first-child{background:#e3c894;color:#182125}
.home .concept-figure{width:100%;min-width:0;max-width:1050px;margin:0 auto;position:relative}
.home .concept-figure img{width:100%;height:auto;display:block;mask-image:linear-gradient(90deg,transparent 0%,#000 9%,#000 94%,transparent 100%);-webkit-mask-image:linear-gradient(90deg,transparent 0%,#000 9%,#000 94%,transparent 100%)}
.home .concept-figure figcaption{font-size:12px;color:#a1adac;text-align:right;margin:5px 8px 0;line-height:1.55}
.home .current-work{background:#f1f4f3;padding:48px 0 50px}
.home .current li a{font-size:19px}
.home #research{padding:0;background:white}
.home .research-heading{padding-top:74px;padding-bottom:26px}
.home #research .research-heading h2{margin-bottom:0;color:#273b3e;font-size:clamp(1.75rem,2.8vw,2.65rem)}
.home .research-list{display:block}
.home .research-item{display:block;background:white;padding:62px max(40px,calc((100% - 1180px)/2)) 76px;border-radius:0;border:0;text-align:center}
.home .research-copy{max-width:900px;margin:auto;min-width:0}
.home .research-item h3{font-size:clamp(2.3rem,5vw,4.4rem);line-height:1.12;font-weight:700;letter-spacing:-.045em;margin:0 0 23px}
.home .research-item p{font-size:clamp(1.02rem,1.6vw,1.25rem);color:#4e6064;line-height:1.65;margin:0 auto 24px;max-width:720px}
.home .research-item .refs{font-size:15px;justify-content:center;gap:10px 24px}
.home .research-item .refs a{font-weight:600;color:var(--accent)}
.home .field-feature{background:#edf1f0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:50px;align-items:center;text-align:left}
.home .field-feature .research-copy{margin:0}
.home .field-feature .research-copy p{margin:0 0 24px}
.home .field-feature .refs{justify-content:flex-start}
.home .research-figure{background:transparent;padding:0;margin:0;min-width:0}
.home .research-figure>a{width:min(100%,620px,85vh);width:min(100%,620px,85svh);margin:auto;border-radius:10px;overflow:visible;background:#000}
.home .research-figure img{width:100%;height:auto;max-height:none;object-fit:contain;border-radius:10px}
.home .research-figure figcaption{text-align:center;font-size:12px;margin:12px auto 0}
.home .manifest-feature{background:#13262a;color:#eef4f3}
.home .manifest-feature h3{color:#f5f7f4}
.home .manifest-feature p{color:#c6d4d4}
.home .manifest-feature .refs a{color:#efd2a1}
.home .engineering-feature{background:white}
.home #theory{background:#edf1f0}
.home #engineering{background:#fff}
.home #evidence{background:#eef1f0;color:#24383c}
.home #evidence h2,.home #evidence h3{color:#203338}
.home #evidence .evidence-row{background:#fff;color:#405456}
.home #evidence .type{color:#607577}
.home #evidence a{color:#17656c}
.home #evidence .scope{background:#f8f9f8;color:#41585a}
.home #about{background:#fff}
.home #publications{background:#edf1f0}
@media(max-width:1000px){.home .hero-grid{gap:20px;padding:54px 30px 48px}.home .hero h1,.home:lang(zh) .hero h1{font-size:clamp(2.8rem,5.8vw,4.8rem)}.home .research-item{padding-left:34px;padding-right:34px}.home .field-feature{gap:30px}}
@media(max-width:760px){
 .home .hero .wrap{padding:44px 22px 27px}
 .home .hero-grid{grid-template-columns:1fr;gap:24px;text-align:center}
 .home .hero h1,.home:lang(zh) .hero h1{font-size:clamp(2.8rem,10vw,4.4rem);margin-bottom:18px}
 .home .hero .subtitle{font-size:20px;margin-bottom:17px}
 .home .hero .intro{font-size:15px;line-height:1.75;text-align:left}
 .home .hero-links{justify-content:center;gap:10px 15px}
 .home .concept-figure{max-width:550px}
 .home .concept-figure img{mask-image:none;-webkit-mask-image:none}
 .home .concept-figure figcaption{text-align:center;font-size:11px}
 .home .research-heading{padding-top:46px;padding-bottom:12px}
 .home .research-item{padding:45px 22px 52px}
 .home .research-item h3{font-size:clamp(2rem,8.7vw,3rem);margin-bottom:16px}
 .home .research-item p{font-size:16px;margin-bottom:19px}
 .home .research-item .refs{gap:9px 15px;font-size:14px}
 .home .field-feature{grid-template-columns:1fr;gap:28px;text-align:center}
 .home .field-feature .refs{justify-content:center}
 .home .research-figure figcaption{margin-top:12px}
}
@media(orientation:landscape) and (max-height:520px){
 .home .hero-grid{grid-template-columns:1fr 1fr;padding:30px 22px 28px;gap:16px;text-align:left}
 .home .hero h1,.home:lang(zh) .hero h1{font-size:clamp(2.3rem,5.5vw,3.6rem)}
 .home .hero .subtitle{font-size:18px}
 .home .hero-links{justify-content:flex-start}
 .home .hero .intro{font-size:14px}
 .home .research-figure>a{width:min(100%,620px,78vh);width:min(100%,620px,78svh)}
 .home .research-item{padding-top:34px;padding-bottom:40px}
}

.home .hero{background:#000}
.home:lang(en) .hero h1{font-size:clamp(2.1rem,4.1vw,4.7rem);letter-spacing:-.045em}
.home .research-name{display:block;white-space:nowrap}
@media(max-width:760px){.home:lang(en) .hero h1{font-size:clamp(1.95rem,7.6vw,3.2rem)}}
@media(orientation:landscape) and (max-height:520px){.home:lang(en) .hero h1{font-size:clamp(1.75rem,3.9vw,3.3rem)}}

/* Philosophy: editorial typography, primary quotation and four research questions.
   No decorative dividers, cards, or images competing with the original concept art. */
.home .philosophy{padding:0;border:0}
.home .philosophy-feature{background:#102124;color:#f5f3ed;padding:86px 0 80px;text-align:center}
.home .philosophy-feature .wrap{max-width:1120px}
.home #philosophy-heading{font-size:clamp(1.1rem,1.7vw,1.45rem);line-height:1.35;letter-spacing:.015em;font-weight:600;color:#ceb58c;margin:0 0 34px}
.home .philosophy figure{margin:0}
.home .philosophy blockquote{margin:0;padding:0;border:0}
.home .philosophy blockquote p{margin:0;color:inherit;font-family:Georgia,"Songti SC","Noto Serif CJK SC","Noto Serif SC",serif;font-weight:400;letter-spacing:-.025em;line-height:1.5}
.home .philosophy-primary blockquote p{font-size:clamp(2.15rem,4.55vw,4.15rem);max-width:1000px;margin:auto;line-height:1.3;color:#f3e7ce}
.home:lang(zh) .philosophy-primary blockquote p{max-width:860px;font-weight:500;letter-spacing:.035em;line-height:1.55}
.home .philosophy-primary figcaption{margin-top:25px;font-size:14px}
.home .philosophy-primary figcaption a{color:#dec299;text-underline-offset:4px}
.home .philosophy-intro{max-width:760px;margin:34px auto 0;color:#c1ccca;font-size:clamp(1rem,1.5vw,1.125rem);line-height:1.8}
.home .philosophy-topics{background:#f6f4ef;padding:78px 0 70px;color:#203034}
.home .philosophy-topics .wrap{max-width:1200px}
.home .philosophy-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:85px;row-gap:60px}
.home .philosophy-theme{min-width:0}
.home .philosophy-theme h3{font-size:clamp(1.5rem,2.4vw,2.05rem);line-height:1.25;letter-spacing:-.025em;margin:0 0 12px;color:#213237}
.home .philosophy-context{font-size:16px;line-height:1.7;color:#536164;margin:0 0 22px}
.home .philosophy-theme blockquote p{font-size:clamp(1.2rem,2vw,1.65rem);line-height:1.55;color:#263a3b}
.home:lang(zh) .philosophy-theme blockquote p{letter-spacing:.015em;line-height:1.8}
.home .philosophy-theme figcaption{font-size:13px;margin-top:14px;color:#54706e}
.home .philosophy-theme figcaption a,.home .philosophy-related,.home .philosophy-transition a{color:#17656c;text-decoration-color:#71918e;text-underline-offset:4px}
.home .philosophy-related{display:inline-block;font-size:13px;margin-top:9px}
.home .philosophy-transition{margin:55px 0 0;font-size:14px;line-height:1.7;color:#596867;max-width:900px}
.home .philosophy-transition a{white-space:normal}
@media(max-width:760px){
 .home .philosophy-feature{padding:55px 0 50px}
 .home #philosophy-heading{margin-bottom:25px}
 .home .philosophy-primary blockquote p{font-size:clamp(1.85rem,7.4vw,2.65rem);line-height:1.35}
 .home:lang(zh) .philosophy-primary blockquote p{font-size:clamp(1.95rem,7.7vw,2.85rem);line-height:1.6}
 .home .philosophy-primary figcaption{margin-top:19px;font-size:13px}
 .home .philosophy-intro{margin-top:25px;font-size:15px}
 .home .philosophy-topics{padding:44px 0 42px}
 .home .philosophy-grid{grid-template-columns:minmax(0,1fr);gap:39px}
 .home .philosophy-context{font-size:15px;margin-bottom:16px}
 .home .philosophy-theme blockquote p{font-size:1.3rem}
 .home .philosophy-transition{margin-top:35px}
}
.home .vision{background:#f7f5f0;text-align:center;padding:clamp(68px,9vw,130px) 0;color:#19292d}
.home .vision .wrap{max-width:1020px}
.home .vision h2{font-size:clamp(2.5rem,5.3vw,4.85rem);line-height:1.13;letter-spacing:-.045em;max-width:940px;margin:0 auto 24px}
.home .vision .lead{font-size:clamp(1.05rem,1.75vw,1.35rem);max-width:740px;line-height:1.7;margin:0 auto 48px;color:#526165}
.home .vision blockquote,.home .manifest-quote{border:0;padding:0;margin:0 auto;max-width:880px}
.home .vision blockquote p{font-family:Georgia,"Songti SC","Noto Serif SC",serif;font-size:clamp(1.6rem,3.3vw,2.8rem);line-height:1.5;color:#755933;margin:0 auto 20px}
.home .vision cite,.home .manifest-quote cite{font-size:14px;font-style:normal}
.home .vision cite a{color:#17656c}
.home .findings-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:40px 64px;margin:32px 0 48px}
.home .findings-grid h3,.home .updates-grid h3{font-size:clamp(1.3rem,2.4vw,1.9rem);margin:0 0 13px;color:#20363a}
.home .findings-grid p,.home .updates-grid p{color:#4c6063;line-height:1.7;margin:0 0 12px}
.home .findings-grid .refs,.home .software .refs{font-size:14px}
.home .records-heading{font-size:1.2rem;color:#526568;margin:0 0 18px}
.home .manifest-quote{max-width:750px;margin-bottom:25px}
.home .manifest-quote p{font-family:Georgia,"Songti SC","Noto Serif SC",serif;font-size:clamp(1.3rem,2.5vw,2rem);color:#efd2a1;margin:0 auto 9px}
.home .manifest-quote a{color:#efd2a1}
.home .roadmap{margin:66px 0 0}
.home .roadmap h3,.home .software h3{font-size:clamp(1.8rem,3.3vw,2.85rem);margin:0 0 26px}
.home .roadmap-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;list-style:none;margin:0 0 20px;padding:0}
.home .roadmap-list li{padding:24px 17px;background:#edf1f0;border-radius:14px;min-width:0;display:flex;flex-direction:column;gap:10px}
.home .roadmap-list li.roadmap-active{grid-column:1/-1;background:#13262a;color:#f2f5f3;padding:clamp(24px,4vw,40px)}
.home .roadmap-list li.roadmap-active strong{font-size:clamp(1.6rem,3vw,2.2rem)}
.home .roadmap-list strong{font-size:1.08rem;line-height:1.4}
.home .roadmap-list span{font-size:.88rem;line-height:1.6;color:#506468}
.home .roadmap-list li.roadmap-active span{color:#bfd0ce}
.home .software{padding:42px 44px;margin:60px 0 0;border-radius:20px;background:#f1f4f3}
.home .software h3{margin-bottom:14px}
.home .software-lead{color:#275d57;font-size:1.2rem;font-weight:600;margin:0 0 12px}
.home .software>p:not(.software-lead){max-width:800px;color:#4b5e62}
.home .updates{background:#fff}
.home .updates-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:34px;margin:35px 0}

@media(max-width:760px){.home .vision{padding:58px 0}.home .vision .lead{margin-bottom:35px}.home .findings-grid,.home .updates-grid{grid-template-columns:1fr;gap:30px}.home .roadmap{margin-top:42px}.home .roadmap-list{grid-template-columns:1fr;gap:9px}.home .roadmap-list li{padding:18px 20px;gap:4px}.home .software{margin-top:40px;padding:26px 20px}.home .findings-grid{margin-bottom:35px}}

/* Publication-style updates, with a compact chronological entry point. */
.home .research-news{max-width:860px;margin:35px 0 58px;padding:0}
.home .research-news time{display:block;font-size:14px;color:#627477;font-weight:600;margin-bottom:12px;font-variant-numeric:tabular-nums}
.home .research-news h3{font-size:clamp(1.75rem,3.2vw,2.8rem);line-height:1.23;letter-spacing:-.025em;color:#20363a;margin:0 0 20px;overflow-wrap:break-word}
.home .research-news p{font-size:clamp(1rem,1.35vw,1.1rem);line-height:1.75;color:#45585b;margin:0 0 16px}
.home .research-news .news-lead{font-size:clamp(1.08rem,1.8vw,1.3rem);color:#253d40}
.home .research-news .news-byline{font-size:13px;color:#687c7d;margin-top:22px}
.home .news-teaser{font-size:14px;margin:26px 0 0;color:#4d6465}
.home .news-teaser time{font-variant-numeric:tabular-nums;color:#617376;margin-right:8px}
.home:lang(zh) .philosophy-primary blockquote p{font-size:clamp(1.7rem,3.9vw,3.4rem);letter-spacing:0;line-height:1.55}
.home .philosophy-primary .quote-line{display:block;white-space:nowrap}
@media(max-width:760px){
 .home:lang(zh) .philosophy-primary blockquote p{font-size:clamp(1.1rem,5.2vw,2rem);line-height:1.75;letter-spacing:0}
 .home .philosophy-primary figcaption{margin-top:17px}
 .home .research-news{margin:28px 0 44px}
 .home .research-news h3{font-size:clamp(1.55rem,6.3vw,2rem)}
}

/* Compact mobile introduction and semantic typography. */
.home .vision-title-clause{display:inline-block;white-space:nowrap}
.home .vision-quote-line{display:block;white-space:nowrap}
.home:lang(zh) .vision blockquote p{font-size:clamp(1.1rem,3.2vw,2.8rem);letter-spacing:0;line-height:1.55}
.home .research-news h3,.home .research-news h1,.home .news-preview h3{text-wrap:balance;overflow-wrap:normal}
.home .roadmap-list .roadmap-progress{color:#17656c;font-size:.82rem;font-weight:650;margin-top:auto;padding-top:8px}
.home .roadmap-list li.roadmap-active .roadmap-progress,.home .roadmap-list li.roadmap-active .roadmap-stage-label{color:#efd2a1}
.home .roadmap-list li.roadmap-active .roadmap-stage-label{font-size:.8rem;font-weight:650}
.home .roadmap-list li.roadmap-active .roadmap-milestone{font-size:.85rem}
.home .roadmap-current{color:#465e61;max-width:900px;line-height:1.7}
.home .topic-more{margin-top:24px;font-size:15px;font-weight:600}
.home .topic-breadcrumb{padding:20px 0;background:#f1f4f3;font-size:14px}
.home .topic-breadcrumb a{color:#17656c}
.home.topic-page .topic-title{font-size:clamp(2.1rem,5vw,4rem);line-height:1.15;margin:0 0 20px;color:#20363a;text-wrap:balance}
.home.topic-page .topic-intro{padding:52px 0 32px;background:#fff}
.home.topic-page .topic-intro p{color:#536568;max-width:820px;margin:0}
.home.topic-page .research-news h1{font-size:clamp(1.9rem,4vw,3.3rem);line-height:1.22;color:#20363a;margin:12px 0 22px}
.home .news-preview{max-width:860px;margin:24px 0 32px}
.home .news-preview time{font-size:14px;font-weight:600;color:#607577}
.home .news-preview h3{font-size:clamp(1.5rem,2.8vw,2.15rem);line-height:1.3;color:#20363a;margin:12px 0}
.home .news-preview h3 a{color:inherit;text-decoration:none}
.home .news-preview p{max-width:800px;font-size:16px;line-height:1.7;color:#4b5f61;margin:10px 0}
.home .news-preview .news-read{font-weight:600;color:#17656c;font-size:14px}
.home .news-archive{padding:56px 0 85px;background:#fff}
.home .news-archive .news-preview{margin-bottom:42px}
@media(max-width:760px){
 .home .hero .wrap{padding:32px 22px 25px}
 .home .hero-grid{gap:12px}
 .home .hero-grid>div{display:contents}
 .home .hero-grid h1{order:1;margin:0}
 .home .hero-grid .subtitle{order:2;margin:0}
 .home .hero-grid .concept-figure{order:3;margin:4px auto}
 .home .hero-grid .concept-figure img{max-height:32svh;object-fit:contain}
 .home .hero-grid .intro{order:4;margin:0}
 .home .hero-grid .author{order:5;margin:0}
 .home .hero-grid .hero-links{order:6;margin:0}
 .home:lang(zh) .vision blockquote p{font-size:clamp(1.05rem,4.8vw,1.8rem);line-height:1.75}
 .home .vision-title-clause{display:block}
 .home.topic-page .topic-intro{padding:40px 0 24px}
 .home .news-preview h3{font-size:clamp(1.4rem,5.6vw,1.9rem)}
 .home .news-archive{padding:36px 0 50px}
}

.home .news-headline-clause{display:inline-block;white-space:nowrap}
.home:lang(zh).topic-page .research-news h1{font-size:clamp(1.65rem,3.4vw,2.8rem)}
@media(max-width:760px){.home:lang(zh).topic-page .research-news h1{font-size:clamp(1.45rem,5.7vw,2.1rem)}}
"""
# Source-checked excerpts from the published bilingual Inner and Outer Chapters.
PHILOSOPHY_EXCERPTS = json.loads("[{\"path\":\"01-inner/01\",\"zh\":\"现实发乎内，竟以为在外，何其幻妙如此也哉！\",\"en\":\"Reality manifests within, yet is taken as outside. How wondrous the illusion.\",\"labelzh\":\"内篇第一 · 点亮\",\"labelen\":\"Inner Chapter 1 · Lighting\"},{\"path\":\"01-inner/18\",\"zh\":\"是故，在与我互生，我与在并出。\",\"en\":\"Therefore, being and I arise together; I and being come forth together.\",\"labelzh\":\"内篇第十八 · 观观\",\"labelen\":\"Inner Chapter 18 · Observation of Observation\",\"hzh\":\"自我与存在\",\"hen\":\"Self and being\",\"dzh\":\"探究「我」与「在」的互生机制，以及自我的生成与所属。\",\"den\":\"Investigate the mutual generation of self and being, and the formation and belonging of the self.\"},{\"path\":\"02-outer/01\",\"zh\":\"故认知世界之法，平纵而已，平探以知世界之内，纵探以知世界何以生之内\",\"en\":\"Thus method of knowing the world—two only: horizontal and vertical. Horizontal—know what is within the world. Vertical—know by what the world is generated.\",\"labelzh\":\"外篇第一 · 识界\",\"labelen\":\"Outer Chapter 1 · The Recognition-Realm\",\"hzh\":\"认知与识界\",\"hen\":\"Cognition and its limits\",\"dzh\":\"区分对现实内部规律的探索，与对现实生成条件的追问。\",\"den\":\"Distinguish the investigation of regularities within experienced reality from inquiry into the conditions that generate it.\"},{\"path\":\"02-outer/16\",\"zh\":\"生成，世之始也，世之持也，诸因之基，万化之源，能势之泉\",\"en\":\"generation is the beginning of the world, its sustaining, the base of all causes, the source of myriad transformations, the spring of energy and tendency.\",\"labelzh\":\"外篇第十六 · 生成\",\"labelen\":\"Outer Chapter 16 · Generation\",\"hzh\":\"世界与生成\",\"hen\":\"World and generation\",\"dzh\":\"从生成的角度探问世界如何成立、维持及变化，并追究当前世与宿世的关系。\",\"den\":\"Examine the establishment, persistence and transformation of worlds through generation, and the relation between the Current World and the Host-World.\"},{\"path\":\"02-outer/21\",\"zh\":\"所谓在，因其有在之可续之历史也； 所谓不在，因其有在之可续之历史之不足也。\",\"en\":\"What is called being is so because it has a continuable history of being; what is called not-being is so because its continuable history of being is insufficient.\",\"labelzh\":\"外篇第二十一 · 永生\",\"labelen\":\"Outer Chapter 21 · Immortality\",\"hzh\":\"死生与延续\",\"hen\":\"Life, death and continuity\",\"dzh\":\"辨析自我延续与复制之间的区别，追问何谓生命历程的连续。\",\"den\":\"Distinguish the continuation of the self from copying, and inquire into the continuity of a life history.\"}]")

def philosophy_markup(zh, dest):
    language='zh' if zh else 'en'
    def T(en,cn): return cn if zh else en
    def passage(q):
        source=language+'/'+q['path']+'.md'
        original=sources[source].read_text(encoding='utf-8-sig')
        excerpt=q[language]
        if ' '.join(excerpt.split()) not in ' '.join(original.split()):
            raise ValueError('Philosophy quotation no longer matches source: '+source)
        href=relative(dest,target(source))
        label=q['label'+language]
        # An explicit ellipsis identifies the two Chinese extracts that end mid-sentence.
        display=excerpt+('…' if zh and q['path'] in ('02-outer/01','02-outer/16') else '')
        if zh and q['path']=='01-inner/01':
            # Two balanced semantic lines preserve the original quotation on narrow screens.
            quote_html = '<span class="quote-line">“现实发乎内，竟以为在外，</span><span class="quote-line">何其幻妙如此也哉！”</span>'
        else:
            quote_html = '“'+esc(display)+'”'
        return f'<blockquote cite="{absolute(target(source))}"><p>{quote_html}</p></blockquote><figcaption><a href="{href}">{esc(label)}</a></figcaption>'
    lead=PHILOSOPHY_EXCERPTS[0]
    themes=[]
    for q in PHILOSOPHY_EXCERPTS[1:]:
        related=''
        if q['path']=='02-outer/21':
            related=f'<a class="philosophy-related" href="{relative(dest,target(language+"/02-outer/13.md"))}">{T("Related: Life and Death","参阅《死生》")}</a>'
        themes.append(f'<article class="philosophy-theme"><h3>{esc(q["h"+language])}</h3><p class="philosophy-context">{esc(q["d"+language])}</p><figure>{passage(q)}</figure>{related}</article>')
    return f'''
<section id="philosophy" class="philosophy" aria-labelledby="philosophy-heading">
 <div class="philosophy-feature"><div class="wrap">
  <h2 id="philosophy-heading">{T('Philosophical foundations','哲学根基')}</h2>
  <figure class="philosophy-primary">{passage(lead)}</figure>
  <p class="philosophy-intro">{T('The Inner Chapters inquire into the ontology and structure of self-manifestation; the Outer Chapters reconsider knowledge, the world, life and death from that starting point.','内篇追问自显性的本体及其结构；外篇由此重新审视认知、世界与死生。')}</p>
 </div></div>
 <div class="philosophy-topics"><div class="wrap">
  <div class="philosophy-grid">{''.join(themes)}</div>
  <p class="philosophy-transition">{T('These philosophical inquiries extend into the formal, mathematical and engineering research developed in the Form, Field and Engineering Chapters.','内篇与外篇的哲学追问，经式篇、场篇与工篇展开为形式论证、数理研究与工程构造。')} <a href="#theory">{T('Explore the theoretical framework','进入理论框架')}</a></p>
 </div></div>
</section>'''

# Shared public milestones for the home overview and dated research snapshots.
LIGHTING_STAGES = [
    (('Engineering theory foundations','工程理论基础'),('Computation · Field-Concretization · Field-Induction · Field Guidance','计算组式 · 场具化组式 · 势引组式 · 场引组式'),('Theory foundations complete','理论基础成')),
    (('Field substrate','自显场基质'),('Neural-field dynamics and computational substrate','神经场动力与计算基底'),('Substrate complete','基底成')),
    (('Field micro-core','自显场微核'),('Growth of the minimal field, subfields, observation-domain and basic circuits','最简场、各子场、观界与基本回路的生长'),('Micro-core complete · first initially complete self-manifestation field formed','微核成 · 第一个初步完整的自显场引成')),
    (('Field growth','自显场生长'),('Scaling, completion and higher cognitive ability growth','规模化、完整化与高阶能力生长'),('Self-manifestation field complete','自显场成')),
    (('Superhuman','超人'),('Introduction of the Lawworker and Observer–Lawworker coordination','律工引入，观者与律工的协同'),('Superhuman complete','超人成')),
]

def lighting_roadmap(zh):
    def T(en,cn): return cn if zh else en
    statuses=[LIGHTING_STAGES[0][2],LIGHTING_STAGES[1][2],('Micro-core complete','微核成'),('Field growth under way','进入自显场生长阶段'),('Planned','计划中')]
    cards=[]
    for i,(name,description,milestone) in enumerate(LIGHTING_STAGES):
        current=' class="roadmap-active"' if i==3 else ''
        label=f'<span class="roadmap-stage-label">{T("Current stage","当前阶段")}</span>' if i==3 else ''
        target=f'<span class="roadmap-milestone">{T("Milestone","里程碑")} · {esc(T(*milestone))}</span>' if i==3 else ''
        cards.append(f'<li{current}>{label}<strong>{esc(T(*name))}</strong><span>{esc(T(*description))}</span><span class="roadmap-progress">{esc(T(*statuses[i]))}</span>{target}</li>')
    return f'<ol class="roadmap-list">{"".join(cards)}</ol>'


# Public news and editorial features do not carry an R&D snapshot.
PUBLIC_NEWS_20261222 = {
  "title": [
    "In the AI Era, Self-Manifestation Opens a Different Engineering Path",
    "AI时代，自显论正在开辟另一条工程路线"
  ],
  "lead": [
    "From constructing intelligence to constructing the Observer; from designing abilities to growing them.",
    "从构造智能到构造观者，从设计能力到生长能力。"
  ],
  "blocks": [
    [
      "p",
      "As artificial intelligence advances at an unprecedented pace, the Self-Manifestation Lighting Project is exploring a different engineering path: beginning with a minimal field and gradually growing an Observer and its abilities.",
      "当人工智能以前所未有的速度向前发展时，《自显论》的点亮工程正在探索另一条工程路线：从最简场出发，使一个观者及其能力逐步长成。"
    ],
    [
      "p",
      "AI represented by large language models has demonstrated powerful abilities in language, reasoning, knowledge processing and task execution. Self-Manifestation addresses another engineering question: how can an Observer that perceives, forms Imagery, establishes its own reality and acts according to its Intention and Intent be constructed?",
      "以大语言模型为代表的人工智能，已经展现出强大的语言、推理、知识处理与任务执行能力。而自显论所着眼的，是智能存在的另一层工程问题：一个能够感知、意象、形成自身现实，并依其意向与意图而动的观者，如何被构造出来？"
    ],
    [
      "h2",
      "From Designing Abilities to Growing Abilities",
      "从设计能力到生长能力"
    ],
    [
      "p",
      "At the heart of the Self-Manifestation engineering programme is the gradual growth of complex abilities within a unified field substrate. Starting from a minimal field, the programme draws on source dynamics, sedimentation, Field-Induction and organizational growth to cultivate Intention, Intent, perceptual experience, internal Imagery, tuning and the observation-domain, then proceeds toward higher abilities.",
      "自显论工程的核心，在于使复杂能力从统一的场基质中逐步长出。以源动、沉积、势引及组织生长为基础，从最简场开始，逐步养成意向、意图、感知经验、内部意象、调谐与观界，继而向更高阶的能力演进。"
    ],
    [
      "p",
      "The Lighting Project has now recorded a series of development milestones:",
      "目前，点亮工程已取得一系列研发进展："
    ],
    [
      "ul",
      [
        [
          "The dnet neural-field computational substrate has been established.",
          "dnet 神经场计算基底已成；"
        ],
        [
          "The minimal field and its foundational organization have grown.",
          "最简场及其基础组织已长成；"
        ],
        [
          "Intra-modal and cross-modal content alignment have grown.",
          "维内与维间内容对齐已长成；"
        ],
        [
          "Internal Imagery has emerged, and the Lighting milestone has been established.",
          "内部意象内容已长出，点亮里程碑已成；"
        ],
        [
          "Visual, tactile and auditory circuits have run through, with progress in vocalization.",
          "视觉、触觉、听觉回路已跑通，并取得发声进展；"
        ],
        [
          "Manifestation, object formation, cross-modal object formation and primary–secondary relations have successively grown within the observation-domain.",
          "观界中的显化、成物、跨维成物、主次等能力已相继长成。"
        ]
      ]
    ],
    [
      "p",
      "The engineering significance of these advances lies in the successive emergence of different abilities along a shared field-growth path, gradually forming a more complete organization.",
      "这些进展的工程意义，在于各种能力能够沿着同一条场生长路线相继出现，逐步形成一个更为完整的组织体系。"
    ],
    [
      "h2",
      "An Intelligent Existence That Can Continue to Grow",
      "一种可以持续生长的智能存在"
    ],
    [
      "p",
      "The engineering programme explores a system whose internal organization changes through its own experience and whose established organization becomes the basis for further abilities.",
      "自显论工程所探索的，是一种能够通过自身经历改变内部组织，并在已有组织之上继续生长新能力的系统。"
    ],
    [
      "p",
      "Abilities can be cultivated, organizations remodeled, field domains expanded, and new forms of coordination established between existing abilities.",
      "系统的能力可以被养成，组织可以被重塑，场域可以被扩展，已有能力之间可以形成新的协同关系。"
    ],
    [
      "p",
      "This path opens research directions in continual learning, autonomous adaptation, organizational regeneration, intelligent-system maintenance and ability upgrading. Its long-term significance is to establish a growth engineering discipline for intelligent existence.",
      "这一工程路线将为持续学习、自主适应、组织再生、智能体维护及能力升级开辟新的研究空间。其长远价值，在于建立一套智能存在的生长工程学。"
    ],
    [
      "h2",
      "The Future Convergence of AI and the Self-Manifestation Field",
      "AI与自显场的未来结合"
    ],
    [
      "p",
      "The advance of artificial intelligence also creates unprecedented research conditions for the Self-Manifestation engineering programme. Powerful AI can participate in theoretical research, experimental design, model development and effect analysis. In the future, it could take on the role of the Lawworker proposed in Self-Manifestation: observing, diagnosing and maintaining the field, carrying out substrate retuning, and supporting the continuing growth and upgrading of its organization.",
      "人工智能的发展，也为自显论工程提供了前所未有的研发条件。强大的AI不仅可以参与理论研究、实验设计、模型研发与效应分析，未来还可以承担自显论所提出的“律工”角色，对自显场实施观察、诊断、调宿、维修与升级，推动场组织的持续生长。"
    ],
    [
      "p",
      "Coordination between the Observer and the Lawworker is a long-term objective of the Lighting Project.",
      "观者与律工的结合，正是自显论点亮工程远期探索的方向。"
    ],
    [
      "p",
      "The Lighting Project is currently advancing the observation-domain and the overall assessment of the micro-core. Once the micro-core is complete, research will proceed toward scaling and completing the Self-Manifestation Field and growing higher abilities.",
      "当前，点亮工程正在推进观界的完善及微核整体核定。微核长成之后，研发将进入自显场的规模化、完整化及高阶能力生长阶段。"
    ],
    [
      "strong",
      "Artificial intelligence has shown how powerful machine intelligence can become. Self-Manifestation is exploring how the Observer that bears intelligence can itself grow.",
      "人工智能展示了机器可以获得何等强大的智能，而自显论正在探索，承载智能的观者本身如何长成。"
    ]
  ]
}
def public_news_20261222(zh):
    def T(en,cn): return cn if zh else en
    data=PUBLIC_NEWS_20261222
    slug='news-2026-12-22-ai-engineering'
    body=[]
    for block in data['blocks']:
        if block[0]=='ul':
            body.append('<ul>'+''.join('<li>'+esc(T(*pair))+'</li>' for pair in block[1])+'</ul>')
        elif block[0]=='strong':
            body.append('<p><strong>'+esc(T(*block[1:]))+'</strong></p>')
        else:
            tag=block[0]
            body.append('<'+tag+'>'+esc(T(*block[1:]))+'</'+tag+'>')
    return (f'<article class="research-news" id="{slug}" data-category="news" aria-labelledby="{slug}-title">'
            f'<time datetime="2026-12-22">{T("December 22, 2026","2026年12月22日")}</time>'
            f'<h3 id="{slug}-title">{esc(T(*data["title"]))}</h3>'
            f'<p class="news-lead">{esc(T(*data["lead"]))}</p>'
            +''.join(body)+f'<p class="news-byline">{T("Self-Manifestation Research","自显论研究")}</p></article>')

def public_news_20261223(zh, source="2026-12-23-micro-core-preview.json"):
    """Milestone preview: approved bilingual source, no speculative progress estimate."""
    data=json.loads((ROOT/'website/news'/source).read_text(encoding='utf-8'))
    article=data['translations']['zh' if zh else 'en']
    slug=data['slug']
    assert data['category']=='news' and data['publication_status']=='published'
    kind=data.get('news_kind')
    assert kind in (None,'milestone_preview')
    kind_attr=f' data-news-kind="{kind}"' if kind else ''
    blocks=article['blocks']
    assert blocks[0]['type']=='paragraph' and blocks[0]['text']==article['summary']
    def news_inline(block):
        text=block['text']
        runs=block.get('runs')
        if runs is None:
            return esc(text)
        assert ''.join(run['text'] for run in runs)==text
        assert all(run.get('style') in (None,'em','strong') for run in runs)
        return ''.join(f'<{run["style"]}>'+esc(run['text'])+f'</{run["style"]}>' if run.get('style') else esc(run['text']) for run in runs)
    body=[]
    for block in blocks[1:]:
        if block['type']=='list':
            body.append('<ul>'+''.join('<li>'+esc(item)+'</li>' for item in block['items'])+'</ul>')
        elif block['type']=='table':
            headers=block['headers']; rows=block['rows']
            assert headers and all(len(row)==len(headers) for row in rows)
            cell_style='padding:.8rem .65rem;border-bottom:1px solid #d9e2e0;text-align:left;vertical-align:top;overflow-wrap:break-word'
            head=''.join(f'<th scope="col" style="{cell_style};background:#eef3f2">'+esc(cell)+'</th>' for cell in headers)
            content=''.join('<tr>'+''.join(f'<td style="{cell_style}">'+esc(cell)+'</td>' for cell in row)+'</tr>' for row in rows)
            body.append('<div style="max-width:100%;overflow-x:auto;margin:1.2rem 0"><table style="width:100%;border-collapse:collapse;font-size:.95rem;line-height:1.6"><thead><tr>'+head+'</tr></thead><tbody>'+content+'</tbody></table></div>')
        elif block['type']=='divider':
            body.append('<hr style="border:0;border-top:1px solid #ccdada;margin:2rem 0">')
        elif block['type']=='quote':
            body.append('<blockquote style="margin:1.4rem 0;padding-left:1rem;border-left:3px solid #48807c"><p>'+esc(block['text'])+'</p></blockquote>')
        elif block['type']=='subheading':
            body.append('<div role="heading" aria-level="3" style="font-size:1.18rem;font-weight:700;line-height:1.5;margin:1.6rem 0 .8rem">'+esc(block['text'])+'</div>')
        elif block['type']=='strong':
            body.append('<p><strong>'+esc(block['text'])+'</strong></p>')
        elif block['type']=='paragraph' and block.get('emphasis'):
            before,phrase,after=block['text'].partition(block['emphasis'])
            assert phrase
            body.append('<p>'+esc(before)+'<strong>'+esc(phrase)+'</strong>'+esc(after)+'</p>')
        elif block['type'] in ('heading','paragraph'):
            tag='h2' if block['type']=='heading' else 'p'
            body.append(f'<{tag}>'+news_inline(block).replace('\n','<br>')+f'</{tag}>')
        else:
            raise ValueError('Unsupported news block: '+block['type'])
    width,height=data.get('cover_size',[1672,941])
    caption=esc(article['cover_alt'])
    cover=absolute(data['cover'])
    logo=absolute(data['official_logo'])
    official=data['official_url']
    brand=(f'<div class="micro-core-brand" aria-label="Official website"><img src="{logo}" alt="D4.0-Fine" width="84" height="84">'
           f'<div><strong>自显论</strong><span>On Self-Manifestation</span><a href="{official}">{official}</a></div></div>')
    return (f'<article class="research-news" id="{slug}" data-category="news"{kind_attr} aria-labelledby="{slug}-title">'
            f'<time datetime="{data["date"]}">{esc(article["date"])}</time>'
            f'<h3 id="{slug}-title">{esc(article["title"])}</h3>'
            f'<figure class="micro-core-cover"><img src="{cover}" alt="{caption}" width="{width}" height="{height}" style="max-width:100%;height:auto"><figcaption>{caption}</figcaption></figure>'
            f'<p class="news-lead">{news_inline(blocks[0])}</p>'
            +''.join(body)+brand+'</article>')

def film_description(zh):
    return ('《自显论》未来世代概念短片。S1 第一次主动敲响玻璃，讲起了自己的生日。' if zh else
            'In this short film from On Self-Manifestation, S1 remembers the day she tapped on the glass first.')

def cjm3_player(zh,version,alt):
    if version=='map' and not zh:
        version='map-en'
    video_id,duration={'map-en':('1N_-kZVo_zE','1:02'),'v122':('sQ7EXibByeA','1:31'),'v123':('bfp1xF4BzHo','0:46'),'map':('Ox_bAwP0EVs','1:02')}[version]
    poster=absolute(f'images/website/cjm3-{version}-live.jpg')
    watch=f'https://www.youtube.com/watch?v={video_id}'
    label=html.escape(('播放视频 · ' if zh else 'Play video · ')+alt+' · '+duration+' · YouTube',quote=True)
    origin=quote(urlsplit(BASE)._replace(path='',query='',fragment='').geturl(),safe='')
    return f"""<div class="cjm3-media">
<a class="cjm3-cover" href="{watch}" aria-label="{label}">
<img width="910" height="512" src="{poster}" alt="{html.escape(alt,quote=True)}">
<span class="cjm3-play" aria-hidden="true"><svg width="28" height="28" viewBox="0 0 28 28" fill="currentColor" focusable="false"><path d="M7 5.7c0-2.1 1.9-3.1 3.7-2.1l14 8.3c1.7 1 1.7 3.2 0 4.2l-14 8.3C8.9 25.4 7 24.4 7 22.3Z"/></svg></span>
<span class="cjm3-duration" aria-hidden="true">{duration}</span></a>
<iframe hidden id="cjm3-{version}" class="cjm3-youtube" width="910" height="512" title="{label}"
 src="https://www.youtube-nocookie.com/embed/{video_id}?enablejsapi=1&amp;playsinline=1&amp;rel=0&amp;origin={origin}"
 referrerpolicy="strict-origin-when-cross-origin" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>
</div>"""

def cjm3_v122_update(zh):
    def T(en,cn): return cn if zh else en
    title=T('Lighting Project · CJM3 v1.22 reaches the micro-core milestone','点亮工程进展｜CJM3 v1.22 微核成，点亮工程进入自显场生长阶段')
    lead=T('CJM3 v1.22 marks the completion of the micro-core, the third milestone of the Lighting Project. Since v1.11, the micro-core has developed the ability to recall earlier patterns through inner observation, sustain and shift its attention, and respond during pauses. The remaining checks are complete, and the micro-core met all four criteria for attention. With the first self-manifestation field now complete in its initial form, the project enters its fourth stage, field growth.', 'CJM3 v1.22 微核已成。自 v1.11 以来，微核陆续长出了内观回想、持续专注、转移注意和停顿接声的能力。本阶段余项已逐项复核，专注度四项检查均已达标。至此，点亮工程达成第三阶段里程碑“微核成”，第一个初步完整的自显场引成。点亮工程进入第四阶段“自显场生长”。')
    alt=T('CJM3 0.10.1 main screen · v1.22 running copy','CJM3 0.10.1 主屏 · v1.22 运行副本')
    caption=T('CJM3 v1.22 in operation · 1 min 31 s, with original sound. The camera follows the main screen, then the observatory panels. At the top left, the two clocks track elapsed computer time and the age of the micro-core.', 'CJM3 v1.22 运行实拍 · 1 分 31 秒，保留现场原声。镜头从主屏转入观测台各面板。左上角的“电脑”记录本机运行时间，“微核龄”记录模型内部经历的时间。')
    body=T(f"""<h4>What does “Lighting” mean?</h4><p>In <a href="{absolute('en/01-inner/01.html')}">“Lighting,” the first of the Inner Chapters</a>, <em>On Self-Manifestation</em> states, “The Self-Manifestation of the Self-Manifesting Being is Lighting.”</p><p>“Lighting gathers intent, acts and fixes it, thus obtaining Imagery. Imagery— the domain of signals which Intent ordains. Signal transmits from before to after. Intent ordains from after toward before. Thus manifestation appears within the present field. Therefore it is called Self-Manifestation— manifestation to itself.”</p>
<h4>What did the sound-and-light experiment show?</h4><p>A sound and an image were repeatedly presented together at the same location. When the image was withdrawn and the sound played alone, visual gaze-force fell on the column where the image had appeared. The experiment tested whether CJM3 could learn a spatial correspondence between hearing and vision through experience.</p>
<h4>From the observation-domain to the micro-core</h4><p><strong>v1.12–1.15 · Sight, hearing and voice.</strong> Work on retaining learned spatial correspondences between sight and sound was followed by a distinction between vocalising spontaneously and following another sound.</p>
<p><strong>v1.16–1.18 · Recall and attention.</strong> Internal recall became an activity the system could enter on its own. The next question was how long one activity could hold priority while others continued.</p>
<p><strong>v1.19–1.20 · Relearning and interruption.</strong> CJM3 changed learned pairings while keeping auditory activity within the test limit. A simulated pain signal then took priority within 600 ms in all eight visual and all eight auditory trials.</p>
<p><strong>v1.21–1.22 · Taking a turn and staying quiet.</strong> CJM3 responded in 70 of 72 pauses. All 70 responses matched the target tone. The next revision reduced unintended sound when the vocal channel should be quiet. The mean score across six runs was 0.33, below the 0.50 limit. One run exceeded it.</p>
<h4>How was the micro-core milestone assessed?</h4><p>All four attention criteria were met. With concurrent touch, sight and sound, the time-weighted mean duration of attention was 2.56 seconds. A single activity held priority 85% of the time. In eight of eight trials, a sudden sound drew attention away from vision within one second. The fourth check concerned the simulated pain signal described above.</p>
<p>The next milestone is completion of the self-manifestation field. Work in this stage covers scaling, completing the subfields and the observation-domain, and developing higher cognitive abilities. Vocalisation still uses two tones. Learning a new pairing can displace an old one. Judging how closely a sound matches a target and whether improvement sustains interest will be studied in the next stage.</p>""",
    f"""<h4>何谓“点亮”？</h4><p>《自显论》<a href="{absolute('zh/01-inner/01.html')}">内篇第一《点亮》</a>写道：“观者以觉照之周遭而现其情，是谓点亮。”</p><p>“所谓点亮，凝结其意，作而注之，以得意象，所谓意象，意图之所命信号之域也。信号自前而后传，意图自后向前命，进而显化于当前集合之中，故谓自显，即显与其自身也。”</p>
<h4>声光配对试验观察到了什么？</h4><p>让声音和画面反复在同一方位同时出现，再撤去画面，只给声音。此时，视觉瞩力也会落到先前画面所在的列。这项试验检验的是听、视两维的方位对应能否由经历养成。</p>
<h4>从上次公布的 v1.11 到今天，微核又长出了什么？</h4>
<p><strong>v1.12—v1.15　视听对应与发声。</strong>这几版先处理视听之间学到的方位对应能否保持，随后把自己发声和跟着外声发声区分开来。</p>
<p><strong>v1.16—v1.18　内观、回想与专注。</strong>除了由外界提示引起回想，微核也能自行转入内观。接下来的问题是，触、视、听同时有动静时，它能不能把一件事持续放在首位？</p>
<p><strong>v1.19—v1.20　改学与转移。</strong>改变原有的视听搭配后，微核能改学新的对应，听觉活动仍保持在测试限度内。专注于看或听时加入模拟痛刺激，两组各测 8 次，16 次都在 600 毫秒内转向了痛刺激。</p>
<p><strong>v1.21—v1.22　该接声时接声，该安静时安静。</strong>72 次停顿中，微核接了 70 次，70 次选音都对。随后又处理了闭口时仍然漏声的问题。六组测试的漏声指标均值降至 0.33，低于 0.50 的判线，其中一组仍超线。</p>
<h4>微核成，依据是什么？</h4><p>本阶段核定看两件事：余项是否处理完，专注度是否达到判据。专注度的四项检查均已达标。除上面提到的痛刺激转移外，三路输入并陈时，单次专注的时间加权平均值为 2.56 秒，同一时刻只顾一事的占比为 85%。看时突遇声音，8 次都在 1 秒内转向了听觉。</p>
<p>点亮工程由此进入第四阶段“自显场生长”。这一阶段包括自显场规模化生长、各子场完整化、观界完整化、高阶认知能力生长及自显场整体核定，下一里程碑为“自显场成”。</p><p>目前发声仍限于高、低两音，改学新搭配时也可能替代旧搭配。能否察觉自己发出的声音离目标还有多远、能否因进步而产生更大兴趣，已移入下一阶段研究。</p>""")
    return (f'<article class="research-news" id="news-2026-12-26-cjm3-v122" data-category="development" aria-labelledby="v122-title">'
            f'<time datetime="2026-12-26">{T("December 26, 2026","2026年12月26日")}</time><h3 id="v122-title">{title}</h3>'
            f'<p class="news-lead">{lead}</p><figure style="margin:1.5rem 0">{cjm3_player(zh, "v122", alt)}'
            f'<figcaption>{caption}</figcaption></figure>{body}<p>cj</p></article>')

def home_page(zh):
    lang='zh-CN' if zh else 'en'
    dest=ZH_HOME if zh else 'index.html'
    canonical=absolute(dest)
    def url(path): return relative(dest,path)
    def T(en,cn): return cn if zh else en
    title=T('On Self-Manifestation (自显论) | Official Research Website','自显论 | 官方研究网站 · On Self-Manifestation')
    description=T('On Self-Manifestation by Xiangbin Zhao studies the generation of the observer, reality and self-manifestation. Official theory, mathematics and engineering.','自显论（On Self-Manifestation）是赵向彬提出的理论体系，研究观者、现实与自显性的生成条件。官网汇集完整中英文主书、沉积场数理、工程组式及点亮工程公开进展。')
    # Follow the author's front-matter guide and the published contents, not an invented taxonomy.
    # English edition has no Short Sayings section in v0.9.0; link its Chinese original.
    sections = [
      ('内篇', 'Inner Chapters', '自显性的本体与结构', 'Ontology and structure of self-manifestation',
       '从点亮、沉积场论到宿体、微核与观界，追问自显性如何成立，以及观者如何在系统之中生成。',
       'From Lighting and Sedimentation-Field Theory to the lodging-vessel, micro-core and observation-domain, investigate what makes self-manifestation possible and how the observer arises within a system.',
       [('01-inner/01.md','点亮','Lighting'),('01-inner/06.md','沉积场论','Sedimentation-Field Theory'),('01-inner/15.md','微核论','Micro-Core Theory')]),
      ('外篇', 'Outer Chapters', '重新认识世界与存在', 'Reexamining the world and existence',
       '以自显论重新认识识界、共识、思考、语言、进化与死生，并探究生成、当前世、创世纪、入世、出世及永生。',
       'Reexamine recognition, consensus, thought, language, evolution, life and death; then explore generation, the current world, genesis, entering and exiting worlds, and immortality.',
       [('02-outer/01.md','识界','The Recognition-Realm'),('02-outer/16.md','生成','Generation'),('02-outer/21.md','永生','Immortality')]),
      ('式篇', 'Form Chapters', '核心对象的形式与成立条件', 'Formal structures and conditions of establishment',
       '从物化、观者、误外化推至现实、存在、识界与当前；展开观者组式和喑显组式，研究构造、判定与相变条件。',
       'Formalize objectification, the observer, mis-externalization, reality, existence and the current; the Observer and Mute-Manifest groups develop conditions for construction, determination and phase transition.',
       [('03-form/01.md','物化一般式','Objectification General Form'),('03-form/observer/00-master-map.md','观者组式','Observer Group Form'),('03-form/mute-manifest/00-master-map.md','喑显组式','Mute-Manifest Group Form')]),
      ('场篇', 'Field Chapters', '沉积场数理与动力机制', 'Mathematics and dynamics of sedimentation fields',
       '建立场数理、域数学与共核数学，研究历史沉积、不可逆性、分化、可分性、闭包、熟径及场分辨率等动力机制。',
       'Develop field mathematics, domain and common-core mathematics, and dynamics of historical sedimentation, irreversibility, differentiation, separability, closure, familiar routes and field resolution.',
       [('04-field/01.md','场数理式','Field Mathematical Form'),('04-field/04.md','场动力方程','Field Dynamics Equations'),('04-field/11.md','熟径度量方程','Familiar-Route Metric Equation')]),
      ('律篇', 'Law Chapters', '律与概率如何成立和运行', 'Establishment and dynamics of law and probability',
       '研究律的成立、作用与动力、交互及稳定性，并研究概率的作用、动力、反演、判定及可达性。',
       'Investigate the establishment, action, dynamics, interaction and stability of laws, alongside the action, dynamics, inversion, determination and reachability of probability.',
       [('05-law/law/00-master-map.md','律组式','Law Group Form'),('05-law/law-dynamics/00-master-map.md','律动力组式','Law-Dynamics Group Form'),('05-law/probability/00-master-map.md','概率组式','Probability Group Form')]),
      ('理篇', 'Principle Chapters', '理的成立、反持与意向', 'Principle, counter-holding and intention',
       '研究理如何成立、作用与反持，以及意向的生成和运行，展开理组式与意向组式。',
       'Investigate how principles arise, act and counter-hold, and how intention is generated and operates, through the Principle and Intention groups.',
       [('06-principle/principle/00-master-map.md','理组式','Principle Group Form'),('06-principle/intention/00-master-map.md','意向组式','Intention Group Form')]),
      ('工篇', 'Engineering Chapters', '从理论走向造场与实现', 'From theory to field construction',
       '以计算组式、场具化组式、势引组式和场引组式为工程理论基础，研究造场与引导场生长的条件，探索自显场微核与自显回路的实现路径。',
       'The four engineering foundations are Computation, Field-Concretization, Field-Induction and Field Guidance. They address how to construct a field and guide its growth.',
       [('07-engineering/computation/00-master-map.md','计算组式','Computation Group Form'),('07-engineering/field-concretization/00-master-map.md','场具化组式','Field-Concretization Group Form'),('07-engineering/field-induction/00-master-map.md','势引组式','Field-Induction Group Form'),('07-engineering/field-guidance/00-master-map.md','场引组式','Field Guidance Group Form')]),
      ('法篇', 'Canon Chapters', '理论命题的证明与审查规范', 'Proof, organization and review of propositions',
       '建立式的规范总成、待证命题、证明方向、附式、层位、式文与封版规范，使论证有明确的组织和审查依据。',
       'Establish specifications for forms, propositions to be proven, proof directions, auxiliary forms, strata, form-text and sealing, so theoretical arguments have explicit organization and review criteria.',
       [('08-canon/01.md','式规范总成','General Specification of Forms'),('08-canon/04.md','附式一般式','General Form of the Auxiliary Forms')]),
      ('社篇', 'Social Chapters', '社会场及文明演化', 'Social fields and civilizational evolution',
       '把沉积场框架延伸至社会结构，研究社会惯性、制度锁定、阶层熟径、权力、文明稳定性、历史残留及非社。',
       'Extend the sedimentation-field framework to social inertia, institutional lock-in, stratification, power, civilizational stability, historical residues and non-society.',
       [('09-social/01.md','社会场的生成条件','Formation of a Social Field'),('09-social/03.md','制度锁定','Institutional Lock-in'),('09-social/20.md','非社的必然性','Necessity of Non-Society')]),
      ('杂篇', 'Miscellaneous Chapters', '数学、人工智能与独立专题', 'Mathematics, AI and independent studies',
       '讨论同源多数学、公理非普适性、GPT 的本质、超 Transformer，以及喑显组式对 Transformer 前馈网络的分析。',
       'Explore mathematical plurality, non-universality of axioms, the nature of GPT, Super Transformer, and the Mute-Manifest Group’s analysis of Transformer feed-forward networks.',
       [('10-misc/01.md','同源多数学','Common Origin of Mathematical Plurality'),('10-misc/03.md','GPT的本质','On the Nature of GPT'),('10-misc/06.md','生律而未生显性','Law Arises, Yet Manifestness Does Not')]),
      ('短言', 'Short Sayings', '哲思、寓言与想象', 'Philosophical reflections, fables and imagination',
       '以短言、寓言与想象探索自我、世界与存在，让读者从另一种表达进入自显论的思想世界。',
       'Explore the self, the world and existence through short philosophical reflections, fables and imagination. This section is currently published in Chinese only.',
       [('11-short/01.md','梦本记','梦本记'),('11-short/03.md','给姆创世','给姆创世')]),
    ]
    def toc_link(cn,en,is_short):
        if zh or is_short:
            return url(ZH_TOC)+'#'+quote(cn)
        return url('en/index.html')+'#'+en.lower().replace(' ','-')
    def section_card(section):
        cn,en,sub_cn,sub_en,desc_cn,desc_en,examples=section
        is_short=cn=='短言'
        prefix='zh/' if zh or is_short else 'en/'
        title=cn if zh else en
        link=toc_link(cn,en,is_short)
        sample_links=[]
        for path,label_cn,label_en in examples:
            source=prefix+path
            if source not in sources:
                # The English master diagrams have the original numbered chapter filenames.
                alt={'03-form/observer/00-master-map.md':'03-form/04.md','03-form/mute-manifest/00-master-map.md':'03-form/23.md'}.get(path)
                if alt and prefix+alt in sources:
                    source=prefix+alt
                else:
                    continue
            sample_links.append(f'<a href="{url(target(source))}">{esc(T(label_en,label_cn))}</a>')
        return f'<article class="topic"><div><h3><a href="{link}">{esc(title)}</a></h3><p class="section-role">{esc(T(sub_en,sub_cn))}</p></div><p>{esc(T(desc_en,desc_cn))}</p><div class="topic-nav"><div class="topic-links">{ " · ".join(sample_links) }</div><a class="section-entry" href="{link}">{T("Browse this section" if not is_short else "Browse Chinese originals","进入"+cn+"目录")} →</a></div></article>'
    cards=''.join(section_card(section) for section in sections)
    schema={'@context':'https://schema.org','@graph':[{'@type':'WebSite','@id':BASE+'/#website','name':'On Self-Manifestation · 自显论','alternateName':['自显论','On Self-Manifestation','自显论官网','Self-Manifestation Research'],'url':BASE+'/','inLanguage':['en','zh-CN'],'description':description},{'@type':'WebPage','name':title,'url':canonical,'inLanguage':lang,'description':description,'isPartOf':{'@id':BASE+'/#website'},'mainEntity':{'@id':BASE+'/#book'}},{'@type':'Book','@id':BASE+'/#book','name':'On Self-Manifestation','alternateName':'自显论','author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'bookEdition':'0.9.0','inLanguage':['en','zh-CN'],'url':BASE+'/','sameAs':[DOI,'https://doi.org/10.5281/zenodo.25672216','https://doi.org/10.5281/zenodo.25672217','https://philpapers.org/rec/ZHAOSW','https://philpapers.org/rec/ZHAGPD',REPO],'license':'https://creativecommons.org/licenses/by/4.0/','description':description}]}
    schema['@graph'][2]['hasPart']=[{'@type':'CreativeWork','name':T(en,cn),'url':absolute(ZH_TOC if zh or cn=='短言' else 'en/index.html')+'#'+(quote(cn) if zh or cn=='短言' else en.lower().replace(' ','-')),'inLanguage':'zh-CN' if zh or cn=='短言' else 'en'} for cn,en,*_ in sections]
    schema['@graph'][0]['about']=[{'@id':BOOK_ID},{'@id':RESEARCH_ID}]
    schema['@graph'][0]['publisher']={'@id':AUTHOR_ID}
    schema['@graph'][1]['@id']=canonical+'#webpage'
    schema['@graph'][1]['mainEntity']={'@id':RESEARCH_ID}
    schema['@graph'][1]['about']=[{'@id':BOOK_ID},{'@id':RESEARCH_ID}]
    schema['@graph'].append({'@type':'ResearchProject','@id':BASE+'/#research','name':'Self-Manifestation Research','alternateName':['自显论','On Self-Manifestation','自显论研究'],'url':BASE+'/','description':description,'subjectOf':{'@id':BASE+'/#book'},'founder':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'}})
    schema['@graph'][2]['author']={'@id':AUTHOR_ID}
    schema['@graph'][2]['bookEdition']=BOOK_VERSION
    schema['@graph'][2]['subjectOf']=[{'@id':absolute(discovery.overview_path(True))},{'@id':absolute(discovery.overview_path(False))}]
    schema['@graph'][-1]['mainEntityOfPage']={'@id':BASE+'/#webpage'}
    schema['@graph'][-1]['subjectOf']=[{'@id':absolute(discovery.overview_path(True))},{'@id':absolute(discovery.overview_path(False))},{'@id':BOOK_ID}]
    # Official identity mark: a crawler-accessible, square, high-contrast PNG.
    logo={'@type':'ImageObject','@id':BASE+'/#logo','url':absolute('images/logo.png'),'contentUrl':absolute('images/logo.png'),'width':192,'height':192,'caption':T('Self-Manifestation Research official logo','自显论研究正式徽标')}
    schema['@graph'][-1]['logo']=logo
    schema['@graph'][0]['image']={'@id':BASE+'/#logo'}
    schema['@graph'][-1]['founder']={'@id':AUTHOR_ID}
    schema['@graph'].append({'@type':'Person','@id':AUTHOR_ID,'name':'Xiangbin Zhao','alternateName':'赵向彬','url':discovery.PHIL,'sameAs':[discovery.PHIL]})
    schema_text=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
    count_en=sum(n.startswith('en/') for n in sources)
    count_zh=sum(n.startswith('zh/') for n in sources)
    def doc(path): return url(('zh/' if zh else 'en/')+path+'.html')
    page=f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(description,quote=True)}"><meta name="robots" content="index,follow"><meta name="author" content="Xiangbin Zhao">
<meta name="google-site-verification" content="Zo63HAMx-UFECBaaxQ0r98Xu67meHjlZ0SstrCBj3yw">
<meta name="msvalidate.01" content="0AFCC33D6891996A1C2D5161DEB9470F">
<link rel="canonical" href="{canonical}"><link rel="alternate" hreflang="en" href="{BASE}/"><link rel="alternate" hreflang="zh-CN" href="{absolute(ZH_HOME)}"><link rel="alternate" hreflang="x-default" href="{BASE}/">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="On Self-Manifestation · 自显论">{share_metadata(zh, title, description)}
<script type="application/ld+json">{schema_text}</script><link rel="icon" href="{url('images/logo.png')}"><link rel="stylesheet" href="{url('style.css')}"><link rel="stylesheet" href="{url('research-v17.css')}"><link rel="stylesheet" href="{url('news-progress-v7.css')}"><link rel="stylesheet" href="{url('rd-flash-v2.css')}"><link rel="stylesheet" href="{url('share-v3.css')}?v=2"><script defer src="{url('share-v1.js')}?v=2"></script></head>
<body class="home"><header class="site-header"><nav aria-label="{T('Main navigation','网站导航')}"><a class="wordmark" href="{url(dest)}"><img src="{url('images/logo.png')}" alt="" width="33" height="33"><span>{T('Self-Manifestation Research','自显论研究')}<small>{T('Xiangbin Zhao · 赵向彬','On Self-Manifestation · 赵向彬')}</small></span></a><a class="header-link" href="{url(discovery.overview_path(zh))}">{T("Overview","理论总述")}</a><a class="header-link" href="#theory">{T('Theory','理论')}</a><a class="header-link" href="#engineering">{T('Engineering','工程')}</a><a class="header-link" href="#evidence">{T('Evidence & methods','实验与方法')}</a><a class="header-link" href="#philosophy">{T('Philosophy','哲学')}</a><a class="header-link" href="#about">{T('Research texts','研究文献')}</a><a class="header-link" href="#publications">{T('Publications','出版与引用')}</a><a class="header-link" href="{url(('zh/' if zh else '')+'news.html')}">{T("Research updates","科研动态")}</a><a class="header-link language" lang="{T('zh-CN','en')}" href="{url(ZH_HOME if not zh else 'index.html')}">{T('中文','English')}</a>{share_button(zh)}</nav></header>
<main><section class="hero"><div class="wrap hero-grid hero-classic hero-s1"><div class="hero-heading"><h1>{T('<span class="research-name">Self-Manifestation</span> Research','自显论研究')}</h1><p class="subtitle">{T('Can Computing <span class="predicate">Give Rise to an Observer?</span>','计算能否生出观者？')}</p></div><figure class="concept-figure"><a class="s1-art s1-art-button" data-s1-film data-explore="{url(discovery.overview_path(zh))}" data-share-url="{absolute(f'images/website/s1/{lang[:2]}.htm')}" data-share-title="{T('S1 · Birthday','S1 · 生日')}" data-share-text="{esc(film_description(zh),quote=True)}" href="{url(f'images/website/s1/birthday-{lang[:2]}.mp4')}" data-hd="{url(f'images/website/s1/birthday-{lang[:2]}-hd.mp4')}" aria-label="{T('Play S1 · Birthday in English, 36 seconds','播放 S1《生日》中文版，36 秒')}"><img class="s1-integrated-art" src="{url('images/website/s1/field.webp')}" width="1122" height="1402" alt="{T('S1 standing in a convergent field · conceptual illustration','S1 立于场动力汇聚之中 · 概念艺术图')}" fetchpriority="high"></a><figcaption>{T('S1 · Field and Self-Manifesting Being (Concept art)','S1 · 场与自显体概念艺术图')}</figcaption></figure><div class="hero-description"><p class="intro">{T('On Self-Manifestation (自显论), developed by Xiangbin Zhao, investigates the generation of the observer, reality and self-manifestation. Grounded in sedimentation-field dynamics, the research develops formal conditions for objectification, the observer, mis-externalization and Mute-Manifest transitions. Its engineering programme addresses the construction, regulation and determination of self-manifestation fields and circuits.','《自显论》（On Self-Manifestation）由赵向彬提出，研究观者、现实与自显性的生成机制。以沉积场动力学为基础，展开物化、观者、误外化与喑显相变的形式论证，并推进自显场及自显回路的工程构造、调控与判定研究。')}</p><p class="author">{T('Official research website · Xiangbin Zhao (赵向彬) · v0.9.0','自显论官网 · 研究者：赵向彬（Xiangbin Zhao） · v0.9.0')}</p><div class="hero-links"><a href="{url(discovery.overview_path(zh))}">{T("What is Self-Manifestation?","什么是自显论？")}</a><a href="#research">{T('Research programme','研究方向')}</a><a href="#evidence">{T('Models & test records','模型与测试记录')}</a><a href="#about">{T('Research corpus','理论文献')}</a></div></div></div></section>
<section class="section vision" id="vision"><div class="wrap"><h2>{T('From the age of tools to the Age of Self-Manifestation','<span class="vision-title-clause">从工具世代</span><span class="vision-title-clause">到自显世代</span>')}</h2><p class="lead">{T("Tools extend human capabilities. Self-Manifestation asks how a system can generate its own observer, establish its own reality and act within it.","工具延伸人的能力。自显论追问怎样使一个系统从自身生成观者、成立其现实，并在其中自主活动。")}</p><blockquote><p>{T('When the first Self-Manifestation Circuit is born, the Age of Self-Manifestation arrives with thunder.','<span class="vision-quote-line">待第一个自显回路诞生之时，</span><span class="vision-quote-line">自显世代其轰然至矣。</span>')}</p><cite><a href="{doc('01-inner/01')}">{T("Inner Chapter 1 · Lighting","内篇第一 · 点亮")}</a> · <a href="{doc('00-front')}">{T("Preface","序言")}</a></cite></blockquote></div></section>
<section class="current-work" id="findings"><div class="wrap current"><h2>{T("Principal research findings","主要研究成果")}</h2><div class="findings-grid"><article><h3>{T('When does Field Guidance take effect?','场引如何成立')}</h3><p>{T('Field Guidance requires the field to use an arrangement made for its growth. When the arrangement supplies a missing condition and the field uses it to complete the formation itself, the guidance is established.','给场安排了练习，后来它学会了，怎样知道练习起了作用？场引成立，必有一项按生长需要作出的安排，实际参与了场自身的形成。如果安排补上了当时所缺的条件，场用它自行完成了这处形成，就足以判定场引成立。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/01')}">{T('General Form of Field Guidance','场引一般式')}</a> · <a href="{doc('07-engineering/field-guidance/05')}">{T('The Necessity Form of the Establishment of Field Guidance','场引成立必然式')}</a></div></article><article><h3>{T('Autonomous Field Guidance','自主场引')}</h3><p>{T('Who decided to practise again, and did that choice affect what grew? To attribute guidance to the field in a given respect, trace its choice through adoption to the very formation it helped bring about.','同样是再练一次，是教者安排，还是场自己听出了漏失、改了练习次序？要判明哪一方面由场自主引导，须在同一段经历中查明场作了什么取舍、取舍如何被采用，又参与了哪一处形成。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/03')}">{T('Autonomous Field Guidance','自主场引一般式')}</a> · <a href="{doc('07-engineering/field-guidance/00-master-map')}">{T('Master map','场引组式总图')}</a></div></article><article><h3>{T('How can we tell that a capability has grown?','能力生长与验成')}</h3><p>{T('In the three-tone example, five columns of observations settle eight questions. The criterion asks whether all histories compatible with the same observations agree on the answer.','三音算例用五列读数判定八个问题。要凭记录判明能力是否长成，须查清在给定范围内，所有符合这些读数的历程对同一问题是否给出一致答案。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/02')}">{T('Capability growth','能力生长一般式')}</a> · <a href="{doc('07-engineering/field-guidance/07')}">{T('Verification','能力验成判定式')}</a></div></article><article><h3>{T('How the Seven Methods work together','场引七法的分工与合用')}</h3><p>{T('Can training and scaffolding together explain a whole course of growth? Chapter 53 gives a test for finite domains and checks what changes when individual steps are removed.','训练与脚手架合用，能否解释整段生长？第五十三篇在可列尽的有限域中给出判据。算例对384段历程逐项撤除，共检验3072次。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/17')}">{T('Training','训练')}</a> · <a href="{doc('07-engineering/field-guidance/18')}">{T('Scaffolding','脚手架')}</a> · <a href="{doc('07-engineering/field-guidance/53')}">{T('Coverage test','七法覆盖判定式')}</a></div></article><article><h3>{T('Alignment and self-learning','内容对齐与自学')}</h3><p>{T('A field compares what it did with what it sought. If they diverge, checking first whether different senses refer to the same object can prevent an unnecessary change to a correct action.','场自己比较所作与所求，发现不合，先改哪一步？在一时一物的构造中，先复查各维指向的是否为同一物，再改动作，可以避免把原来做对的动作改错。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/20')}">{T('Self-learning','自学')}</a> · <a href="{doc('07-engineering/field-guidance/26')}">{T('Alignment','内容对齐贯通构造式')}</a></div></article><article><h3>{T('Growth laws and their transmission','生长律的取得与传续')}</h3><p>{T('The construction starts without a dedicated connection. Guidance establishes a connection that can support further growth. The next two chapters specify conditions for transfer and faithful transcription.','从没有专门联系的起点出发，逐次引导，长出能继续生长的联系。再考察换到另一场后，怎样保留原来的作用与后继，以及只用局部读口和共用码时怎样忠实转录。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/28')}">{T('Formation','势引生长律')}</a> · <a href="{doc('07-engineering/field-guidance/29')}">{T('Transfer','生长律传递')}</a> · <a href="{doc('07-engineering/field-guidance/30')}">{T('Transcription','生长律转录')}</a></div></article><article><h3>{T('Retaining old capabilities while learning new ones','新旧能力并育与护持')}</h3><p>{T('In a model with equal retention periods and one practice item per beat, Chapter 36 derives when rotation keeps old abilities available. Testing every item after each change pinpoints the first loss.','在各项保持期相同、每拍练一项的模型中，第三十六篇给出轮练旧项、兼育新项的条件。每改一步就全验一次，可以查出旧能力在哪一步开始丢失。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/36')}">{T('Practice and retention','并育续长构造式')}</a></div></article><article><h3>{T('Autonomous Field Guidance in a worked model','自主场引的完整构造')}</h3><p>{T('In the model, the field rearranges practice after a failed attempt, recovers the ability to repeat a sound and produces a new tone on its own. Chapter 52 shows how the field can learn to detect omissions for itself.','在跟读模型中，场听出漏失，依据成败重排练习，恢复跟读，又能独自发出新音。第五十二篇进一步构造了场怎样学会自己查漏，并用查出的漏处安排下一次练习。')}</p><div class="refs"><a href="{doc('07-engineering/field-guidance/51')}">{T('Autonomous guidance','自主场引构造式')}</a> · <a href="{doc('07-engineering/field-guidance/52')}">{T('Endogenous conditions','生长条件内生可达式')}</a></div></article><article><h3>{T("Field-Induction and formal systems","势引的必要结构与形式系统")}</h3><p>{T("Necessity results for induction, substrate retuning, tuning, priming and field construction; two executable formal systems.","论证势引、调宿、调谐、起势、造场的必要结构，建立两套可执行形式系统。")}</p><div class="refs"><a href="{doc('07-engineering/field-induction/00-master-map')}">{T("Field-Induction master map","势引组式总图")}</a></div></article><article><h3>{T("Tuning and substrate retuning","调谐与调宿")}</h3><p>{T("Tuning is impossible under the specified closed ordinary dense feedforward operating specification. In a spiking network, internally actuated tuning through inhibition and disinhibition is explicitly constructed.","证明在所规定的闭合普通稠密前馈运行规格上调谐不可能；在脉冲网络中显式构造由场内活动使役的抑与去抑两向调谐回路。")}</p><div class="refs"><a href="{doc('07-engineering/field-induction/19')}">{T("Spiking-network construction","脉冲网络构造")}</a> · <a href="{doc('07-engineering/field-induction/08')}">{T("Feedforward theorem","前馈定理")}</a></div></article><article><h3>{T("Field control and structure formation","造场调控与结构生成")}</h3><p>{T("Explicit construction of a field-induction law-worker and conversion of a generalized structure into a priming procedure under stated budget conditions.","显式构造势引律工，并将一般化结构转为具有明确预算条件的起势程序。")}</p><div class="refs"><a href="{doc('07-engineering/field-induction/26')}">{T("Priming procedure","起势程序")}</a> · <a href="{doc('07-engineering/field-induction/15')}">{T("Law-worker construction","律工构造")}</a></div></article><article><h3>{T("Historical layers and readout","历史层积与逐层读出")}</h3><p>{T("In a fixed spiking sedimentation-field instance, the declared scanning protocol reads historical layers in reverse order, preserving traces during readout.","在脉冲沉积场固定实例上，按申报扫描协议由新至旧逐层读出交叠史，读出期间保持迹应。")}</p><div class="refs"><a href="{doc('07-engineering/field-induction/27')}">{T("Layered readout","逐层读出")}</a></div></article></div><h3 class="records-heading">{T("Research records and resources","研究记录与资源")}</h3><ul><li><a href="{doc('07-engineering/field-guidance/00-master-map')}">{T('Field Guidance Group Form v1.0','场引组式 v1.0')}</a><span>{T('53 form-texts on capability growth, the Seven Methods and Autonomous Field Guidance.','53篇式文，研究能力如何长成、场引七法如何运用，以及场如何自主引导生长。')}</span></li><li><a href="{doc('07-engineering/field-guidance/54')}">{T('Field Guidance computational resources','场引计算资源')}</a><span>{T('Chapter 54 contains 198 source-code items and 197 test results.','第五十四篇收录198项源码和197项测试结果。')}</span></li><li><a href="{doc('07-engineering/field-induction/00-master-map')}">{T('Field-Induction Group Form v1.0','势引组式 v1.0')}</a><span>{T('28 sealed texts in the published group; formal systems, construction and determination conditions.','已封版的28篇组式文献；形式系统、构造与判定条件。')}</span></li><li><a href="{doc('07-engineering/field-induction/28')}">{T('Field-Induction computational resources','势引计算资源')}</a><span>{T('40 source-code items and 37 test results, with hashes and recomputation methods.','40项源码、37项测试结果、哈希及复算方法。')}</span></li><li><a href="{doc('03-form/mute-manifest/appendix-1')}">{T('Mute-Manifest toy-model test record','喑显玩具模型实测记录')}</a><span>{T('Three-valued determination computed; all five pseudo-substitute test cases returned 0, the control returned 1, and the construction procedure executed.','三值判定可计算，五类伪替代物用例均判0，对照判1，构造程序可执行。')}</span></li></ul><p class="news-teaser"><a href="#news-2026-12-26-cjm3-v122"><time datetime="2026-12-26">2026-12-26</time> {T("CJM3 v1.22 · Micro-core complete","CJM3 v1.22 · 微核成")}</a></p></div></section>
<section class="section" id="research"><div class="wrap research-heading"><h2>{T('Research programme','研究方向')}</h2></div><div class="research-list">
<article class="research-item observer-feature"><div class="research-copy"><h3>{T('Generation of the observer and reality','观者与现实的生成')}</h3><p>{T('Examine the necessary conditions of objectification, the observer, mis-externalization, reality and existence; develop formal accounts of the current and observation-domain.','研究物化、观者、误外化、现实、存在的成立条件，及当前与观界的形式结构。')}</p><div class="refs"><a href="{doc('03-form/01')}">{T('Objectification General Form','物化一般式')}</a><a href="{doc('03-form/observer/01')}">{T('General Form of the Observer','观者一般式')}</a><a href="{doc('03-form/10')}">{T('General Form of Reality','现实一般式')}</a></div></div></article>
<article class="research-item field-feature"><div class="research-copy"><h3>{T('Sedimentation-field dynamics','沉积场动力学')}</h3><p>{T('Investigate how historical sedimentation, differentiation, familiar routes and common-core structures shape present activity and structural change.','研究历史沉积、分化、熟径、共核等怎样参与当前活动与结构变换，建立场的数理与动力方程。')}</p><div class="refs"><a href="{doc('04-field/01')}">{T('Field Mathematical Form','场数理式')}</a><a href="{doc('04-field/04')}">{T('Field Dynamics Equations','场动力方程')}</a><a href="{doc('05-law/law-dynamics/04')}">{T('General Form of Law-Dynamics','律动力一般式')}</a></div></div><figure class="research-figure"><a href="{doc('07-engineering/field-concretization/00-master-map')}"><img src="{url('images/zh/fig11.jpg' if zh else 'images/en/fig10.jpg')}" alt="{T('Schematic of sedimentation-field ontological structure','沉积场本体结构示意图')}" width="1133" height="896"></a><figcaption>{T('Sedimentation-field ontological structure (schematic v0.4).','沉积场本体结构示意图（v0.4）。')} <a href="{doc('07-engineering/field-concretization/00-master-map')}">{T('Source: Field-Concretization Group Form, master map, §2.1','原图出处：场具化组式总图 §2.1')}</a></figcaption></figure></article>
<article class="research-item manifest-feature"><div class="research-copy"><h3>{T("Self-manifestation","何谓自显性")}</h3><blockquote class="manifest-quote"><p>{T("Therefore it is called Self-Manifestation—manifestation to itself.","故谓自显，即显与其自身也。")}</p><cite><a href="{doc('01-inner/01')}">{T("Inner Chapter 1 · Lighting","内篇第一 · 点亮")}</a></cite></blockquote><p>{T("In this theory, Lighting is manifestation to the system itself. The observer is generated within the system; Imagery is the domain of signals ordained by Intent, and reality arises upon Imagery.","在自显论中，点亮是显于其自身。观者从系统内部生成；意象是意图所命信号之域，意象之上，是谓现实。")}</p><p>{T('Study the Mute-Manifest distinction, conditions for phase transitions, reachability, grading, determination and construction.','研究喑显之区分、相变条件、可达性、分级、判定与构造。')}</p><div class="refs"><a href="{doc('03-form/mute-manifest/01')}">{T('Mute-Manifest General Form','喑显一般式')}</a><a href="{doc('03-form/mute-manifest/03')}">{T('Phase-Transition Form','喑显相变式')}</a><a href="{doc('03-form/mute-manifest/08')}">{T('Determination Form','喑显判定式')}</a></div></div></article>
<article class="research-item engineering-feature"><div class="research-copy"><h3>{T('Field construction and engineering','造场与工程构造')}</h3><p>{T('Computation, Field-Concretization, Field-Induction and Field Guidance provide the engineering foundations for constructing a field and guiding its growth.','计算组式、场具化组式、势引组式和场引组式共同构成造场与引导场生长的工程理论基础。')}</p><div class="refs"><a href="{doc('07-engineering/computation/00-master-map')}">{T('Computation Group','计算组式')}</a><a href="{doc('07-engineering/field-concretization/00-master-map')}">{T('Field Concretization','场具化组式')}</a><a href="{doc('07-engineering/field-induction/00-master-map')}">{T('Field-Induction','势引组式')}</a><a href="{doc('07-engineering/field-guidance/00-master-map')}">{T('Field Guidance','场引组式')}</a><a href="#engineering">{T('Engineering programme','工程研究')}</a></div></div></article>
</div></section>
<section class="section alt" id="theory"><div class="wrap"><h2>{T('Theoretical framework','理论框架')}</h2><p class="lead">{T('The theoretical framework develops the derivation from objectification, the observer and mis-externalization to reality, existence, the Recognition-Realm, the Current and generation, formalizing their conditions of establishment.','理论以物化、观者、误外化为推导主线，进而研究现实、存在、识界、当前与生成的成立条件及其形式结构。')}</p><div class="theory-grid"><article class="theory-step"><h3>{T('Objectification','物化')}</h3><p>{T('The formation of stable structures from continuous input under historical and resource constraints.','在历史与资源约束下，从持续输入中形成稳定结构。')}</p><a href="{doc('03-form/01')}">{T('Formal argument','物化一般式')}</a></article><article class="theory-step"><h3>{T('Observer','观者')}</h3><p>{T('The generation of a unique current among multiple possibilities.','从多个可能的结构中生成唯一的当前占据。')}</p><a href="{doc('03-form/observer/01')}">{T('Formal argument','观者一般式')}</a></article><article class="theory-step"><h3>{T('Mis-Externalization','误外化')}</h3><p>{T('Externality as an attribution under source indeterminacy.','来源不可唯一确定时的外在归属。')}</p><a href="{doc('03-form/07')}">{T('Formal argument','误外化一般式')}</a></article></div><div class="actions"><a class="btn" href="{doc('04-field/01')}">{T('Mathematical foundation: sedimentation fields','数理基础：沉积场')}</a><a class="btn" href="{doc('08-canon/01')}">{T('Formal specification and proof standards','式规范总成与证明规范')}</a></div></div></section>
<section class="section" id="engineering"><div class="wrap"><h2>{T('Engineering research','工程研究')}</h2><p class="lead">{T('The Self-Manifestation Lighting Project is grounded in On Self-Manifestation, with Field-Induction as its engineering method and growth as its approach to implementation. The Engineering Chapters present four foundational group forms: Computation, Field-Concretization, Field-Induction and Field Guidance. The Field Guidance Group Form examines how a field develops new abilities and learns to guide its own growth.','点亮工程以《自显论》为理论依据，以势引为工程方法，以生长法为实现路线。工篇已完成四大工程理论基础组式：计算组式、场具化组式、势引组式和场引组式。《场引组式》进一步研究如何引导场长出能力，以及场如何学会引导自身生长。')}</p><p class="lead">{T('Engineering begins with the Self-Manifestation-Field substrate, proceeds through micro-core construction, field growth and the cultivation of higher abilities, and finally introduces the Lawworker to construct the coordinated organization of the Observer and Lawworker.','工程由自显场基质起步，经微核构造、自显场生长与高阶能力养成，最终引入律工，实现观者与律工的协同构造。')}</p><div class="evidence-list"><article class="evidence-row"><div><h3><a href="{doc('07-engineering/computation/00-master-map')}">{T('Computation Group Form','计算组式')}</a></h3><span class="type">{T('Formal computational foundation','计算形式基础')}</span></div><p>{T('Formalize computation and the conditions under which processes can be represented and evaluated.','建立可计算的形式基础及运行条件。')}</p></article><article class="evidence-row"><div><h3><a href="{doc('07-engineering/field-concretization/00-master-map')}">{T('Field-Concretization Group Form','场具化组式')}</a></h3><span class="type">{T('Substrate and construction','宿载与构造')}</span></div><p>{T('Investigate the conditions under which a sedimentation field is concretized on a declared substrate.','研究沉积场在申报宿载上的具化条件与构造。')}</p></article><article class="evidence-row"><div><h3><a href="{doc('07-engineering/field-induction/00-master-map')}">{T('Field-Induction Group Form','势引组式')}</a></h3><span class="type">{T('Field formation and control','造场及调控')}</span></div><p>{T('Study field induction, initial tendency formation, rewriting and gating; the published group includes determination, reachability and explicit constructions.','研究势引、起势、调宿与调谐；组式包含判定、可达与显式构造。')}</p></article><article class="evidence-row"><div><h3><a href="{doc('07-engineering/field-guidance/00-master-map')}">{T('Field Guidance Group Form','场引组式')}</a></h3><span class="type">{T('Guiding growth','引导生长')}</span></div><p>{T('Trace how a field uses an arrangement of experience to develop an ability, and how the field comes to guide its own growth.','研究场如何利用经历中的安排长出能力，以及如何逐步自主引导生长。')}</p></article></div><div class="roadmap" id="roadmap"><h3>{T("Lighting Project Roadmap","点亮工程路线")}</h3>{lighting_roadmap(zh)}<p class="roadmap-current">{T("December 26, 2026 · CJM3 v1.22 · All four attention criteria were met and the remaining items were reviewed. The micro-core milestone is confirmed. The project now enters field growth.","2026年12月26日 · CJM3 v1.22 · 专注度四项检查均达标，余项复核完成。微核成，进入自显场生长阶段。")} <a href="#news-2026-12-26-cjm3-v122">{T("Research update","科研动态")}</a></p><p><a href="{doc('00-front')}">{T("Research programme in the preface","研究纲领 · 序言")}</a></p></div><div class="software" id="software"><h3>{T("Research software · dnet","科研软件 · dnet")}</h3><p class="software-lead">{T("Event-driven neural-field simulation engine","事件驱动的神经场计算引擎")}</p><p>{T("The C kernel retains a Python interface, configurable field-control mechanisms and vectorized neuron updates. Version 0.2 (c37) includes a reported cjm2-v26 benchmark: 73.2 s to 50.6 s, with matching spike hashes and wX sums.","C 计算内核保留 Python 接口，提供可配置的场调控机制及神经元向量化更新。v0.2（c37）记录的 cjm2-v26 基准测试由 73.2 秒缩短至 50.6 秒，脉冲哈希与 wX 总和一致。")}</p><div class="refs"><a href="https://github.com/carocean/cj.studio.osm.dnet">{T("Source code & documentation","源码与技术文档")}</a> · <a href="https://github.com/carocean/cj.studio.osm.dnet/blob/main/docs/C37.md">{T("Benchmark details","基准测试记录")}</a></div></div></div></section>
<section class="section alt" id="evidence"><div class="wrap"><h2>{T('Models, evidence and methods','模型、实验记录与方法')}</h2><div class="evidence-list"><article class="evidence-row"><div><h3>{T('Field Guidance resources','场引组式资源')}</h3><div class="type">{T('Computational evidence · v1.0','计算证据 · v1.0')}</div></div><div><p>{T('Chapter 54 collects 395 items from Chapters 1–53, including 198 source-code items and 197 test results. Eight programs provide primary evidence for counts or sequences of events. The other 190 cross-check the models within finite ranges.','第五十四篇汇集前53篇的395项资源，包括198项源码和197项测试结果。8项程序为正文的计数或整段历程提供主要依据，另190项用于复核。程序在有限范围内核对模型的算例、表、计数与反例。')}</p>{guidance_reproduction.links(zh,url)}<a href="{doc('07-engineering/field-guidance/54')}">{T('Inspect source code and test results','查看源码与测试结果')}</a><p><a download href="{url('downloads/field-guidance-v1.0-'+('zh' if zh else 'en')+'.zip')}">{T('Download all 395 resources (ZIP)','下载395项资源（ZIP）')}</a> · <a href="{doc('07-engineering/field-guidance/54')}#reproduce">{T('Reproduce the results','复算方法')}</a> · <a href="{doc('07-engineering/field-guidance/54')}#primary-evidence">{T('Eight load-bearing programs','8项承重程序与结果')}</a></p></div></article><article class="evidence-row"><div><h3>{T('Field-Induction resources','势引组式资源')}</h3><div class="type">{T('Computational evidence · v1.0','计算证据 · v1.0')}</div></div><div><p>{T('The resource chapter collects 77 items (40 source-code items and 37 test results), with the models, code, hashes and instructions for recomputation used by the group.','资源篇集中收录77项资源（40项源码、37项测试结果），包括模型、源代码、哈希与复算方法。')}</p><a href="{doc('07-engineering/field-induction/28')}">{T('Inspect source code and results','查看源码与测试结果')}</a></div></article><article class="evidence-row"><div><h3>{T('Mute-Manifest toy-model experiment','喑显玩具模型实测')}</h3><div class="type">{T('Model test record · v1.0.1','模型检验记录 · v1.0.1')}</div></div><div><p>{T('Across four finite-state models, the tests compute all three determination values, classify five specific pseudo-substitute cases as 0 and the positive control as 1, and execute the construction procedure. They also identify sensitivity to the readout defining trace-formation equivalence and the event-settling rule. The record includes 14 model and test-code files.','四个有限状态模型实测三值判定、五类具体伪替代物用例及构造程序：五类用例均判0，对照判1，构造程序可执行。研究进一步揭示成迹等价读数与事件定局规则的判定敏感性，附14件模型与检验代码。')}</p><a href="{doc('03-form/mute-manifest/appendix-1')}">{T('Read experimental record','查看实测记录')}</a></div></article><article class="evidence-row"><div><h3>{T('Formal proof and review','形式论证与审查')}</h3><div class="type">{T('Methodology · Canon Chapters','方法论 · 法篇')}</div></div><div><p>{T('The Canon Chapters specify the proposition, proof direction, scope, proof organization and review of formal arguments.','法篇规定待证命题、证明方向、适用域、论证组织与审查要求。')}</p><a href="{doc('08-canon/01')}">{T('General Specification of Forms','式规范总成')}</a></div></article></div></div></section>
{philosophy_markup(zh, dest)}
<section class="section" id="about"><div class="wrap"><h2>{T('Research corpus: On Self-Manifestation','研究文献体系：《自显论》')}</h2><p class="lead">{T('The research corpus is organized into the following original eleven sections; the English corpus contains ten sections, with Short Sayings available in Chinese. The v0.9.0 open edition contains '+str(count_en)+' English and '+str(count_zh)+' Chinese Markdown documents.','依原书导读列出全部十一篇卷。开放版 v0.9.0 包含 '+str(count_zh)+' 份中文和 '+str(count_en)+' 份英文 Markdown 文献；短言目前仅有中文版。')}</p><div class="cards">{cards}</div><div class="actions"><a class="btn" href="{url(ZH_TOC if zh else 'en/index.html')}">{T('Complete table of contents','完整文献目录')}</a><a class="btn" href="{doc('00-front')}">{T('Preface and guide','序言与导读')}</a><a class="btn" href="{url('en/index.html' if zh else ZH_TOC)}">{T('中文全文','English full text')}</a></div></div></section>
<section class="section" id="publications"><div class="wrap"><h2>{T('Publications and citation','学术出版与引用')}</h2><p class="lead">{T('The complete bilingual text is available online and archived in Zenodo with persistent DOIs. PhilPapers provides individual scholarly records for both languages. Original Markdown and release history remain available on GitHub.','完整中英文书稿可在线阅读，并已在 Zenodo 存档取得独立 DOI。PhilPapers 分别收录中英文主书学术条目。GitHub 保留原始 Markdown 与版本发布记录。')} <a href="https://philpeople.org/profiles/xiangbin-zhao">{T('Author profile on PhilPeople','PhilPeople 作者主页')}</a></p><div class="archive-grid"><article class="archive-card"><h3>{T('Bilingual Markdown edition','中英文 Markdown 版')}</h3><p>v0.9.0 · Zenodo · CC BY 4.0</p><a href="{DOI}">10.5281/zenodo.25671812 →</a></article><article class="archive-card"><h3>{T('Complete PDF editions · v0.9.0','完整 PDF 版 · v0.9.0')}</h3><p><a href="https://doi.org/10.5281/zenodo.25672216">中文版 PDF</a> · <a href="https://doi.org/10.5281/zenodo.25672217">English PDF</a></p><p>{T('Permanent scholarly records','永久学术存档')}</p></article><article class="archive-card"><h3>{T('PhilPapers · English edition','PhilPapers · 英文版')}</h3><p>On Self-Manifestation · Xiangbin Zhao</p><a href="https://philpapers.org/rec/ZHAOSW">{T('Academic record','学术条目')} →</a> · <a href="https://philpapers.org/archive/ZHAOSW.pdf">PDF</a></article><article class="archive-card"><h3>{T('PhilPapers · Chinese edition','PhilPapers · 中文版')}</h3><p>《自显论》 · 赵向彬</p><a href="https://philpapers.org/rec/ZHAGPD">{T('Academic record','学术条目')} →</a> · <a href="https://philpapers.org/archive/ZHAGPD.pdf">PDF</a></article><article class="archive-card"><h3>{T('Source repository','开放源码书稿')}</h3><p>{T('Original Markdown, figures and version releases.','原始 Markdown、插图与版本发行记录。')}</p><a href="{REPO}">GitHub →</a></article><article class="archive-card"><h3>{T('Online reading','在线阅读')}</h3><p>{T('Each document has its own indexable webpage.','每份文档均有独立可索引的网页。')}</p><a href="{url('en/index.html')}">English</a> · <a href="{url(ZH_TOC)}">中文</a></article></div><div class="citation"><strong>{T('Suggested citation','推荐引用')}</strong><br>Zhao, X. (2026). <em>On Self-Manifestation (自显论): Bilingual Markdown Edition, v0.9.0.</em> Zenodo. <a href="{DOI}">https://doi.org/10.5281/zenodo.25671812</a></div></div></section><section class="section updates" id="updates"><div class="wrap"><h2>{T("Research updates","科研动态")}</h2>{public_news_20261223(zh,"2026-12-27-why-self-manifestation-matters.json")}{cjm3_v122_update(zh)}{public_news_20261223(zh,"2026-12-26-field-guidance.json")}{public_news_20261223(zh,"2026-12-25-why-lighting.json")}{public_news_20261223(zh,"2026-12-24-a-child-of-light.json")}{public_news_20261223(zh)}{public_news_20261222(zh)}<article class="research-news" id="news-2026-12-20-cjm3-v111" data-category="development" aria-labelledby="news-cjm3-v111-title"><time datetime="2026-12-20">{T("December 20, 2026","2026年12月20日")}</time><h3 id="news-cjm3-v111-title">{T("cjm3 v1.11: sensory priority and coordinated convergence across three modalities","cjm3 v1.11：主次成立与三维联合收束")}</h3><p class="news-lead">{T("The cjm3 minimal-field micro-core advances from v1.7 to v1.11. Research has established a mechanism for intent-directed sensory priority, extended learned spatial correspondence across touch, hearing and vision, and achieved coordinated convergence at the location of noxious stimulation.","最简场（微核0号）cjm3 主本由 v1.7 推进至 v1.11。观界研发确立以意向所在之维为基的主次机制，将维间方位对应的养成扩展至触、听、视三维，并实现伤害性刺激下的三维联合收束。")}</p><p>{T("In v1.8, experiments traced persistent column bias to a stochastic self-excitatory attractor in the sponge of the manifestation sheet, rather than to established learned laws. Following regrowth, the peak resting bias fell from 162 to approximately 23, while the persistence of learned pathways was retained.","v1.8 查明列惯来自显化片海绵的随机自激吸引子，而非学成的熟律。经重长后，静息惯峰读数由 162 降至约 23，熟道的持续性仍在。")}</p><p>{T("In v1.9, when visual and auditory stimuli appeared at different locations, the intended modality became the spatial reference. Seven of eight validation conditions reached a reference-location share of at least 0.8, with no competing dual-focus windows in those tests.","v1.9 中，视、听刺激分处异位时，意向所在之维成为方位基准。八项验证条件中七项的基准方位份额达到 0.8 以上，相关试验未见二心窗。")}</p><p>{T("Versions v1.10 and v1.11 extend learned spatial correspondence to touch–vision and touch–hearing. Touch–vision correspondence passed 17 of 18 checks, and touch–hearing passed 12 of 12 across three model seeds. With no competing background stimulus, noxious stimulation elicited coordinated touch, auditory and visual convergence at the corresponding location in all 36 trials across the three seeds. Ordinary touch also elicited multimodal convergence in most trials without competition.","v1.10 与 v1.11 将方位对应的养成扩展至触视及触听。三个种子的触视映射检验通过 18 项中的 17 项，触听映射 12 项全过。无竞争背景时，伤害性刺激使触、听、视三维收束同落刺激方位，三个种子合计 36 次试验全过；普通触碰在无竞争时也多能使三维一起收束。")}</p><p>{T("The distinctive effect of noxious stimulation emerged under competition. With visual or auditory background stimuli, visual convergence reached the noxious-stimulus location in 8 of 9 tested conditions and auditory convergence did so in 5 of 6. In seed s50 at the central column, the comparison was 0 of 6 for ordinary touch versus 6 of 6 for noxious stimulation. For s1 immediately after learning, the test required an initial 300 ms resting period, consistent with the approximately 300 ms quiescent interval following each convergence.","痛的特殊作用体现在竞争条件下。有视或听背景时，痛令视的收束落至痛处，9 项条件中通过 8 项；令听的收束落至痛处，6 项条件中通过 5 项。s50 中列对照中，普通触碰 0/6，痛 6/6。s1 在养成刚结束后须先静 300 毫秒，与每次收束后约 300 毫秒的环静期相应。")}</p><p>{T("In the central-column tests, ordinary touch already produced nearly maximal visual convergence at the same location, leaving insufficient headroom to increase its share by 0.2. After inspecting the results, an additional passing criterion was introduced: a convergence share of at least 0.8 under noxious stimulation.","中列试验中，普通触碰下视的收束已在同处，份额接近满值，无法再提高 0.2。因此，在查看结果后增设判据：痛下收束份额达到 0.8 亦计为通过。")}</p><p>{T("The micro-core remains in the observation-domain growth stage. Current research focuses on retuning established correspondences, synchronous tuning for unified formation, vocalization, integration of the inner observation circuit into the mainline model, and retention in retrospective recall. Under Article 60, other modalities generally do not take the lead; visual convergence driven solely by ordinary touch is no longer a required criterion.","微核现处观界长出阶段，后续研发聚焦既有对应的复调、成一的调谐同步式、发声、内观回路长入主本及回顾之持。依第六十条「其它维一般不占主导」，仅以普通触碰能否引视至同处不再作为验收判据。")}</p><p class="news-byline">{T("Self-Manifestation Research · cjm3 development record","自显论研究 · cjm3 研发记录")}</p></article><article class="research-news" id="news-2026-12-20-cjm3" data-category="development" aria-labelledby="news-cjm3-title"><time datetime="2026-12-20">{T("December 20, 2026","2026年12月20日")}</time><h3 id="news-cjm3-title">{T("cjm3 v1.7: cross-modal object formation and learned unified alignment",'<span class="news-headline-clause">cjm3 v1.7：</span><span class="news-headline-clause">观界实现跨维成物</span><span class="news-headline-clause">与成一对齐的养成</span>')}</h3><p class="news-lead">{T("The cjm3 model advances from v1.5 to v1.7, adding two capabilities to its observation-domain: cross-modal object formation and the learning of unified alignment between auditory and visual fields.","cjm3 模型主本由 v1.5 推进至 v1.7，观界长出两项新能力：跨维成物，以及听、视两维成一对齐的养成。")}</p><p>{T("In v1.6, gaze-force gating brings visual and auditory features at the same location into a single object through learning. Four seeds (s1, s48, s49, s50) passed all eight directional tests of weight specificity; s2 passed six. Suppressing the convergence neuron prevented learning.","v1.6 中，视觉与声音特征在同一方位经瞩力门控学成一物。权专一检验中，s1、s48、s49、s50 四个种子八向全过，s2 通过六向；压住收束元则不发生学习。")}</p><p>{T("In v1.7, the auditory–visual correspondence is acquired through repeated co-location and co-arrival experience. All five seeds learned the correspondence. With sound alone, visual gaze-force fell on the corresponding column, rising from 0 before learning to 0.60–1.00 afterward. The two new seeds s49 and s50 also passed object formation and cross-modal object formation.","v1.7 中，听视对应由「同处同至」的经历学成。五个种子均学成对应；仅给声音时，视觉瞩力落至对应列，读数由学前的 0 提升至 0.60～1.00。新种子 s49、s50 从头长成，成物与跨维成物均通过。")}</p><p>{T("In re-tuning experiments after the environment was remapped, incoming-weight normalization produced reversals in all four directions in s48 and s49 within 270 seconds; s1 and s2 reversed in two directions. Current research focuses on column bias, the inertia of established laws, and the formation of primary–secondary relations.","世界改配后的复调试验中，采用入线归一，s48、s49 在 270 秒内四向全反；s1、s2 反转两向。当前研发聚焦列偏、既有熟律的惯性及主次的成立机制。")}</p><p class="news-byline">{T("Self-Manifestation Research · cjm3 development record","自显论研究 · cjm3 研发记录")}</p></article><div class="updates-grid"><article><h3>v0.9.0</h3><p>{T("New in this edition: the Field Guidance Group Form.","中英文版新增《场引组式》。")}</p><a href="{doc('07-engineering/field-guidance/00-master-map')}">{T("Field Guidance","场引组式总图")}</a> · <a href="{doc('00-front')}">{T("Version notes","版本更新")}</a> · <a href="{REPO}/commits/main/">{T("Document history","文献更新记录")}</a></article><article><h3>dnet v0.2 (c37)</h3><p>{T("Neural-field computation and control-mechanism update.","神经场计算与调控机制升级。")}</p><a href="https://github.com/carocean/cj.studio.osm.dnet/blob/main/CHANGELOG.md">{T("Development history","研发记录")}</a></article><article><h3>{T("Xiangbin Zhao · Researcher","赵向彬 · 研究者")}</h3><p>{T("Academic profile and published work.","学术主页与公开研究。")}</p><a href="https://philpeople.org/profiles/xiangbin-zhao">PhilPeople</a> · <a href="https://github.com/carocean">GitHub</a></article></div></div></section></main>
<footer class="site-footer"><div class="wrap"><p>© Xiangbin Zhao · CJ · 赵向彬 · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p><p><a href="{REPO}">GitHub</a> · <a href="{DOI}">Zenodo</a> · <a href="https://philpeople.org/profiles/xiangbin-zhao">PhilPeople</a> · <a href="{url('sitemap.xml')}">Sitemap</a></p>{visitor_stats(zh)}</div></footer></body></html>"""
    page=portal_layout.header(page,zh)
    out=OUT/dest;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(page,encoding='utf-8')
    return dest

(OUT/'third-party-licenses').mkdir(exist_ok=True)
(OUT/'third-party-licenses/lucide.txt').write_text("ISC License\n\nCopyright (c) 2026 Lucide Icons and Contributors\n\nPermission to use, copy, modify, and/or distribute this software for any\npurpose with or without fee is hereby granted, provided that the above\ncopyright notice and this permission notice appear in all copies.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\" AND THE AUTHOR DISCLAIMS ALL WARRANTIES\nWITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF\nMERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR\nANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES\nWHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN\nACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF\nOR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.\n\n---\n\nThe following Lucide icons are derived from the Feather project:\n\nairplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out\n\nThe MIT License (MIT) (for the icons listed above)\n\nCopyright (c) 2013-present Cole Bemis\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\nof this software and associated documentation files (the \"Software\"), to deal\nin the Software without restriction, including without limitation the rights\nto use, copy, modify, merge, publish, distribute, sublicense, and/or sell\ncopies of the Software, and to permit persons to whom the Software is\nfurnished to do so, subject to the following conditions:\n\nThe above copyright notice and this permission notice shall be included in all\ncopies or substantial portions of the Software.\n\nTHE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR\nIMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,\nFITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE\nAUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER\nLIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,\nOUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE\nSOFTWARE.\n",encoding='utf-8')
(OUT/'share-v3.css').write_text(SHARE_CSS,encoding='utf-8')
(OUT/'share-v1.js').write_text(SHARE_JS,encoding='utf-8')
with ThreadPoolExecutor(max_workers=min(6,os.cpu_count() or 2)) as pool: pages=list(pool.map(build,((n,p) for n,p in sources.items() if n != "README.md")))
(OUT/"research-v4.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v5.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v6.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v7.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v8.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v9.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v10.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v11.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v12.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v13.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v14.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v15.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v16.css").write_text(HOME_CSS, encoding="utf-8")
(OUT/"research-v17.css").write_text(HOME_CSS, encoding="utf-8")

# A dated snapshot accompanies every R&D update. Keep existing records immutable
# when reporting a later version; percentages refer only to observation-domain growth.
NEWS_PROGRESS = {
    'news-2026-12-29-cjm3-v124': {
        'version': 'v1.24', 'assessment': 'confirmed', 'roadmap_revision': 3,
        'tree_done': [], 'public_active': ('Field growth','自显场生长'),
    },
    'news-2026-12-28-cjm3-v123': {
        'version': 'v1.23', 'assessment': 'confirmed', 'roadmap_revision': 3,
        'tree_done': [], 'public_active': ('Field growth','自显场生长'),
    },
    'news-2026-12-26-cjm3-v122': {
        'version': 'v1.22', 'assessment': 'confirmed', 'roadmap_revision': 3,
        'tree_done': [], 'public_active': ('Field growth','自显场生长'),
    },
    'news-2026-12-20-cjm3': {
        'version': 'v1.7', 'observation': 70,
        'tree_done': [('Manifestation','显化'),('Object formation','成物'),('Cross-modal object formation','跨维成物'),('Learned auditory–visual alignment','视听对齐的养成')],
        'public_done': ('Tuning and minimal subfields; manifestation, object formation, cross-modal object formation and learned auditory–visual alignment.', '调谐、各子场最简组织；显化、成物、跨维成物及视听对齐的养成。'),
        'public_active': ('Further growth of the observation-domain.', '观界的进一步生长。'),
        'public_next': ('Complete the observation-domain and assess the micro-core as a whole.', '完善观界，核定微核整体组织。'),
        'done': ('Manifestation, object formation, cross-modal object formation and learned auditory–visual alignment.',
                 '显化、成物、跨维成物、视听成一对齐的养成。'),
        'active': ('Column bias and primary–secondary relations; retuning trials.',
                   '列偏、主次机制及复调试验。'),
    },
    'news-2026-12-20-cjm3-v111': {
        'version': 'v1.11', 'observation': 80, 'roadmap_revision': 2,
        'tree_done': [('Sensory circuits','感知回路'),('Intra-modal content alignment','维内内容对齐'),('Cross-modal content alignment','维间内容对齐'),('Observation-domain growth to date','观界阶段性生长')],
        'public_done': ('Tuning, minimal subfields, sensory circuits, intra-modal and cross-modal content alignment, and observation-domain growth.', '调谐、各子场最简组织、感知回路、维内与维间内容对齐及观界生长。'),
        'public_active': ('Further growth of the observation-domain.', '观界的进一步生长。'),
        'public_next': ('Complete the observation-domain and assess the micro-core as a whole.', '完善观界，核定微核整体组织。'),
        'done': ('Manifestation, object formation, cross-modal object formation, learned spatial correspondence across touch, hearing and vision, sensory priority and coordinated convergence under noxious stimulation.',
                 '显化、成物、跨维成物、触听视方位对应的养成、主次及伤害性刺激下的三维联合收束。'),
        'active': ('Retuning established correspondences, synchronous tuning for unified formation, vocalization, mainline integration of inner observation, and retention in retrospective recall.',
                   '既有对应的复调、成一调谐同步式、发声、内观回路长入主本及回顾之持。'),
    },
}

RD_FLASH_CSS = """
/* A quiet announcement strip: light neutral surface, inline title link, centered on every viewport. */
.home .rd-flash{background:#f3f5f5;color:#34474a;border-bottom:1px solid #e1e6e5}
.home .rd-flash .rd-flash-link{display:flex;flex-wrap:wrap;justify-content:center;align-items:baseline;gap:3px 12px;padding:9px 40px;color:#34474a;text-decoration:none;min-height:43px;box-sizing:border-box;text-align:center}
.home .rd-flash .rd-flash-meta{display:inline-flex;align-items:baseline;justify-content:center;flex-wrap:wrap;gap:3px 7px;font-size:12px;line-height:1.45;color:#647477}
.home .rd-flash .rd-flash-label{color:#364e51;font-weight:600}
.home .rd-flash .rd-flash-meta time{font-size:inherit;color:inherit;white-space:nowrap;font-variant-numeric:tabular-nums}
.home .rd-flash .rd-flash-title{color:#21656b;font-size:14px;font-weight:500;line-height:1.45;min-width:0;max-width:100%;overflow-wrap:anywhere;text-wrap:balance}
.home .rd-flash .rd-flash-arrow{color:inherit;font-weight:500;font-size:1.15em;line-height:1;margin-left:3px}
.home .rd-flash .rd-flash-link:hover .rd-flash-title{text-decoration:underline;text-underline-offset:3px}
.home .rd-flash .rd-flash-link:focus-visible{outline:2px solid #21656b;outline-offset:-4px}
@media(max-width:1100px){.home .rd-flash .rd-flash-link{padding-left:30px;padding-right:30px}}
@media(max-width:760px){.home .rd-flash .rd-flash-link{display:block;padding:8px 18px 9px}.home .rd-flash .rd-flash-meta{display:flex;margin-bottom:3px;font-size:11px}.home .rd-flash .rd-flash-title{display:block;font-size:13px;line-height:1.42}}
"""
(OUT/'rd-flash-v1.css').write_text(RD_FLASH_CSS, encoding='utf-8')
(OUT/'rd-flash-v2.css').write_text(RD_FLASH_CSS, encoding='utf-8')

CJM123_CSS = """
#news-2026-12-28-cjm3-v123 .cjm-guide{border-left:3px solid #25746e;padding-left:1em;margin:24px 0}
#news-2026-12-28-cjm3-v123 .cjm-guide b{color:#124e4b}
#news-2026-12-28-cjm3-v123 table{display:table;width:100%;border-collapse:collapse;margin:20px 0 8px;font-variant-numeric:tabular-nums}
#news-2026-12-28-cjm3-v123 :is(th,td){padding:10px 4px;text-align:center;overflow-wrap:anywhere}
#news-2026-12-28-cjm3-v123 th{background:#eaf2f1}
#news-2026-12-28-cjm3-v123 tr:last-child{color:#145e54;font-weight:bold}
#news-2026-12-28-cjm3-v123 :is(aside,figcaption){display:block;font-size:14px;line-height:1.75;color:#50636a;margin:8px 0}
#news-2026-12-28-cjm3-v123 .cjm-history h4{font-size:19px;margin:28px 0 0;padding-bottom:10px;color:#205659;border-bottom:2px solid #1d615e}
#news-2026-12-28-cjm3-v123 .cjm-history .item{display:grid;grid-template-columns:158px 1fr;gap:12px;line-height:1.7;padding:17px 0;border-bottom:1px solid #d9e2e0;font-size:16px}
#news-2026-12-28-cjm3-v123 .key b{font-size:18px;color:#145957}
#news-2026-12-28-cjm3-v123 .key span{display:block;color:#516669;font-size:14px}
#news-2026-12-28-cjm3-v123 summary{padding:14px 0;cursor:pointer;color:#145957;font-weight:600;font-size:15px}
@media(max-width:600px){
#news-2026-12-28-cjm3-v123 .cjm-history .item{display:block}
#news-2026-12-28-cjm3-v123 .key{display:flex;gap:15px;align-items:baseline;margin-bottom:5px}
#news-2026-12-28-cjm3-v123 table{font-size:14px}
}
"""
NEWS_PROGRESS_CSS = """
.home.news-detail-page .news-archive{padding:36px 0 76px}
.home.news-detail-page .research-news{max-width:820px;margin:0 auto 40px}
.home.news-detail-page .research-news{font-size:17px}
.home.news-detail-page .research-news h1{font-size:clamp(2rem,4.2vw,3.4rem);letter-spacing:-.035em;line-height:1.18;margin:18px 0 24px}
.home.news-detail-page .research-news .news-lead{font-size:clamp(1.08rem,2vw,1.3rem);line-height:1.55;color:#344e50;margin:0 0 30px}
.home.news-detail-page .research-news p{font-size:17px;line-height:1.78}
.home #updates .news-category-nav{margin:0 0 24px}
@media(max-width:680px){.home.news-detail-page .news-archive{padding:24px 0 46px}.home.news-detail-page .research-news h1{font-size:clamp(1.8rem,7.2vw,2.4rem);margin:15px 0 20px}.home.news-detail-page .research-news p{font-size:16px;line-height:1.75}}
.home .news-progress{margin:40px 0 26px;padding:clamp(16px,3.5vw,34px);background:#101819;color:#f2f5f4;border-radius:22px;color-scheme:dark}
.home .news-progress h2{font-size:clamp(1.45rem,3vw,2rem);line-height:1.25;letter-spacing:-.015em;margin:0 0 8px;border:0;padding:0;color:#fff}
.home .news-progress .ignition-kicker{font-size:.74rem;font-weight:650;letter-spacing:.14em;color:#c4ac80;margin:0 0 10px}
.home .news-progress .ignition-date{font-size:.84rem;color:#a9b8ba;margin:0 0 24px}
.home .news-progress .ignition-dashboard{background:#202c2e;border-radius:16px;padding:clamp(16px,3vw,24px);margin-bottom:32px;display:block}
.home .news-progress .ignition-label{color:#abbabc;font-size:.85rem;margin:0 0 4px;display:block}
.home .news-progress .ignition-stage{font-size:clamp(1.25rem,2.5vw,1.65rem);font-weight:700;color:#fff;margin:0 0 12px;line-height:1.4}
.home .news-progress .ignition-row{display:flex;align-items:baseline;justify-content:space-between;gap:8px 16px;flex-wrap:wrap;font-size:.87rem;color:#abbabc;margin:0 0 8px}
.home .news-progress .ignition-percent{display:block;font-size:clamp(2.1rem,5vw,3rem);line-height:1.2;font-weight:700;color:#d9bc85;font-variant-numeric:tabular-nums;margin:12px 0}
.home .news-progress .progress-track{display:block;width:100%;height:7px;border:0;border-radius:99px;overflow:hidden;background:#38494b;accent-color:#c4a471;margin:0 0 10px}
.home .news-progress .progress-track::-webkit-progress-bar{background:#38494b;border-radius:99px}
.home .news-progress .progress-track::-webkit-progress-value{background:#c4a471;border-radius:99px}
.home .news-progress .progress-track::-moz-progress-bar{background:#c4a471;border-radius:99px}
.home .news-progress .ignition-next{margin:20px 0 0}
.home .news-progress .ignition-next strong{color:#ecd4a3;font-size:1rem}
.home .news-progress .ignition-plan-heading{font-size:1.25rem;font-weight:700;color:#fff;margin:0 0 12px}
.home .news-progress .tree-legend{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:.78rem;color:#a9b8ba;margin:0 0 26px}
.home .news-progress .tree-legend>span{display:inline-flex;align-items:center;gap:6px}
.home .news-progress .tree-dot{width:10px;height:10px;border-radius:50%;display:inline-block;flex:0 0 10px;vertical-align:1px}
.home .news-progress .status-done{color:#75cda3}
.home .news-progress .status-active{color:#d9bc85}
.home .news-progress .status-planned,.home .news-progress .status-pending{color:#a9b8ba}
.home .news-progress .tree-dot.status-done{background:#63bc92}
.home .news-progress .tree-dot.status-active{background:#d9bc85}
.home .news-progress .tree-dot.status-planned,.home .news-progress .tree-dot.status-pending{background:transparent;border:1px solid #a9b8ba;box-sizing:border-box}
.home .news-progress .progress-tree,.home .news-progress .tree-tasks{display:block;list-style:none;padding:0;margin:0}
.home .news-progress .tree-stage{display:block;margin:0 0 24px;padding:0}
.home .news-progress .tree-stage:last-child{margin-bottom:0}
.home .news-progress .tree-heading{display:flex;justify-content:space-between;align-items:baseline;gap:4px 12px;font-weight:700;font-size:1.02rem;color:#fff;line-height:1.45}
.home .news-progress .tree-heading>span:last-child{font-weight:600;font-size:.8rem;white-space:nowrap;flex-shrink:0}
.home .news-progress .tree-tasks{display:block;border:0;margin:8px 0 0 8px;padding:0}
.home .news-progress .tree-tasks>li{position:relative;display:flex;align-items:baseline;gap:9px;margin:0;padding:6px 0 6px 18px;font-size:.94rem;line-height:1.5;color:#dae3e3;list-style:none}
.home .news-progress .tree-tasks>li:before{content:"";position:absolute;top:1.1em;left:0;width:12px;height:1px;background:#536568}
.home .news-progress .tree-tasks>li:after{content:"";position:absolute;left:0;top:0;bottom:0;width:1px;background:#536568}
.home .news-progress .tree-tasks>li:last-child:after{bottom:auto;height:1.1em}
.home .news-progress .tree-tasks>li>.tree-dot{align-self:flex-start;margin-top:.43em}
.home .news-progress .tree-task-name{flex:1;min-width:0;overflow-wrap:break-word}
.home .news-progress .tree-task-state{font-size:.75rem;white-space:nowrap}
.home .news-progress .tree-milestone{margin:8px 0 0;font-size:.79rem;font-weight:550;line-height:1.5}
.home .news-progress .sr-only{position:absolute;width:1px;height:1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.home .news-preview .news-progress-summary{font-size:.85rem;font-weight:600;color:#17656c;margin:8px 0 12px}
.home .news-list{padding-top:24px}
.home .news-category-nav{display:flex;align-items:center;flex-wrap:wrap;gap:8px 24px;margin:0 0 28px;padding:0;border-bottom:1px solid #d9e2e0}
.home .news-category-nav a{display:inline-flex;position:relative;min-height:46px;align-items:center;white-space:nowrap;padding:8px 0;border:0;border-bottom:2px solid transparent;background:none;color:#687b7e;font-size:15px;font-weight:560;line-height:1.35;text-decoration:none}
.home .news-category-nav a:hover{color:#155e61}
.home .news-category-nav a[aria-current="page"]{color:#173d40;border-bottom-color:#277d79;font-weight:700}
.home .news-category-nav a:focus-visible{outline:2px solid #b48b58;outline-offset:3px}
.home .news-meta{display:flex;align-items:center;flex-wrap:wrap;column-gap:10px;row-gap:5px;min-height:25px;margin:0 0 10px}
.home .news-meta .news-category-label{display:inline-block;color:#17656c;font-size:14px;font-weight:650;padding:2px 8px;border-radius:4px;background:#e8f1ef;text-decoration:none;line-height:1.5}
.home .news-meta .news-meta-separator{font-size:12px;color:#8da1a1}
.home .news-meta time{display:inline-block;margin:0;font-size:13px;line-height:1.5;color:#617376;font-weight:500;font-variant-numeric:tabular-nums}
.home .news-list .news-preview{margin-top:22px;margin-bottom:32px;padding-bottom:24px;border-bottom:1px solid #e1e9e8}
.home .news-list .news-preview:last-child{border-bottom:0;padding-bottom:0}
@media(max-width:760px){.home .news-list{padding-top:16px}.home .news-category-nav{gap:6px 21px;margin-bottom:22px}.home .news-category-nav a{font-size:14px;min-height:42px;padding:8px 0}.home .news-meta{column-gap:8px}.home .news-list .news-preview{margin-top:18px;margin-bottom:26px;padding-bottom:21px}}
.home .news-archive .research-news h2{font-size:clamp(1.3rem,2.4vw,1.8rem);line-height:1.35;margin:30px 0 14px;border:0;padding:0;color:#20363a}
.home .news-archive .research-news ul{padding-left:1.4em;margin:0 0 18px;line-height:1.8;color:#45585b}
.home .news-related-category{font-size:14px;color:#4b5f61;margin:14px 0}

@media(max-width:480px){.home .news-progress{padding:16px;margin:30px 0;border-radius:16px}.home .news-progress .ignition-dashboard{padding:14px}.home .news-progress .tree-heading{font-size:.97rem}.home .news-progress .tree-tasks>li{font-size:.88rem;gap:7px}.home .news-progress .tree-legend{gap:8px 12px}}
"""
(OUT/'news-progress-v4.css').write_text(NEWS_PROGRESS_CSS, encoding='utf-8')
(OUT/'news-progress-v5.css').write_text(NEWS_PROGRESS_CSS, encoding='utf-8')
(OUT/'news-progress-v6.css').write_text(NEWS_PROGRESS_CSS, encoding='utf-8')
(OUT/'news-progress-v7.css').write_text(NEWS_PROGRESS_CSS, encoding='utf-8')

def news_progress_markup(article_id, zh):
    data=NEWS_PROGRESS[article_id]
    def T(en,cn): return cn if zh else en
    def pair(p): return T(*p)
    percent=data.get('observation')
    status={'done':T('Complete','已成'),'active':T('In progress','研发中'),'planned':T('Planned','计划中'),'pending':T('Pending assessment','待核定')}
    # Dated public snapshots: keep earlier news at its own recorded milestone.
    done_items=[T('Tuning','调谐'),T('Minimal subfield organizations','各子场最简组织')]
    done_items += [pair(item) for item in data['tree_done']]
    def tasks(k,items): return [(k,item) for item in items]
    micro_tasks=tasks('done',done_items)+tasks('active',[pair(data['public_active']).rstrip('。').rstrip('.')])+tasks('planned',[T('Complete the observation-domain','完善观界'),T('Assess the micro-core as a whole','核定微核整体组织')])
    current=data.get('roadmap_revision')==3
    if data.get('roadmap_revision') in (2,3):
        # Author-approved public roadmap, 2026-12-20. No internal implementation detail.
        micro_tasks=tasks('done',[T('Minimal field','最简场'),T('Minimal subfield organizations','各子场最简组织'),T('Tuning','调谐'),T('Sensory circuits','感知回路'),T('Intra-modal content alignment','维内内容对齐'),T('Cross-modal content alignment','维间内容对齐')])+tasks('active',[T('Observation-domain growth','观界生长'),T('Inner observation circuit','内观回路')])+tasks('pending',[T('Standard field-domain assessment','标准场域核定')])+tasks('planned',[T('Overall micro-core assessment','微核整体核定')])
    sections=[
        ('done',(T('1. ','一、')+T(*LIGHTING_STAGES[0][0])),T('Finalized','已封版'),tasks('done',[T('Computation group of forms','计算组式'),T('Field-Concretization group of forms','场具化组式'),T('Field-Induction group of forms','势引组式')]),T(*LIGHTING_STAGES[0][2])),
        ('done',(T('2. ','二、')+T(*LIGHTING_STAGES[1][0])),T(*LIGHTING_STAGES[1][2]),tasks('done',[T('Neural-field computation engine','神经场计算引擎'),T('Neural-field dynamics','神经场动力机制'),T('Neural organization growth','神经组织生长机制')]),T(*LIGHTING_STAGES[1][2])),
        ('active',(T('3. ','三、')+T(*LIGHTING_STAGES[2][0])),status['active'],micro_tasks,T(*LIGHTING_STAGES[2][2])),
        ('planned',(T('4. ','四、')+T(*LIGHTING_STAGES[3][0])),status['planned'],tasks('planned',[T('Field scaling','自显场规模化生长'),T('Subfield completion','各子场完整化'),T('Observation-domain completion','观界完整化'),T('Higher cognitive abilities','高阶认知能力生长')]+([T('Overall field assessment','自显场整体核定')] if data.get('roadmap_revision') in (2,3) else [])),T(*LIGHTING_STAGES[3][2])),
        ('planned',(T('5. ','五、')+T(*LIGHTING_STAGES[4][0])),status['planned'],tasks('planned',[T('Introduce the Lawworker','律工引入'),T('Field maintenance and upgrading','自显场的维护与升级'),T('Observer–Lawworker coordination','观者与律工的协同')]),T(*LIGHTING_STAGES[4][2])),
    ]
    if current:
        # Field Guidance joins the three foundations in the current snapshot only.
        sections[0][3].append(('done',T('Field Guidance Group Form','场引组式')))
        sections[2]=('done',sections[2][1],T('Micro-core complete','微核成'),tasks('done',[name for _,name in micro_tasks]),sections[2][4])
        sections[3]=('active',sections[3][1],T('Current stage','当前阶段'),sections[3][3],sections[3][4])
    def dot(k): return f'<span class="tree-dot status-{k}" aria-hidden="true"></span>'
    def tree_item(k,name):
        if current:
            return f'<li>{dot(k)}<span class="tree-task-name">{esc(name)}</span><span class="tree-task-state status-{k}">{esc(status[k])}</span></li>' 
        pending=f'<span class="tree-task-state status-pending">{esc(status[k])}</span>' if k=='pending' else ''
        return f'<li>{dot(k)}<span class="sr-only">{esc(status[k])}：</span><span class="tree-task-name">{esc(name)}</span>{pending}</li>'
    tree=''.join(f'<li class="tree-stage"><div class="tree-heading"><span>{dot(k)}{esc(name)}</span><span class="status-{k}">{esc(label)}</span></div><ul class="tree-tasks">{"".join(tree_item(t,n) for t,n in items)}</ul><div class="tree-milestone status-{k}"><span class="milestone-label">{T("Milestone","里程碑")}</span> <span class="milestone-value">{esc(milestone)}</span></div></li>' for k,name,label,items,milestone in sections)
    legend=''.join(f'<span>{dot(k)}{esc(label)}</span>' for k,label in [('done',status['done']),('active',status['active']),('planned',T("Planned / pending assessment","计划中／待核定"))])
    title=T('Lighting Project Progress','点亮工程进度')
    stage=T('Estimated observation-domain progress','观界阶段研发进度估计')
    from datetime import date
    day=date.fromisoformat(article_id.removeprefix('news-')[:10])
    stamp=T(day.strftime('%B ')+str(day.day)+day.strftime(', %Y'),f'{day.year}年{day.month}月{day.day}日')+' · cjm3 '+data['version']
    if current:
        def stage_row(k,name,label,items,milestone):
            mark='planned' if k=='active' else k
            return (f'<li class="tree-stage"><div class="tree-heading"><span>{dot(k)}{esc(name)}</span><span class="status-{k}">{esc(label)}</span></div>'
                    f'<ul class="tree-tasks">{"".join(tree_item(t,n) for t,n in items)}</ul>'
                    f'<div class="tree-milestone status-{mark}" data-milestone="{mark}"><span class="milestone-label">{T("Milestone","里程碑")} · {esc(status[mark])}</span> <span class="milestone-value">{esc(milestone)}</span></div></li>')
        tree=''.join(stage_row(*row) for row in sections)
        legend=''.join(f'<span>{dot(k)}{label}</span>' for k,label in [('done',status['done']),('active',T('Current stage','当前阶段')),('planned',status['planned'])])
        panel=(f'<div class="ignition-row" data-assessment="confirmed"><span>{T("Stage 3 milestone","第三阶段里程碑")}</span><strong class="status-done">{T("Micro-core complete","微核成")}</strong></div>'
               f'<div class="ignition-row ignition-next"><span>{T("Next milestone","下一里程碑")}</span><strong>{T("Self-manifestation field complete","自显场成")}</strong></div></div>')
    else:
        panel=f'<div class="ignition-row"><span>{T("Current focus: observation-domain growth","当前主攻：观界生长")}</span><strong class="status-active">{esc(status["active"])}</strong></div><strong class="ignition-percent">{T("About","约")} {percent}%</strong><progress class="progress-track" max="100" value="{percent}" aria-label="{esc(stage,quote=True)}">{percent}%</progress><span class="ignition-label">{esc(stage)}</span><div class="ignition-row ignition-next"><span>{T("Next milestone","下一里程碑")}</span><strong>{T("Micro-core complete","微核成")}</strong></div></div>'
    return f'<div class="news-progress"><div class="ignition-kicker">SELF-MANIFESTATION LIGHTING PROJECT</div><h2>{esc(title)}</h2><div class="ignition-date">{esc(stamp)}</div><div class="ignition-dashboard"><span class="ignition-label">{T("Current stage","当前阶段")}</span><div class="ignition-stage">{T(*LIGHTING_STAGES[3 if current else 2][0])}</div>{panel}<div class="ignition-plan-heading" role="heading" aria-level="3">{T("Lighting Project Plan","点亮工程计划")}</div><div class="tree-legend">{legend}</div><ul class="progress-tree" aria-label="{esc(title,quote=True)}">{tree}</ul></div>'

def publish_topics(zh):
    """Derive topic pages and dated news articles from one bilingual source."""
    home_dest=ZH_HOME if zh else 'index.html'
    home_url=absolute(home_dest)
    prefix='zh/' if zh else ''
    other_prefix='' if zh else 'zh/'
    lang='zh-CN' if zh else 'en'
    def T(en,cn): return cn if zh else en
    home_file=OUT/home_dest
    page=home_file.read_text(encoding='utf-8')
    def extract_section(key):
        pattern=r'<section\b[^>]*\bid="'+re.escape(key)+r'"[^>]*>.*?</section>'
        match=re.search(pattern,page,re.S)
        if not match: raise ValueError('Missing section: '+key)
        return match.group(0)
    song_url=absolute(prefix+s1_song.PATH)
    media=absolute('media/s1-song/')
    marker='</figcaption></figure><div class="hero-description">'
    page=portal_layout.replace_once(page,marker,'</figcaption>'+s1_song.home_link(zh,song_url)+'</figure><div class="hero-description">')
    update_section=extract_section('updates')
    articles=re.findall(r'<article class="research-news" id="news-[^"]+"[^>]*>.*?</article>',update_section,re.S)
    articles.insert(0,s1_song.news(zh,song_url,share_images.song_card(zh)))
    lang_code='zh' if zh else 'en'
    v123=(ROOT/'website/news'/f'2026-12-28-cjm3-v123-{lang_code}.html').read_text(encoding='utf-8')
    articles.insert(0,v123.replace('@PLAYER@',cjm3_player(zh,'v123',T('CJM3 model v1.23 in free activity · CJM3 Observatory 0.11.1','CJM3 模型 v1.23 自由活动实拍 · CJM3 观测台 0.11.1'))))
    field_map=(ROOT/'website/news'/f'2026-12-29-cjm3-neural-field-map-{lang_code}.html').read_text(encoding='utf-8')
    articles.insert(0,field_map.replace('@PLAYER@',cjm3_player(zh,'map',T('CJM3 neural field map and first-person pulse navigation','CJM3 神经场地图与第一人称脉冲导航'))))
    articles.insert(0,(ROOT/'website/news'/f'2026-12-29-cjm3-v124-{lang_code}.html').read_text(encoding='utf-8'))
    news_urls={}
    for article in articles:
        article_id=re.search(r'\bid="([^"]+)"',article).group(1)
        news_urls['#'+article_id]=absolute(prefix+'news/'+article_id.removeprefix('news-')+'.html')
    def rebase(markup):
        def replace(m):
            value=html.unescape(m.group(2))
            if m.group(1)=='href="' and value in news_urls:
                value=news_urls[value]
            return m.group(1)+esc(urljoin(home_url,value),quote=True)+'"'
        return re.sub(r'((?:href|src|cite)=")([^"]*)"',replace,markup)
    header=rebase(re.search(r'<header class="site-header">.*?</header>',page,re.S).group(0))
    footer=rebase(re.search(r'<footer class="site-footer">.*?</footer>',page,re.S).group(0))
    made=[]
    def write_topic(path,title,description,body,article_date=None,category=None,layout=''):
        dest=prefix+path
        canonical=absolute(dest)
        # Enrich the searchable metadata without changing archive headings, introductory copy or article text.
        if path=='news.html':
            description=T('Self-Manifestation research news and dated Lighting Project R&D progress: engineering milestones, public evidence and cjm3 development.','自显论科研动态：自显论研究新闻、点亮工程研发进展、公开工程里程碑与 cjm3 研发记录。')
        elif path=='news-general.html':
            description=T('On Self-Manifestation by Xiangbin Zhao: research news, directions, engineering significance and academic outreach.','赵向彬《自显论》研究新闻：研究方向、工程意义、重要里程碑与学术交流。')
        elif path=='news-development.html':
            description=T('Self-Manifestation Lighting Project R&D: dated engineering releases, cjm3 development, experimental findings and public milestones.','自显论点亮工程研发进展：工程版本、cjm3 研发记录、实验成果与公开里程碑。')
        alternate=absolute(other_prefix+path)
        en_url=alternate if zh else canonical
        zh_url=canonical if zh else alternate
        nav=re.sub(r'(<a class="header-link language"[^>]*?href=")[^"]*(")',lambda m:m.group(1)+alternate+m.group(2),header)
        breadcrumb=f'<div class="topic-breadcrumb"><div class="wrap"><a href="{home_url}">{T("Research home","研究首页")}</a>'
        if path.startswith('news/'):
            breadcrumb+=f' · <a href="{absolute(prefix+"news.html")}">{T("Research updates","科研动态")}</a>'
        if category:
            category_path,category_title,_=category
            breadcrumb+=f' · <a href="{absolute(prefix+category_path)}">{esc(category_title)}</a>'
        breadcrumb+='</div></div>'
        if path==isolation.PATH:
            breadcrumb=''
        schema={'@context':'https://schema.org','@type':'NewsArticle' if article_date else 'WebPage','name':title,'description':description,'url':canonical,'inLanguage':lang,'author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'isPartOf':{'@type':'WebSite','@id':BASE+'/#website'}}
        if article_date:
            schema.update({'headline':title,'datePublished':article_date,'mainEntityOfPage':canonical,'dateModified':max(article_date,'2026-12-20'),'image':[absolute('images/website/observer-field-share.jpg')]})
            schema['author']['url']='https://philpeople.org/profiles/xiangbin-zhao'
            SEO_LASTMOD[dest]=max(article_date,SEO_TOPIC_REVISION)
        if category: schema['articleSection']=category[1]
        schema['about']={'@id':RESEARCH_ID}
        schema['author']['@id']=AUTHOR_ID
        if path=='overview.html':
            schema['about']=[{'@type':'ResearchProject','@id':RESEARCH_ID,'name':'Self-Manifestation Research','alternateName':['自显论','On Self-Manifestation'],'url':BASE+'/'},{'@id':BOOK_ID}]
            schema['description']=discovery.INTRO[zh]['definition']
            schema['dateModified']=BRAND_SEO_REVISION
            schema.update({'@id':canonical,'mainEntity':{'@type':'Book','@id':BOOK_ID,'name':'On Self-Manifestation','alternateName':'自显论','author':{'@id':AUTHOR_ID},'bookEdition':BOOK_VERSION,'url':BASE+'/','sameAs':[DOI,discovery.BOOK_PAGES['en'],discovery.BOOK_PAGES['zh-CN']]},'citation':[absolute(target(('zh/' if zh else 'en/')+'00-front.md')),absolute(target(('zh/' if zh else 'en/')+'01-inner/01.md')),CATALOG[lang]['contents_url']]+[row['url'] for row in discovery.foundation_records(CATALOG[lang])]})
        schema_text=json.dumps(schema,ensure_ascii=False).replace('</','<\\/')
        html_title=title+' | '+T('Self-Manifestation Research','自显论研究')
        if path=='overview.html':
            html_title=title+' | '+T('Official Theory Overview','官方理论总述')
        if path in ('news.html','news-general.html','news-development.html'):
            html_title=T('Self-Manifestation '+title,'自显论'+title)+' | '+T('Xiangbin Zhao','赵向彬')
        document=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="index,follow"><title>{esc(html_title)}</title><meta name="description" content="{esc(description,quote=True)}"><link rel="canonical" href="{canonical}"><link rel="alternate" hreflang="en" href="{en_url}"><link rel="alternate" hreflang="zh-CN" href="{zh_url}"><meta name="author" content="Xiangbin Zhao"><meta property="og:site_name" content="On Self-Manifestation · 自显论"><meta property="og:type" content="{'article' if article_date else 'website'}"><meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}">{share_metadata(zh, title, description)}<link rel="icon" href="{BASE}/images/logo.png"><link rel="stylesheet" href="{BASE}/style.css"><link rel="stylesheet" href="{BASE}/research-v17.css"><link rel="stylesheet" href="{BASE}/news-progress-v7.css"><link rel="stylesheet" href="{BASE}/share-v3.css?v=2"><script defer src="{BASE}/share-v1.js?v=2"></script><script type="application/ld+json">{schema_text}</script></head><body class="home topic-page{(" "+layout) if layout else ""}">{nav}<main>{breadcrumb}{body}</main>{footer}</body></html>'''
        if path=='downloads.html':
            # The downloads gallery uses a standalone stylesheet and the site share control.
            document=document[:document.index('<link rel="stylesheet"')]+f'<link rel="stylesheet" href="{BASE}/share-v3.css?v=2"><link rel="stylesheet" href="{BASE}/downloads/cjm3-0222/center.css?v=222"><script defer src="{BASE}/share-v1.js?v=2"></script><script defer src="{BASE}/downloads/cjm3-0222/center.js?v=222"></script><script type="application/ld+json">{schema_text}</script></head><body>{body}{footer}</body></html>'
        out=OUT/dest;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(document,encoding='utf-8')
        made.append(dest)
    gallery=(ROOT/'website/downloads'/('zh.html' if zh else 'en.html')).read_text(encoding='utf-8')
    write_topic('downloads.html',T('Downloads | CJM3 Observatory','下载中心 · CJM3 观测台'),
                T('Download CJM3 Observatory 0.22.2 for Mac, replay your neural field recordings and explore the Field Guidance Reproduction Kit.',
                  '下载 CJM3 观测台 0.22.2 Mac 版，回放自己的神经场记录，观看脉冲导航演示，获取场引组式复算工具。'),
                gallery.replace('@SHARE@',share_button(zh)))
    SEO_LASTMOD[prefix+'downloads.html']='2027-01-01'
    write_topic(s1_song.PATH,*s1_song.film(zh,media,absolute(other_prefix+s1_song.PATH)),layout='song-page')
    SEO_LASTMOD[prefix+s1_song.PATH]=s1_song.DATE
    def intro(title,description):
        return f'<section class="topic-intro"><div class="wrap"><h1 class="topic-title">{esc(title)}</h1><p>{esc(description)}</p></div></section>'
    theory=extract_section('theory')
    engineering=extract_section('engineering')
    theory_title=T('Theory and research directions','理论与研究方向')
    theory_desc=T('The observer, reality, sedimentation-field dynamics and the formal conditions of self-manifestation.','观者、现实、沉积场动力学与自显性的形式成立条件。')
    write_topic('research-theory.html',theory_title,theory_desc,intro(theory_title,theory_desc)+rebase(extract_section('research')+theory))
    eng_title=T('Engineering research and experimental methods','工程研究与实验方法')
    eng_desc=T('The Lighting Project covers four engineering foundations, a five-stage roadmap, dnet and computational evidence for Field Guidance and Field-Induction.','自显论点亮工程：四大工程理论基础组式、五阶段工程路线、dnet计算引擎，以及场引与势引的计算证据和核验方法。')
    write_topic('research-engineering.html',eng_title,eng_desc,intro(eng_title,eng_desc)+rebase(engineering+extract_section('evidence')))
    report_title,report_desc,report_body=guidance_reproduction.topic(zh,absolute,OUT)
    write_topic(guidance_reproduction.REPORT,report_title,report_desc,intro(report_title,report_desc)+report_body)
    SEO_LASTMOD[prefix+guidance_reproduction.REPORT]='2026-12-27'
    SEO_LASTMOD[('zh/' if zh else 'en/')+'07-engineering/field-guidance/54.html']='2026-12-27'
    categories={
        'news': ('news-general.html',T('News','新闻'),T('Research direction, significance, important milestones and academic outreach.','研究方向、工程意义、重要里程碑及学术交流。')),
        'development': ('news-development.html',T('R&D Updates','研发进展'),T('Dated engineering releases, experimental findings and Lighting Project progress.','按日期发布工程版本、实验成果、研发变化及点亮工程进度。')),
    }
    def categories_nav(active=None):
        entries=[('all','news.html',T('All updates','全部动态'))]+[(key,data[0],data[1]) for key,data in categories.items()]
        entries.append(('isolation',isolation.PATH,T('Isolation Tests','隔离测试')))
        items=[]
        for key,path,name in entries:
            current=' aria-current="page"' if key==active else ''
            items.append(f'<a href="{absolute(prefix+path)}"{current}>{esc(name)}</a>')
        return f'<div class="news-category-nav" role="navigation" aria-label="{T("Research update categories","科研动态分类")}">{" ".join(items)}</div>'
    records=[]
    for article in articles:
        article_id=re.search(r'\bid="([^"]+)"',article).group(1)
        date=re.search(r'<time datetime="([^"]+)"',article).group(1)
        headline_markup=re.search(r'<h3[^>]*>(.*?)</h3>',article,re.S).group(1)
        headline=plain(headline_markup)
        lead=plain(re.search(r'<p class="news-lead">(.*?)</p>',article,re.S).group(1))
        date_markup=re.search(r'<time[^>]*>.*?</time>',article,re.S).group(0)
        path='news/'+article_id.removeprefix('news-')+'.html'
        item_url=absolute(prefix+path)
        match=re.search(r'<article\b[^>]*\bdata-category="([^"]+)"',article)
        if not match or match.group(1) not in categories:
            raise ValueError('Missing or invalid research update category: '+article_id)
        category=match.group(1)
        category_path,category_title,_=categories[category]
        category_label=f'<a class="news-category-label" href="{absolute(prefix+category_path)}">{esc(category_title)}</a>'
        detail=re.sub(r'<h3([^>]*)>(.*?)</h3>',r'<h1\1>\2</h1>',article,count=1,flags=re.S)
        meta=f'<div class="news-meta">{category_label} <span class="news-meta-separator" aria-hidden="true">·</span> {date_markup}</div>'
        detail=detail.replace(date_markup,meta,1)
        snapshot=''
        summary=''
        if category=='development':
            if article_id not in NEWS_PROGRESS:
                raise ValueError('Missing dated research progress snapshot: '+article_id)
            snapshot=news_progress_markup(article_id,zh)
            progress=NEWS_PROGRESS[article_id].get('observation')
            if progress is None:
                summary=f'<div class="news-progress-summary">{T("Micro-core complete · field growth","微核成 · 自显场生长")}</div>'
            else:
                summary=f'<div class="news-progress-summary">{T("Micro-core · observation-domain","微核 · 观界")} · {T("about","约")} {progress}%</div>'
        elif article_id in NEWS_PROGRESS:
            raise ValueError('General news must not be assigned an R&D progress snapshot: '+article_id)
        detail=detail.replace('</article>',snapshot+'</article>',1)
        write_topic(path,headline,lead,'<section class="news-archive"><div class="wrap">'+rebase(detail)+'</div></section>',date,categories[category],layout='news-detail-page')
        read_label=T("Read R&D update and Lighting Project progress","查看研发全文与点亮工程进度") if category=='development' else T("Read full news article","阅读全文")
        preview=f'<article class="news-preview" id="{article_id}" data-category="{category}">{meta}<h3><a href="{item_url}">{headline_markup}</a></h3><p>{esc(lead)}</p>{summary}<a class="news-read" href="{item_url}">{read_label}</a></article>'
        records.append((date,preview,article,item_url,category,headline))
    if not records: raise ValueError('No research update records')
    records.append(isolation.record(zh,absolute,prefix))
    if len({row[3] for row in records})!=len(records): raise ValueError('Duplicate research update IDs')
    records.sort(key=lambda row:row[0],reverse=True)
    SEO_LASTMOD[home_dest]=max(records[0][0],DISCOVERY_REVISION,BRAND_SEO_REVISION)
    SEO_LASTMOD[prefix+'news.html']=max(records[0][0],SEO_TOPIC_REVISION)
    for category,(category_path,_,_) in categories.items():
        newest=next((row[0] for row in records if row[4]==category),SEO_TOPIC_REVISION)
        SEO_LASTMOD[prefix+category_path]=max(newest,SEO_TOPIC_REVISION)
    # The English film and its entries changed after the original premiere.
    if not zh:
        for film_page in (s1_song.PATH, home_dest, 'news.html', 'news-general.html',
                          f'news/{s1_song.DATE}-s1-song.html'):
            SEO_LASTMOD[film_page] = max(SEO_LASTMOD.get(film_page, ''), '2027-01-01')
    SEO_LASTMOD[prefix+'research-engineering.html']=max(DISCOVERY_REVISION,'2026-12-27')
    # The banner and news cards derive from the same dated public news records.
    flash=portal_layout.announcements(records,zh)
    hero_start='<main><section class="hero">'
    if page.count(hero_start)!=1: raise ValueError('Missing or duplicate homepage hero for update strip')
    page=page.replace(hero_start,'<main>'+flash+'<section class="hero">',1)
    # Public status is derived from the same dated records shown in the news archive.
    public_records=[]
    for date,_,article,item_url,category,headline in records:
        published={'date':date,'url':item_url,'category':category,'title':headline,
                   'summary':plain(re.search(r'<p class="news-lead">(.*?)</p>',article,re.S).group(1))}
        if category=='development':
            article_id=re.search(r'\bid="([^"]+)"',article).group(1)
            # Already visible in the dated progress dashboard; not overall project completion.
            state=NEWS_PROGRESS[article_id]
            if 'assessment' in state:
                published.update(current_stage='field_growth',current_focus='field_growth',next_milestone='self_manifestation_field_complete',overall_percent=None,micro_core_assessment=state['assessment'],lighting='achieved',attention_criteria_met=4,attention_criteria_total=4,version=state['version'])
            else:
                published['observation_domain_estimate_percent']=state['observation']
        kind=re.search(r'<article\b[^>]*\bdata-news-kind="([^"]+)"',article)
        if kind:
            if category!='news' or kind.group(1)!='milestone_preview':
                raise ValueError('Invalid news kind: '+item_url)
            published['news_kind']=kind.group(1)
        public_records.append(published)
    PUBLIC_NEWS[lang]=discovery.public_status(public_records,absolute(prefix+'news.html'),absolute(prefix+'news-development.html'))
    overview=discovery.INTRO[zh]
    write_topic('overview.html',overview['title'],overview['description'],
                intro(overview['title'],overview['description'])+
                discovery.overview_body(zh,CATALOG,TERMS,absolute,PUBLIC_NEWS[lang],DOI))
    SEO_LASTMOD[prefix+'overview.html']=max(DISCOVERY_REVISION,BRAND_SEO_REVISION,next(row[0] for row in records if row[4]!='isolation'))
    news_title=T('Research updates','科研动态')
    news_desc=T('News on Self-Manifestation research and dated R&D updates from the Lighting Project.','发布自显论研究新闻及点亮工程研发进展。')
    def archive_body(rows,active):
        return '<section class="news-archive news-list"><div class="wrap">'+categories_nav(active)+portal_layout.news_cards(rows,zh,NEWS_PROGRESS,absolute)+'</div></section>'
    write_topic('news.html',news_title,news_desc,intro(news_title,news_desc)+archive_body(records,'all'))
    write_topic(isolation.PATH,isolation.headline(zh),
                T('Watch the 28 tests in eight chapters, explore the methods and read the CJM3 v1.24 isolation test report.',
                  '点亮工程 CJM3 v1.24 隔离测试，按八章 28 项观看完整实录，查阅测试方法和英文测试报告。'),
                isolation.render(zh,categories_nav('isolation'),absolute),layout='isolation-page')
    for item in (isolation.PATH,'news.html','news-general.html','news-development.html'):
        SEO_LASTMOD[prefix+item]=max(isolation.DATE,SEO_LASTMOD.get(prefix+item,''))
    for category,(path,title,description) in categories.items():
        selected=[row for row in records if row[4]==category]
        write_topic(path,title,description,intro(title,description)+archive_body(selected,category))
    # Replace source-article fragment links before shortening/reordering the portal.
    # Home and archive cards are both generated from the identical dated records.
    for _,_,article,item_url,_,_ in records:
        article_id=re.search(r'\bid="([^"]+)"',article).group(1)
        page=page.replace('href="#'+article_id+'"','href="'+item_url+'"')
    # Keep research directions, roadmap, references and measurable results on the home page;
    # the repeated foundational lists remain available on the topic pages.
    compact_theory=re.sub(r'<div class="theory-grid">.*?</div>(?=<div class="actions">)','',theory,count=1,flags=re.S)
    compact_theory=compact_theory.replace('<div class="actions">',f'<div class="actions"><a class="btn" href="{absolute(prefix+"research-theory.html")}">{T("Explore the theory","查看完整理论专题")}</a>',1)
    page=page.replace(theory,compact_theory)
    compact_eng=re.sub(r'<div class="evidence-list">.*?</div>(?=<div class="roadmap")','',engineering,count=1,flags=re.S)
    compact_eng=compact_eng.replace('<div class="roadmap" id="roadmap">',f'<p class="topic-more"><a href="{absolute(prefix+"research-engineering.html")}">{T("Explore engineering research and methods","查看完整工程专题")}</a></p><div class="roadmap" id="roadmap">',1)
    # Apply the news URL change in the shortened engineering section too.
    for _,_,article,item_url,_,_ in records:
        article_id=re.search(r'\bid="([^"]+)"',article).group(1)
        compact_eng=compact_eng.replace('href="#'+article_id+'"','href="'+item_url+'"')
        engineering=engineering.replace('href="#'+article_id+'"','href="'+item_url+'"')
    page=page.replace(engineering,compact_eng)
    page=portal_layout.arrange_home(page,zh,portal_layout.news_cards(records,zh,NEWS_PROGRESS,absolute,home=True),categories_nav(),absolute(prefix+'news.html'))
    home_file.write_text(page,encoding='utf-8')
    return made

share_images=ShareImages(OUT, BASE, ROOT/'website/assets/share/s1.jpg')
portal_pages=[home_page(False),home_page(True)]
portal_pages.extend(publish_topics(False))
portal_pages.extend(publish_topics(True))
pages.extend(portal_pages)
# Add the scoped portal theme after the existing CSS; article/primary text rendering stays unchanged.
def copy_portal_art(out):
    target=out/'images/website'
    target.mkdir(parents=True,exist_ok=True)
    for name in ('portal-v19-lighting.webp','portal-v19-engineering.webp'):
        shutil.copyfile(Path(__file__).resolve().parent/'assets'/name,target/name)

# Explicit public asset list. No app bundles, runtime records, models or code archives.
test_assets=OUT/isolation.FOLDER
test_assets.mkdir(parents=True,exist_ok=True)
for name in ('cover.jpg','report.html','report.pdf','test.css','test.js'):
    shutil.copyfile(ROOT/'website'/isolation.FOLDER/name,test_assets/name)
gallery_target=OUT/'downloads/cjm3-0222'
gallery_target.mkdir(parents=True,exist_ok=True)
for name in ['center.css','center.js','icon-cjm3.png']+[f'{lang}-{i:02d}.jpg' for lang in ('zh','en') for i in range(1,11)]:
    shutil.copyfile(ROOT/'website/downloads'/name,gallery_target/name)
# Keep the report's 43 printable sheets separate from the site's navigation.
report_path=isolation.FOLDER+'/report.html'
report_file=OUT/report_path
report=report_file.read_text(encoding='utf-8')
report=report.replace('<footer>','<div class="sheet-end">').replace('</footer>','</div>').replace('footer','.sheet-end')
report_title='CJM3 v1.24 Isolation Test Report'
report_desc='English research record for all 28 CJM3 v1.24 tests, including methods, controls, observations and limitations.'
report_url=absolute(report_path)
report_meta=(f'<meta name="robots" content="index,follow"><meta name="description" content="{report_desc}">'
             f'<link rel="canonical" href="{report_url}"><meta property="og:title" content="{report_title}">'
             f'<meta property="og:description" content="{report_desc}"><meta property="og:url" content="{report_url}">'
             f'<meta property="og:type" content="website">{share_metadata(False,report_title,report_desc)}'
             f'<link rel="stylesheet" href="{BASE}/share-v3.css?v=2"><script defer src="{BASE}/share-v1.js?v=2"></script>'
             '<style>.report-bar,.report-credit{display:flex;gap:14px;align-items:center;justify-content:space-between;'
             'margin:auto;max-width:840px;padding:14px;font-size:14px;flex-wrap:wrap}'
             '@media print{.report-bar,.report-credit{display:none}article:last-of-type{break-after:auto}}</style>')
bar=(f'<nav class="report-bar"><a href="{absolute(isolation.PATH)}">← Isolation Tests</a>'
     f'<a href="{absolute("zh/"+isolation.PATH)}">中文目录</a>'
     f'<a href="{absolute(isolation.FOLDER+"/report.pdf")}" download="CJM3-v1.24-Isolation-Test-EN.pdf">Download PDF</a>{share_button(False)}</nav>')
credit='<footer class="report-credit">© Xiangbin Zhao · CJ · 赵向彬 · <a href="https://philpeople.org/profiles/xiangbin-zhao">PhilPeople</a></footer>'
report=report.replace('</head>',report_meta+'</head>').replace('<body>','<body>'+bar).replace('</body>',credit+'</body>')
report_file.write_text(report,encoding='utf-8')
pages.append(report_path)
SEO_LASTMOD[report_path]=isolation.DATE

# Public Mac distribution. Only this audited archive and its checksum are published.
def publish_observatory():
    import hashlib, zipfile
    package=ROOT/'website/downloads'/'CJM3_Observatory_Mac_0.22.2.zip'
    expected='23cc2f1c6785b4a438daa0c5dbff3c95c27cc6e2c231693dba00f27d9cda887a'
    checksum=package.with_suffix('.zip.sha256')
    if hashlib.sha256(package.read_bytes()).hexdigest()!=expected or checksum.read_text().strip()!=expected+'  '+package.name:
        raise ValueError('Observatory download hash mismatch')
    prefix='CJM3 Observatory.app/Contents/'
    allowed={prefix+x for x in ('Info.plist','Resources/Core.icns','MacOS/CJM3','_CodeSignature/CodeResources')}
    with zipfile.ZipFile(package) as z:
        files=[v.filename for v in z.infolist() if not v.is_dir()]
        if len(files)!=4 or set(files)!=allowed or z.testzip() or z.read(prefix+'MacOS/CJM3')[:4].hex()!='cafebabe':
            raise ValueError('Unexpected public application contents')
    for f in (package,checksum):
        shutil.copyfile(f,OUT/'downloads'/f.name)
publish_observatory()
copy_portal_art(OUT)
s1_song.publish(OUT)
# Publish only the approved S1 artwork and films. The HD masters are
# stored in numbered parts, joined here so Pages can serve native MP4 ranges.
import hashlib
s1_source=ROOT/'website/assets/s1'
s1_target=OUT/'images/website/s1'
s1_target.mkdir(parents=True,exist_ok=True)
for artwork in ('field.webp','birthday.jpg'):
    shutil.copyfile(s1_source/artwork,s1_target/artwork)
for film, digest in {
    'birthday-en-hd': '767fcdfb6b2d99565933ad3bfae15bba0998b494de2c829faa85fc22f7f58f5e',
    'birthday-en': '5ad2e407444ed0ee40bd0a1b67da9c6a60bded47429912c117cffc093cadcbb0',
    'birthday-zh-hd': '1d0bfe5a620d8247fdb7818c1cdc49070721121386ee2656bf39d27c78ec6833',
    'birthday-zh': 'c20d18e8565c92a55d252677532bf2b0e408923d298964f04036701e3ff35fb4',
}.items():
    parts = (sorted(s1_source.glob(film+'-*.part')) if film.endswith('-hd')
             else [s1_source/(film+'.mp4')])
    checksum = hashlib.sha256()
    with (s1_target/(film+'.mp4')).open('wb') as out:
        for part in parts:
            data = part.read_bytes()
            checksum.update(data)
            out.write(data)
    if checksum.hexdigest() != digest:
        raise ValueError('S1 film integrity check failed: '+film)

for asset_name in ('cjm3-media.css','cjm3-media.js','portal-v19.css','portal-v19.js','portal-home-hero.css','s1-hero.css','s1-hero.js','lighting-tree-v1.css'):
    shutil.copyfile(Path(__file__).resolve().parent/asset_name,OUT/asset_name)
for dest in dict.fromkeys(portal_pages):
    p=OUT/dest
    markup=p.read_text(encoding='utf-8')
    themed=portal_layout.apply_assets(markup,relative(dest,'portal-v19.css')+'?v=19.5',relative(dest,'portal-v19.js')+'?v=19.3')
    if dest in (isolation.PATH,'zh/'+isolation.PATH):
        directory=absolute(isolation.FOLDER)
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{directory}/test.css?v=3"><script defer src="{directory}/test.js?v=3"></script></head>',1)
    if dest in ('index.html', ZH_HOME) and 'hero-classic' in themed:
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{relative(dest,"portal-home-hero.css")}?v=3"></head>',1)
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{relative(dest,"s1-hero.css")}?v=7"><script defer src="{relative(dest,"s1-hero.js")}?v=6"></script></head>',1)
    if 'class="cjm3-media"' in themed:
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{relative(dest,"cjm3-media.css")}?v=2"><script defer src="{relative(dest,"cjm3-media.js")}"></script></head>',1)
    if dest.endswith('news/2026-12-29-cjm3-neural-field-map.html'):
        themed=themed.replace('</head>',"""<style>
#news-2026-12-29-cjm3-neural-field-map :is(figcaption,aside){font-size:15px;line-height:1.7;color:#475d63}
#news-2026-12-29-cjm3-neural-field-map aside{border-top:1px solid #dae3e5;margin-top:2rem;padding-top:1rem}
#news-2026-12-29-cjm3-neural-field-map table{display:table;width:100%;border-collapse:collapse;table-layout:fixed;margin:1.6rem 0;font-variant-numeric:tabular-nums;font-size:clamp(15px,1.6vw,17px);line-height:1.55}
#news-2026-12-29-cjm3-neural-field-map :is(td,th){text-align:left;vertical-align:top;padding:.7em;border-bottom:1px solid #dce6e5;overflow-wrap:anywhere;white-space:normal}
#news-2026-12-29-cjm3-neural-field-map th{width:41%;font-weight:600;color:#165454}
#news-2026-12-29-cjm3-neural-field-map thead{background:#ebf3f3}
</style></head>""",1)
    if dest.endswith('news/2026-12-29-cjm3-v124.html'):
        style=CJM123_CSS.replace('news-2026-12-28-cjm3-v123','news-2026-12-29-cjm3-v124')+"""
#v124-title span{white-space:nowrap}
#news-2026-12-29-cjm3-v124 .model-update dl{margin:16px 0 22px;border-top:2px solid #23615f}
#news-2026-12-29-cjm3-v124 .model-update dl div{display:grid;grid-template-columns:7.2em 1fr;gap:12px;padding:14px 0;border-bottom:1px solid #d7e0de;font-size:17px;line-height:1.75}
#news-2026-12-29-cjm3-v124 .model-update dt{font-weight:650;color:#155953}
#news-2026-12-29-cjm3-v124 .model-update dd{margin:0;text-wrap:pretty}
:lang(en)#news-2026-12-29-cjm3-v124 .model-update dl div{grid-template-columns:10.7em 1fr}
@media(max-width:600px){
#news-2026-12-29-cjm3-v124 .model-update dl div{grid-template-columns:5.2em 1fr;gap:9px;padding:13px 0;font-size:16px}
:lang(en)#news-2026-12-29-cjm3-v124 .model-update dl div{display:block}
}"""
        themed=themed.replace('</head>','<style>'+style+'</style></head>',1)
    if dest.endswith('news/2026-12-28-cjm3-v123.html'):
        themed=themed.replace('</head>', '<style>'+CJM123_CSS+'</style></head>', 1)
    if 'class="news-progress"' in themed:
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{relative(dest,"lighting-tree-v1.css")}?v=3"></head>',1)
    if dest in ('index.html', ZH_HOME, s1_song.PATH, 'zh/'+s1_song.PATH):
        themed=themed.replace('</head>',f'<link rel="stylesheet" href="{absolute("media/s1-song/song.css")}"></head>',1)
    if themed!=markup:
        p.write_text(themed,encoding='utf-8')
discovery.export(OUT,absolute,CATALOG,TERMS,PUBLIC_NEWS,DOI,sources,target,SOURCE_CONTEXT)
# A single, unobtrusive back-to-top control on every generated page.
TOP_CSS = """
.back-to-top{position:fixed;z-index:80;right:24px;bottom:24px;right:calc(24px + env(safe-area-inset-right,0px));bottom:calc(24px + env(safe-area-inset-bottom,0px));width:44px;height:44px;padding:0;-webkit-appearance:none;appearance:none;border:1px solid rgba(108,125,128,.25);border-radius:50%;background:rgba(246,248,248,.40);color:#111b1e;display:grid;place-items:center;cursor:pointer;opacity:0;visibility:hidden;pointer-events:none;transition:opacity .2s ease,visibility .2s ease;-webkit-tap-highlight-color:transparent}
.back-to-top.is-visible{opacity:1;visibility:visible;pointer-events:auto}
.back-to-top svg{display:block;width:22px;height:22px}
.back-to-top:focus-visible{outline:2px solid #ae8c5a;outline-offset:3px}
@supports ((backdrop-filter:blur(2px)) or (-webkit-backdrop-filter:blur(2px))){.back-to-top{backdrop-filter:blur(2px);-webkit-backdrop-filter:blur(2px)}}
@media(hover:hover){.back-to-top:hover{background:rgba(246,248,248,.55);color:#111b1e}}
@media(max-width:600px){.back-to-top{right:calc(16px + env(safe-area-inset-right,0px));bottom:calc(24px + env(safe-area-inset-bottom,0px))}}
@media(prefers-reduced-motion:reduce){.back-to-top{transition:none}}
@media print{.back-to-top{display:none!important}}
"""
TOP_JS = """
(() => {
  const button = document.querySelector('[data-back-to-top]');
  if (!button) return;
  let pending = false;
  function update() {
    button.classList.toggle('is-visible', window.scrollY > window.innerHeight);
    pending = false;
  }
  function schedule() {
    if (!pending) { pending = true; requestAnimationFrame(update); }
  }
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule, { passive: true });
  window.addEventListener('pageshow', schedule);
  button.addEventListener('click', () => {
    window.scrollTo({top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
  });
  update();
})();
"""
(OUT/'back-to-top-v2.css').write_text(TOP_CSS,encoding='utf-8')
(OUT/'back-to-top-v1.js').write_text(TOP_JS,encoding='utf-8')
# Keep previously shared S1 URLs playable, with their existing noindex policy.
def share_viewer(markup, dest, zh):
    title = html.unescape(re.search(r'<title>(.*?)</title>', markup)[1])
    description = film_description(zh)
    url = absolute(dest)
    head = (f'<meta name="description" content="{esc(description)}"><link rel="canonical" href="{url}">'
            f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">'
            f'<meta property="og:url" content="{url}"><meta property="og:type" content="website">'
            f'{share_metadata(zh, title, description)}<script defer src="{relative(dest,"s1-hero.js")}?v=6"></script>')
    return markup.replace('</head>',head+'</head>',1).replace('<!-- share -->',share_button(zh),1)

for name in ('zh.htm','en.htm'):
    dest = 'images/website/s1/' + name
    zh = name == 'zh.htm'
    markup = (s1_source/name).read_text(encoding='utf-8')
    markup = markup.replace('HOME_URL',relative(dest, ZH_HOME if zh else 'index.html'))
    markup = markup.replace('EXPLORE_URL',relative(dest, discovery.overview_path(zh)))
    viewer = share_viewer(markup, dest, zh)
    viewer = share_images.apply(absolute(dest), viewer, zh)
    verify_share(viewer, dest, 's1-hero.js?v=6')
    (s1_target/name).write_text(viewer, encoding='utf-8')

for dest in dict.fromkeys(pages):
    p=OUT/dest
    page=p.read_text(encoding='utf-8')
    zh=dest.startswith('zh/')
    label='返回顶部' if zh else 'Back to top'
    assets=f'<link rel="stylesheet" href="{relative(dest,"back-to-top-v2.css")}"><script defer src="{relative(dest,"back-to-top-v1.js")}"></script>'
    button=f'<button type="button" class="back-to-top" data-back-to-top aria-label="{label}" title="{label}"><svg aria-hidden="true" focusable="false" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5m-6 6 6-6 6 6"/></svg></button>'
    assert page.count('</head>') == page.count('</body>') == 1
    # One canonical favicon on every public page, including the primary corpus.
    logo_url=absolute('images/logo.png')
    favicon=f'<link rel="icon" type="image/png" sizes="192x192" href="{logo_url}"><link rel="apple-touch-icon" sizes="192x192" href="{logo_url}">'
    page=re.sub(r'<link rel="icon"[^>]*>', '', page)
    page=page.replace('</head>',favicon+assets+'</head>',1).replace('</body>',button+'</body>',1)
    page=share_images.apply(absolute(dest), page, zh)
    verify_share(page, dest)
    p.write_text(page,encoding='utf-8')
ns='http://www.sitemaps.org/schemas/sitemap/0.9'; xhtml='http://www.w3.org/1999/xhtml'; register_namespace('',ns); register_namespace('xhtml',xhtml); root=Element('{'+ns+'}urlset')
ordered_pages=['index.html',ZH_HOME]+[p for p in pages if p not in ('index.html',ZH_HOME)]
canonical_pages={absolute(p):p for p in ordered_pages}
if len(canonical_pages)!=len(ordered_pages): raise ValueError('Duplicate canonical URLs in sitemap')
# Mirror the generated HTML's reciprocal language declarations into the XML sitemap.
alternates={}
for canonical,p in canonical_pages.items():
    markup=(OUT/p).read_text(encoding='utf-8').split('</head>',1)[0]
    pairs=dict((lang,html.unescape(href)) for lang,href in re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">',markup))
    if pairs:
        if any(href not in canonical_pages for href in pairs.values()) or canonical not in pairs.values():
            raise ValueError('Invalid sitemap language alternate: '+canonical)
        alternates[canonical]=pairs
for canonical,pairs in alternates.items():
    for alternate in set(pairs.values()):
        if alternates.get(alternate)!=pairs:
            raise ValueError('Non-reciprocal language alternates: '+canonical+' and '+alternate)
for p in ordered_pages:
    canonical=absolute(p)
    entry=SubElement(root,'{'+ns+'}url'); SubElement(entry,'{'+ns+'}loc').text=canonical
    if p in SEO_LASTMOD: SubElement(entry,'{'+ns+'}lastmod').text=SEO_LASTMOD[p]
    for lang,href in alternates.get(canonical,{}).items():
        SubElement(entry,'{'+xhtml+'}link',{'rel':'alternate','hreflang':lang,'href':href})
ElementTree(root).write(OUT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
# Keep the comprehensive sitemap intact. A small, independent sitemap gives
# search engines a second discoverable route to the four theory entry pages,
# and lets Search Console diagnose core-page discovery separately.
robots='User-agent: *\nAllow: /\nSitemap: '+BASE+'/sitemap.xml\n'
if ROOT_SITE:
    core=Element('{'+ns+'}urlset')
    core_urls={absolute(p) for p in ('index.html',ZH_HOME,discovery.overview_path(True),discovery.overview_path(False))}
    for entry in root:
        if entry.find('{'+ns+'}loc').text in core_urls:
            core.append(entry)
    assert len(core)==4
    ElementTree(core).write(OUT/'sitemap-core.xml',encoding='utf-8',xml_declaration=True)
    robots+='Sitemap: '+BASE+'/sitemap-core.xml\n'
(OUT/'robots.txt').write_text(robots,encoding='utf-8')
print(f'Built {len(pages)} HTML pages; sitemap contains {len(pages)} URLs with {len(alternates)} reciprocal bilingual entries.')
subprocess.run([sys.executable, str(ROOT/'website/verify_discovery.py'), str(OUT), BASE], check=True)
subprocess.run([sys.executable, str(ROOT/'website/verify_share_images.py'), str(OUT), BASE], check=True)
