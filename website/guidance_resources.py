"""Build the public chapter 54 downloads from checked, published text only."""
from pathlib import Path
import re
import zipfile
import guidance_extract
from guidance_reproduction import links

def publish(body, raw, source, out, zh):
    lang = 'zh' if zh else 'en'
    script = Path(guidance_extract.__file__).read_text(encoding='utf-8')
    if script != raw.split('~~~python\n',1)[1].split('~~~\n',1)[0]:
        raise ValueError('Chapter 54 extractor drift')
    files = guidance_extract.resources(raw)
    folder = out / 'downloads'
    folder.mkdir(exist_ok=True, parents=True)
    archive = 'field-guidance-v1.0-' + lang + '.zip'
    ch46 = source.with_name('46.md').read_bytes()
    if len(re.findall(rb'^    [01] ', ch46, re.M)) != 8:
        raise ValueError('Check Chapter 46 input table')
    support = ('场引中的着色作用区分式_v1.0.txt' if zh else
               '46_The_Discrimination_Form_of_Coloring_Action_in_Field_Guidance_v1.0.txt')
    instructions = ('场引组式 v1.0 · 第五十四篇\n395 项资源已按登记路径展开。另附第四十六篇供 extra/check28.py 读表。\n在解压目录中运行以下命令，逐行对照 expected/practice.txt。\n'
                    if zh else 'Field Guidance v1.0 · Chapter 54\nThe 395 resources are in their registered locations. Chapter 46 supplies the table for extra/check28.py.\nFrom the extracted directory, run the commands below and compare the output with expected/practice.txt.\n')
    instructions += 'cd work/32\npython3 practice.py\n'
    with zipfile.ZipFile(folder/archive, 'w') as z:
        for p, data in [*files.items(), (Path('work/28')/support,ch46), (Path('README.txt'),instructions.encode())]:
            z.writestr(zipfile.ZipInfo(p.as_posix()),data,compress_type=zipfile.ZIP_DEFLATED)
    # The resource pairs are adjacent in both published indices.
    headings = re.findall(r'^(?:资源 |Resource )(\d{3})[　 ]+(?:源码|source code)[　 ]+([^\n]+)\n[^\n]*(?:作用：承重|Role: load-bearing)',raw,re.M)
    if [i for i,_ in headings] != '067 071 093 097 368 378 392 394'.split():
        raise ValueError('Check load-bearing evidence list')
    body, n = re.subn(r'<p>(【资源 |\[Resource )(\d{3})( 起】| start\])</p>',
                      r'<p id="fg-\2">\1\2\3</p>',body)
    if n != 395:
        raise ValueError('Missing resource anchors')
    from html import escape
    code, result = ('源码','结果') if zh else ('Code','Output')
    rows = ''.join(f'<li>{escape(label.strip())} · <a href="#fg-{num}">{code} {num}</a> · <a href="#fg-{int(num)+1:03}">{result} {int(num)+1:03}</a></li>' for num,label in headings)
    download = '下载 395 项资源（ZIP）' if zh else 'Download all 395 resources (ZIP)'
    title = '八项承重程序及对应结果' if zh else 'Eight load-bearing programs and their outputs'
    guide = '取出与复算' if zh else 'Extraction and reproduction'
    menu = (f'<p><a download href="../../../downloads/{archive}">{download}</a> · <a href="#reproduce">{guide}</a></p>'
            f'<details open><summary id="primary-evidence"><strong>{title}</strong></summary><ul>{rows}</ul></details>')
    menu = links(zh, lambda path: '../../../' + path) + menu
    body = body.replace('</h1>','</h1>'+menu,1)
    return re.sub(r'(<h3[^>]*>1\.5\s)',r'<div id="reproduce"></div>\1',body,count=1)
