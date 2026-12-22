"""Small per-HSK packs shared by the three standalone listening modes."""
from pathlib import Path
from random import Random
import re
from listening_repository import PACKS, read_json

KINDS = ('choose', 'fill', 'reorder')

def available_sentence_levels(assets):
    directory = Path(assets) / 'listening_sentences'
    return [name for name, filename in PACKS.items() if (directory / filename).is_file()]

def load_sentence_pack(assets, level):
    filename = PACKS.get(level)
    if filename is None:
        return []
    path = Path(assets) / 'listening_sentences' / filename
    return read_json(path) if path.is_file() else []

def review_sentence_items(assets, ids):
    """Use the level in the persistent ID, avoiding reads of unrelated packs."""
    if not ids:
        return []
    wanted = set(ids)
    prefixes = {m.group(1) for ident in wanted if (m := re.fullmatch(r'LS-(hsk[1-6]|hsk7-9)-[0-9a-f]{16}', ident))}
    result = []
    for level, filename in PACKS.items():
        if filename[:-5].lower() in prefixes:
            result.extend(item for item in load_sentence_pack(assets, level) if item['id'] in wanted)
    return result

def prepare_sentence_question(item, kind, rng=None):
    """One source sentence, three independent questions with stable review IDs."""
    rng = rng or Random()
    if kind not in KINDS:
        raise ValueError('Loại bài nghe câu không hợp lệ')
    q = dict(id='LIST-'+kind+'-'+item['id'], type=kind, level=item['level'],
             audio_text=item['han'], pinyin=item.get('pinyin',''), meaning=item['vi'],
             options=[], tokens=[], answer='', question='')
    if kind == 'choose':
        options = list(item['options'])
        rng.shuffle(options)
        q.update(question='Nghe và chọn nghĩa tiếng Việt đúng.', answer=item['vi'], options=options)
    elif kind == 'fill':
        q.update(question='Nghe và điền từ còn thiếu:\n'+item['fill']['question'], answer=item['fill']['answer'])
    else:
        original = list(item['tokens'])
        tokens = original[:]
        for _ in range(8):
            rng.shuffle(tokens)
            if tokens != original and ''.join(tokens) != ''.join(original):
                break
        else:
            # Rotate at the first position giving a different reconstruction.
            # Packs are validated to have at least two distinct reorderable tokens.
            for i in range(1,len(original)):
                tokens = original[i:]+original[:i]
                if ''.join(tokens) != ''.join(original):
                    break
        q.update(question='Nghe rồi xếp các từ/cụm từ thành câu.', answer=''.join(original), tokens=tokens)
    return q
