"""Expose the verified offline bundle and its two recorded runs. Never execute ZIP contents."""
import hashlib
import json
import re
import zipfile
from html import escape
from pathlib import Path

FILE = 'FieldGuidance_Reproduction_1.0.0.zip'
DOWNLOAD = 'downloads/' + FILE
REPORT = 'field-guidance-reproduction.html'
SHA256 = 'f5d0d170e11026c27ba35757cc11bc99811d5a18270cbd6881d11f1d08d869f3'
IDS = '067 071 093 097 368 378 392 394'.split()
ROOT = 'FieldGuidance/'


def links(zh, url):
    label = '下载八项承重程序一键复算工具（ZIP）' if zh else 'Download the eight-program reproduction kit (ZIP)'
    report = '查看复算报告' if zh else 'View reproduction report'
    page = ('zh/' if zh else '') + REPORT
    return (f'<p><a download href="{url(DOWNLOAD)}">{label}</a> · '
            f'<a href="{url(page)}">{report}</a></p>')


def checked_report(out, lang):
    source = Path(__file__).parent/'assets'/FILE
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Field Guidance kit SHA-256 mismatch')
    target = out / DOWNLOAD
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_bytes(data)
    with zipfile.ZipFile(source) as z:
        path, = [p for p in z.namelist() if p.startswith(ROOT+'evidence/') and
                 '-'+lang+'-' in p and p.endswith('/report.json')]
        report = json.loads(z.read(path))
        recorded = z.read(path[:-4]+'html').decode('utf-8')
        if (report['language'] != lang or report['pass_count'] != 8 or not report['preflight']
                or report['inventory'] != {'zh':395,'en':395} or report['exit_code']
                or [r['id'] for r in report['runs']] != IDS):
            raise ValueError('Invalid recorded run ' + lang)
        for r in report['runs']:
            prefix = path.rsplit('/',1)[0]+'/'+r['id']
            raw = z.read(prefix+'.stdout')
            if (r['status'] != 'PASS' or r['exit'] != 0 or r['timeout'] or not r['identical']
                    or z.read(prefix+'.stderr') or raw != z.read(prefix+'.expected')
                    or hashlib.sha256(raw).hexdigest() != r['expected']['sha256']
                    or r['stdout'] != raw.decode('utf-8') or r['body']['zh'] != r['body']['en']):
                raise ValueError('Recorded output mismatch ' + r['id'])
            article = recorded.split('<article id="r'+r['id']+'">',1)[1].split('</article>',1)[0]
            notes = re.findall(r'<p(?: class="en" lang="en")?>([^<]+)</p>',article)
            if len(notes) != 2:
                raise ValueError('Missing bilingual reading ' + r['id'])
            r['summary'] = notes[0 if lang=='zh' else 1]
    return report


def topic(zh, absolute, out):
    lang = 'zh' if zh else 'en'
    def T(en, cn):
        return cn if zh else en
    run = checked_report(out, lang)
    folder = lang+'/07-engineering/field-guidance/'
    resources = absolute(folder+'54.html')
    title = T('Field Guidance · Reproduction report', '《场引组式》八项承重程序复算报告')
    desc = T('All eight programs reproduced the registered outputs byte for byte. Download the offline Python kit and inspect the counts, traces and sources.',
             '《场引组式》第五十四篇的八项承重程序均已复算，实际输出与登记结果逐字节一致。下载离线工具，逐项查看计数、运行输出与对应正文。')
    action = T('Download reproduction kit', '下载一键复算工具')
    guide = T('Extract the ZIP and run the following command in its folder with Python 3.12 or 3.13. No third-party packages or network access are needed.',
              '解压后进入工具目录，用 Python 3.12 或 3.13 执行以下命令。全程离线，无需安装第三方包。')
    note = T('The runs check finite examples, counts and traces. The general arguments are in the cited chapters. Both editions passed 395 resource checks each.',
             '中英文第 54 篇各 395 项资源均通过字节数与 SHA-256 校验。复算覆盖下列有限算例、计数与历程。一般情形的证明见对应正文。')
    command = 'python3 reproduce.py' + (' --lang zh' if zh else '')
    body = [f'<section class="section" id="reproduction"><div class="wrap" style="max-width:920px;overflow-wrap:anywhere">',
            f'<h2>8 / 8　{T("Passed","全部通过")}</h2><p>{run["utc"][:10]} · {escape(run["runtime"])} · {lang.upper()}</p>',
            f'<p>{note}</p><div class="actions"><a class="btn" download href="{absolute(DOWNLOAD)}">{action} · ZIP · 437 KiB</a>',
            f'<a href="{resources}#primary-evidence">{T("Chapter 54","第 54 篇")} ↗</a></div>',
            f'<p>{guide}</p><pre><code>{command}</code></pre>',
            f'<p>{T("Open report.html in the new runs subfolder. The kit includes both recorded runs and the tests.","运行后，在 runs 下的新目录打开 report.html。包内另附两版实测记录和自动测试。")}</p>',
            f'<p><small>v1.0.0 · ZIP SHA-256　<code>{SHA256}</code></small></p>']
    for r in run['runs']:
        num, res = r['id'], r['result']
        chapter = str(r['chapter'])
        md = folder+chapter+'.md'
        cite = 'https://github.com/carocean/cj.studio.self-manifestation/blob/'+run['source']+'/'+md
        text = absolute(folder+chapter+'.html')
        loc = f'第 {chapter} 篇' if zh else 'Chapter '+chapter
        anchors = ' · '.join(f'<a href="{cite}#L{a}-L{b}">L{a}–{b}</a>' for a,b in r['lines'])
        body.extend([f'<article id="r{num}" style="border-top:1px solid #ccd5d5;padding:1.6rem 0">',
                     f'<h3><a href="{resources}#fg-{num}">{num}</a> → <a href="{resources}#fg-{res}">{res}</a>　{escape(r["source"]["path"])}</h3>',
                     f'<p>{escape(r["summary"])}</p><p><a href="{text}">{loc} §{r["section"]}</a> · {anchors}</p>',
                     f'<details><summary style="cursor:pointer">{T("Run details and output","运行记录与实际输出")} · {r["stdout_size"]} B · {r["elapsed"]} s</summary>',
                     f'<p>Exit 0 · stderr 0 B · stdout = {res}</p>',
                     f'<p>{num} SHA-256　<code>{r["source"]["sha256"]}</code></p>',
                     f'<p>{res} / stdout SHA-256　<code>{r["expected"]["sha256"]}</code></p>'])
        if r.get('counts'):
            counts = json.dumps(r['counts'],indent=2)
            body.append(f'<h4>{T("Runtime counters","运行计数")}</h4><pre>{escape(counts)}</pre>')
        body.append(f'<h4>stdout</h4><pre style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(r["stdout"])}</pre></details></article>')
    return title, desc, ''.join(body)+'</div></section>'
