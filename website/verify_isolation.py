"""CJM3 v1.24 regression checks for verify_portal.py. No production assets are modified."""
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Error as PlaywrightError

from isolation import CHAPTERS, PATH, TESTS, VIDEO

# One desktop and two touch viewports from the portal matrix.
SIZES = [(1440, 900), (390, 844), (932, 430)]
FRAME = '#isolation-video'
COVER = '#isolation .launch'
WATCH = '#watch-external'
EMBED = f'https://www.youtube-nocookie.com/embed/{VIDEO}'
API = 'https://www.youtube.com/iframe_api'


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def seconds(index):
    minutes, sec = map(int, TESTS[index][0].split(':'))
    return minutes * 60 + sec


def press(page, locator):
    if page.evaluate('navigator.maxTouchPoints > 0'):
        locator.tap()
    else:
        locator.click()


def embedded(page, start=None):
    frame = page.locator(FRAME)
    src = frame.get_attribute('src')
    params = parse_qs(urlsplit(src).query, keep_blank_values=True)
    origin = page.evaluate('location.origin')
    expected = {'playsinline': ['1'], 'origin': [origin], 'rel': ['0']}
    if start is None:
        expected['enablejsapi'] = ['1']
    else:
        expected.update(autoplay=['1'], start=[str(start)])
    check(src.split('?')[0] == EMBED and params == expected, f'Incorrect iframe URL: {src}')
    check('autoplay' in (frame.get_attribute('allow') or '').split(';'), 'Missing autoplay permission')


def in_view(page):
    page.wait_for_function("""() => {
        const f = document.querySelector('#isolation-video');
        const r = f.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && r.left >= -1 && r.right <= innerWidth+1 &&
            document.documentElement.scrollWidth <= innerWidth+1 &&
            document.elementFromPoint(r.x+r.width/2, r.y+r.height/2) === f;
    }""", timeout=4000)


# Live mode never intercepts requests or calls playback methods. Inspect actual
# decoded frames in the cross-origin player, not the cover, SDK or iframe load.
def advancing_video(page, start, timeout):
    deadline = monotonic() + timeout
    first = last = None
    while monotonic() < deadline:
        page.wait_for_timeout(400)
        try:
            last = page.frame_locator(FRAME).locator('video').first.evaluate("""v =>
                [v.currentTime, v.getVideoPlaybackQuality().totalVideoFrames,
                 v.readyState, v.paused, v.duration, v.videoWidth]""", timeout=1200)
        except PlaywrightError:  # The iframe can navigate during native fallback.
            first = None
            continue
        t, frames, ready, paused, duration, width = last
        if not (ready >= 2 and not paused and width and duration and abs(duration-3416) < 3
                and start-3 <= t <= start+15):
            first = None
            continue
        if first is None:
            first = t, frames
        elif t-first[0] >= 1 and frames > first[1]:
            print(f'  video {first[0]:.2f} -> {t:.2f}s, frames {first[1]} -> {frames}')
            return
    raise AssertionError(f'No verified playback at {start}s. Last [time,frames,ready,paused,duration,width]={last}')


def live(page):
    press(page, page.locator(COVER))
    advancing_video(page, 0, 35)
    in_view(page)
    # Sample a cross-chapter jump and a backward seek on the live stream.
    press(page, page.locator('#isolation [data-expand]'))
    for index in (28, 1):
        press(page, page.locator('#isolation .cue').nth(index-1))
        advancing_video(page, seconds(index), 25)
        in_view(page)


def run_case(browser, url, lang, size, handle, scenario):
    w, h = size
    touch = size != SIZES[0]
    with browser.new_context(viewport={'width': w, 'height': h}, is_mobile=touch,
                             has_touch=touch, service_workers='block',
                             reduced_motion='reduce' if handle else 'no-preference') as context:
        page = context.new_page()
        page.set_default_timeout(5000 if handle else 20000)
        errors, media_errors, navigations = [], set(), []
        context.on('page', lambda p: errors.append('unexpected new tab'))
        page.on('framenavigated', lambda f: navigations.append(f.url) if f == page.main_frame else None)
        if handle:
            page.on('pageerror', lambda e: errors.append(str(e)))
            embeds = mock_setup(page, handle, errors, url)
        else:
            def failed(request):
                if 'googlevideo.com' in request.url:
                    media_errors.add(f'googlevideo.com {request.failure}')
            page.on('requestfailed', failed)
        try:
            page.goto(url, wait_until='load' if handle else 'domcontentloaded', timeout=45000)
            check(page.locator('html').get_attribute('lang') == lang, 'Wrong language')
            embedded(page)
            page.locator(COVER).wait_for(state='visible')
            scenario(page)
            if handle and scenario not in (timeout, sdk_error):
                check(len(embeds) == 1, f'Expected one iframe request, got {embeds}')
            check(page.url == url and navigations == [url] and not errors,
                  f'Navigation or script error: {navigations}, {errors}')
        finally:
            if media_errors:
                print('  Failed media requests:', sorted(media_errors))


