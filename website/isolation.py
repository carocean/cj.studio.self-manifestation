"""Public CJM3 isolation tests. Run data and the film master stay outside the site."""
from urllib.parse import quote, urlsplit

PATH = "news-isolation.html"
FOLDER = "isolation/cjm3-v1.24"
VIDEO = "Hf_ztd8YFVI"
DATE = "2026-12-30"
CHAPTERS = [(1, '自发活动与内在动力', 'Spontaneous Activity and Internal Drive'), (4, '感受与显化', 'Sensing and Manifestation'), (9, '意向与专注', 'Intention and Focus'), (13, '成物与对象', 'Object Formation and the Object Field'), (17, '跨维成物与经验关联', 'Cross-Modal Object Formation and Association'), (21, '内观与回想', 'Introspection and Recall'), (24, '发声与应答', 'Vocalization and Response'), (27, '去动与行动', 'Motor Intention and Action')]
TESTS = [('00:00', '序章', 'Prologue'), ('02:58', '自由活动', 'Spontaneous Activity'), ('05:20', '源动与动力环', 'Source Drive and the Drive Loop'), ('07:00', '意向自起与轮转', 'Spontaneous Shifts in Intention'), ('08:40', '触觉位置分辨', 'Touch Localization'), ('10:20', '压力与痛受', 'Pressure and Pain Signals'), ('12:00', '视觉位置分辨', 'Visual Localization'), ('13:40', '听觉分辨', 'Tone Discrimination'), ('15:20', '感受与显化', 'Sensing and Manifestation'), ('17:00', '多路竞争与择一', 'Competition Between Inputs'), ('18:40', '专注保持', 'Sustained Focus'), ('20:20', '专注转移', 'Shifting Focus'), ('22:00', '痛夺专注与痛处对准', 'Pain Signals and Redirection of Focus'), ('23:40', '视内成物', 'Visual Object Formation'), ('25:20', '匹配与错配', 'Matched and Mismatched Features'), ('27:00', '见半补全', 'Completion from a Partial Cue'), ('28:40', '对象场二次分类', 'Secondary Classification in the Object Field'), ('31:04', '触视成物', 'Touch and Vision'), ('32:44', '触听成物', 'Touch and Hearing'), ('34:24', '声光配对与双向补全', 'Sound–Light Pairing and Bidirectional Completion'), ('37:04', '复调与重新配对', 'Retuning and Re-pairing'), ('39:32', '内观', 'Introspection'), ('41:12', '外给回想', 'Cued Recall'), ('42:52', '自起回想', 'Spontaneous Recall'), ('44:32', '自主发声与自说自闻', 'Spontaneous Vocalization and Self-Hearing'), ('46:12', '边听边跟', 'Vocalizing While Listening'), ('47:52', '停顿接话与闭口', 'Responding in Pauses and Falling Silent'), ('49:32', '去动意向与去动门', 'Motor Intention and the Motor Gate'), ('51:52', '定向去动与效应元响应', 'Directional Action and Effector Response'), ('54:16', '尾声', 'What the Tests Showed')]

