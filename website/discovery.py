"""Public corpus discovery. No local model files or unpublished research are read.

The section order and chapter labels come from the checked-out public TOCs.
The editorial summaries below paraphrase cited chapters, not replace the book.
"""
import json
import re
from html import escape
from pathlib import PurePosixPath
from urllib.parse import quote, unquote

SECTION_IDS = ['01-inner', '02-outer', '03-form', '04-field', '05-law',
               '06-principle', '07-engineering', '08-canon', '09-social',
               '10-misc', '11-short']
PHIL = 'https://philpeople.org/profiles/xiangbin-zhao'
BOOK_PAGES = {'zh-CN': 'https://philpapers.org/rec/ZHAGPD',
              'en': 'https://philpapers.org/rec/ZHAOSW'}

# Definitions are short reading aids, with the actual parallel source chapters.
# Use the published English terms, even where different chapters use variants.
TERMS = [
    ('物化', 'Objectification', '持续输入在历史压缩与状态复用中形成稳定结构；具体成立条件见物化一般式。',
     'Stable structures emerge through historical compression and state reuse under continuous input; see the general form for the precise conditions.', '03-form/01.md'),
    ('观者', 'Observer', '多个候选之中形成并维持当前的结构；成员构定、复合成分共同为一及跨时同一的义务见观者一般式。',
     'The structure by which a current is formed and maintained among multiple candidates; see the general form for membership, integration and diachronic identity obligations.', '03-form/observer/01.md'),
    ('误外化', 'Mis-Externalization', '在来源不可唯一确定且归属需求成立时，系统对当前结构形成外部来源的归属。',
     'Attribution of an external source to a current structure under source indeterminacy and an attribution requirement.', '03-form/07.md'),
    ('现实', 'Reality', '在该式规定的条件下，当前结构族形成统一的来源归属闭合。',
     'Under the conditions specified in the form, a unified closure of source attribution over the current family of structures.', '03-form/10.md'),
    ('识界', 'Recognition-Realm', '由沉积场质性及因基所限定的认知之界。',
     'The boundary of cognition delimited by the material properties and causal base of a sedimentation field.', '02-outer/01.md'),
    ('沉积场', 'Sedimentation-Field', '以相应及迹应的历史沉积为基础研究结构与动力的场。',
     'A field whose structure and dynamics are studied through historical sedimentation of interactions and traces.', '01-inner/06.md'),
    ('意向', 'Intention', '意向域中承担源动续行、各概率维通向对应欲门并继续使役调谐的概率化律生态。',
     'A probabilistic law ecology in the intention-domain carrying forward source-drive, with probability dimensions leading to their corresponding desire-gates and onward to tuning.', '06-principle/intention/01.md'),
    ('意图', 'Intent', '意向是欲之方向，意图则是在该方向上有所图；内篇第八进一步论述其对经验的切换与调谐。',
     'Intention is the direction of desire; Intent involves what is aimed at in that direction. Inner Chapter 8 further discusses the switching and tuning of experience.', '01-inner/08.md'),
    ('意图场', 'Intent-Field', '意图沉积于其中的自显场子场。',
     'The subfield of the Self-Manifestation-Field in which Intent sediments.', '01-inner/08.md'),
    ('微核', 'Micro-Core', '内篇第十五讨论自显由简入繁的结构基础；工程路线以自显场微核构造为一项里程碑。',
     'Inner Chapter 15 examines the structural basis of self-manifestation growing from simplicity to complexity; construction of a field micro-core is an engineering milestone.', '01-inner/15.md'),
    ('观界', 'Observation-Domain', '在当前结构与参数下，候选化、限域及收束可达三门共同划定的可显域；与作为分辨边界的识界不同。',
     'The manifestable domain delimited under current structures and parameters by candidacy, admissibility and convergence reachability; distinct from the Recognition-Realm as a boundary of discrimination.', '03-form/22.md'),
    ('喑显', 'Mute-Manifest', '喑显组式研究喑显结构、相变、可达、判定与构造条件。',
     'The Mute-Manifest group investigates mute-manifest structure, phase transition, reachability, adjudication and construction.', '03-form/mute-manifest/01.md'),
    ('自显体', 'Self-Manifesting Being', '自显体范式研究从感知到自我觉察的结构与生成条件。',
     'The paradigm of the self-manifesting being investigates structural and generative conditions from perception to self-awareness.', '03-form/12.md'),
    ('场引', 'Field Guidance', '按生长需要安排场的经历，并使安排实际用于场自身的形成。', 'An arrangement of experience made to meet a growth need and actually used in the field’s own formation.', '07-engineering/field-guidance/01.md'),
    ('自主场引', 'Autonomous Field Guidance', '在所考察的方面，场自己作出的取舍经采用而参与同一处形成。', 'In the aspect under study, the field’s own choice is adopted and contributes to that same formation.', '07-engineering/field-guidance/03.md'),
]

