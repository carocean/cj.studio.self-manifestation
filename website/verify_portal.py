#!/usr/bin/env python3
"""Check bilingual actual generated portal. --browser adds Chromium viewport and interaction checks."""
import argparse,json,mimetypes,re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote,unquote,urljoin,urlsplit

class Page(HTMLParser):
    def __init__(self,path):
        super().__init__(convert_charrefs=True)
        self.path=path;self.markup=path.read_text(encoding='utf-8');self.ids=[];self.links=[];self.meta=[];self.canonical=[];self.alternates=[];self.schemas=[];self.ld=None;self.cards=[];self.announcements=[];self.section_ids=[]
        self.films=[];self.film_homes=[];self.film_explore=[];self.players=[]
        self.feed(self.markup);self.close()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);classes=a.get('class','').split()
        if 'id' in a:self.ids.append(a['id'])
        if tag=='a' and 'href' in a:
            self.links.append(a['href'])
            if 'data-s1-film' in a:self.films.append(a)
            if 'data-announcement-item' in a:self.announcements.append((a['href'],'hidden' in a))
            if 's1-return' in classes:self.film_homes.append(a['href'])
        if tag=='iframe' and 'cjm3-youtube' in classes:self.players.append(a)
        if tag=='video' and 'data-explore' in a:self.film_explore.append(a['data-explore'])
        if tag=='section' and 'id' in a:self.section_ids.append(a['id'])
        if tag=='meta':self.meta.append(a)
        if tag=='link' and a.get('rel')=='canonical':self.canonical.append(a['href'])
        if tag=='link' and a.get('rel')=='alternate':self.alternates.append((a['hreflang'],a['href']))
        if tag=='script' and a.get('type')=='application/ld+json':self.ld=[]
        if tag=='article' and 'editorial-card' in classes:self.cards.append((a['id'],a['data-category']))
    def handle_data(self,data):
        if self.ld is not None:self.ld.append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.ld is not None:self.schemas.append(json.loads(''.join(self.ld)));self.ld=None