def svg(name):
 d={'play':'<path d="M6 4.8c0-1 1-1.6 2-1.1l12 7.2q1.3 1.1 0 2.2L8 20.3c-1 .5-2-.1-2-1.1z" stroke="none" fill="currentColor"/>','down':'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>','chev':'<path d="m6 9 6 6 6-6"/>','doc':'<path d="M5 3q0-1 1-1h8l5 5v14q0 1-1 1H6q-1 0-1-1zm9-1v6h5M9 12h6M9 16h5"/>','out':'<path d="M5 19 19 5M5 5h14v14"/>','time':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'}[name]
 return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+d+'</svg>'

def headline(zh):
    return 'CJM3 v1.24 隔离测试' if zh else 'CJM3 v1.24 Isolation Test'

def description(zh):
    return ('没有触觉、光和声音输入时，CJM3 内部会发生什么？从自由活动开始，观察同一个运行副本如何感受、回想和行动。' if zh else
            'What happens inside CJM3 without touch, light or sound? Follow one running copy from spontaneous activity through perception, recall and action.')

def record(zh, absolute, prefix):
    """One dated publication for the homepage, announcements, archive and public status."""
    title, lead = headline(zh), description(zh)
    url, directory = absolute(prefix+PATH), absolute(FOLDER)
    label = '隔离测试' if zh else 'Isolation Tests'
    stats = (f'{len(CHAPTERS)} 章 · {len(TESTS)-2} 项测试' if zh else
             f'{len(CHAPTERS)} chapters · {len(TESTS)-2} tests') + ' · 56:56'
    watch = '观看测试' if zh else 'Watch test'
    report = '阅读报告' if zh else 'Read report'
    article = (f'<article id="news-isolation" data-category="isolation">'
               f'<img src="{directory}/cover.jpg" width="1306" height="735" alt="{title}" loading="lazy">'
               f'<p class="news-lead">{lead}</p></article>')
    preview = (f'<article class="news-preview" id="news-isolation" data-category="isolation">'
               f'<div class="news-meta"><a class="news-category-label" href="{url}">{label}</a> '
               f'<span class="news-meta-separator" aria-hidden="true">·</span> <time datetime="{DATE}">{DATE}</time></div>'
               f'<h3><a href="{url}">{title}</a></h3>'
               f'<strong style="color:#235f5c;font-size:15px">{stats}</strong><p>{lead}</p>'
               f'<div style="display:flex;flex-wrap:wrap;gap:0 24px">'
               f'<a class="news-read" href="{url}">{watch}</a>'
               f'<a class="news-read" href="{directory}/report.html">{report}</a></div></article>')
    return DATE, preview, article, url, 'isolation', title

def render(zh,nav,absolute):
    def T(cn,en):
        return cn if zh else en

    directory=absolute(FOLDER)
    origin=quote(urlsplit(directory)._replace(path='',query='',fragment='').geturl(),safe='')
    def cue(k,kind='cue'):
        stamp,cn,en=TESTS[k]
        seconds=int(stamp[:2])*60+int(stamp[3:])
        marker=f'<small>{k:02}</small>' if kind=='cue' else svg('play')
        end=svg('play') if kind=='cue' else ''
        return (f'<button type="button" class="{kind}" data-start="{seconds}">'
                f'{marker}<span>{T(cn,en)}</span><time datetime="PT{seconds}S">{stamp}</time>{end}</button>')

    rows=[]
    for i,(s,cn,en) in enumerate(CHAPTERS):
        e=CHAPTERS[i+1][0] if i+1<len(CHAPTERS) else len(TESTS)-1
        items=''.join(cue(k) for k in range(s,e))
        opened=' open' if i==0 else ''
        rows.append(f'<details class="part"{opened}><summary><b>{i+1:02}</b><strong>{T(cn,en)}</strong>'
                    f'<span>{e-s}{T(" 项"," tests")}</span><time>{TESTS[s][0]}</time>{svg("chev")}</summary>'
                    f'<div class="nested">{items}</div></details>')
    info=[('模型','Model','CJM3 v1.24'),('观测台','Observatory','0.21.1 · Build 47'),
          ('运行环境','Environment',T('Linux 兼容环境','Linux compatibility environment')),
          ('刺激输入','Inputs',T('模拟触觉、光与声音','Simulated touch, light and sound'))]
    facts=''.join(f'<div><dt>{T(a,b)}</dt><dd>{v}</dd></div>' for a,b,v in info)
    title=headline(zh)
    return f"""
<div id="isolation" data-film="{VIDEO}"><div class="wrap">
<div class="mast"><h1>{T('科研动态','Research updates')}</h1>{nav}</div>
<div class="film" id="v1-24">
<div class="poster" id="film-player">
<iframe id="isolation-video" title="{title}" loading="eager"
 src="https://www.youtube-nocookie.com/embed/{VIDEO}?enablejsapi=1&amp;playsinline=1&amp;rel=0&amp;origin={origin}"
 allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen
 referrerpolicy="strict-origin-when-cross-origin"></iframe>
<button type="button" class="launch" data-start="0" hidden><img src="{directory}/cover.jpg" width="1306" height="735" alt="">
<span class="scrim"></span><span class="control"><i>{svg('play')}</i>{T('播放全片','Play full video')}<time datetime="PT56M56S">56:56</time></span></button>
</div>
<div class="summary">
<div class="eyebrow">{T('点亮工程','The Lighting Project')}<em></em>{DATE.replace("-",".")}</div>
<h2>{title}</h2><div class="spec">{T('8 章','8 chapters')}<em></em>{T('28 项能力测试','28 tests')}<em></em>{T('英文解说与字幕','English audio and captions')}</div>
</div>
<div class="extra"><p>{description(zh)}</p>
<div class="report"><div class="reportmeta">{svg('doc')}<strong>{T('隔离测试报告','Isolation test report')}</strong><span>{T('英文 · 43 页','PDF · 43 pages')}</span></div>
<div class="read"><a href="{directory}/report.html" target="_blank" rel="noopener">{T('在线阅读','Read report')}{svg('out')}</a>
<a href="{directory}/report.pdf" download="CJM3-v1.24-Isolation-Test-EN.pdf">{svg('down')}{T('下载 PDF','Download PDF')}</a></div></div></div>
</div>
<a id="watch-external" hidden href="https://youtu.be/{VIDEO}" target="_blank" rel="noopener">{T('在 YouTube 观看','Watch on YouTube')} ↗</a>
<div class="below"><div class="chapters"><div class="labelbar"><h2>{T('分章观看','Watch by chapter')}</h2>
<button type="button" hidden data-expand="{T('展开全部','Expand all')}" data-collapse="{T('全部收起','Collapse all')}"><span>{T('展开全部','Expand all')}</span>{svg('chev')}</button></div>
{cue(0,'ends')}{''.join(rows)}{cue(len(TESTS)-1,'ends')}</div>
<aside><h2>{T('测试环境与方法','Test environment and method')}</h2><dl>{facts}</dl>
<p>{T('测试逐项控制外部输入，保持模型内部回路连通。各项测试使用同一个运行副本，保留此前形成的经验。','External inputs are controlled while internal circuits remain connected. The same copy retains its experience across tests.')}</p>
<div class="archive"><h3>{T('版本记录','Version history')}</h3><div><a href="#v1-24" aria-current="true"><b>CJM3 v1.24</b></a><span>2026.12.30</span></div></div></aside></div></div></div>"""
