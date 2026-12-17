"""Check generated pages, assets, and local fragment links."""
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
from bs4 import BeautifulSoup
root=Path(__file__).resolve().parents[1]/'dist'
pages={p:BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser') for p in root.rglob('*.html')}
errors=[]
if root/'index.html' not in pages:
    errors.append('Missing GitHub Pages homepage at web/dist/index.html')
elif not pages[root/'index.html'].select_one('.chapter-map a[href]'):
    errors.append('index.html: missing chapter map links')

atlas = pages.get(root/'research-projects/index.html')
data = atlas and atlas.find(id='atlas-topic-data')
if not data:
    errors.append('Missing research map')
else:
    nodes = json.loads(data.string)
    directory = {a.get('id'): a['href'] for a in atlas.select('.atlas-directory a[href]')}
    expected = {node['id']: '../' + node['href'] for node in nodes}
    if not nodes or len(expected) != len(nodes) or directory != expected:
        errors.append('Research directory must link to every unique map node')
    for node in nodes:
        name = node['id'] + '.html'
        path = root/'research-projects'/'nodes'/name
        if node['href'] != path.relative_to(root).as_posix() or path not in pages:
            errors.append(f'{name}: missing or incorrect research page')
            continue
        article = pages[path].main
        for key, title in [('problem', 'Problem definition'), ('results', 'Known results'),
                           ('future', 'Future research direction')]:
            heading = article and article.find('h2', id=key)
            paragraph = heading and heading.find_next_sibling()
            if not heading or heading.get_text(strip=True) != title or not paragraph or paragraph.name != 'p' or not paragraph.get_text(strip=True):
                errors.append(f'{name}: missing or empty {title}')

preview = root.parent/'index.html'
preview_page = BeautifulSoup(preview.read_text(encoding='utf-8'), 'html.parser')
if root/'index.html' in pages:
    published = pages[root/'index.html']
    for selector in ('.entry-links a', '.toolbar a', 'a.overview', 'a.brand'):
        targets = [a['href'] for a in published.select(selector)]
        if [a['href'] for a in preview_page.select(selector)] != ['dist/' + url for url in targets]:
            errors.append(f'web/index.html: {selector} links must point to the built site')

for path,soup in [*pages.items(), (preview, preview_page)]:
    if len(soup.find_all('h1'))!=1: errors.append(f'{path.name}: expected one h1')
    ids=[x['id'] for x in soup.find_all(id=True)]
    if len(ids)!=len(set(ids)): errors.append(f'{path.name}: duplicate ids')
    for tag in soup.select('[href], [src]'):
        link=urlsplit(tag.get('href',tag.get('src','')))
        if link.scheme or link.netloc: continue
        dest=path.parent/unquote(link.path) if link.path else path
        dest=dest.resolve()
        if dest.is_dir(): dest=dest/'index.html'
        if not dest.exists(): errors.append(f'{path.name}: missing {link.path}')
        elif link.fragment and dest in pages and not pages[dest].find(id=unquote(link.fragment)):
            errors.append(f'{path.name}: missing fragment {link.path}#{link.fragment}')
    for img in soup.find_all('img'):
        if not img.get('alt'): errors.append(f'{path.name}: missing image alt text')
print('\n'.join(errors[:60]))
print(f'Checked {len(pages)} published pages and the local homepage; {len(errors)} errors')
raise SystemExit(bool(errors))