def verify(browser, base, handle):
    mode = 'MOCK' if handle else 'LIVE'
    print(f'{mode} CJM3 isolation / Chromium {browser.version}', flush=True)
    cases = [live] if not handle else [play_and_seek, direct_cue, early, timeout, blocked, sdk_error]
    failures = []
    count = 0
    for lang, prefix in [('en', ''), ('zh-CN', 'zh/')]:
        for size in SIZES:
            for scenario in cases:
                label = f'{mode} {lang} {size[0]}x{size[1]} {scenario.__name__}'
                try:
                    run_case(browser, base+prefix+PATH, lang, size, handle, scenario)
                except (AssertionError, PlaywrightError) as error:
                    print('FAIL', label, error, flush=True)
                    failures.append(label)
                else:
                    print('PASS', label, flush=True)
                count += 1
    print(f'{mode} {count-len(failures)}/{count} scenarios passed', flush=True)
    check(not failures, f'{mode} failed: {failures}')


# Replace only the two external dependencies. The generated HTML, styles,
# poster and test.js are served by the portal verifier's normal handler.
SDK = """
const mock = window.mock = {calls: [], muted: false, instances: 0};
let click;
window.addEventListener('click', e => { click = e; }, true);
window.YT = {Player: function(frame, {events}) {
    mock.instances++;
    mock.frame = frame;
    mock.emit = name => events[name]({target: this});
    this.seekTo = (time, ahead) => mock.calls.push(['seek', time, ahead]);
    this.playVideo = () => mock.calls.push(['play', !!(click?.isTrusted && click.eventPhase)]);
    this.isMuted = () => mock.muted;
    this.mute = () => { mock.muted = true; mock.calls.push(['mute']); };
}};
window.onYouTubeIframeAPIReady();
"""


def mock_setup(page, handle, errors, url):
    embeds = []

    def route_request(route):
        request = route.request
        if request.url == API:
            return route.fulfill(content_type='application/javascript', body=SDK)
        if request.url.split('?')[0] == EMBED and request.frame != page.main_frame:
            embeds.append(request.url)
            return route.fulfill(content_type='text/html', body='<!doctype html><title>Mock embed</title>')
        if request.is_navigation_request() and request.url != url:
            errors.append(f'unexpected navigation {request.url}')
            return route.abort()
        return handle(route)

    page.context.route('**/*', route_request)
    # Freeze before navigation so taps and assertions cannot move the 8 s boundary.
    page.clock.install(time='2026-12-30T12:00:00Z')
    page.clock.pause_at('2026-12-30T12:01:00Z')
    return embeds


def emit(page, event='onReady'):
    page.evaluate('event => mock.emit(event)', event)


def calls(page, *expected):
    actual = page.evaluate('mock.calls.splice(0)')
    check(actual == list(expected), f'Expected {expected}, got {actual}')


def selected(page, button, start, native=False):
    check(button.get_attribute('aria-current') == 'true' and
          page.locator('#isolation [data-start][aria-current="true"]').count() == 1,
          f'Expected one selection at {start}s')
    watch = page.locator(WATCH)
    expected = f'https://youtu.be/{VIDEO}' + (f'?t={start}' if start else '')
    check(watch.is_visible() and watch.get_attribute('href') == expected, f'Wrong watch link at {start}s')
    check(page.locator(COVER).is_hidden() and page.locator(COVER).get_attribute('aria-busy') is None,
          f'Cover still busy at {start}s')
    check(page.evaluate("""mock.instances === 1 && mock.frame === document.querySelector('#isolation-video')
                           && document.querySelectorAll('#film-player iframe').length === 1"""),
          'Player replaced or duplicated')
    embedded(page, start if native else None)
    in_view(page)


def cue(page, index):
    return page.locator('#isolation .cue').nth(index-1)


