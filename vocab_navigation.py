"""Group flat vocabulary lessons without modifying their IDs or content."""
import re
import random

HSK_ID = re.compile(r'^HSK\s*(\d+)(?:\s*[-–]\s*(\d+))?(?=$|[-_\s])', re.I)
COMPANY_LEVEL = 'Công ty điện tử'

EXERCISE_TYPES = ('multiple_choice', 'fill_blank', 'reorder', 'zh_to_vi', 'vi_to_zh')


def level_key(lesson):
    if lesson['id'].startswith('COMPANY-'):
        return COMPANY_LEVEL
    match = HSK_ID.match(lesson['id'])
    if not match:
        return 'other'
    first, last = match.groups()
    return 'HSK' + first + ('–' + last if last else '')


def group_lessons(lessons):
    groups = {}
    for lesson in lessons:
        groups.setdefault(level_key(lesson), []).append(lesson)
    def order(item):
        key = item[0]
        if key == COMPANY_LEVEL: return (1, 0, key)
        if key == 'other': return (2, 0, key)
        return (0, int(re.search(r'\d+', key).group()), key)
    return dict(sorted(groups.items(), key=order))


def speaking_candidates(word):
    """Use the existing example sentences; never store a new copy in the pack."""
    return [q for q in word['exercises'] if q['type'] == 'zh_to_vi'
            and any('\u3400' <= ch <= '\u9fff' for ch in q['question'])]


def speaking_id(source):
    return source['id'] + '-speak-repeat'


def select_word_questions(word, rng=random):
    """Five independent existing prompts plus one random read-aloud prompt."""
    questions = word['exercises']
    by_type = {kind: [] for kind in EXERCISE_TYPES}
    for question in questions:
        if question['type'] in by_type:
            by_type[question['type']].append(question)
    if all(by_type.values()) and all(q['type'] in by_type for q in questions):
        selected = [rng.choice(by_type[kind]) for kind in EXERCISE_TYPES]
    else:
        selected = list(questions)
    candidates = speaking_candidates(word)
    if candidates:
        source = rng.choice(candidates)
        selected.append(dict(id=speaking_id(source), type='speak_repeat',
            instruction='Luyện nói · Đọc lại câu tiếng Trung',
            question=source['question'], answer=source['question'],
            audioText=source['question'], meaning=source['answer'],
            pinyin=source.get('pinyin', ''), acceptedAnswers=source.get('speechAnswers', [])))
    return selected