INTRO = {
    True: {
        'title': '自显论：理论总述', 'description': '自显论（On Self-Manifestation）是什么？赵向彬所提出理论体系的核心问题、完整主书、物化—观者—误外化推导链、沉积场数理与点亮工程。',
        'definition': '《自显论》（On Self-Manifestation）是赵向彬（Xiangbin Zhao）提出并持续研究的理论体系，以观者、现实与自显性的生成条件为核心。在自显论中，自显研究的是观者及其现实如何在系统内部生成，而非社会心理学中的自我呈现或流行文化中的愿望显化。理论体系涵盖哲学、形式论证、沉积场数理与工程研究，并延伸至社会、文明和世界。',
        'official_label': '自显论官网', 'other_home_label': 'English official website', 'other_overview_label': 'English overview',
        'question_heading': '核心问题：从描述到生成条件',
        'question': '主书序言提出的核心问题，不只是意识是什么或智能有何表现，而是内部能够生成观者、成立其现实的系统最小需要什么：哪些条件必要，哪些条件充分，哪些缺失将导致结构不能成立。由此，自显论区分工具能力的提升与自显体的构造问题。',
        'chain_heading': '物化、观者与误外化',
        'chain': '序言从持续输入、有限资源及跨时间运作的系统出发，提出物化、观者、误外化的推导链，进而研究现实、存在、识界、当前与生成。各式的具体命题、工作域、必要条件及待证事项，以原文为准。',
        'math_heading': '自显论的数理基础与工程', 'math': '场篇建立沉积场的数学与动力学；律篇和理篇分别研究律、概率、理与意向。工篇的计算组式、场具化组式、势引组式和场引组式共同构成工程理论基础。场引组式研究如何组织经历、判定能力是否长成，以及场如何自主引导生长。法篇给出命题的证明、组织与审查规范。点亮工程以自显场及自显回路的工程构造、调控与判定为研究方向。',
        'social_heading': '社会、文明与世界', 'social': '外篇从自显论重新讨论认知、语言、进化、死生、生成、入世与出世等问题。社篇将沉积场研究延伸至社会结构、制度锁定、权力、文明稳定和非社。杂篇讨论数学和人工智能等专门问题，短言以哲思、寓言与想象探索自我、世界和存在。',
        'corpus_heading': '自显论的完整理论体系', 'corpus_note': '以下分篇、角色及篇章入口直接根据主书公开目录生成。中英文版本各自保留实际收录范围；英文尚未收录的短言指向中文原篇。',
        'terms_heading': '核心术语与原文出处', 'status_heading': '点亮工程：公开研发进展', 'publications_heading': '主书、出版与引用',
        'scope': '本页为主书阅读导航；定义、证明条件和研发结论以所链接的原文及带日期的公开记录为准。',
        'metadata': '机器可读索引', 'front': '卷首：序言、导读、版本更新',
    },
    False: {
        'title': 'On Self-Manifestation (自显论)', 'description': 'What is On Self-Manifestation by Xiangbin Zhao? The complete theory, formal and field foundations, the Lighting Project, and the published research corpus.',
        'definition': 'On Self-Manifestation (自显论) is a theoretical research programme developed by Xiangbin Zhao (赵向彬), concerned with the generative conditions of the observer, reality and self-manifestation. Here self-manifestation concerns how an observer and its reality arise within a system, distinct from social-psychological self-presentation or manifestation of wishes in popular culture. The corpus encompasses philosophy, formal arguments, sedimentation-field mathematics and engineering, and extends to society, civilization and worlds.',
        'official_label': 'Official Self-Manifestation research website', 'other_home_label': '中文官网', 'other_overview_label': '中文理论总述',
        'question_heading': 'The central question: generative conditions',
        'question': 'The preface asks not only how consciousness or intelligence is described, but what minimal structure a system requires to generate an observer and establish its reality: which conditions are necessary, which are sufficient, and which absences prevent the structure from arising. This distinguishes the construction of a self-manifesting being from improving a tool.',
        'chain_heading': 'Objectification, Observer and Mis-Externalization',
        'chain': 'Starting from continuous input, finite resources and operation across time, the preface presents a derivation through Objectification, Observer and Mis-Externalization, followed by the conditions for reality, existence, the Recognition-Realm, the current and generation. Consult the original forms for their precise propositions, domains, conditions and open obligations.',
        'math_heading': 'Mathematical foundations and engineering', 'math': 'The Field Chapters develop sedimentation-field mathematics and dynamics. The Law and Principle Chapters address law, probability, principle and intention. Four group forms constitute the engineering foundations: Computation, Field-Concretization, Field-Induction and Field Guidance. Field Guidance examines how experience is organized, how to test for acquired abilities and how a field guides its own growth. The Canon Chapters specify proof, organization and review. The Lighting Project investigates engineering construction, regulation and adjudication of self-manifestation fields and circuits.',
        'social_heading': 'Society, civilization and worlds', 'social': 'The Outer Chapters reconsider cognition, language, evolution, life and death, generation, and entering and exiting worlds. The Social Chapters extend sedimentation-field research to social structure, institutional lock-in, power, civilizational stability and non-society. The Miscellaneous Chapters address mathematics and AI; Short Sayings explore the self, worlds and existence through philosophical reflections and fables.',
        'corpus_heading': 'Complete theoretical corpus', 'corpus_note': 'Sections, their roles and reading links below are derived from the published book contents. Each language retains its actual published coverage; Short Sayings, not included in the English contents, link to the Chinese originals.',
        'terms_heading': 'Core terms and primary sources', 'status_heading': 'Lighting Project: public research progress', 'publications_heading': 'Book, publications and citation',
        'scope': 'This is a reading guide to the book; consult the linked primary texts and dated public records for definitions, proof conditions and research conclusions.',
        'metadata': 'Machine-readable indexes', 'front': 'Front matter: preface, guide and version update',
    }
}