def play_and_seek(page):
    language = 1 if page.locator('html').get_attribute('lang') == 'zh-CN' else 2
    expected = []
    check(len(CHAPTERS) == 8 and len(TESTS) == 30, 'Expected 8 chapters, 28 tests and two bookends')
    for n, chapter in enumerate(CHAPTERS):
        end = CHAPTERS[n+1][0] if n+1 < len(CHAPTERS) else 29
        expected.append([chapter[language], TESTS[chapter[0]][0],
                         [[f'{i:02}', TESTS[i][language], TESTS[i][0], str(seconds(i))]
                          for i in range(chapter[0], end)]])
    actual = page.locator('#isolation .part').evaluate_all("""parts => parts.map(p => [
        p.querySelector('summary strong').textContent, p.querySelector('summary time').textContent,
        [...p.querySelectorAll('button.cue')].map(b => [b.querySelector('small').textContent,
            b.querySelector('span').textContent, b.querySelector('time').textContent, b.dataset.start])
    ])""")
    check(actual == expected, f'Wrong chapter, test label or timestamp: {actual}')
    check(page.locator('#isolation button[data-start]').count() == 31 and
          not page.locator('#isolation a[data-start]').count(), 'Missing buttons or external start links')
    emit(page)
    check(page.locator(FRAME).is_hidden() and page.locator(WATCH).is_hidden(), 'Premature reveal')
    calls(page)
    cover = page.locator(COVER)
    press(page, cover)
    calls(page, ['play', True])
    selected(page, cover, 0)
    press(page, page.locator('#isolation [data-expand]'))
    # One instance throughout, including reverse jumps and a return to 00:00.
    for i in [*range(1, 29), 29, 4, 27, 1, 0]:
        button = cue(page, i) if 1 <= i <= 28 else page.locator('#isolation .ends').nth(int(i == 29))
        press(page, button)
        calls(page, ['seek', seconds(i), True], ['play', True])
        selected(page, button, seconds(i))
    if page.evaluate('navigator.maxTouchPoints'):
        size = page.viewport_size
        page.set_viewport_size({'width': size['height'], 'height': size['width']})
        press(page, cue(page, 17))
        calls(page, ['seek', seconds(17), True], ['play', True])
        selected(page, cue(page, 17), seconds(17))

def direct_cue(page):
    # A first gesture can be a chapter selection, without a cover tap.
    emit(page)
    press(page, cue(page, 2))
    calls(page, ['seek', seconds(2), True], ['play', True])
    selected(page, cue(page, 2), seconds(2))


def pending(page):
    check(page.locator(COVER).get_attribute('aria-busy') == 'true' and
          page.locator(COVER).is_visible() and page.locator(FRAME).is_hidden() and
          page.locator(WATCH).is_hidden(), 'Expected pending start')
    embedded(page)
    calls(page)


def early(page):
    press(page, page.locator(COVER))
    pending(page)
    press(page, page.locator('#isolation [data-expand]'))
    press(page, cue(page, 1))
    press(page, cue(page, 28))
    pending(page)
    emit(page)
    calls(page, ['seek', seconds(28), True], ['play', False])
    page.clock.fast_forward(9000)
    selected(page, cue(page, 28), seconds(28))
    calls(page)


def timeout(page):
    press(page, cue(page, 1))
    page.clock.fast_forward(2000)
    press(page, cue(page, 3))
    page.clock.fast_forward(7999)
    pending(page)
    page.clock.fast_forward(1)
    selected(page, cue(page, 3), seconds(3), native=True)
    emit(page)
    emit(page, 'onAutoplayBlocked')
    selected(page, cue(page, 3), seconds(3), native=True)
    press(page, cue(page, 2))
    selected(page, cue(page, 2), seconds(2), native=True)
    calls(page)


def blocked(page):
    emit(page, 'onAutoplayBlocked')
    calls(page)
    press(page, page.locator(COVER))
    emit(page)
    calls(page, ['play', False])
    selected(page, page.locator(COVER), 0)
    emit(page, 'onAutoplayBlocked')
    calls(page, ['mute'], ['play', False])
    page.evaluate('mock.muted = false')  # Duplicate event even after manual unmute.
    emit(page, 'onAutoplayBlocked')
    calls(page)
    press(page, cue(page, 1))
    calls(page, ['seek', seconds(1), True], ['play', True])
    page.evaluate('mock.muted = true')
    emit(page, 'onAutoplayBlocked')
    calls(page)
    page.evaluate('mock.muted = false')
    emit(page, 'onAutoplayBlocked')
    calls(page, ['mute'], ['play', False])
    selected(page, cue(page, 1), seconds(1))


def sdk_error(page):
    press(page, page.locator(COVER))
    emit(page, 'onError')
    selected(page, page.locator(COVER), 0, native=True)
    calls(page)
