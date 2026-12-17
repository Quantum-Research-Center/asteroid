"""Generate the asteroid research atlas from the book's chapters and sections."""
import html
import json
from bs4 import BeautifulSoup

FIELDS = [
    ('Observations and measurement', ('Astrometry', 'Photometry', 'Spectroscopy', 'Radar,')),
    ('Dynamics and populations', ('Populations', 'Orbital', 'Rotation', 'Binaries')),
    ('Surfaces and composition', ('Scattering', 'Surface-Colour', 'Taxonomy')),
    ('Interiors and physical properties', ('Size,', 'Thermal Emission', 'Internal Thermal', 'Rubble Piles')),
    ('Origins and evolution', ('Formation', 'Collisions', 'Active Asteroids')),
    ('Computation and inference', ('Mathematical', 'How Asteroid', 'Numerical', 'Statistical', 'Reproducible', 'From Observations')),
    ('Exploration and samples', ('Spacecraft', 'Returned Samples', 'Comparative', 'Asteroids as')),
    ('Planetary defence and applications', ('Impacts', 'Resources', 'Open Problems')),
]

def research_nodes(chapters, folder):
    """Match each map entry to its editable page and related book reading."""
    nodes = []

    def add(node_id, label, parent=None, reading=None):
        source = folder / (node_id + '.html')
        article = BeautifulSoup(source.read_text(encoding='utf-8'), 'html.parser')
        if not article.h1 or article.h1.get_text(strip=True) != label:
            raise ValueError(f'{source}: heading must match {label!r}')
        question = article.select_one('#problem + p')
        if not question:
            raise ValueError(f'{source}: missing problem definition')
        node = dict(id=node_id, label=label, parent=parent['id'] if parent else None,
                    branch=parent['branch'] if parent and parent['parent'] else label,
                    description=question.get_text(' ', strip=True),
                    href='research-projects/nodes/' + source.name)
        if reading:
            node['reading'] = reading
        nodes.append(node)
        return node

    root = add('asteroid-research', 'Asteroid research', reading='index.html#chapter-map-heading')
    grouped = [[] for _ in FIELDS]
    for chapter in chapters:
        for i, (_, prefixes) in enumerate(FIELDS):
            if chapter['title'].startswith(prefixes):
                grouped[i].append(chapter)
                break
        else:
            raise ValueError(f"Assign a research field to {chapter['title']!r} in FIELDS")
    for i, ((label, _), group) in enumerate(zip(FIELDS, grouped), 1):
        field = add(f'field-{i}', label, root)
        for chapter in group:
            reading = chapter['slug'] + '.html'
            area = add('area-' + chapter['slug'], chapter['title'], field, reading)
            for j, section in enumerate(chapter['sections'], 1):
                if section['title'].lower() in ('references', 'bibliography'):
                    continue
                add(f"{area['id']}-topic-{j}", section['title'], area, reading + '#' + section['id'])
    sources = {source.stem for source in folder.glob('*.html')}
    unused = sources - {node['id'] for node in nodes}
    if unused:
        raise ValueError(f'Unlinked research pages: {sorted(unused)}')
    return nodes