def require(ok,msg):
    if not ok:raise AssertionError(msg)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path);parser.add_argument('--base',default='https://carocean.github.io')
    parser.add_argument('--baseline',type=Path);parser.add_argument('--chromium')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--browser',action='store_true',help='Portal checks plus offline isolation player tests')
    mode.add_argument('--isolation-only',action='store_true',help='Only offline player tests against generated files in OUT')
    mode.add_argument('--isolation-live',action='store_true',help='Only live playback at --base (OUT unused, network required)')
    parser.add_argument('--screenshots',type=Path,default=Path('portal-screenshots'))
    args=parser.parse_args();root=args.out.resolve();base=args.base.rstrip('/')+'/'
    def local(url):
        require(url.startswith(base),f'Not an internal generated path: {url}')
        rel=unquote(urlsplit(url).path[len(urlsplit(base).path):])
        return root/(rel+'index.html' if not rel or rel.endswith('/') else rel)
    def handle(route):
        url=route.request.url
        if not url.startswith(base):return route.abort()
        p=local(url).resolve()
        if p.is_relative_to(root) and p.is_file():
            return route.fulfill(path=str(p),content_type=mimetypes.guess_type(p)[0] or 'application/octet-stream')
        return route.abort()
    def launch(pw):
        opt={'args':['--no-sandbox']}
        if args.chromium:opt['executable_path']=args.chromium
        return pw.chromium.launch(**opt)

    if args.isolation_only or args.isolation_live:
        from playwright.sync_api import sync_playwright
        from verify_isolation import verify
        with sync_playwright() as pw:
            with launch(pw) as browser:
                verify(browser,base,None if args.isolation_live else handle)
        return

    status_path=root/'research-status.json'
    status=json.loads(status_path.read_text())['languages'] if status_path.exists() else json.loads((root/'research-status-preview.json').read_text())
    checked=[]
    for lang,prefix in [('en',''),('zh-CN','zh/')]:
        home=base+('zh/home.html' if prefix and base!='https://carocean.github.io/' else prefix)
        records=status[lang]['records'];latest=status[lang]['latest_development']
        paths=[home,*[base+prefix+x for x in ('news.html','news-general.html','news-development.html','research-theory.html','research-engineering.html','overview.html')],*[r['url'] for r in records]]
        pages={u:Page(local(u)) for u in paths}
        guidance=base+('zh/' if prefix else 'en/')+'07-engineering/field-guidance/'
        for url, section, chapters in [(home,'findings',('00-master-map','01','02','03','05','07','17','18','20','26','28','29','30','36','51','52','53','54')),
                                       (home,'evidence',('54',)),(base+prefix+'research-engineering.html','evidence',('54',))]:
            block=pages[url].markup.split('id="'+section+'"',1)[-1].split('</section>',1)[0]
            links={urljoin(url,x) for x in re.findall(r'href="([^"]+)"',block)}
            for chapter in chapters:
                target=guidance+chapter+'.html'
                require(target in links and local(target).is_file(),f'Missing {target} in {url}#{section}')
            if section=='evidence':
                require(all(n in block for n in ('395','198','197')),f'Field Guidance inventory missing on {url}')
                pack=base+'downloads/field-guidance-v1.0-'+('zh' if prefix else 'en')+'.zip'
                require(pack in links and local(pack).is_file(),f'Missing ZIP on {url}')
                chapter_url=guidance+'54.html'
                resource_page=Page(local(chapter_url))
                for anchor in ('primary-evidence','reproduce'):
                    require(chapter_url+'#'+anchor in links and anchor in resource_page.ids, f'Missing {anchor} on {url}')
                require(all(f'fg-{i:03}' in resource_page.ids for i in range(1,396)), 'Incomplete resource anchors')
        # The current roadmap and the dated archive use different snapshots.
        if latest and latest.get('version') in ('v1.22','v1.23','v1.24') and latest.get('micro_core_assessment')=='confirmed':
            zh=lang=='zh-CN'
            forms=['计算组式','场具化组式','势引组式','场引组式'] if zh else ['Computation','Field-Concretization','Field-Induction','Field Guidance']
            article=pages[latest['url']].markup
            tasks=re.findall(r'<span class="tree-task-name">(.*?)</span>',article)
            old=next(row for row in records if row['url'].endswith('2026-12-20-cjm3-v111.html'))
            previous=re.findall(r'<span class="tree-task-name">(.*?)</span>',pages[old['url']].markup)
            require(len(previous)==24 and tasks==previous[:3]+[('场引组式' if zh else 'Field Guidance Group Form')]+previous[3:],f'Public plan items changed: {lang}')
            require(latest['current_stage']=='field_growth' and latest['next_milestone']=='self_manifestation_field_complete' and latest['overall_percent'] is None,f'Wrong current milestone: {lang}')
            for url in [home,base+prefix+'research-engineering.html',base+prefix+'overview.html']:
                markup=pages[url].markup
                if not url.endswith('/overview.html'):
                    roadmap=markup.split('<ol class="roadmap-list">',1)[1].split('</ol>',1)[0]
                    rows=roadmap.split('</li>')[:-1]
                    require(len(rows)==5 and [i for i,row in enumerate(rows) if 'roadmap-active' in row]==[3],f'Wrong active stage: {url}')
                    require(('微核成' if zh else 'Micro-core complete') in rows[2] and ('自显场成' if zh else 'Self-manifestation field complete') in rows[3],f'Milestone mismatch: {url}')
                    markup=rows[0]
                require(all(form in markup for form in forms),f'Missing engineering foundation: {url}')
            for topic in ('research-theory.html','research-engineering.html'):
                url=base+prefix+topic
                doc=pages[url]
                for key in ('computation','field-concretization','field-induction','field-guidance'):
                    target=base+('zh/' if zh else 'en/')+'07-engineering/'+key+'/00-master-map.html'
                    require(target in {urljoin(url,x) for x in doc.links} and local(target).is_file(),f'Broken foundation link {key}: {url}')
            for url in (home,base+prefix+'research-theory.html',base+prefix+'research-engineering.html',base+prefix+'overview.html',latest['url']):
                for stale in ('three foundational groups of forms','三大工程理论基础组式','proposed micro-core','微核整体待核定','微核整体核查中','微核整体是否已成','overall micro-core assessment is pending'):
                    require(stale not in pages[url].markup,f'Stale current status {stale}: {url}')
            print(f'{lang}: checked four master maps on both topic pages and current milestone wording')
            print(f'{lang}: 4 engineering foundations, 25 plan items, 3 milestones complete, stage 4 active')
        for u,p in pages.items():
            require(p.canonical==[u],f'Canonical mismatch {u}')
            require(len(set(p.ids))==len(p.ids),f'Duplicate IDs {u}')
            require('portal-v19.css?v=19.5' in p.markup and 'portal-v19.js?v=19.3' in p.markup,f'Portal assets not included {u}')
            require(p.markup.count('class="portal-menu"')==1,f'Missing or duplicate responsive navigation {u}')
            for group in ('portal-navlinks','portal-menu-panel'):
                block=re.search(r'<div class="'+group+r'">(.*?)</div>',p.markup,re.S)
                require(block,f'Missing {group} {u}')
                targets=[urljoin(u,v) for v in re.findall(r'<a [^>]*href="([^"]+)"',block[1])]
                require(len(targets)==9 and targets[-1]==base+prefix+'downloads.html',f'Expected Downloads as ninth item of {group} {u}')
            switch=re.findall(r'<a class="header-link language"[^>]*>(.*?)</a>',p.markup,re.S)
            require(switch==(['中文'] if lang=='en' else ['English']),f'Language selector must display only the destination language: {u}')
            if args.baseline:
                old=Page(args.baseline.resolve()/p.path.relative_to(root))
                require((p.meta,p.canonical,p.alternates,p.schemas)==(old.meta,old.canonical,old.alternates,old.schemas),f'SEO changed: {u}')
                # In home, moved content and new cards must not remove a pre-existing link.
                oldlinks={urljoin(u,x) for x in old.links};newlinks={urljoin(u,x) for x in p.links}
                require(oldlinks<=newlinks,f'Missing original links {u}: {oldlinks-newlinks}')
            checked.append(u)
        h=pages[home]
        require(len(h.films)==1 and 'data-s1-viewer' not in h.markup,f'Expected one S1 film and no 3D viewer: {home}')
        caption='S1 · 场与自显体概念艺术图' if lang=='zh-CN' else 'S1 · Field and Self-Manifesting Being (Concept art)'
        require(f'<figcaption>{caption}</figcaption>' in h.markup,f'Wrong S1 artwork caption: {home}')
        film=h.films[0]
        share_url=base+'images/website/s1/'+lang[:2]+'.htm'
        player=Page(local(share_url))
        overview=base+prefix+'overview.html'
        require([urljoin(share_url,x) for x in player.film_homes]==[home],f'Wrong S1 homepage: {share_url}')
        require(urljoin(home,film.get('data-explore',''))==overview and
                [urljoin(share_url,x) for x in player.film_explore]==[overview] and local(overview).is_file(),
                f'Wrong S1 end screen destination: {share_url}')
        require(film.get('data-share-url')==share_url and player.canonical==[share_url],f'Wrong S1 share link: {home}')
        tags={m.get('property',m.get('name')):m.get('content') for m in player.meta}
        require(tags.get('og:url')==share_url and 'data-share ' in player.markup,f'Missing S1 share target: {share_url}')
        for field,key in [('title','title'),('text','description')]:
            value=film.get('data-share-'+field)
            require(value and value==tags.get('og:'+key)==tags.get('twitter:'+key),f'Wrong S1 share {key}: {home}')
        cover=tags.get('og:image')
        require(cover and cover==tags.get('twitter:image') and local(cover).is_file() and
                tags.get('og:image:width')=='1200' and 'poster="birthday.jpg"' in player.markup and
                (local(share_url).parent/'birthday.jpg').is_file(),f'Missing S1 film cover: {share_url}')
        for src,suffix in zip((film['href'],film.get('data-hd','')),('.mp4','-hd.mp4')):
            url=urljoin(home,src)
            expected=base+'images/website/s1/birthday-'+lang[:2]+suffix
            require(url==expected and local(url).is_file(),f'Incorrect or missing S1 film for {home}: {url}')
        require(h.section_ids[:2]==['updates','engineering'],f'Latest updates and engineering are not first after hero: {home}')
        def card_id(row):
            return 'news-isolation' if row['category']=='isolation' else 'news-'+row['url'].split('/')[-1].removesuffix('.html')
        require(h.cards and h.cards[0][0]==card_id(records[0]),f'Wrong lead story {home}')
        for kind in set(r['category'] for r in records):
            require(any(c==kind for _,c in h.cards),f'Latest category absent {kind} {home}')
        # Author's permanent editorial priority: newest R&D leads, even if news is newer.
        news=next((row for row in records if row['category']=='news'),None)
        tests=[row for row in records if row['category']=='isolation']
        require(len(tests)==1 and tests[0]['url']==base+prefix+'news-isolation.html','Missing isolation test publication')
        ordered=[row for row in (latest,tests[0],news) if row is not None]
        expected_announcements=[(row['url'],i!=0) for i,row in enumerate(ordered)]
        require(h.announcements==expected_announcements,f'R&D must be the default announcement; isolation and general news must remain accessible: {home}')
        for path,kind in [('news.html',None),('news-general.html','news'),('news-development.html','development')]:
            p=pages[base+prefix+path]
            selected=[r for r in records if kind is None or r['category']==kind]
            expected=[(card_id(r),r['category']) for r in selected]
            require(p.cards==expected,f'Wrong archive membership/order {p.path}')
        for r in records:
            p=pages[r['url']]
            if r['category']=='isolation':
                for u in (home,base+prefix+'news.html'):
                    card=re.search(r'<article [^>]*data-category="isolation"[^>]*>.*?</article>',pages[u].markup,re.S)
                    require(card and all(value in card[0] for value in (r['title'],r['date'],r['url'],r['summary'],'56:56','28','8','/cover.jpg','/report.html')),f'Incomplete isolation card: {u}')
                require('class="news-progress"' not in p.markup and 'id="isolation-video"' in p.markup,'Invalid isolation page')
            elif r.get('micro_core_assessment')=='confirmed':
                require('data-assessment="confirmed"' in p.markup and p.markup.count('data-milestone=')==5 and p.markup.count('data-milestone="done"')==3 and '<progress ' not in p.markup, 'Missing assessment')
                if r['version']=='v1.24':
                    require(not p.players and 'class="model-update"' in p.markup and p.markup.count('<dt>')==4, f'Expected the four-part model update: {p.path}')
                    require('class="cjm-history"' in p.markup and 'class="key"><b>v1.24</b>' in p.markup and p.markup.count('class="item"')==25, f'Incomplete model history: {p.path}')
                    continue
                video_id={'v1.22':'sQ7EXibByeA','v1.23':'bfp1xF4BzHo'}[r['version']]
                origin=quote(urlsplit(base)._replace(path='',query='',fragment='').geturl(),safe='')
                expected_src=f'https://www.youtube-nocookie.com/embed/{video_id}?enablejsapi=1&playsinline=1&rel=0&origin={origin}'
                require(len(p.players)==1 and p.players[0].get('src')==expected_src and 'hidden' in p.players[0] and 'autoplay' in p.players[0].get('allow',''),f'Incorrect standby player: {p.path}')
                poster='cjm3-'+r['version'].replace('.','')+'-live.jpg'
                duration={'v1.22':'1:31','v1.23':'0:46'}[r['version']]
                require(p.links.count('https://www.youtube.com/watch?v='+video_id)==1 and poster in p.markup and p.markup.count('class="cjm3-cover"')==1 and '>'+duration+'</span>' in p.markup, f'Invalid video cover: {p.path}')
                require(all(x in p.markup for x in ('cjm3-media.css','cjm3-media.js')) and not any(x in p.markup for x in ('data-embed=', 'cjm3-player.js', '-live.mp4')), f'Invalid player assets: {p.path}')
                if r['version']=='v1.23':
                    require('cjm3-v123-live.jpg' in p.markup and '0.11.1' in p.markup and 'class="cjm-history"' in p.markup and p.markup.count('class="item"')==27, 'Missing v1.23 poster or version history')
            elif r['category']=='development':
                require(f'value="{r["observation_domain_estimate_percent"]}"' in p.markup,f'Invalid dated R&D status {r["url"]}')
            else:
                require('class="news-progress"' not in p.markup,f'General story given R&D dashboard {r["url"]}')
        print(lang,':',len(pages),'pages, correct news ordering/category, source URLs and metadata')
    print('PASS static portal verification:',len(checked),'pages')
    if not args.browser:return
    from playwright.sync_api import sync_playwright
    args.screenshots.mkdir(exist_ok=True,parents=True)
    results=[]
    with sync_playwright() as pw:
        browser=launch(pw)
        from verify_isolation import verify
        verify(browser,base,handle)
        for lang,prefix in [('en',''),('zh-CN','zh/')]:
            home=base+('zh/home.html' if prefix and base!='https://carocean.github.io/' else prefix)
            for width,height in [(1440,900),(1280,800),(1231,900),(1230,900),(1024,768),(1020,768),(954,587),(932,430),(834,1194),(768,1024),(761,1024),(760,1024),(760,390),(667,375),(600,900),(600,390),(599,375),(430,932),(390,844),(320,568)]:
                page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1)
                page.route('**/*',handle)
                for url,kind in [(home,'home'),(base+prefix+'downloads.html','downloads'),*[(base+prefix+x,'section') for x in ('news.html','news-general.html','news-development.html','research-theory.html','research-engineering.html','overview.html')],*[(r['url'],'detail' if r['category']=='development' else 'article') for r in status[lang]['records']]]:
                    page.goto(url,wait_until='load')
                    case=f'{lang} {width}x{height} {url}'
                    require(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),f'Horizontal page overflow {case}')
                    downloads=kind=='downloads'
                    direct=width>=761 or (width>=600 and width>height)
                    nav=page.locator('#links' if downloads else '.portal-navlinks')
                    toggle=page.locator('#menu' if downloads else '.portal-menu summary')
                    menu=nav if downloads else page.locator('.portal-menu')
                    require(toggle.count()==1 and nav.is_visible()==direct and toggle.is_visible()!=direct,f'Wrong navigation mode: {case}')
                    if kind=='home':
                        home_links=nav.locator('a').evaluate_all('links=>links.map(a=>a.href)')
                    if downloads:
                        other=base+('' if prefix else 'zh/')+'downloads.html'
                        require(page.locator('html').get_attribute('lang')==lang and page.locator('#lang').evaluate('a=>a.href')==other,f'Wrong Downloads language: {case}')
                        targets=nav.locator('a').evaluate_all('links=>links.map(a=>a.href)')
                        require(targets==home_links[:8]+[url+'#software'] and nav.locator('#current[aria-current="page"]:last-child').count()==1,f'Wrong Downloads entries: {case}')
                    if not direct:
                        toggle.click()
                        opened=toggle.get_attribute('aria-expanded')=='true' if downloads else menu.get_attribute('open') is not None
                        require(opened,f'Mobile menu failed to open: {case}')
                    links=(nav if direct else menu).locator('a')
                    require(links.count()==9,f'Navigation missing entries: {case}')
                    # Only the single-row Downloads header uses 40px targets.
                    min_height=40 if downloads and width>1230 else 44
                    clipped=links.evaluate_all("""(links, minHeight) => links.filter(a => {
                        const r=a.getBoundingClientRect();
                        return !r.width || r.height<minHeight || r.left < -1 || r.right>innerWidth+1 ||
                            r.top < -1 || r.bottom>innerHeight+1 ||
                            !a.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                    }).map(a=>a.textContent)""",min_height)
                    require(not clipped,f'Clipped or obscured navigation: {case} {clipped}')
                    if not direct:
                        dividers=menu.locator('a').evaluate_all('(links) => links.map(link => parseFloat(getComputedStyle(link).borderBottomWidth))')
                        require(all(w>0 for w in dividers[:6]) and dividers[6:]==[0,0,0],f'Mobile row dividers: {case}')
                        rows=menu.locator('a').evaluate_all('(items)=>items.map(a=>[a.offsetTop,a.offsetLeft,a.offsetWidth,a.offsetHeight])')
                        require(all(rows[i][0]==rows[i+1][0] and rows[i][1]<rows[i+1][1] for i in range(0,8,2)),f'Two-column menu: {case}')
                        require(rows[-1][2]>=2*rows[0][2] and rows[-1][0]>rows[-2][0] and min(r[3] for r in rows)>=44,f'Downloads row or tap targets: {case}')
                        require(menu.locator('a').last.evaluate("e=>parseFloat(getComputedStyle(e).borderTopWidth)>0"),f'Missing Downloads divider: {case}')
                        style=menu.locator('a').last.evaluate("""e => {
                            const s=getComputedStyle(e), icon=e.querySelector('svg').getBoundingClientRect();
                            const label=document.createRange();
                            label.selectNodeContents(e.lastChild);
                            return [s.color,s.fontSize,icon.width,icon.height,
                                    Math.abs(label.getBoundingClientRect().right-e.getBoundingClientRect().right)<=1];
                        }""")
                        require(style==['rgb(113, 128, 128)','13px',15,15,True],f'Mobile Downloads appearance: {case} {style}')
                        page.keyboard.press('Escape')
                        closed=toggle.get_attribute('aria-expanded')=='false' if downloads else menu.get_attribute('open') is None
                        require(closed and not menu.locator('a:visible').count(),f'Mobile escape did not close: {case}')
                    if kind=='home':
                        items=page.locator('[data-announcement-item]')
                        if items.count()>1:
                            require(items.nth(0).is_visible(),'Initial banner hidden')
                            require(items.nth(0).get_attribute('href')==status[lang]['latest_development']['url'],'Latest R&D is not the default announcement')
                            page.locator('[data-announcement-next]').click()
                            require(items.nth(1).is_visible() and not items.nth(0).is_visible(),'Announcement next failed')
                            page.locator('[data-announcement-next]').click()
                            require(items.nth(2).is_visible() and not items.nth(1).is_visible(),'News announcement missing')
                            page.locator('[data-announcement-prev]').click()
                            page.locator('[data-announcement-prev]').click()
                            require(items.nth(0).is_visible(),'Announcement previous failed')
                    if kind=='detail':
                        dated=next(r for r in status[lang]['records'] if r['url']==url)
                        if dated.get('micro_core_assessment')=='confirmed':
                            require(page.locator('[data-milestone="done"]').count()==3 and page.locator('.tree-stage').count()==5 and not page.locator('progress').count(),'Incorrect stage or milestone')
                        else:
                            require(page.locator('progress').first.get_attribute('value')==str(dated['observation_domain_estimate_percent']),'Detail progress incorrect')
                    screen=args.screenshots/f'{lang}-{kind}-{urlsplit(url).path.strip("/").replace("/","-")}-{width}x{height}.png'
                    page.screenshot(path=screen)
                    if kind=='home':
                        page.locator('#updates').scroll_into_view_if_needed()
                        page.screenshot(path=args.screenshots/f'{lang}-updates-{width}x{height}.png')
                    results.append({'language':lang,'viewport':[width,height],'page':kind,'screen':str(screen)})
                page.close()
        browser.close()
    (args.screenshots/'results.json').write_text(json.dumps(results,indent=2))
    print('PASS Chromium render and interaction checks:',len(results))

if __name__=='__main__':main()
