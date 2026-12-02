"""Smoke checks do not solve or grade learner TODOs."""
import ast
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import sys
import pytest
from config import load_config
from model_provider import normalize_provider, ProviderConfig, build_chat_model
from vi_text import split_sentences, normalize_text, find_known_locations

ROOT = Path(__file__).resolve().parents[2]

@pytest.mark.parametrize('filename,count,turns,questions', [('conversations.json', 10, 101, 14), ('advanced_long_context.json', 1, 16, 3)])
def test_dataset_contract(filename, count, turns, questions):
    data = json.loads((ROOT / 'lab/raw-data' / filename).read_text(encoding='utf-8'))
    assert len(data) == count and sum(len(c['turns']) for c in data) == turns
    assert sum(len(c['recall_questions']) for c in data) == questions
    for conversation in data:
        assert conversation['user_id'] and conversation['id']
        assert all(isinstance(t, str) and t for t in conversation['turns'])

def test_offline_config_paths(tmp_path):
    config = load_config(ROOT)
    assert config.base_dir == ROOT and config.data_dir == ROOT / 'lab/raw-data'
    assert not config.live_mode
    assert config.compact_keep_messages > 0 and config.compact_threshold_tokens > 0

@pytest.mark.parametrize('text,expected', [
    ('Mình ở Huế. Còn bạn?', ['Mình ở Huế.', 'Còn bạn?']),
    ('Mình ở Huế\nMình thích trà', ['Mình ở Huế', 'Mình thích trà']),
    ('Mach 1.1 nhanh hơn. Đúng không?', ['Mach 1.1 nhanh hơn.', 'Đúng không?']),
])
def test_sentence_helper_preserves_boundaries(text, expected):
    assert split_sentences(text) == expected

def test_unicode_and_location_helpers():
    import unicodedata
    assert normalize_text(unicodedata.normalize('NFD', '  Huế  ')) == 'Huế'
    assert [x[0] for x in find_known_locations('Huế không phải Đà Nẵng')] == ['Huế', 'Đà Nẵng']

def test_provider_import_is_lazy():
    assert normalize_provider('google') == 'gemini'
    with pytest.raises(ValueError, match='explicit model'):
        build_chat_model(ProviderConfig('gemini', '', 0))
    assert 'langchain_openai' not in sys.modules

def test_all_python_parses():
    for folder in ('lab', 'docs/references/examples'):
        for path in (ROOT / folder).rglob('*.py'):
            ast.parse(path.read_text(encoding='utf-8'), filename=str(path))

def test_rubric_has_exactly_100_core_and_separate_bonus():
    text = (ROOT / 'docs/RUBRIC.md').read_text(encoding='utf-8')
    points = [int(m.group(1)) for m in re.finditer(r'^\| C\d+ \|[^\n]*?\| (\d+) \|', text, re.M)]
    assert len(points) == 10 and sum(points) == 100
    bonus = [int(m.group(1)) for m in re.finditer(r'^\| B\d+ \|[^\n]*?\| \+(\d+) \|', text, re.M)]
    assert sum(bonus) == 10

def test_fixed_paths_and_no_other_lesson_content():
    for path in [ROOT / 'README.md', *(ROOT / 'docs').rglob('*')]:
        if path.is_file() and path.suffix in ('.md', '.html', '.js'):
            text = path.read_text(encoding='utf-8')
            for pattern, expected in ((r'\b(?:day|lab)\s*0?(\d+)\b', 18), (r'\btrack\s*0?(\d+)\b', 3)):
                assert all(int(value) == expected for value in re.findall(pattern, text, re.I)), path
    for filename in ('RULES.md', 'CHECKPOINTS.md', 'RUBRIC.md', 'SUBMISSION.md'):
        assert (ROOT / 'docs' / filename).is_file()

class Resources(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids = []; self.resources = []; self.hrefs = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs: self.ids.append(attrs['id'])
        if tag in ('script', 'img') and attrs.get('src'): self.resources.append(attrs['src'])
        if tag == 'link' and attrs.get('href'): self.resources.append(attrs['href'])
        if tag == 'a' and attrs.get('href'): self.hrefs.append(attrs['href'])

def test_offline_html_resources_and_anchors_are_local():
    page = ROOT / 'docs/guide/index.html'
    parser = Resources(); parser.feed(page.read_text(encoding='utf-8'))
    assert len(parser.ids) == len(set(parser.ids))
    for resource in parser.resources:
        assert not resource.startswith(('http:', 'https:', '//'))
        resolved = (page.parent / resource).resolve()
        assert resolved.is_relative_to(ROOT) and resolved.is_file()
    for href in parser.hrefs:
        if href.startswith('#'): assert href[1:] in parser.ids
    js = (ROOT / 'docs/guide/app.js').read_text(encoding='utf-8')
    assert not re.search(r'fetch\(|https?://', js)
    assert set(re.findall(r'getElementById\("([^"\n]+)"\)', js)) <= set(parser.ids)

def test_document_links_resolve_inside_repository():
    for source in [ROOT / 'README.md', *(ROOT / 'docs').rglob('*.md'), ROOT / 'lab/src/README.md', ROOT / 'lab/results/README.md']:
        for href in re.findall(r'\[[^\]]+\]\(([^)]+)\)', source.read_text(encoding='utf-8')):
            if href.startswith(('https:', 'http:', '#')): continue
            target = (source.parent / href.split('#')[0]).resolve()
            assert target.is_relative_to(ROOT) and target.exists(), (source, href)
