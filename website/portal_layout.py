"""Visual presentation only; research text, dated status and canonical URLs stay in build.py."""
from html import escape
import re

VERSION = '19'

def tr(zh, en, cn):
    return cn if zh else en

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Portal layout expected exactly one occurrence: '+old[:80])
    return text.replace(old, new, 1)

def header(page, zh):
    match = re.search(r'(<header class="site-header"><nav[^>]*>)(.*?)(</nav></header>)', page, re.S)
    if not match:
        raise ValueError('Cannot identify portal navigation')
    inner=match[2]
    brand=re.search(r'<a class="wordmark".*?</a>',inner,re.S).group(0)
    links=re.findall(r'<a class="header-link".*?</a>',inner,re.S)
    language=re.search(r'<a class="header-link language".*?</a>',inner,re.S).group(0)
    share=re.search(r'<button type="button" class="share-button".*?</button>',inner,re.S).group(0)
    if len(links)!=8:
        raise ValueError('Unexpected primary navigation; review portal header mapping')
    # Both desktop and mobile use the same public URLs. Native details opens even without JS.
    joined=''.join(links)
    mobile = ('<details class="portal-menu"><summary aria-label="'+tr(zh,'Open navigation','展开网站导航')+
              '"><span class="menu-lines" aria-hidden="true"></span></summary>'
              '<div class="portal-menu-panel">'+joined+'</div></details>')
    downloads='<a class="portal-download" href="downloads.html">'+tr(zh,'Downloads','下载')+'</a>'
    downloads_css="""<style>
.home.portal-v19 .portal-controls .portal-download{display:flex;align-items:center;justify-content:center;min-height:44px;font-size:12px;white-space:nowrap;color:#fff;padding:0 14px;background:linear-gradient(#202124,#202124) center/100% 28px no-repeat;clip-path:inset(8px 0 round 20px)}
.home.portal-v19 .portal-controls .portal-download:hover,.home.portal-v19 .portal-controls .portal-download:focus-visible{background-color:#0066c5;background-image:none}
@media(max-width:760px){.home.portal-v19 .portal-controls .portal-download{padding:0 8px;font-size:11px}}
@media(max-width:365px){.home.portal-v19 .site-header nav .wordmark{overflow-wrap:anywhere}.home.portal-v19 .portal-controls .portal-download{padding:0 6px}}
@media(min-width:1231px) and (max-width:1450px){.home.portal-v19 .site-header nav{gap:9px}.home.portal-v19 .portal-navlinks{gap:10px}.home.portal-v19 .portal-controls{gap:3px}}
</style>"""
    nav=match[1]+brand+'<div class="portal-navlinks">'+joined+'</div><div class="portal-controls">'+downloads+language+share+mobile+'</div>'+match[3]
    return (page[:match.start()]+nav+page[match.end():]).replace('</head>',downloads_css+'</head>',1)

def announcements(records, zh):
    """Latest R&D always first, latest general news second; manual navigation only."""
    selected=[]
    for kind in ('development','news'):
        row=next((r for r in records if r[4]==kind),None)
        if row is not None:
            selected.append(row)
    if not selected:
        return ''
    items=[]
    for i, (date,_,_,url,kind,headline) in enumerate(selected):
        label=tr(zh,'R&D update','研发快讯') if kind=='development' else tr(zh,'News','新闻')
        hidden=' hidden' if i else ''
        items.append(f'<a class="rd-flash-link" data-announcement-item{hidden} href="{escape(url,quote=True)}"><span class="rd-flash-meta"><strong class="rd-flash-label">{label}</strong> · <time datetime="{date}">{date}</time></span><span class="rd-flash-title">{escape(headline)} <span aria-hidden="true">↗</span></span></a>')
    prev=tr(zh,'Previous update','上一条消息')
    nxt=tr(zh,'Next update','下一条消息')
    return f'<aside class="rd-flash portal-announcements" data-announcements aria-label="{tr(zh,"Latest public updates","最新消息")}"><div class="announcement-wrap"><button hidden class="announcement-control" type="button" data-announcement-prev aria-label="{prev}">‹</button><div class="announcement-items" aria-live="polite">{"".join(items)}</div><button hidden class="announcement-control" type="button" data-announcement-next aria-label="{nxt}">›</button></div></aside>'

def section(page,key):
    m=re.search(r'<section\b[^>]*\bid="'+re.escape(key)+r'"[^>]*>.*?</section>',page,re.S)
    if not m:
        raise ValueError('Portal section missing: '+key)
    return m.group(0)