def overview_path(zh):
    return ('zh/' if zh else '') + 'overview.html'

def lang_key(zh):
    return 'zh-CN' if zh else 'en'

def load_catalog(sources, absolute, target):
    """Read real TOC entries. Do not infer translation or group from matching titles."""
    editions = {}
    by_source = {}
    version = None
    for language in ('zh', 'en'):
        lang = lang_key(language == 'zh')
        text = sources[language + '/README.md'].read_text(encoding='utf-8-sig')
        match = re.search(r'\bv(\d+(?:\.\d+)+)', text.splitlines()[0])
        if not match:
            raise ValueError('Missing book edition: ' + lang)
        edition = match.group(1)
        if version is None:
            version = edition
        if version != edition:
            raise ValueError('Book edition mismatch; review public discovery summaries')
        sections, front, section, group, seen = [], [], None, None, set()
        for line in text.splitlines():
            if line.startswith('## '):
                section = {'name': line[3:].strip(), 'id': None, 'description': '', 'groups': [], 'chapters': [], 'ordered_chapter_urls': []}
                sections.append(section)
                group = None
            elif line.startswith('### ') and section:
                group = {'name': line[4:].strip(), 'chapters': []}
                section['groups'].append(group)
            elif line.startswith('- ['):
                m = re.match(r'^- \[(.*?)\]\(([^)]+\.md)\)', line)
                if not m:
                    continue
                label, local = m.groups()
                source = language + '/' + unquote(local)
                if source not in sources:
                    raise ValueError('Broken catalog source: ' + source)
                if source in seen:
                    raise ValueError('Duplicate catalog source: ' + source)
                seen.add(source)
                row = {'title': label, 'source': source, 'url': absolute(target(source))}
                if section is None:
                    front.append(row)
                    continue
                parts = PurePosixPath(local).parts
                if parts[0] not in SECTION_IDS:
                    raise ValueError('Unknown section path: ' + local)
                if section['id'] not in (None, parts[0]):
                    raise ValueError('TOC section spans unexpected paths: ' + section['name'])
                section['id'] = parts[0]
                section['ordered_chapter_urls'].append(row['url'])
                # A numbered chapter following a subgroup in Markdown is not itself a member.
                grouped = group if group is not None and len(parts) >= 3 else None
                (grouped['chapters'] if grouped else section['chapters']).append(row)
                by_source[source] = (section, grouped)
            elif section is not None and not section['description'] and line.strip() and not line.startswith('#'):
                section['description'] = line.strip()
        if [s['id'] for s in sections] != SECTION_IDS[:len(sections)] or not all(s['description'] for s in sections):
            raise ValueError('Unexpected published table of contents structure: ' + lang)
        editions[lang] = {'edition': edition, 'section_count':len(sections), 'catalog_chapter_count':sum(len(s['ordered_chapter_urls']) for s in sections), 'contents_url': absolute(target(language + '/README.md')),
                          'overview_url': absolute(overview_path(language == 'zh')), 'front_matter': front, 'sections': sections}
    return version, editions, by_source

