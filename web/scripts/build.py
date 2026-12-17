#!/usr/bin/env python3
"""Build the web edition from the book's canonical LaTeX source."""
from pathlib import Path
import argparse, concurrent.futures, hashlib, html, json, os, re, shutil, subprocess, tempfile
from bs4 import BeautifulSoup
from research_map import research_nodes, research_pages
ROOT=Path(__file__).resolve().parents[2]
WEB=ROOT/'web'; OUT=WEB/'dist'
SOURCE=ROOT/'Asteroid Research Encyclopedia.tex'

def clean_title(s):
    s=re.sub(r'\\\\\s*',' ',s)
    return re.sub(r'\\[a-zA-Z]+|[{}]','',s).strip()

def chapter_map(chapters):
    """Render a linked thematic tree, usable without JavaScript."""
    themes = [
        ('Foundations and populations', ('Asteroids as', 'Mathematical and', 'How Asteroid', 'Formation and', 'Populations and', 'Orbital and')),
        ('Observations and exploration', ('Astrometry and', 'Photometry and', 'Spectroscopy,', 'Radar,', 'Spacecraft Exploration', 'Returned Samples')),
        ('Physical properties and surfaces', ('Size,', 'Rotation and', 'Scattering,', 'Surface-Colour', 'Taxonomy,', 'Thermal Emission', 'Internal Thermal')),
        ('Evolution and interacting bodies', ('Collisions and', 'Rubble Piles', 'Binaries,', 'Active Asteroids')),
        ('Computation and inference', ('Numerical Methods', 'Statistical Inference', 'Reproducible Computational', 'From Observations')),
        ('Applications and open questions', ()),
    ]
    groups = [[] for _ in themes]
    for chapter in chapters:
        group = next((i for i, (_, prefixes) in enumerate(themes) if chapter['title'].startswith(prefixes)), len(themes)-1)
        groups[group].append(chapter)
    branches = []
    for (title, _), group in zip(themes, groups):
        if not group:
            continue
        nodes = ''.join(f'<li><a href="{c["slug"]}.html">{html.escape(c["title"])}</a></li>' for c in group)
        branches.append(f'<details class="map-branch" open><summary>{title}<span>{len(group)} chapters</span></summary><ul>{nodes}</ul></details>')
    return '''<section class="chapter-map" aria-labelledby="chapter-map-heading">
<div class="map-heading"><h2 id="chapter-map-heading">A map of the book</h2><button type="button" id="map-toggle" hidden>Collapse branches</button></div>
<p id="map-description">Follow a branch to explore related chapters. Select any chapter to start reading. These connections group topics rather than prescribe prerequisites.</p>
<nav class="map-tree" aria-label="Chapter graph" aria-describedby="map-description"><div class="map-root">Asteroid Research<small>Observations · models · evidence</small></div><div class="map-branches">'''+''.join(branches)+'''</div></nav></section>'''

def diagram(item):
    name, code=item
    target=OUT/'assets'/f'{name}.svg'
    if target.exists(): return
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        pre=r'''\documentclass[tikz,border=8pt]{standalone}
\usepackage{amsmath,amssymb,bm,pgfplots}
\usetikzlibrary{arrows.meta,calc,angles,quotes,positioning,shapes.geometric,fit,decorations.pathreplacing}
\pgfplotsset{compat=1.18,ydir/.style={y dir=#1}}
\definecolor{ChapterColor}{HTML}{1F4E79}
\definecolor{OrbitGray}{HTML}{6B7280}
\begin{document}
'''
        (p/'diagram.tex').write_text(pre+code+'\n\\end{document}\n', encoding='utf-8')
        run=subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','diagram.tex'],cwd=p,stdout=subprocess.PIPE)
        if run.returncode:
            raise RuntimeError(f'Diagram {name} failed: '+run.stdout.decode(errors='replace')[-1600:])
        subprocess.run(['pdftocairo','-svg',str(p/'diagram.pdf'),str(target)],check=True,stdout=subprocess.DEVNULL)