def news_card(row, zh, progress, absolute, featured=False):
    date,preview,article,url,category,headline=row
    article_id=re.search(r'\bid="([^"]+)"',article).group(1)
    visual=''
    if article_id=='news-2026-12-29-cjm3-neural-field-map':
        figure=absolute('images/website/cjm3-map-live.jpg' if zh else 'images/website/cjm3-map-en-live.jpg')
        label=tr(zh,'CJM3 v1.24 · Observatory 0.21.0 · 1 min 02 s','CJM3 v1.24 · 观测台 0.21.0 · 1 分 02 秒')
        visual=f'<figure class="news-visual news-editorial-visual" style="background:#0e2338"><a style="display:block;position:absolute;inset:0" href="{escape(url,quote=True)}"><img style="object-fit:contain" src="{figure}" alt="{label}" width="1280" height="720" loading="lazy"></a><figcaption>{label}</figcaption></figure>'
    elif article_id=='news-2026-12-28-cjm3-v123':
        figure=absolute('images/website/cjm3-v123-live.jpg')
        label=tr(zh,'CJM3 model v1.23 · Observatory 0.11.1 · 46 s','CJM3 模型 v1.23 · 观测台 0.11.1 · 46 秒')
        visual=f'<figure class="news-visual news-editorial-visual"><img src="{figure}" alt="{label}" width="910" height="512" loading="lazy"><figcaption>{label}</figcaption></figure>'
    elif article_id=='news-2026-12-26-cjm3-v122':
        figure=absolute('images/website/cjm3-v122-live.jpg')
        label=tr(zh,'CJM3 v1.22 · Live recording · 1 min 31 s','CJM3 v1.22 · 运行实拍 · 1 分 31 秒')
        visual=f'<figure class="news-visual news-editorial-visual"><img src="{figure}" alt="{label}" width="910" height="512" loading="lazy"><figcaption>{label}</figcaption></figure>'
    elif category=='development':
        state=progress[article_id]
        version=escape(state['version'])
        estimate=int(state['observation'])
        if not 0<=estimate<=100:
            raise ValueError('Invalid observation-domain estimate')
        # Label the same dated estimate used in the article; never present this as overall project completion.
        visual=f'''<div class="news-visual news-rd-visual">
         <div class="news-rd-top"><span>cjm3</span><span>{tr(zh,'Observation-domain','观界')}</span></div>
         <div class="news-version">{version}</div>
         <div class="news-stat"><span>{tr(zh,'Dated observation-domain estimate','当期观界研发估计')}</span><strong>≈ {estimate}%</strong></div>
         <progress value="{estimate}" max="100" aria-label="{tr(zh,'Dated observation-domain estimate','当期观界研发估计')}" ></progress>
        </div>'''
    elif article_id=='news-2026-12-28-s1-song':
        # Reuse the linked artwork from the article without the generic 16:9 crop or caption.
        link=re.search(r'<a class="song-news-link"[^>]*>.*?</a>',article,re.S).group(0)
        visual=f'<figure class="news-visual song-news-art">{link}</figure>'
    elif article_id=='news-2026-12-27-why-self-manifestation-matters':
        figure=absolute('images/website/observer-20261227.webp')
        label=tr(zh,'How is the Observer established?','观者何以成立？')
        visual=f'<figure class="news-visual news-editorial-visual"><img src="{escape(figure,quote=True)}" alt="{label}" width="1635" height="962" loading="lazy"><figcaption>{label}</figcaption></figure>'
    elif article_id=='news-2026-12-23-micro-core-preview':
        figure=absolute('images/website/micro-core-news-20261223.webp')
        label=tr(zh,'Growth and Lighting of the Micro-Core · Conceptual illustration','自显微核的生长与点亮 · 概念艺术图')
        visual=f'<figure class="news-visual news-editorial-visual"><img src="{escape(figure,quote=True)}" alt="{label}" width="1672" height="941" loading="lazy"><figcaption>{label}</figcaption></figure>'
    elif article_id=='news-2026-12-22-ai-engineering':
        figure=absolute('images/website/portal-v19-engineering.webp')
        label=tr(zh,'From computation to field dynamics · Conceptual illustration','从计算走向场动力 · 概念艺术图')
        visual=f'<figure class="news-visual news-editorial-visual"><img src="{escape(figure,quote=True)}" alt="{label}" width="1672" height="941" loading="lazy"><figcaption>{label}</figcaption></figure>'
    # Future general news without approved imagery is an editorial text card, not an invented illustration.
    preview=replace_once(preview,'class="news-preview"','class="news-preview editorial-card'+(' editorial-feature' if featured else '')+'"')
    start=preview.index('>')+1
    return preview[:start]+visual+'<div class="news-card-copy">'+preview[start:].replace('</article>','</div></article>',1)

