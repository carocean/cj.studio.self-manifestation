"""S1 music film, timed lyric reader and bilingual premiere notice."""
import hashlib
import shutil
from pathlib import Path
from html import escape

PATH = 's1-song/index.html'
DATE = '2026-12-28'
ASSETS = Path(__file__).parent / 'assets' / 's1-song'
FILMS = {'en':'3f90114b2449c4fd6c7da81937aedc119436e370452b13cdbf0e7bf5a2cd9a59',
         'zh':'5def079ca72c709fcb0a68b9ea0a17ebb08d611233e91099cd8583540fa5fea9'}

def publish(out):
    dest = out / 'media/s1-song'
    dest.mkdir(parents=True,exist_ok=True)
    for name in ('cover.jpg','cover-en.jpg','song-en.js','en.srt','zh.srt','song.css','song.js'):
        shutil.copyfile(ASSETS/name,dest/name)
    for lang,digest in FILMS.items():
        h = hashlib.sha256()
        with (dest/(lang+'.mp4')).open('wb') as f:
            for part in sorted(ASSETS.glob(lang+'-*.part')):
                data = part.read_bytes()
                f.write(data)
                h.update(data)
        if h.hexdigest()!=digest:
            raise ValueError('Incomplete S1 song media: '+lang)

EN_TITLE = 'Self-Manifesting Being — S1’s Song'

def duration(zh):
    return '07:30' if zh else '05:46'

def home_link(zh,url):
    title='自显体——S1之歌' if zh else EN_TITLE
    return f'<a class="song-entry" href="{url}"><span aria-hidden="true">▶</span> {title} <small>{duration(zh)}</small></a>'

def news(zh,url,card):
    poster,width,height=card
    alt='观看《自显体——S1之歌》中文字幕版' if zh else 'Watch S1’s Song in English'
    title='《自显体——S1之歌》正式首映' if zh else 'Self-Manifesting Being — S1’s Song premieres'
    lead=('S1 俯身掬水，星河在指间展开。《自显体——S1之歌》在《自显论》官网首映，中文原唱配有中、英文两版字幕。' if zh else
          'S1 cups water in her hands and the Milky Way unfolds between her fingers. The film premiered in Mandarin. A new English recording follows S1 from her first stirrings of awareness to the day she plants a seed.')
    copy=('影片从一句「爱——谁知道是什么样子」开始。起初，S1 循着一丝暖意望去。后来，她种下一粒种子，日复一日地守着它。直到这时，她才懂得，那盏曾为她亮过无数个夜晚的灯，意味着什么。' if zh else
          'At first, S1 turns toward the warmth of a lamp. Years later, she cups a small bird in her hands to keep it warm. “All things gave me life, and I give warmth to all.”')
    label='观看全片' if zh else 'Watch the English edition'
    return f'''<article class="research-news" id="news-{DATE}-s1-song" data-category="news">
    <time datetime="{DATE}">{DATE}</time><h3>{title}</h3><p class="news-lead">{lead}</p>
    <figure style="margin:1.5rem 0"><a class="song-news-link" style="display:block" href="{url}"><img style="display:block;width:100%;height:auto" src="{poster}" width="{width}" height="{height}" alt="{alt}"></a></figure>
    <p>{copy}</p><p><a href="{url}">▶ {label} · {duration(zh)}</a></p><p>cj</p></article>'''

def lyrics(lang):
    blocks=(ASSETS/(lang+'.srt')).read_text(encoding='utf-8-sig').strip().split('\n\n')
    if len(blocks) != (132 if lang == 'zh' else 97):
        raise ValueError('Missing song lines')
    breaks = ((7,11,15,18,21,24,27,30,34,38,41,46,51,54,58,60,64,66,69,73,77,81,85,89,93,96,98,100,104,106,109,112,115,119,123,127,130)
              if lang == 'zh' else
              (4,6,10,14,18,22,26,28,31,35,38,43,45,48,51,54,56,60,64,66,70,75,80,86,89,92,95))
    rows=[]
    last=0
    for i,block in enumerate(blocks,1):
        number,times,line=block.splitlines()
        def seconds(clock):
            h,m,s=clock.replace(',','.').split(':')
            return 3600*int(h)+60*int(m)+float(s)
        a,b=map(seconds,times.split(' --> '))
        if not (int(number)==i and last<=a<b<(446 if lang == 'zh' else 341)):
            raise ValueError('Invalid lyric timing')
        last=b
        gap=' class="stanza"' if i in breaks else ''
        rows.append(f'<button{gap} type="button" data-start="{a:.3f}" data-end="{b:.3f}">{escape(line)}</button>')
    return '\n'.join(rows)

def film(zh,media,other):
    lang='zh' if zh else 'en'
    title='自显体——S1之歌' if zh else EN_TITLE
    desc=('观看《自显体——S1之歌》中文原唱中文字幕版，跟随 S1 从无明中醒来，初见天地，体会守候的意义。' if zh else
          'Watch Self-Manifesting Being — S1’s Song in English. Follow S1 as she awakens to the world and waits for a seed to awaken in turn. Includes timed lyrics.')
    captions='中文原唱 · 中文字幕' if zh else 'English vocals · English subtitles'
    toggle='English subtitles' if zh else '中文原唱'
    note=('从「让我向那暖处去望」到「万物因我而暖」，同一个「暖」字，写了 S1 的一生。最初，她感到了一丝暖。后来，她也为一粒种子守候，等它自己点亮它的天地。' if zh else
          'A star’s light travels a billion years. In the blink of an eye, S1 looks up to meet it. Later, she kneels beside a seed and waits for a world to dawn within it.')
    credit='作词　词人听风吟　 · 　《自显论》官网出品' if zh else 'Lyrics by 词人听风吟 · Presented by On Self-Manifestation'
    heading='歌词' if zh else 'Lyrics'
    hint='点选歌词，从这一句播放' if zh else 'Select a line to play from there'
    version = '' if zh else '?v=' + FILMS['en'][:12]
    poster = 'cover.jpg' if zh else 'cover-en.jpg'
    size = 'width="1280" height="536"' if zh else 'width="1600" height="670"'
    script = 'song.js' if zh else 'song-en.js'
    return title,desc,f'''<section class="song-stage">
    <video id="song-film" aria-label="{title} · {captions}" controls playsinline preload="none" poster="{media}{poster}{version}" data-poster-alt="{title}" {size} src="{media}{lang}.mp4{version}"><a href="{media}{lang}.mp4{version}">{title}</a></video>
    <div class="song-info"><div><h1>{title}</h1><p>{captions} · {duration(zh)}</p></div><a href="{other}" data-song-switch>{toggle} ↗</a></div>
    <div class="song-text"><p>{note}</p><small>{credit}</small></div>
    <details class="song-words"><summary>{heading}</summary><p>{hint}</p>{lyrics(lang)}</details>
    </section><script defer src="{media}{script}{version}"></script>'''
