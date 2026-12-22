"""Per-HSK JSON packs with a lightweight read-only word index and a bounded cache.

The original lesson/word/exercise objects remain in their individual packs.
Only metadata is read at startup; full exercises are resolved on demand.
"""
from collections import OrderedDict
from collections.abc import Mapping
from pathlib import Path
import argparse
import json
import re

from vocab_navigation import group_lessons, level_key, speaking_candidates, speaking_id, COMPANY_LEVEL
from vocab_study import word_id

PACK_NAME = re.compile(r'^(HSK[1-9](?:-[1-9])?|company|other)\.json$', re.I)
INDEX_VERSION = 1


def read_json(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        return json.load(stream)


def pack_paths(assets):
    return sorted((p for p in (Path(assets) / 'vocab').glob('*.json')
                   if PACK_NAME.fullmatch(p.name)), key=lambda p: (p.name.lower() == 'other.json', p.name.lower()))


def pack_level(path):
    if path.stem.lower() == 'company': return COMPANY_LEVEL
    return 'other' if path.stem.lower() == 'other' else path.stem.upper().replace('-', '–')


def describe_pack(path):
    lessons = read_json(path)
    if not isinstance(lessons, list) or not lessons:
        raise ValueError(f'{path.name}: cần danh sách bài học không rỗng')
    result = []
    for lesson in lessons:
        if pack_level(path) != level_key(lesson):
            raise ValueError(f'{path.name}: cấp độ không khớp ID {lesson["id"]}')
        words = []
        for word in lesson['words']:
            questions = word['exercises']
            words.append({
                'id': word_id(lesson, word),
                'summary': {k: v for k, v in word.items() if k != 'exercises'},
                'question_ids': [q['id'] for q in questions] +
                    [speaking_id(q) for q in speaking_candidates(word)],
            })
        result.append({'lesson': {k: v for k, v in lesson.items() if k != 'words'}, 'words': words})
    return {'size': path.stat().st_size, 'lessons': result}


def rebuild_index(assets):
    assets = Path(assets)
    packs = {p.name: describe_pack(p) for p in pack_paths(assets)}
    if not packs:
        raise ValueError('Không tìm thấy dữ liệu assets/vocab/HSK*.json')
    # Refuse duplicate persistent IDs before generating the index.
    lesson_ids, word_ids, question_ids = set(), set(), set()
    for pack in packs.values():
        for entry in pack['lessons']:
            lid = entry['lesson']['id']
            if lid in lesson_ids:
                raise ValueError('Trùng ID bài: ' + lid)
            lesson_ids.add(lid)
            for word in entry['words']:
                if word['id'] in word_ids:
                    raise ValueError('Trùng ID từ: ' + word['id'])
                word_ids.add(word['id'])
                for qid in word['question_ids']:
                    if qid in question_ids:
                        raise ValueError('Trùng ID câu: ' + qid)
                    question_ids.add(qid)
    index = assets / 'vocab_index.json'
    temporary = index.with_suffix('.tmp')
    temporary.write_text(json.dumps({'version': INDEX_VERSION, 'packs': packs},
                                    ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    temporary.replace(index)
    return index


class LazyWord(Mapping):
    """Expose all original word fields; load the exercise list only when requested."""
    def __init__(self, repository, filename, lesson_number, word_number, descriptor):
        self._repo = repository
        self._file = filename
        self._lesson_number = lesson_number
        self._word_number = word_number
        self._summary = descriptor['summary']
        self.stable_id = descriptor['id']
        self.question_ids = tuple(descriptor['question_ids'])

    def __getitem__(self, key):
        if key == 'exercises':
            lesson = self._repo.load_pack(self._file)[self._lesson_number]
            word = lesson['words'][self._word_number]
            if word_id(lesson, word) != self.stable_id:
                raise ValueError('Chỉ mục từ vựng chưa cập nhật; hãy tạo lại vocab_index.json')
            return word['exercises']
        return self._summary[key]

    def __iter__(self):
        yield from self._summary
        yield 'exercises'

    def __len__(self):
        return len(self._summary) + 1

    def __deepcopy__(self, memo):
        from copy import deepcopy
        return deepcopy(dict(self), memo)


class VocabRepository:
    def __init__(self, assets, cache_size=1):
        self.assets = Path(assets)
        self.cache_size = max(1, cache_size)
        self._cache = OrderedDict()
        try:
            data = read_json(self.assets / 'vocab_index.json')
            indexed = data['packs'] if data['version'] == INDEX_VERSION else {}
        except (OSError, ValueError, KeyError, TypeError):
            indexed = {}
        self.lessons = []
        self.paths = {p.name: p for p in pack_paths(self.assets)}
        if not self.paths:
            raise ValueError('Không tìm thấy file từ vựng trong assets/vocab/')
        for filename, path in self.paths.items():
            descriptor = indexed.get(filename, {})
            # New or resized packs can be used locally too. CI always regenerates
            # the index so even edits of identical byte length are picked up.
            if descriptor.get('size') != path.stat().st_size:
                descriptor = describe_pack(path)
            for li, entry in enumerate(descriptor['lessons']):
                lesson = dict(entry['lesson'])
                lesson['words'] = [LazyWord(self, filename, li, wi, w)
                                   for wi, w in enumerate(entry['words'])]
                self.lessons.append(lesson)
        self.lessons = [l for group in group_lessons(self.lessons).values() for l in group]

    @property
    def loaded_packs(self):
        return tuple(self._cache)

    def load_pack(self, filename):
        if filename not in self._cache:
            # Evict before parsing the next pack to limit peak memory.
            while len(self._cache) >= self.cache_size:
                self._cache.popitem(last=False)
            self._cache[filename] = read_json(self.paths[filename])
        self._cache.move_to_end(filename)
        return self._cache[filename]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Tạo lại chỉ mục từ vựng HSK từ các JSON riêng.')
    parser.add_argument('--assets', type=Path, default=Path(__file__).resolve().parent / 'assets')
    args = parser.parse_args()
    print('Đã tạo:', rebuild_index(args.assets))
