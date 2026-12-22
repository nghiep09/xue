"""Read one listening level at a time; retain legacy dialogues and question IDs."""
from pathlib import Path
import json

PACKS = {
    'Level 1 · Nhập môn': 'HSK1.json',
    'Level 2 · Cơ bản': 'HSK2.json',
    'Level 3 · Sơ trung cấp': 'HSK3.json',
    'Level 4 · Trung cấp': 'HSK4.json',
    'Level 5 · Trung cao cấp': 'HSK5.json',
    'Level 6 · Nâng cao': 'HSK6.json',
    'Level 7–9 · Cao cấp': 'HSK7-9.json',
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def available_levels(assets):
    """Discover packs from filenames without decoding their full dialogue content."""
    assets = Path(assets)
    legacy_path = assets / 'listening_dialogues.json'
    legacy_levels = list(dict.fromkeys(d['level'] for d in read_json(legacy_path))) if legacy_path.exists() else []
    return [level for level, filename in PACKS.items()
            if (assets / 'listening' / filename).is_file() or level in legacy_levels] + [
                level for level in legacy_levels if level not in PACKS]


def load_dialogues(assets, level=None):
    """With a selected level, decode only that level pack plus the small legacy file."""
    assets = Path(assets)
    result, ids, question_ids = [], set(), set()

    def add(dialogue, expected=None):
        if expected is not None and dialogue['level'] != expected:
            raise ValueError('Cấp độ hội thoại không khớp tên gói: ' + dialogue['id'])
        if level is not None and dialogue['level'] != level:
            return
        if dialogue['id'] in ids:
            # A migration may have copied a legacy dialogue into a new pack.
            # Prefer the first record so that old question IDs are retained.
            return
        if any(q['id'] in question_ids for q in dialogue['questions']):
            raise ValueError('Trùng mã câu hỏi nghe hiểu: ' + dialogue['id'])
        ids.add(dialogue['id'])
        question_ids.update(q['id'] for q in dialogue['questions'])
        result.append(dialogue)

    old = assets / 'listening_dialogues.json'
    if old.exists():
        for dialogue in read_json(old):
            add(dialogue)
    for group, filename in PACKS.items():
        if level is not None and group != level:
            continue
        path = assets / 'listening' / filename
        if path.exists():
            for dialogue in read_json(path):
                add(dialogue, group)
    # Put new numbered dialogues in lesson order, followed by the existing samples.
    order = {name: i for i, name in enumerate(PACKS)}
    return sorted(result, key=lambda d: (order.get(d['level'], 99),
        not d['id'].startswith('LISTEN-HSK'), d['id']))


def matching_dialogues(dialogues, review_ids=None):
    """Keep the exact source question IDs for saved wrong-answer review."""
    return [(dialogue, questions) for dialogue in dialogues if
            (questions := [q for q in dialogue['questions']
                           if review_ids is None or q['id'] in review_ids])]
