#!/usr/bin/env python3
"""Verify per-page image priority, actual JPEG metadata, and optionally scope."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image
from share_images import ShareImages, local_image
from verify_portal import Page


def verify(out, base, baseline=None):
    out = out.resolve()
    base = base.rstrip('/')
    covers = ShareImages(out, base, Path(__file__).parent / 'assets/share/s1.jpg', verify_only=True)
    counts = Counter()
    for loc in ET.parse(out / 'sitemap.xml').findall('.//{*}loc'):
        canonical = loc.text
        path = local_image(out, base, canonical, canonical)
        if path is None:
            rel = canonical.removeprefix(base + '/')
            path = out / (rel + 'index.html' if rel.endswith('/') or not rel else rel)
        p = Page(path)
        assert p.canonical == [canonical], canonical
        zh = path.relative_to(out).parts[0] == 'zh'
        expected = covers.select(canonical, p.markup, zh)
        url, width, height, alt = expected
        counts['fallback' if url == covers.fallback[0] else 'page illustration'] += 1
        home_paths = ('index.html', 'zh/index.html') if base == 'https://carocean.github.io' else ('index.html', 'zh/home.html')
        if path.relative_to(out).as_posix() in home_paths:
            assert url != covers.fallback[0] and 's1-integrated-art' in p.markup
        for key, value in {'og:image':url,'og:image:type':'image/jpeg',
                           'og:image:width':str(width),'og:image:height':str(height),
                           'og:image:alt':alt,'twitter:image':url,'twitter:image:alt':alt}.items():
            assert [m.get('content') for m in p.meta if m.get('property',m.get('name'))==key] == [value], (canonical,key)
        file = local_image(out, base, canonical, url)
        assert file and file.is_file(), url
        with Image.open(file) as im:
            assert im.format == 'JPEG' and im.size == (width,height)
            im.verify()
        for schema in p.schemas:
            if schema.get('@type') == 'NewsArticle':
                assert schema.get('image') == [url], canonical
        if baseline:
            old=Page(baseline / path.relative_to(out))
            assert p.markup.split('</head>',1)[1] == old.markup.split('</head>',1)[1], f'Visible content changed: {canonical}'
            def unrelated(meta):
                return [m for m in meta if not m.get('property','').startswith('og:image') and not m.get('name','').startswith('twitter:image')]
            def schema_without_share(schemas):
                return [{k:v for k,v in s.items() if not (s.get('@type')=='NewsArticle' and k=='image')} for s in schemas]
            assert unrelated(p.meta) == unrelated(old.meta), canonical
            assert (p.canonical,p.alternates,schema_without_share(p.schemas)) == (old.canonical,old.alternates,schema_without_share(old.schemas)), canonical
    assert counts['page illustration'] > 0 and counts['fallback'] > 0, counts
    print('PASS per-page sharing:', sum(counts.values()), 'canonical pages;', dict(counts))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('base')
    parser.add_argument('--baseline',type=Path)
    args=parser.parse_args()
    verify(args.out,args.base,args.baseline)
