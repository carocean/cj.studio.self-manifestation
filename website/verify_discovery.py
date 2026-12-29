#!/usr/bin/env python3
"""Regression gate for theory discovery; verify actual generated HTML and public indexes."""
import json
import re
import sys
import html
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from xml.etree import ElementTree as ET

OUT = Path(sys.argv[1]).resolve()
BASE = (sys.argv[2] if len(sys.argv) > 2 else 'https://carocean.github.io').rstrip('/') + '/'
NS = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

def require(ok, why):
    if not ok:
        raise ValueError(why)

def load(name):
    return json.loads((OUT/name).read_text(encoding='utf-8'))

def local_path(url):
    u = urlsplit(url)
    require(url.startswith(BASE) and not u.query, 'Not a canonical public URL: ' + url)
    path = unquote(urlsplit(BASE).path)
    relative = unquote(u.path)[len(path):]
    return OUT/(relative+'index.html' if relative.endswith('/') or not relative else relative)

class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()
        self.canonical = []
        self.alternates = {}
        self.schemas = []
        self.lang = None
        self.script = None
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if 'id' in attrs:
            self.ids.add(attrs['id'])
        if tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        if tag == 'html':
            self.lang = attrs.get('lang')
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.canonical.append(attrs['href'])
        if tag == 'link' and attrs.get('rel') == 'alternate':
            self.alternates[attrs['hreflang']] = attrs['href']
        if tag == 'script' and attrs.get('type') == 'application/ld+json':
            self.script = []

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)

    def handle_endtag(self, tag):
        if tag == 'script' and self.script is not None:
            self.schemas.append(json.loads(''.join(self.script)))
            self.script = None

cache = {}
def page(url):
    p = local_path(url)
    require(p.is_file(), f'Broken generated URL: {url}')
    if p not in cache:
        cache[p] = Page(p)
    parsed = cache[p]
    require(parsed.canonical == [url.split('#')[0]], 'Canonical mismatch: ' + url)
    fragment = urlsplit(url).fragment
    if fragment:
        require(unquote(fragment) in parsed.ids, 'Broken section anchor: ' + url)
    return parsed

def has_link(parsed, source, destination):
    return destination in {urljoin(source, x) for x in parsed.links}