def build():
    OUT.mkdir(exist_ok=True); (OUT/'assets').mkdir(exist_ok=True)
    (OUT/'.nojekyll').touch()
    pandoc = shutil.which('pandoc')
    if not pandoc and os.name == 'nt':
        candidate = Path(os.environ.get('LOCALAPPDATA', '')) / 'Pandoc' / 'pandoc.exe'
        if candidate.is_file():
            pandoc = str(candidate)
    if not pandoc:
        raise RuntimeError('Pandoc is required to build the web edition.')
    render_diagrams = bool(shutil.which('pdflatex') and shutil.which('pdftocairo'))
    shutil.copy2(ROOT/'LICENSE',OUT/'LICENSE')
    shutil.copy2(WEB/'NOTICE',OUT/'NOTICE')
    for asset in (WEB/'assets').iterdir(): shutil.copy2(asset, OUT/'assets'/asset.name)
    source=SOURCE.read_text(encoding='utf-8')
    source=re.sub(r'\\(?:url|href)\{[^}]*\}',lambda m:m[0].replace('%',r'\%'),source)
    # Strip LaTeX comments without swallowing escaped percent signs.
    source=re.sub(r'(?m)(?<!\\)%.*$','',source)
    matches=list(re.finditer(r'(?m)^\\chapter(?!\*)(?:\[[^\]]*\])?\{([^}]+)\}',source))
    chapters=[]; diagrams=[]
    for i,m in enumerate(matches):
        title=clean_title(m[1]); slug=f'{i+1:02d}-'+re.sub(r'[^a-z0-9]+','-',title.lower()).strip('-')
        content=source[m.end():matches[i+1].start() if i+1<len(matches) else source.index(r'\end{document}')]
        def picture(m):
            if not render_diagrams:
                return r'\textit{[Diagram omitted: install TeX Live and Poppler to render this figure.]}'
            code=m[0]; name='diagram-'+hashlib.sha256(code.encode()).hexdigest()[:14]
            diagrams.append((name,code))
            return r'\includegraphics{assets/'+name+'.svg}'
        content=re.sub(r'\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}',picture,content,flags=re.S)
        def bibliography(m):
            entries=re.split(r'\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}',m[1])
            return '\n\\section*{References}\n\\begin{enumerate}\n'+''.join(r'\item\hypertarget{bib-'+entries[j]+'}{} '+entries[j+1] for j in range(1,len(entries),2))+'\n\\end{enumerate}\n'
        content=re.sub(r'\\begin\{thebibliography\}\{[^}]*\}(.*?)\\end\{thebibliography\}',bibliography,content,flags=re.S)
        content=re.sub(r'\\cite[pt]?(?:\[[^\]]*\])?\{([^}]+)\}',lambda m:'['+', '.join(r'\hyperlink{bib-'+k.strip()+'}{'+k.strip()+'}' for k in m[1].split(','))+']',content)
        document='\\documentclass{book}\n\\begin{document}\n'+content+'\n\\end{document}'
        result=subprocess.run([pandoc,'-f','latex','-t','html5','--mathjax','--wrap=none'],input=document,text=True,encoding='utf-8',capture_output=True)
        if result.returncode: raise RuntimeError(f'{title}: {result.stderr}')
        soup=BeautifulSoup(result.stdout,'html.parser')
        for img in soup.find_all('img'):
            caption=img.find_parent('figure')
            text=caption.find('figcaption').get_text(' ',strip=True) if caption and caption.find('figcaption') else 'Scientific diagram from the manuscript'
            img['alt']=text; img['loading']='lazy'
        for n,math in enumerate(soup.select('.math.display'),1):
            labels=re.findall(r'\\label\{([^}]+)\}',math.get_text())
            for label in labels:
                anchor=soup.new_tag('span',id=label)
                anchor['data-equation']=str(n)
                math.insert_before(anchor)
        sections=[{'title':h.get_text(' ',strip=True),'id':h.get('id',h.parent.get('id',''))} for h in soup.find_all('h1')]
        # Pandoc maps the book's sections to h1; reserve h1 for the chapter title.
        for h in soup.find_all(re.compile('^h[1-5]$')): h.name='h'+str(int(h.name[1])+1)
        chapters.append(dict(title=title,slug=slug,body=str(soup),sections=sections))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: list(pool.map(diagram,dict(diagrams).items()))
    targets={}
    for c in chapters:
        for tag in BeautifulSoup(c['body'],'html.parser').find_all(id=True): targets.setdefault(tag['id'],c['slug']+'.html')
    for c in chapters:
        soup=BeautifulSoup(c['body'],'html.parser'); local={x['id'] for x in soup.find_all(id=True)}
        for a in soup.select('a[href^="#"]'):
            key=a['href'][1:]
            if key not in local and key in targets: a['href']=targets[key]+'#'+key
        for a in soup.select('a[data-reference]'):
            key=a.get('data-reference')
            dest=soup.find(id=key)
            if dest and dest.get('data-equation'): a.string='('+dest['data-equation']+')'
            elif dest:
                heading=dest if dest.name.startswith('h') else dest.find(re.compile('^h[1-6]$'))
                a.string=heading.get_text(' ',strip=True) if heading else 'diagram' if key.startswith('fig:') else key
        bib_numbers={x['id']:str(n) for n,x in enumerate(soup.select('[id^="bib-"]'),1)}
        for a in soup.select('a[href^="#bib-"]'):
            if a['href'][1:] in bib_numbers: a.string=bib_numbers[a['href'][1:]]
        c['body']=str(soup)
    nav=''.join(f'<li><a href="{c["slug"]}.html">{html.escape(c["title"])}</a></li>' for c in chapters)
    # The editable homepage links into dist/ when opened directly. Published
    # pages already live in dist/, so use book-relative paths in the template.
    source_page = BeautifulSoup((WEB/'index.html').read_text(encoding='utf-8'), 'html.parser')
    for link in source_page.select('a[href^="dist/"]'):
        link['href'] = link['href'].removeprefix('dist/')
    template = str(source_page)
    def page(title,body=None,current='index.html',toc='',pager=''):
        soup=BeautifulSoup(template,'html.parser')
        if current == 'research-projects/index.html':
            soup.body['class'] = ['research-page']
            soup.select_one('#navigation').decompose()
            soup.select_one('#menu').decompose()
            soup.select_one('.toolbar a[href="index.html"]').string = '← Back to the book'
        else:
            chapter_list=soup.select_one('ol.chapters')
            chapter_list.clear()
            chapter_list.extend(BeautifulSoup(nav,'html.parser'))
            if current.startswith('research-projects/nodes/'):
                soup.select_one('nav a[href="research-projects/index.html"]')['aria-current']='location'
            else:
                soup.select_one(f'nav a[href="{current}"]')['aria-current']='page'
        if body is None:
            soup.select_one('#start-reading')['href']=chapters[0]['slug']+'.html'
            return str(soup).replace('<!-- CHAPTER MAP -->',chapter_map(chapters))
        soup.title.string=f'{title} · Asteroid Research'
        soup.main.clear()
        soup.main.extend(BeautifulSoup(body+pager,'html.parser'))
        if toc:
            soup.select_one('.on-page').extend(BeautifulSoup(toc,'html.parser'))
        if '/' in current:
            depth = len(Path(current).parts)-1
            for tag in soup.select('[href], [src]'):
                for attribute in ('href', 'src'):
                    url = tag.get(attribute, '')
                    if url and not url.startswith(('#', '/', 'https:', 'http:', 'mailto:', 'data:')):
                        tag[attribute] = '../'*depth + url
        return str(soup)
    projects = WEB/'research-projects'
    nodes = research_nodes(chapters, projects/'nodes')
    (OUT/'research-projects'/'nodes').mkdir(parents=True, exist_ok=True)
    for path, title, body in research_pages(nodes, projects):
        (OUT/path).write_text(page(title, body, current=path), encoding='utf-8')
    (OUT/'index.html').write_text(page('Web edition'), encoding='utf-8')
    for i,c in enumerate(chapters):
        toc='<p>On this page</p>'+''.join(f'<a href="#{html.escape(s["id"])}">{html.escape(s["title"])}</a>' for s in c['sections'])
        pager='<nav class="pager" aria-label="Chapter navigation">'
        for n,label in [(i-1,'Previous chapter'),(i+1,'Next chapter')]:
            if 0<=n<len(chapters): pager+=f'<a href="{chapters[n]["slug"]}.html"><small>{label}</small>{html.escape(chapters[n]["title"])}</a>'
        pager+='</nav>'
        body='<div class="title-page"><p class="kicker">Asteroid Research</p><h1>'+html.escape(c['title'])+'</h1></div>'+c['body']
        (OUT/(c['slug']+'.html')).write_text(page(c['title'],body,c['slug']+'.html',toc,pager), encoding='utf-8')
    index=[]
    for c in chapters:
        soup=BeautifulSoup(c['body'],'html.parser')
        index.append(dict(title=c['title'],url=c['slug']+'.html',text=soup.get_text(' ',strip=True)))
    (OUT/'search.json').write_text(json.dumps(index,ensure_ascii=False), encoding='utf-8')
    shutil.copy2(SOURCE,OUT/'book-source.tex')
    pdf=ROOT/'Asteroid Research Encyclopedia.pdf'
    if pdf.exists(): shutil.copy2(pdf,OUT/'book.pdf')
    print(f'Built {len(chapters)} chapters and {len(dict(diagrams))} diagrams in {OUT}')
if __name__=='__main__': build()