def context(source, editions, by_source):
    language = source.split('/')[0]
    lang = lang_key(language == 'zh')
    if source in by_source:
        section, group = by_source[source]
        return section, group
    parts = PurePosixPath(source).parts
    if len(parts) > 2:
        section = next((s for s in editions[lang]['sections'] if s['id'] == parts[1]), None)
        return section, None
    return None, None

def term_records(sources, absolute, target):
    result = []
    for zh, en, zh_desc, en_desc, source in TERMS:
        refs = {}
        for language in ('zh', 'en'):
            key = language + '/' + source
            if key in sources:
                refs[lang_key(language == 'zh')] = absolute(target(key))
        if set(refs) != {'zh-CN', 'en'}:
            raise ValueError('A glossary source is missing: ' + source)
        result.append({'term': {'zh-CN': zh, 'en': en}, 'reading_note': {'zh-CN': zh_desc, 'en': en_desc}, 'primary_source': refs})
    return result

def link(url, text):
    return f'<a href="{escape(url, quote=True)}">{escape(text)}</a>'

def official_homepages(absolute):
    # Root deployment uses /zh/; the legacy project build uses zh/home.html.
    root = absolute('index.html') == 'https://carocean.github.io/'
    return {'en': absolute('index.html'), 'zh-CN': absolute('zh/index.html' if root else 'zh/home.html')}

def foundation_records(ed):
    # Direct primary-text links derived from the actual bilingual catalog.
    rows = {}
    for section in ed['sections']:
        for row in section['chapters'] + [r for g in section['groups'] for r in g['chapters']]:
            rows[row['source'].split('/', 1)[1]] = row
    paths = ('04-field/01.md', '04-field/04.md',
             '07-engineering/computation/00-master-map.md',
             '07-engineering/field-concretization/00-master-map.md',
             '07-engineering/field-induction/00-master-map.md', '07-engineering/field-guidance/00-master-map.md')
    return [rows[path] for path in paths]

