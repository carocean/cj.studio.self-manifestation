"""Derive social preview images from each page's actual main content.

Use the first meaningful local raster illustration; skip branding and widgets.
Keep the complete illustration (no centre crop of a research diagram). A distinct
S1 portrait is the fallback. All generated cards are small, content-addressed JPEGs.
"""
import hashlib
import html
import io
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from PIL import Image, ImageOps

# The two localized social layouts contain this exact film poster. A new
# poster should fall back to the normal page image until its cards are ready.
SONG_POSTER_SHA256 = '97f19301aeff885229f95424d3ca15fb3d85ff4fbfa84611dc79ca0274e18a2f'


class MainImages(HTMLParser):
    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.images = []
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'main':
            self.in_main = True
        if self.in_main and tag == 'img' and a.get('src'):
            self.images.append(a)
        if self.in_main and tag == 'iframe' and a.get('data-poster'):
            self.images.append({'src': a['data-poster'], 'alt': a.get('data-poster-alt', '')})
        if self.in_main and tag == 'video' and a.get('poster'):
            self.images.append({'src': a['poster'], 'alt': a.get('data-poster-alt', '')})

    def handle_endtag(self, tag):
        if tag == 'main':
            self.in_main = False


def local_image(out, base, canonical, src):
    url = urlsplit(urljoin(canonical, src))
    root = urlsplit(base.rstrip('/') + '/')
    if (url.scheme, url.netloc) != (root.scheme, root.netloc) or not url.path.startswith(root.path):
        return None
    path = (out / unquote(url.path[len(root.path):])).resolve()
    if not path.is_relative_to(out) or not path.is_file():
        return None
    return path


def candidate_images(out, base, canonical, markup):
    for a in MainImages(markup).images:
        path = local_image(out, base, canonical, a['src'])
        if not path or path.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp', '.gif'}:
            continue
        name = path.stem.lower()
        if (name == 'logo' or name.startswith(('logo-', 'favicon', 'icon-', 'flagcounter'))
                or a.get('alt', '').strip().lower() in {'logo', '标志', '网站标志'}):
            continue
        yield path, a.get('alt', '').strip()


class ShareImages:
    def __init__(self, out, base, fallback, verify_only=False):
        self.out = Path(out).resolve()
        self.base = base.rstrip('/')
        self.dir = self.out / 'images/website/share'
        self.verify_only = verify_only
        if not verify_only:
            self.dir.mkdir(parents=True, exist_ok=True)
        self.fallback = self._write(fallback.read_bytes(), 's1')
        self.cache = {}

    def _write(self, data, name):
        with Image.open(io.BytesIO(data)) as im:
            assert im.format == 'JPEG'
            dims = im.size
        path = self.dir / (name + '-' + hashlib.sha256(data).hexdigest()[:16] + '.jpg')
        if self.verify_only:
            assert path.is_file() and path.read_bytes() == data, f"Missing or invalid share cover: {path}"
        else:
            path.write_bytes(data)
        return self.base + '/' + path.relative_to(self.out).as_posix(), *dims

    def _cover(self, path):
        if path not in self.cache:
            try:
                with Image.open(path) as original:
                    im = ImageOps.exif_transpose(original)
                    if min(im.size) < 180 or max(im.size) < 320:
                        self.cache[path] = None
                        return None
                    # Keep full art, preserve the aspect ratio, and avoid enlarging.
                    im.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
                    if 'A' in im.getbands() or 'transparency' in im.info:
                        rgba = im.convert('RGBA')
                        im = Image.new('RGB', rgba.size, 'white')
                        im.paste(rgba, mask=rgba.getchannel('A'))
                    else:
                        im = im.convert('RGB')
                    output = io.BytesIO()
                    im.save(output, format='JPEG', quality=88, optimize=True)
                self.cache[path] = self._write(output.getvalue(), 'page')
            except (OSError, ValueError):
                self.cache[path] = None
        return self.cache[path]

    def song_card(self, zh):
        """Publish the approved JPEG once for both the news artwork and social cards."""
        lang = 'zh' if zh else 'en'
        card = Path(__file__).parent / 'assets/share' / f's1-song-{lang}.jpg'
        if card not in self.cache:
            self.cache[card] = self._write(card.read_bytes(), 'page')
        return self.cache[card]

    def select(self, canonical, markup, zh):
        default_alt = 'S1 · 自显体概念形象' if zh else 'S1 · Self-manifesting being, conceptual illustration'
        for path, alt in candidate_images(self.out, self.base, canonical, markup):
            if path.parent == self.dir and path.name == self.song_card(zh)[0].rsplit('/', 1)[-1]:
                return (*self.song_card(zh), alt or default_alt)
            if (path == self.out / 'media/s1-song/cover.jpg'
                    and hashlib.sha256(path.read_bytes()).hexdigest() == SONG_POSTER_SHA256):
                return (*self.song_card(zh), alt or default_alt)
            cover = self._cover(path)
            if cover:
                return (*cover, alt or ('本页正文配图' if zh else 'Illustration from this page'))
        return (*self.fallback, default_alt)

    def apply(self, canonical, markup, zh):
        url, width, height, alt = self.select(canonical, markup, zh)
        # Only modify head metadata. Neither visible page nor share-button code changes.
        head, body = markup.split('</head>', 1)
        tags = {
            'og:image': url, 'og:image:type': 'image/jpeg',
            'og:image:width': str(width), 'og:image:height': str(height), 'og:image:alt': alt,
            'twitter:image': url, 'twitter:image:alt': alt,
        }
        for key, value in tags.items():
            attr = 'property' if key.startswith('og:') else 'name'
            pattern = r'<meta ' + attr + r'="' + re.escape(key) + r'"[^>]*>'
            tag = f'<meta {attr}="{key}" content="{html.escape(value, quote=True)}">'
            if re.search(pattern, head):
                head, count = re.subn(pattern, lambda _: tag, head)
                assert count == 1, (canonical, key)
            else:
                head += tag
        def update_schema(match):
            schema = json.loads(match.group(1))
            if schema.get('@type') != 'NewsArticle':
                return match.group(0)
            schema['image'] = [url]
            return '<script type="application/ld+json">' + json.dumps(schema, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
        head = re.sub(r'<script type="application/ld\+json">(.*?)</script>', update_schema, head, flags=re.S)
        return head + '</head>' + body
