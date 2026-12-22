#!/usr/bin/env python3
"""Replace the legacy project-site HTML with one-to-one permanent migration pages.

The root-domain site is built separately from the same source. Keep the old
sitemap, images, and verification metadata available during migration.
"""
from pathlib import Path
from html import escape
from urllib.parse import quote
import sys
import json
import re

OUT = Path(sys.argv[1])
ROOT = 'https://carocean.github.io/'
for page in sorted(OUT.rglob('*.html')):
    path = page.relative_to(OUT).as_posix()
    if path == 'index.html':
        dest = ROOT
    elif path == 'zh/home.html':
        dest = ROOT + 'zh/'
    elif path == 'zh/index.html':
        dest = ROOT + 'zh/contents.html'
    else:
        dest = ROOT + quote(path, safe='/')
    original = page.read_text(encoding='utf-8')
    verification = re.findall(r'<meta name="google-site-verification"[^>]*>', original)
    verify_tag = ''.join(verification)
    lang = 'zh-CN' if path.startswith('zh/') else 'en'
    title = '自显论 · 网站已迁移' if lang == 'zh-CN' else 'On Self-Manifestation · Website moved'
    message = '请访问新地址' if lang == 'zh-CN' else 'Continue to the new address'
    dest_html = escape(dest, quote=True)
    page.write_text(f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{verify_tag}<title>{title}</title>
<link rel="canonical" href="{dest_html}">
<meta http-equiv="refresh" content="0; url={dest_html}">
<script>location.replace({json.dumps(dest)} + location.search + location.hash);</script>
</head><body><main><h1>{title}</h1><p><a href="{dest_html}">{message}</a></p></main></body></html>''', encoding='utf-8')
print(f'Generated {len(list(OUT.rglob("*.html")))} permanent migration pages.')

# Do not leave a second machine-readable theory identity at the migrated site.
# The HTML overview still redirects one-to-one to its official root URL.
for filename in ('theory-index.json', 'glossary.json', 'research-status.json'):
    (OUT / filename).unlink(missing_ok=True)
(OUT / 'llms.txt').write_text(
    '# On Self-Manifestation (自显论) — official website moved\n\n'
    '- [Official research website](' + ROOT + ')\n'
    '- [Official machine-readable reading guide](' + ROOT + 'llms.txt)\n'
    '- [English theory overview](' + ROOT + 'overview.html)\n'
    '- [中文理论总述](' + ROOT + 'zh/overview.html)\n',
    encoding='utf-8',
)