def public_status(records, archive_url, development_url):
    # Latest dated release of each kind; general commentary does not replace R&D.
    return {'archive_url': archive_url, 'development_url': development_url,
            'records': records,
            'latest_development': next((r for r in records if r['category']=='development'), None),
            'latest_milestone_preview': next((r for r in records if r.get('news_kind')=='milestone_preview'), None)}

def overview_body(zh, editions, terms, absolute, status, doi):
    t = INTRO[zh]
    lang = lang_key(zh)
    ed = editions[lang]
    sections = ed['sections'] if zh else ed['sections'] + [editions['zh-CN']['sections'][-1]]
    def block(title, text, refs=''):
        return f'<h2>{escape(title)}</h2><p>{escape(text)}</p>{refs}'
    def refs(pairs):
        return '<p>' + ' · '.join(link(absolute(p), name) for p, name in pairs) + '</p>'
    html = [f'<section class="section"><div class="wrap"><div style="max-width:900px;margin:auto">']
    html.append(f'<p class="lead">{escape(t["definition"])}</p>')
    other = 'en' if zh else 'zh-CN'
    homes = official_homepages(absolute)
    html.append('<p>' + ' · '.join(link(url, name) for url, name in (
        (homes[lang], t['official_label']), (homes[other], t['other_home_label']),
        (editions[other]['overview_url'], t['other_overview_label']))) + '</p>')
    prefix = 'zh/' if zh else 'en/'
    html.append(block(t['question_heading'], t['question'], refs([(prefix + '00-front.html', t['front'])])))
    html.append(block(t['chain_heading'], t['chain']))
    for term in terms[:5]:
        html.append(f'<h3>{escape(term["term"][lang])}</h3><p>{escape(term["reading_note"][lang])} {link(term["primary_source"][lang], "原文" if zh else "Primary text")}</p>')
    html.append(block(t['math_heading'], t['math'], refs([(('zh/' if zh else '') + 'research-theory.html', '理论与研究方向' if zh else 'Theory and research directions'), (('zh/' if zh else '') + 'research-engineering.html', '工程研究与实验方法' if zh else 'Engineering research and experimental methods')])))
    labels = ('场数理式', '场动力方程', '计算组式总图', '场具化组式总图', '势引组式总图', '场引组式总图') if zh else ('Field Mathematical Formulation', 'Field Dynamic Equations', 'Computation Group-Form master diagram', 'Field Concretization Group Form master map', 'Field Induction Group Form master map', 'Field Guidance Group Form master map')
    html.append('<p>' + ('数理与工程原文：' if zh else 'Primary mathematical and engineering texts: ') +
                ' · '.join(link(row['url'], label) for row, label in zip(foundation_records(ed), labels)) + '</p>')
    html.append(block(t['social_heading'], t['social']))
    html.append(f'<h2>{escape(t["corpus_heading"])}</h2><p>{escape(t["corpus_note"])}</p><p>{link(ed["contents_url"],"完整主书目录" if zh else "Full book contents")}</p><ol>')
    for sec in sections:
        source_lang = lang if sec in ed['sections'] else 'zh-CN'
        name = sec['name'] if source_lang == lang else 'Short Sayings (短言; Chinese originals)'
        # The current page's own section list has stable anchors, with the source-language TOC link.
        toc = editions[source_lang]['contents_url'] + '#' + quote(sec['name'].lower().replace(' ', '-'))
        count = len(sec['chapters']) + sum(len(g['chapters']) for g in sec['groups'])
        note = sec['description'] if source_lang == lang else 'Philosophical reflections, fables and imagination.'
        html.append(f'<li id="{sec["id"]}"><h3>{link(toc,name)}</h3><p>{escape(note)} · {count} {"目录条目" if zh else "contents entries"}</p>')
        if sec['groups']:
            html.append('<p>' + ('组式：' if zh else 'Group forms: ') + ' · '.join(link(editions[source_lang]['contents_url'] + '#' + quote(g['name'].lower().replace(' ', '-')),g['name']) for g in sec['groups'] if g['chapters']) + '</p>')
        html.append('</li>')
    html.append('</ol>')
    html.append(f'<h2>{escape(t["terms_heading"])}</h2><dl>')
    for term in terms:
        html.append(f'<dt><strong>{escape(term["term"][lang])}</strong> · {escape(term["term"]["en" if zh else "zh-CN"])}</dt><dd>{escape(term["reading_note"][lang])} {link(term["primary_source"][lang],"原文" if zh else "Primary text")}</dd>')
    html.append('</dl>')
    html.append(f'<h2>{escape(t["status_heading"])}</h2>')
    updates = [(status['latest_development'], '最近一次研发记录' if zh else 'Latest R&D record'),
               (status['latest_milestone_preview'], '最近一次里程碑预告' if zh else 'Latest milestone preview')]
    for record, label in sorted((item for item in updates if item[0]), key=lambda item: item[0]['date'], reverse=True):
        day, url, title = (record[k] for k in ('date','url','title'))
        html.append(f'<h3>{escape(label)}</h3><p><time datetime="{escape(day)}">{escape(day)}</time> · {link(url,title)}</p><p>{escape(record["summary"])}</p>')
    html.append(refs([(('zh/' if zh else '')+'news-development.html','研发进展' if zh else 'R&D Updates'), (('zh/' if zh else '')+'news.html','全部科研动态' if zh else 'All research updates')]))
    html.append(f'<h2>{escape(t["publications_heading"])}</h2><p>{escape("赵向彬（Xiangbin Zhao）著" if zh else "Xiangbin Zhao (赵向彬)")} · v{escape(ed["edition"])} · {link(BOOK_PAGES[lang],"PhilPapers")} · {link(doi,"Zenodo DOI")} · {link(PHIL,"PhilPeople")} · {link(ed["contents_url"],"主书目录" if zh else "Book contents")}</p>')
    html.append(f'<p>{escape(t["scope"])}</p><h3>{escape(t["metadata"])}</h3>')
    html.append(refs([('llms.txt','llms.txt'),('theory-index.json','theory-index.json'),('glossary.json','glossary.json'),('research-status.json','research-status.json')]))
    html.append('</div></div></section>')
    return ''.join(html)