def render_map(nodes, children):
    def entry(node):
        link = f'<a id="{node["id"]}" href="{node["href"]}">{html.escape(node["label"])}</a>'
        child_nodes = children[node['id']]
        if not child_nodes:
            return link
        items = ''.join(f'<li>{entry(child)}</li>' for child in child_nodes)
        if not node['parent']:
            return f'<p>{link}</p><ul>{items}</ul>'
        label = html.escape(node['label'])
        if node['id'].startswith('area-'):
            label = f"Chapter {int(node['id'].split('-')[1])} · {label}"
        return f'<details><summary>{label}</summary><p>{link}</p><ul>{items}</ul></details>'

    directory = entry(nodes[0])
    data=json.dumps(nodes,ensure_ascii=False).replace('<','\\u003c')
    return '''<section class="research-atlas" aria-labelledby="atlas-heading">
<div class="atlas-intro"><div><h2 id="atlas-heading">Map of asteroid research</h2><p>Follow a field into its research areas, questions, and methods.</p></div><p id="atlas-map-count"></p></div>
<div class="atlas-workspace"><aside class="atlas-explorer" aria-label="Explore asteroid research">
<label for="atlas-search">Find a research topic</label><input id="atlas-search" type="search" placeholder="Try light curves, thermal, uncertainty…" autocomplete="off">
<label for="atlas-branch">Research field</label><select id="atlas-branch"><option value="">All fields</option></select>
<label for="atlas-depth">Level of detail</label><select id="atlas-depth"><option value="3">All research topics</option><option value="2">Fields and research areas</option><option value="1">Main fields</option></select>
<p id="atlas-results-status" role="status"></p><div id="atlas-results" class="atlas-results" aria-label="Matching topics"></div>
<div class="atlas-legend"><p class="kicker">Research fields</p><div id="atlas-legend"></div></div>
</aside><section class="atlas-graph-panel" aria-label="Interactive research map">
<p class="atlas-graph-heading">Asteroid research · Fields, areas, and topics</p>
<canvas id="atlas-graph" tabindex="0" aria-label="Asteroid research graph. Drag to pan, scroll to zoom. Arrow keys pan, plus and minus zoom, and Home fits the graph. Use search or the text directory to select a topic."></canvas>
<div class="atlas-graph-controls"><button id="atlas-zoom-in" aria-label="Zoom in" type="button">+</button><button id="atlas-zoom-out" aria-label="Zoom out" type="button">−</button><button id="atlas-fit" type="button">Fit graph</button></div>
<p class="atlas-graph-help">Drag to explore · Scroll to zoom · Select a topic</p>
</section><aside id="atlas-detail" class="atlas-detail" aria-label="Selected research topic" aria-live="polite"></aside></div>
<p class="atlas-note">The map groups topics by research field. Each page proposes a study based on the book. These proposals do not imply an active project.</p>
<details class="atlas-directory"><summary>Browse the research topic directory</summary><p>Open any topic to read its problem definition, known results and proposed research direction.</p>'''+directory+'''</details>
<noscript><p>The interactive graph requires JavaScript. Use the research topic directory above to open any research page.</p></noscript>
<script id="atlas-topic-data" type="application/json">'''+data+'''</script>
<script defer src="assets/research-map.js"></script></section>'''


def research_pages(nodes, folder):
    by_id = {node['id']: node for node in nodes}
    children = {key: [] for key in by_id}
    for node in nodes:
        if node['parent']:
            children[node['parent']].append(node)

    def link(node):
        return f'<a href="{node["href"]}">{html.escape(node["label"])}</a>'

    yield 'research-projects/index.html', 'Research Projects', (folder/'index.html').read_text(encoding='utf-8').replace(
        '<!-- RESEARCH MAP -->', render_map(nodes, children))
    for node in nodes:
        key = node['id']
        crumbs = [f'<a href="research-projects/index.html#{key}">Research map</a>']
        parent = by_id.get(node['parent'])
        while parent:
            crumbs.insert(1, link(parent))
            parent = by_id.get(parent['parent'])
        body = '<nav aria-label="Research path">' + ' / '.join(crumbs) + '</nav>'
        if key.startswith('area-'):
            body += f'<p class="kicker">Chapter {int(key.split("-")[1])}</p>'
        body += (folder/'nodes'/(key+'.html')).read_text(encoding='utf-8')
        if node.get('reading'):
            body += f'<p><a href="{html.escape(node["reading"])}">Read the related book section</a></p>'
        if children[key]:
            body += '<h2>Explore related topics</h2><ul>'
            body += ''.join(f'<li>{link(child)}</li>' for child in children[key])
            body += '</ul>'
        yield node['href'], node['label'], body