index, glossary, status = map(load, ('theory-index.json','glossary.json','research-status.json'))
editions = index['editions']
require(set(editions) == {'zh-CN','en'}, 'Missing edition')
require(index['identity'] == glossary['identity'] == status['identity'], 'Conflicting identities')
require(index['identity']['official_website'] == BASE, 'Wrong site identity')
require(index['identity']['names']=={'zh-CN':'自显论','en':'On Self-Manifestation'}, 'Exact bilingual names missing')
require(all(index['identity']['definitions'][lang] for lang in editions), 'Missing bilingual theory definitions')
homes={'en':BASE,'zh-CN':BASE+('zh/' if BASE=='https://carocean.github.io/' else 'zh/home.html')}
require(index['identity']['official_homepages']==homes, 'Missing bilingual official homepage identity')
# Ensure the approved public identity is indexed consistently and uses a crawlable square favicon.
logo_url=BASE+'images/logo.png'
require(index['identity']['logo'] == logo_url and index['identity']['logo_svg'] == BASE+'images/logo.svg', 'Wrong brand identity')
png=(OUT/'images/logo.png').read_bytes()
require(png[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(png[16:20],'big')==192 and int.from_bytes(png[20:24],'big')==192,'Invalid website icon size or format')
require((OUT/'images/logo.svg').is_file(), 'Missing official vector emblem')
require(logo_url in (OUT/'llms.txt').read_text(encoding='utf-8'),'Missing brand URL in machine-readable navigation')
for home_url in (BASE, BASE+('zh/' if BASE=='https://carocean.github.io/' else 'zh/home.html')):
    graph=page(home_url).schemas[0]['@graph']
    research=next(n for n in graph if n.get('@type')=='ResearchProject')
    website=next(n for n in graph if n.get('@type')=='WebSite')
    require(research['logo']['url']==logo_url and research['logo']['width']==research['logo']['height']==192,'Missing research-project logo metadata')
    require(website['image']['@id']==research['logo']['@id'],'Unlinked website identity image')
    require({n['@id'] for n in website['about']}=={BASE+'#book',BASE+'#research'}, 'Website not connected to the book and research project')
    require(website['publisher']['@id']==BASE+'#author' and research['founder']['@id']==BASE+'#author', 'Inconsistent website authorship')
    require({'自显论','On Self-Manifestation'}.issubset(website['alternateName']) and {'自显论','On Self-Manifestation'}.issubset(research['alternateName']), 'Missing exact bilingual brand aliases')
sitemap_root=ET.parse(OUT/'sitemap.xml')
sitemap = {a.text for a in sitemap_root.findall('s:url/s:loc',NS)}
if BASE=='https://carocean.github.io/':
    core=ET.parse(OUT/'sitemap-core.xml')
    entries={e.find('s:loc',NS).text:ET.tostring(e) for e in sitemap_root.findall('s:url',NS)}
    core_entries={e.find('s:loc',NS).text:ET.tostring(e) for e in core.findall('s:url',NS)}
    expected=set(homes.values())|{ed['overview_url'] for ed in editions.values()}
    require(set(core_entries)==expected and len(core.findall('s:url',NS))==4,'Unexpected core sitemap URLs')
    require(all(core_entries[url]==entries[url] for url in expected),'Core sitemap differs from canonical entries')
    require('Sitemap: '+BASE+'sitemap-core.xml' in (OUT/'robots.txt').read_text(),'Core sitemap missing in robots')
    print('Core sitemap verified: four canonical bilingual entry pages with reciprocal language links.')
# Validate metadata on every public canonical URL, not only portal and glossary pages.
titles, descriptions = {}, {}
for url in sorted(sitemap):
    markup = local_path(url).read_text(encoding='utf-8').split('</head>', 1)[0]
    require(markup.count(f'<link rel="icon" type="image/png" sizes="192x192" href="{logo_url}">')==1, 'Missing or duplicate site icon: '+url)
    require(markup.count(f'<link rel="apple-touch-icon" sizes="192x192" href="{logo_url}">')==1, 'Missing touch icon: '+url)
    fields = {
        'title': re.search(r'<title>(.*?)</title>', markup, re.S),
        'description': re.search(r'<meta name="description" content="([^"]*)"', markup),
        'robots': re.search(r'<meta name="robots" content="([^"]*)"', markup),
    }
    require(all(match and match.group(1).strip() for match in fields.values()), 'Missing SEO metadata: ' + url)
    require('noindex' not in fields['robots'].group(1).lower(), 'Canonical page disallows indexing: ' + url)
    for key, seen in (('title', titles), ('description', descriptions)):
        value = html.unescape(fields[key].group(1)).strip()
        require(value not in seen, f'Duplicate {key}: {seen.get(value)} and {url}')
        seen[value] = url
    page(url)
print(f'SEO metadata verified: {len(sitemap)} unique titles and descriptions; canonical URLs indexable.')
all_catalogued = set()
for lang, ed in editions.items():
    zh = lang == 'zh-CN'
    overview = ed['overview_url']
    home = BASE+('zh/' if zh and BASE=='https://carocean.github.io/' else 'zh/home.html' if zh else '')
    o = page(overview)
    toc = page(ed['contents_url'])
    require(o.lang == lang, 'Wrong overview language: ' + lang)
    require(o.alternates == {k:v['overview_url'] for k,v in editions.items()}, 'Missing reciprocal overview alternates')
    require(overview in sitemap, 'Overview missing in sitemap')
    require(has_link(page(home), home, overview), 'Homepage missing overview entry')
    require(has_link(o, overview, ed['contents_url']), 'Overview missing contents entry')
    for dest in list(homes.values())+[editions['en' if zh else 'zh-CN']['overview_url']]:
        require(has_link(o,overview,dest),'Overview missing explicit bilingual official entry: '+dest)
    foundation_paths=('04-field/01.html','04-field/04.html','07-engineering/computation/00-master-map.html','07-engineering/field-concretization/00-master-map.html','07-engineering/field-induction/00-master-map.html')
    for path in foundation_paths:
        dest=BASE+('zh/' if zh else 'en/')+path
        require(has_link(o,overview,dest) and dest in o.schemas[0]['citation'], 'Missing primary mathematical/engineering citation: '+dest)
        require(page(dest).lang==lang, 'Incorrect primary citation language')
    require(o.schemas[0]['mainEntity']['@id'] == BASE+'#book', 'Wrong book identity on overview')
    brand=index['identity']['names'][lang]
    require(titles and re.search(r'<title>'+re.escape(brand),local_path(home).read_text()),'Homepage title does not begin with exact name')
    overview_html=local_path(overview).read_text()
    require(re.search(r'<title>'+re.escape(brand),overview_html),'Overview title does not begin with exact name')
    require(re.search(r'<h1[^>]*>'+re.escape(brand),overview_html),'Overview heading does not begin with exact name')
    require(o.schemas[0]['description']==index['identity']['definitions'][lang], 'Inconsistent theory definition')
    require(o.schemas[0]['about'][0]['@id']==BASE+'#research', 'Overview missing research entity')
    for href in o.links:
        url = urljoin(overview, href)
        if url.startswith(ed['contents_url']+'#') or url.startswith(editions['zh-CN']['contents_url']+'#'):
            page(url)

    require(len(ed['sections']) == ed['section_count'], 'Section count mismatch')
    count = 0
    for section in ed['sections']:
        # Every section link points to the real directory anchor; every chapter
        # points back to the overview/section, including the whole book corpus.
        section_url = overview+'#'+section['id']
        page(section_url)
        require(section['name'] and section['description'], 'Missing section name or role')
        toc_anchor = ed['contents_url']+'#'+section['name'].lower().replace(' ','-')
        page(toc_anchor)
        entries = section['chapters'] + [r for g in section['groups'] for r in g['chapters']]
        require(set(section['ordered_chapter_urls']) == {r['url'] for r in entries} and len(entries)==len(section['ordered_chapter_urls']), 'Lost or duplicated chapter order')
        for row in entries:
            url = row['url']
            require(url not in all_catalogued and url in sitemap, 'Duplicate or unlisted chapter: '+url)
            all_catalogued.add(url)
            ch = page(url)
            require(ch.lang == lang,'Wrong chapter language: '+url)
            require(has_link(ch,url,overview) and has_link(ch,url,section_url) and has_link(ch,url,ed['contents_url']), 'Chapter cannot navigate back to whole theory: '+url)
            require(ch.schemas[0]['isPartOf']['@id']==BASE+'#book','Chapter has inconsistent book identity: '+url)
            require(has_link(toc,ed['contents_url'],url),'Chapter missing in actual contents HTML: '+url)
            count += 1
    require(count == ed['catalog_chapter_count'], 'Catalog count mismatch')
    for entry in ed['front_matter']:
        require(has_link(o,overview,entry['url']) and page(entry['url']).lang==lang, 'Broken front matter path')
    for file in ('llms.txt','theory-index.json','glossary.json','research-status.json'):
        require(has_link(o,overview,BASE+file), 'Overview missing machine-readable file '+file)
    for record in status['languages'][lang]['records']:
        require(record['url'] in sitemap and page(record['url']).lang == lang, 'News URL is not a public article')
        require(record['summary'] and record['title'], 'Missing public news summary')
        if record.get('micro_core_assessment')=='confirmed':
            assessment_html=local_path(record['url']).read_text(encoding='utf-8')
            require(record['category']=='development' and 'data-assessment="confirmed"' in assessment_html and 'observation_domain_estimate_percent' not in record and record['attention_criteria_met']==record['attention_criteria_total']==4 and record['overall_percent'] is None and record['current_stage']=='field_growth' and record['next_milestone']=='self_manifestation_field_complete' and assessment_html.count('data-milestone="done"')==3 and '<progress ' not in assessment_html, 'Invalid micro-core review status')
        elif record['category']=='development':
            value=record['observation_domain_estimate_percent']
            require(isinstance(value,int) and 0<=value<=100 and f'value="{value}"' in local_path(record['url']).read_text(encoding='utf-8'), 'Status estimate does not match public progress dashboard')
        else:
            require('observation_domain_estimate_percent' not in record, 'General news has an R&D progress estimate')
        if 'news_kind' in record:
            require(record['category']=='news' and record['news_kind']=='milestone_preview', 'Invalid milestone classification')
            require('data-news-kind="milestone_preview"' in local_path(record['url']).read_text(encoding='utf-8'), 'Milestone classification not present in public article')
    latest = status['languages'][lang]['latest_development']
    first_rd = next((r for r in status['languages'][lang]['records'] if r['category']=='development'),None)
    require(latest and first_rd and latest['date']==first_rd['date'] and latest['url']==first_rd['url'], 'Latest public development does not match archive order')
    require(has_link(o,overview,latest['url']), 'Overview not linked to latest actual public development')
    preview=status['languages'][lang]['latest_milestone_preview']
    first_preview=next((r for r in status['languages'][lang]['records'] if r.get('news_kind')=='milestone_preview'),None)
    require(preview==first_preview and preview is not None, 'Latest public milestone preview does not match archive order')
    require(preview['url']!=latest['url'] and has_link(o,overview,preview['url']), 'Overview not linked to separate milestone preview')
    require(preview['url'] in (OUT/'llms.txt').read_text(encoding='utf-8'), 'Milestone preview missing from machine-readable navigation')
    print(f'{lang}: {count} catalog entries, {len(ed["sections"])} sections, overview, identity, return paths and public R&D link verified')
for item in index['additional_published_pages']:
    require(item['url'] not in all_catalogued and item['url'] in sitemap, 'Auxiliary page not published')
    page(item['url'])
for term in glossary['terms']:
    require(set(term['primary_source'])==set(editions), 'Missing term source')
    for lang, url in term['primary_source'].items():
        require(url in all_catalogued and page(url).lang==lang, 'Glossary source not catalogued')
llms=(OUT/'llms.txt').read_text(encoding='utf-8')
require(all(v in llms for v in index['identity']['definitions'].values()),'Missing bilingual definitions in llms.txt')
for link in re.findall(r'\]\((https://[^)]+)\)',llms):
    if link.startswith(BASE):
        require(local_path(link).is_file(), 'llms.txt has broken public URL '+link)
for lang in editions:
    require(editions[lang]['overview_url'] in llms, 'llms.txt lacks bilingual overview')
print(f'Discovery verification passed: {len(all_catalogued)} chapters, {len(glossary["terms"])} bilingual term notes, {len(sitemap)} canonical pages.')