def news_cards(rows,zh,progress,absolute,home=False):
    if not rows: return ''
    rows=list(rows)
    if home:
        # Pin newest of each category, then fill spare positions chronologically.
        selected=[rows[0]]
        for category in ('development','news'):
            item=next((r for r in rows if r[4]==category),None)
            if item and item not in selected: selected.append(item)
        selected+= [r for r in rows if r not in selected][:max(0,3-len(selected))]
        rows=selected
    featured=news_card(rows[0],zh,progress,absolute,True)
    other=''.join(news_card(r,zh,progress,absolute) for r in rows[1:])
    wrap=(f'<div class="news-secondary" aria-label="{tr(zh,"More research updates","更多科研动态")}"'+
          (' tabindex="0"' if home else '')+'>'+other+'</div>') if other else ''
    return '<div class="editorial-news">'+featured+wrap+'</div>'

def arrange_home(page, zh, news_markup, categories, all_url):
    old_updates=section(page,'updates')
    extra=re.search(r'<div class="updates-grid">.*?</div>',old_updates,re.S)
    if not extra:
        raise ValueError('Homepage resources block missing')
    heading=tr(zh,'Latest research','最新科研动态')
    updates=f'''<section class="section updates latest-updates" id="updates"><div class="wrap">
      <div class="portal-section-heading"><h2>{heading}</h2><a class="section-all" href="{escape(all_url,quote=True)}">{tr(zh,"All research updates","查看全部动态")} <span aria-hidden="true">↗</span></a></div>
      {categories}{news_markup}
    </div></section>'''
    page=replace_once(page,old_updates,updates)
    pubs=section(page,'publications')
    extra_markup='<div class="resource-links"><h3>'+tr(zh,'Research resources','研究资源')+'</h3>'+extra[0]+'</div>'
    new_pubs=pubs.rsplit('</div></section>',1)
    page=replace_once(page,pubs,new_pubs[0]+extra_markup+'</div></section>')
    # Keep all chapter links in the DOM and in an accessible native disclosure; full corpus links remain visible.
    about=section(page,'about')
    marker='<div class="cards">'
    if marker not in about or '</div><div class="actions">' not in about:
        raise ValueError('Unexpected corpus cards structure')
    summary=tr(zh,'Explore the original eleven sections','浏览原书十一篇卷')
    about_new=about.replace(marker,f'<details class="corpus-disclosure"><summary>{summary}</summary>{marker}',1).replace('</div><div class="actions">','</div></details><div class="actions">',1)
    page=replace_once(page,about,about_new)
    # Move whole source-derived sections, preserving anchor names, exact factual text and links.
    keys=['updates','engineering','vision','research','theory','findings','evidence','philosophy','about','publications']
    ordered=[section(page,k) for k in keys]
    for block in ordered:
        page=replace_once(page,block,'')
    page=replace_once(page,'</main>','\n'+'\n'.join(ordered)+'\n</main>')
    return page

SONG_CARD_STYLE = """<style>
#news-2026-12-28-s1-song .song-news-art { min-height:0; width:100%; align-self:center }
@media (min-width:761px) {
  #news-2026-12-28-s1-song.editorial-feature { min-height:0 }
  #news-2026-12-28-s1-song.editorial-feature .news-card-copy { padding:clamp(18px,2vw,30px) clamp(24px,2.6vw,38px); gap:8px }
  #news-2026-12-28-s1-song.editorial-feature h3 { font-size:clamp(1.5rem,2.45vw,2.1rem) }
}
@media (min-width:761px) and (max-width:1079px) {
  #news-2026-12-28-s1-song.editorial-feature { display:flex }
  #news-2026-12-28-s1-song.editorial-feature .news-card-copy { align-self:stretch }
}
</style>"""

def apply_assets(page, css_url, js_url):
    if '<body class="home' not in page:
        return page
    page=page.replace('<body class="home','<body class="home portal-v19',1)
    if 'class="news-visual song-news-art"' in page:
        page=replace_once(page,'</head>',SONG_CARD_STYLE+'</head>')
    return replace_once(page,'</head>',f'<link rel="stylesheet" href="{escape(css_url,quote=True)}"><script defer src="{escape(js_url,quote=True)}"></script></head>')
