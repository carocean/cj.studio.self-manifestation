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
ROOT_SITE = BASE == 'https://carocean.github.io'
ZH_HOME = 'zh/index.html' if ROOT_SITE else 'zh/home.html'
ZH_TOC = 'zh/contents.html' if ROOT_SITE else 'zh/index.html'
REPO = 'https://github.com/carocean/cj.studio.self-manifestation'
DOI = 'https://doi.org/10.5281/zenodo.25441104'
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
.brand{font-weight:700;color:var(--ink);margin-right:auto}a{color:var(--accent);text-underline-offset:3px}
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
    links=[(relative(dest,'index.html'),'自显论 · On Self-Manifestation'),(relative(dest,'en/index.html'),'English'),(relative(dest,ZH_TOC),'中文')]
    if alt and not name.endswith('README.md'):links.append((relative(dest,alt),'English chapter' if zh else '中文篇章'))
    links.append((DOI,'Zenodo DOI'))
    nav=''.join(f'<a{" class=brand" if i==0 else ""} href="{esc(u)}">{esc(t)}</a>' for i,(u,t) in enumerate(links))
    hreflang=(f'<link rel="alternate" hreflang="{lang}" href="{canonical}"><link rel="alternate" hreflang="{"en" if zh else "zh-CN"}" href="{absolute(alt)}">' if alt else '')
    schema={'@context':'https://schema.org','@type':'Book' if name.endswith('README.md') else 'Chapter','name':title,'url':canonical,'description':description,'inLanguage':lang,'author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'isPartOf':{'@type':'Book','name':'On Self-Manifestation / 自显论','sameAs':DOI},'bookEdition':'0.8.2','license':'https://creativecommons.org/licenses/by/4.0/'}
    schema_text=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
    original=REPO+'/blob/main/'+path_url(name)
    page=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="index,follow"><title>{esc(title)}</title><meta name="description" content="{esc(description,quote=True)}"><meta name="author" content="Xiangbin Zhao"><link rel="canonical" href="{canonical}">{hreflang}<meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}"><link rel="stylesheet" href="{relative(dest,'style.css')}"><script type="application/ld+json">{schema_text}</script></head><body><header><nav aria-label="Navigation">{nav}</nav></header><main><div class="meta">{"赵向彬 著" if zh else "Xiangbin Zhao"} · v0.8.2 · <a href="{original}">{"原始 Markdown" if zh else "Source Markdown"}</a></div><article>{body}</article></main><footer><p>© Xiangbin Zhao · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · <a href="{DOI}">DOI 10.5281/zenodo.25441104</a> · <a href="{REPO}">GitHub</a></p>{visitor_stats(zh)}</footer></body></html>'''
    p=OUT/dest;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(page,encoding='utf-8')
    return dest