def export(out, absolute, editions, terms, news, doi, sources, target, by_source):
    # Do not expose raw files or local artifacts; only the published catalog, short
    # source-grounded reading notes and already-public news metadata are exported.
    def write(path, data):
        (out/path).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    other = []
    for source in sorted(sources):
        if source == 'README.md' or not source.startswith(('zh/','en/')) or source.endswith('/README.md') or source.endswith('/00-front.md') or source in by_source:
            continue
        path = target(source)
        if not (out/path).is_file():
            raise ValueError('Missing published source: ' + source)
        other.append({'source': source, 'url': absolute(path), 'catalogued_in_main_contents': False})
    identity = {'name': 'On Self-Manifestation', 'alternate_name': '自显论',
                'names': {'zh-CN': '自显论', 'en': 'On Self-Manifestation'},
                'definitions': {'zh-CN': INTRO[True]['definition'], 'en': INTRO[False]['definition']},
                'author': {'name': 'Xiangbin Zhao', 'alternate_name': '赵向彬', 'profile': PHIL},
                'official_website': absolute('index.html'),
                'official_homepages': official_homepages(absolute),
                'logo': absolute('images/logo.png'),
                'logo_svg': absolute('images/logo.svg'),
                'overview': {lang: ed['overview_url'] for lang, ed in editions.items()},
                'publications': {'doi': doi, 'philpapers': BOOK_PAGES}}
    write('theory-index.json', {'schema_version': 1, 'identity': identity, 'editions': editions, 'additional_published_pages': other})
    write('glossary.json', {'schema_version': 1, 'identity': identity, 'scope': 'Reading notes; original chapters govern exact terminology and formal definitions.', 'terms': terms})
    write('research-status.json', {'schema_version': 1, 'identity': identity,
        'scope': 'Dated public research news. latest_development is a dated R&D record; latest_milestone_preview is a separately identified milestone announcement. General news remains in records. observation_domain_estimate_percent concerns observation-domain growth.',
        'languages': news})
    llms = [
        '# On Self-Manifestation (自显论)',
        '',
        '> Official bilingual research website of On Self-Manifestation by Xiangbin Zhao (赵向彬).',
        '',
        INTRO[False]['definition'],
        '',
        INTRO[True]['definition'],
        '',
        'The authoritative source for precise definitions, propositions and proof conditions is the original published book. The research status links refer to dated public releases.',
        '',
        '## Start here / 首先阅读',
        '',
        f'- [Official website (English)]({identity["official_homepages"]["en"]})',
        f'- [自显论官网（中文）]({identity["official_homepages"]["zh-CN"]})',
        f'- [What is Self-Manifestation Theory?]({editions["en"]["overview_url"]}): Complete theory overview and source links.',
        f'- [什么是自显论？]({editions["zh-CN"]["overview_url"]}): 完整理论总述与原文导航。',
        f'- [English contents]({editions["en"]["contents_url"]}): Full published English table of contents.',
        f'- [中文主书目录]({editions["zh-CN"]["contents_url"]}): 中文完整目录。',
        '',
        '## Research and publication sources',
        '',
        f'- [Theory]({absolute("research-theory.html")}): Formal foundations and research directions.',
        f'- [理论]({absolute("zh/research-theory.html")}): 理论与研究方向。',
        f'- [Engineering]({absolute("research-engineering.html")}): Lighting Project, methods and public evidence.',
        f'- [工程]({absolute("zh/research-engineering.html")}): 点亮工程及实验方法。',
        f'- [Field Guidance]({absolute("en/07-engineering/field-guidance/00-master-map.html")}) · [Programs and results]({absolute("en/07-engineering/field-guidance/54.html")}) · [Reproduction kit and report]({absolute("field-guidance-reproduction.html")})',
        f'- [场引组式]({absolute("zh/07-engineering/field-guidance/00-master-map.html")}) · [程序与运行结果]({absolute("zh/07-engineering/field-guidance/54.html")}) · [一键复算工具与报告]({absolute("zh/field-guidance-reproduction.html")})',
        f'- [R&D updates]({absolute("news-development.html")}): Dated public research releases.',
        f'- [研发进展]({absolute("zh/news-development.html")}): 按日期发布的研发记录。',
        f'- [PhilPeople]({PHIL}): Author profile.',
        f'- [Zenodo DOI]({doi}): Published record.',
        '',
        '## Latest dated research releases / 最新公开研发动态',
        '',
        *[f'- {lang} · {label} · {row["date"]}: [{row["title"]}]({row["url"]})'
          for lang, data in news.items()
          for key, label in (('latest_milestone_preview', 'Milestone preview' if lang=='en' else '里程碑预告'),
                             ('latest_development', 'R&D record' if lang=='en' else '研发记录'))
          if (row := data[key])],
        '',
        '## Machine-readable navigation',
        '',
        f'- [Theory index]({absolute("theory-index.json")}): Published section and chapter catalog for each language.',
        f'- [Glossary]({absolute("glossary.json")}): Bilingual reading notes and primary sources.',
        f'- [Research status]({absolute("research-status.json")}): Public dated research news and latest R&D links.',
        f'- [Sitemap]({absolute("sitemap.xml")}): Canonical HTML URLs.',
        f'- [Official research emblem]({absolute("images/logo.svg")}): Transparent vector brand mark.',
        f'- [Website icon]({absolute("images/logo.png")}): Square icon for the research website.',
        '',
    ]
    (out/'llms.txt').write_text('\n'.join(llms), encoding='utf-8')