# The landing page is intentionally separate from the source-book reading pages.
HOME_CSS = """
:root{--ink:#182c29;--muted:#586b65;--accent:#176b5c;--paper:#f8f7f2;--line:#d9ded5;--forest:#183d35;--gold:#d7b776}
html{scroll-behavior:smooth}
body.home{color-scheme:light;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.home a{text-decoration:none;color:var(--accent)}.home a:hover{text-decoration:underline}.home a:focus-visible{outline:3px solid #ad863a;outline-offset:4px}
.home .site-header{padding:20px 30px;border-bottom:1px solid var(--line);background:#fffdf9}
.home .site-header nav{max-width:1180px;display:flex;gap:26px;align-items:center;flex-wrap:wrap}
.home .wordmark{display:flex;align-items:center;gap:12px;margin-right:auto;color:var(--ink);font-size:15px;font-weight:750;line-height:1.3}
.home .wordmark img{width:40px;height:34px;object-fit:contain}.home .wordmark small{display:block;font-size:12px;font-weight:500;color:var(--muted)}
.home .header-link{font-size:14px;font-weight:600;color:var(--ink)}.home .language{border:1px solid var(--line);padding:7px 12px;border-radius:5px}
.home main{max-width:none;margin:0;padding:0;overflow-wrap:normal}.home .wrap{max-width:1180px;margin:auto;padding:0 30px}
.home .hero{padding:80px 0 72px;background:linear-gradient(140deg,#faf9f3 20%,#eef2e9 100%);border-bottom:1px solid var(--line)}
.home .hero-grid{display:grid;grid-template-columns:1.2fr .8fr;gap:64px;align-items:center}
.home .eyebrow{font-size:12px;letter-spacing:.14em;text-transform:uppercase;font-weight:750;color:var(--accent);margin:0 0 18px}
.home h1,.home h2,.home .thesis{font-family:Georgia,"Times New Roman","Noto Serif SC","Songti SC",serif;letter-spacing:-.035em}
.home h1{font-size:clamp(3.1rem,6.2vw,5.5rem);margin:0;line-height:1.05;color:var(--ink);font-weight:500}
.home:lang(zh) h1{letter-spacing:.05em;font-size:clamp(3.3rem,6.2vw,5.5rem);font-weight:650}
.home .subtitle{font-size:clamp(1.35rem,2.8vw,2rem);font-weight:550;line-height:1.3;margin:14px 0 20px;max-width:690px;color:#3c554d}
.home .intro{font-size:18px;line-height:1.75;max-width:680px;color:#455950;margin:0 0 25px}
.home .author{font-size:14px;font-weight:650;color:var(--muted);margin:0 0 23px}
.home .actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:25px}
.home .btn{display:inline-flex;align-items:center;justify-content:center;padding:13px 19px;border-radius:5px;border:1px solid #83968a;color:var(--forest);font-size:15px;font-weight:750;min-height:48px;transition:background .15s}
.home .btn.primary{background:var(--forest);color:white;border-color:var(--forest)}
.home .btn.primary:hover{background:#245d4f;text-decoration:none}.home .btn:not(.primary):hover{background:#e6ece3;text-decoration:none}
.home .framework{background:var(--forest);color:#f8f8ed;position:relative;border-radius:12px;padding:34px;box-shadow:0 20px 48px #183d3520;overflow:hidden}
.home .framework:before{content:"";position:absolute;width:330px;height:330px;border:1px solid #ffffff14;border-radius:50%;right:-120px;top:-160px;pointer-events:none}
.home .framework .eyebrow{color:#b9d9c7;margin-bottom:12px}.home .framework h2{font-size:30px;margin:0 0 24px;padding:0;border:0;line-height:1.25;color:#fff}
.home .step{border:1px solid #ffffff35;border-radius:6px;padding:15px 17px;background:#ffffff0b}
.home .step strong{display:block;font-size:18px;font-weight:650;color:#fff}.home .step span{display:block;color:#d1e5d9;font-size:14px;line-height:1.5;margin-top:3px}
.home .step-arrow{color:var(--gold);font-size:21px;text-align:center;line-height:1.3;margin:4px 0}
.home .framework-note{font-size:13px;color:#c0d7ca;margin:18px 0 0;line-height:1.6}
.home .strip{border-bottom:1px solid var(--line);background:#fffdf9}.home .strip .wrap{display:grid;grid-template-columns:repeat(3,1fr);padding-top:20px;padding-bottom:20px;gap:22px}
.home .strip-item{border-left:2px solid var(--gold);padding:3px 14px}.home .strip-item strong{display:block;font-size:17px}.home .strip-item span{font-size:13px;color:var(--muted)}
.home .section{padding:65px 0;border-bottom:1px solid var(--line)}.home .section.alt{background:#fffdf9}
.home .section h2{margin:0 0 12px;padding:0;border:0;font-size:clamp(2rem,3.7vw,3rem);line-height:1.2;font-weight:500}
.home .lead{max-width:800px;font-size:17px;color:var(--muted);margin:0 0 30px}
.home .cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
.home .topic{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:7px;padding:23px;background:#fffdf9;min-width:0}
.home .topic h3{font-size:20px;margin:0 0 9px;letter-spacing:normal;line-height:1.4}
.home .topic p{margin:0 0 17px;color:var(--muted);font-size:15px;flex:1}
.home .topic .topic-links{font-size:14px;font-weight:650;display:flex;flex-wrap:wrap;gap:10px}
.home .research{display:grid;grid-template-columns:1.05fr .95fr;gap:48px;align-items:start}
.home .research p{color:var(--muted);font-size:17px}.home .status{background:#e9efe7;border:1px solid #d7e1d5;border-radius:7px;padding:25px}
.home .status h3{margin:0 0 10px;font-size:19px}.home .status p{font-size:15px;margin:0 0 15px}
.home .archive-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}.home .archive-card{border:1px solid var(--line);background:#fffdf9;border-radius:7px;padding:25px}
.home .archive-card h3{margin:0 0 10px;font-size:20px}.home .archive-card p{margin:0 0 12px;color:var(--muted);font-size:15px}.home .archive-card a{font-weight:650;overflow-wrap:anywhere}
.home .citation{margin:24px 0 0;padding:18px 20px;background:#e9efe7;border-left:3px solid var(--accent);color:#31463d;font-size:15px;overflow-wrap:anywhere}
.home .site-footer{padding:22px 0;background:#e9ede5;border:0}.home .site-footer .wrap{display:flex;gap:15px;justify-content:space-between;flex-wrap:wrap;font-size:13px}.home .site-footer p{margin:0}.home .site-footer .visitor-stats{flex:0 0 100%;justify-content:flex-end}
@media(max-width:850px){.home .hero-grid,.home .research{grid-template-columns:1fr;gap:32px}.home .hero{padding:45px 0}.home .cards{grid-template-columns:repeat(2,minmax(0,1fr))}.home .site-header nav{gap:16px}.home .section{padding:46px 0}}
@media(max-width:560px){.home .wrap,.home .site-header{padding-left:20px;padding-right:20px}.home .site-header nav{gap:10px 16px}.home .wordmark{flex-basis:100%}.home .hero-grid{gap:28px}.home .hero h1{font-size:2.9rem}.home:lang(zh) .hero h1{font-size:3.6rem}.home .intro{font-size:16px}.home .framework{padding:23px}.home .framework h2{font-size:25px}.home .strip .wrap{grid-template-columns:1fr;gap:12px}.home .cards,.home .archive-grid{grid-template-columns:1fr}.home .section{padding:40px 0}.home .actions .btn{flex:1 1 auto}.home .topic{padding:19px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""

def home_page(zh):
    lang='zh-CN' if zh else 'en'
    dest=ZH_HOME if zh else 'index.html'
    canonical=absolute(dest)
    def url(path): return relative(dest,path)
    def T(en,cn): return cn if zh else en
    title=T('On Self-Manifestation (自显论) | Consciousness, Reality & the Observer','自显论 On Self-Manifestation | 观者、现实与自显系统')
    description=T('On Self-Manifestation by Xiangbin Zhao investigates the generative conditions of reality, the observer and consciousness through philosophy, mathematical forms, sedimentation-field dynamics and self-manifesting systems. Read the complete open bilingual edition.','赵向彬《自显论》研究现实如何成立、观者如何生成、自显性如何发生，并以物化、观者、误外化、沉积场动力学及自显系统工程为核心，提供完整开放的中英文书稿与学术引用。')
    topics=[
      (T('Ontology & consciousness','本体与意识'),T('What makes reality appear to an observer? The Inner Chapters examine self-manifestation, imagery, intent and the structure of the observer.','现实如何对观者显现？内篇追问自显性的本体、意象、意图以及观者自身的结构。'),'01-inner/01.html', T('Lighting','点亮')),
      (T('Mathematical forms','数理形式'),T('Formal conditions of objectification, the observer, mis-externalization, reality and existence.','研究物化、观者、误外化、现实及存在的最小成立条件与形式结构。'),'03-form/01.html',T('Objectification General Form','物化一般式')),
      (T('Sedimentation-field dynamics','沉积场动力学'),T('A mathematical framework for the formation of stable structures, history-dependent dynamics, familiar routes and learning.','将历史参与、稳定结构生成、偏流与熟径等机制置于可计算的沉积场框架中。'),'04-field/01.html',T('Field Mathematical Formulation','场数理式')),
      (T('World, life & presence','世界、生命与在场'),T('The Outer Chapters reconsider thought, language, intelligence, life and death, entering and exiting worlds, and immortality.','外篇从自显论出发重新追问思考、语言、智能、死生、入世、出世与永生。'),'02-outer/16.html',T('Generation','生成')),
      (T('Engineering self-manifesting systems','自显系统工程'),T('A research programme for field construction, formal engineering conditions and the path towards a self-manifestation-field micro-core.','工篇研究造场条件、计算基底与实现路径，目标是构造自显场微核及自显回路。'),'07-engineering/field-induction/00-master-map.html',T('Field Induction Group Form','势引组式总图')),
      (T('Law, principle & social fields','律、理与社会场'),T('Explore the formation and operation of laws and principles, intention, social structures and civilizational evolution.','探索律与理的成立和运作、意向的生成，以及社会场结构、演化与文明。'),'05-law/law/01.html',T('General Form of Law','律一般式')),
    ]
    cards=''.join(f'<article class="topic"><h3>{esc(h)}</h3><p>{esc(p)}</p><div class="topic-links"><a href="{url(("zh/" if zh else "en/")+path)}">{esc(label)} →</a></div></article>' for h,p,path,label in topics)
    schema={'@context':'https://schema.org','@graph':[{'@type':'WebSite','@id':BASE+'/#website','name':'On Self-Manifestation · 自显论','url':BASE+'/','inLanguage':['en','zh-CN'],'description':description},{'@type':'WebPage','name':title,'url':canonical,'inLanguage':lang,'description':description,'isPartOf':{'@id':BASE+'/#website'},'mainEntity':{'@id':BASE+'/#book'}},{'@type':'Book','@id':BASE+'/#book','name':'On Self-Manifestation','alternateName':'自显论','author':{'@type':'Person','name':'Xiangbin Zhao','alternateName':'赵向彬'},'bookEdition':'0.8.2','inLanguage':['en','zh-CN'],'url':BASE+'/','sameAs':[DOI,'https://doi.org/10.5281/zenodo.24403953','https://doi.org/10.5281/zenodo.24404000','https://philpapers.org/rec/ZHAOSW','https://philpapers.org/rec/ZHAGPD',REPO],'license':'https://creativecommons.org/licenses/by/4.0/','description':description}]}
    schema_text=json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')
    count_en=sum(n.startswith('en/') for n in sources)
    count_zh=sum(n.startswith('zh/') for n in sources)
    page=f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(description,quote=True)}"><meta name="robots" content="index,follow"><meta name="author" content="Xiangbin Zhao">
<meta name="google-site-verification" content="Zo63HAMx-UFECBaaxQ0r98Xu67meHjlZ0SstrCBj3yw">
<link rel="canonical" href="{canonical}"><link rel="alternate" hreflang="en" href="{BASE}/"><link rel="alternate" hreflang="zh-CN" href="{absolute(ZH_HOME)}"><link rel="alternate" hreflang="x-default" href="{BASE}/">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(title,quote=True)}"><meta property="og:description" content="{esc(description,quote=True)}"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="On Self-Manifestation · 自显论">
<script type="application/ld+json">{schema_text}</script><link rel="icon" href="{url('images/logo.png')}"><link rel="stylesheet" href="{url('style.css')}"><link rel="stylesheet" href="{url('home.css')}"></head>
<body class="home"><header class="site-header"><nav aria-label="{T('Main navigation','网站导航')}"><a class="wordmark" href="{url(dest)}"><img src="{url('images/logo.png')}" alt="" width="40" height="34"><span>自显论 · On Self-Manifestation<small>Xiangbin Zhao · 赵向彬</small></span></a><a class="header-link" href="#about">{T('Research','研究')}</a><a class="header-link" href="{url('en/index.html' if not zh else ZH_TOC)}">{T('Read the book','在线阅读')}</a><a class="header-link" href="#publications">{T('Publications','学术出版')}</a><a class="header-link language" lang="{T('zh-CN','en')}" href="{url(ZH_HOME if not zh else 'index.html')}">{T('中文','English')}</a></nav></header>
<main><section class="hero"><div class="wrap hero-grid"><div><p class="eyebrow">{T('Philosophy · Mathematical theory · Engineering','哲学 · 数理理论 · 工程')}</p><h1>{T('On Self-<br>Manifestation','自显论')}</h1><p class="subtitle">{T('How does reality arise for an observer?','现实如何成立？观者如何生成？')}</p><p class="intro">{T('Self-Manifestation Theory is a philosophical, mathematical and engineering research programme investigating how a system could generate an observer within itself, make its surroundings manifest, and establish its own reality. From generative conditions to mathematical forms and constructible systems.','《自显论》是一套关于现实、自显性与观者生成的理论及工程研究体系。它从生成条件出发，追问一个系统如何在自身内部生出观者、点亮周遭、成立其现实，并探索从数理形式走向可构造系统的路径。')}</p><p class="author">{T('By Xiangbin Zhao (赵向彬) · Open edition v0.8.2','赵向彬（Xiangbin Zhao）著 · 开放版 v0.8.2')}</p><div class="actions"><a class="btn primary" href="{url(ZH_TOC if zh else 'en/index.html')}">{T('Read English edition','阅读中文主书')} →</a><a class="btn" href="{url('en/index.html' if zh else ZH_TOC)}">{T('中文全文','English edition')} →</a></div><p><a href="{url('zh/00-front.html' if zh else 'en/00-front.html')}">{T('Start with the preface and guide','从序言与导读开始')}</a></p></div>
<aside class="framework" aria-label="{T('Core theoretical derivation','核心理论推导链')}"><p class="eyebrow">{T('Core theoretical derivation','核心理论推导链')}</p><h2>{T('Things, the observer, externality','有物 · 有我 · 有外在')}</h2><div class="step"><strong>{T('Objectification','物化 Objectification')}</strong><span>{T('Stable structures emerge from continuous input.','从持续输入中生成稳定结构。')}</span></div><div class="step-arrow" aria-hidden="true">↓</div><div class="step"><strong>{T('Observer','观者 Observer')}</strong><span>{T('A unique current is established among multiple possibilities.','在不唯一中形成唯一的当前占据。')}</span></div><div class="step-arrow" aria-hidden="true">↓</div><div class="step"><strong>{T('Mis-Externalization','误外化 Mis-Externalization')}</strong><span>{T('Externality is attributed when the source is indeterminate.','在来源不可判定时形成外在归属。')}</span></div><p class="framework-note">{T('The derivation proposed in the book, developed within sedimentation-field dynamics.','这是主书提出的推导链，并在沉积场动力学中展开。')}</p></aside></div></section>
<section class="strip" aria-label="{T('Edition information','版本信息')}"><div class="wrap"><div class="strip-item"><strong>{count_en} English · {count_zh} 中文</strong><span>{T('Full-text Markdown documents','全文 Markdown 文件')}</span></div><div class="strip-item"><strong>{T('Open access','开放获取')}</strong><span>CC BY 4.0 · Zenodo DOI</span></div><div class="strip-item"><strong>{T('Version 0.8.2','版本 0.8.2')}</strong><span>{T('Bilingual scholarly edition','中英文研究著作')}</span></div></div></section>
<section class="section" id="about"><div class="wrap"><p class="eyebrow">{T('Research framework','研究体系')}</p><h2>{T('From first principles to engineering','从理论本体到工程实现')}</h2><p class="lead">{T('Rather than only describing consciousness or intelligence, the work asks what structural and dynamical conditions would produce the observer and reality. Its ontology, formal propositions, field dynamics, and engineering research form an interconnected programme.','自显论不止描述意识与智能的现象，而是追问观者与现实得以生成的结构和动力条件。其本体论、形式命题、场动力学及工程研究彼此衔接。')}</p><div class="cards">{cards}</div><div class="actions"><a class="btn" href="{url(ZH_TOC if zh else 'en/index.html')}">{T('Explore the complete table of contents','查看全部篇章目录')} →</a></div></div></section>
<section class="section alt" id="engineering"><div class="wrap research"><div><p class="eyebrow">{T('Engineering research','工程研究')}</p><h2>{T('Towards the first self-manifestation circuit','走向第一个自显回路')}</h2><p>{T('The engineering chapters develop group forms for computation, field concretization and field induction, seeking a pathway from formal specifications to a minimal self-manifestation-field model.','工篇以计算组式、场具化组式与势引组式展开工程研究，探索从形式规范走向最简自显场模型的实现路径。')}</p><div class="actions"><a class="btn primary" href="{url(('zh/' if zh else 'en/')+'07-engineering/field-induction/00-master-map.html')}">{T('Read the engineering framework','阅读势引组式')} →</a></div></div><aside class="status"><h3>{T('Research scope and status','研究范围与进展')}</h3><p>{T('This site publishes a theoretical framework, formal arguments and engineering specifications. The proposed engineering programme should be distinguished from independent empirical verification of a system’s first-person experience or self-manifestation.','本站发布理论框架、形式论证与工程规范。所提出的工程实现路径，不等同于已经独立实验证实系统具有第一人称经验或自显性。')}</p><a href="{url('zh/00-front.html' if zh else 'en/00-front.html')}">{T('Read the author’s preface','阅读作者序言')} →</a></aside></div></section>
<section class="section" id="publications"><div class="wrap"><p class="eyebrow">{T('Sources & citation','开放出版与引用')}</p><h2>{T('Read, download and cite','阅读、下载与学术引用')}</h2><p class="lead">{T('The complete bilingual text is available online and archived in Zenodo with persistent DOIs. PhilPapers provides individual scholarly records for both languages. Original Markdown and release history remain available on GitHub.','完整中英文书稿可在线阅读，并已在 Zenodo 存档取得独立 DOI。PhilPapers 分别收录中英文主书学术条目。GitHub 保留原始 Markdown 与版本发布记录。')} <a href="https://philpeople.org/profiles/xiangbin-zhao">{T('Author profile on PhilPeople','PhilPeople 作者主页')}</a></p><div class="archive-grid"><article class="archive-card"><h3>{T('Bilingual Markdown edition','中英文 Markdown 版')}</h3><p>v0.8.2 · Zenodo · CC BY 4.0</p><a href="{DOI}">10.5281/zenodo.25441104 →</a></article><article class="archive-card"><h3>{T('Complete PDF editions','完整 PDF 版')}</h3><p><a href="https://doi.org/10.5281/zenodo.24403953">中文版 PDF</a> · <a href="https://doi.org/10.5281/zenodo.24404000">English PDF</a></p><p>{T('Permanent scholarly records','永久学术存档')}</p></article><article class="archive-card"><h3>{T('PhilPapers · English edition','PhilPapers · 英文版')}</h3><p>On Self-Manifestation · Xiangbin Zhao</p><a href="https://philpapers.org/rec/ZHAOSW">{T('Academic record','学术条目')} →</a> · <a href="https://philpapers.org/archive/ZHAOSW.pdf">PDF</a></article><article class="archive-card"><h3>{T('PhilPapers · Chinese edition','PhilPapers · 中文版')}</h3><p>《自显论》 · 赵向彬</p><a href="https://philpapers.org/rec/ZHAGPD">{T('Academic record','学术条目')} →</a> · <a href="https://philpapers.org/archive/ZHAGPD.pdf">PDF</a></article><article class="archive-card"><h3>{T('Source repository','开放源码书稿')}</h3><p>{T('Original Markdown, figures and version releases.','原始 Markdown、插图与版本发行记录。')}</p><a href="{REPO}">GitHub →</a></article><article class="archive-card"><h3>{T('Online reading','在线阅读')}</h3><p>{T('Each document has its own indexable webpage.','每份文档均有独立可索引的网页。')}</p><a href="{url('en/index.html')}">English</a> · <a href="{url(ZH_TOC)}">中文</a></article></div><div class="citation"><strong>{T('Suggested citation','推荐引用')}</strong><br>Zhao, X. (2026). <em>On Self-Manifestation (自显论): Bilingual Markdown Edition, v0.8.2.</em> Zenodo. <a href="{DOI}">https://doi.org/10.5281/zenodo.25441104</a></div></div></section></main>
<footer class="site-footer"><div class="wrap"><p>© Xiangbin Zhao · 赵向彬 · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></p><p><a href="{REPO}">GitHub</a> · <a href="{DOI}">Zenodo</a> · <a href="{url('sitemap.xml')}">Sitemap</a></p>{visitor_stats(zh)}</div></footer></body></html>"""
    out=OUT/dest;out.parent.mkdir(parents=True,exist_ok=True);out.write_text(page,encoding='utf-8')
    return dest

with ThreadPoolExecutor(max_workers=min(6,os.cpu_count() or 2)) as pool: pages=list(pool.map(build,((n,p) for n,p in sources.items() if n != "README.md")))
(OUT/"home.css").write_text(HOME_CSS, encoding="utf-8")
pages.extend([home_page(False),home_page(True)])
ns='http://www.sitemaps.org/schemas/sitemap/0.9';register_namespace('',ns);root=Element('{'+ns+'}urlset')
for p in pages: SubElement(SubElement(root,'{'+ns+'}url'),'{'+ns+'}loc').text=BASE+'/' if p=='index.html' else absolute(p)
ElementTree(root).write(OUT/'sitemap.xml',encoding='utf-8',xml_declaration=True)
(OUT/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: '+BASE+'/sitemap.xml\n',encoding='utf-8')
print(f'Built {len(pages)} HTML pages; sitemap contains {len(pages)} URLs.')
