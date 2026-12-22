"""Optional Kivy UI checks for answer windows. Run with Kivy and a display."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kivy.clock import Clock
from kivy.core.window import Window
from main import ChineseApp, card, label
from vocab_navigation import select_word_questions
from study_plus import TONES, TONE_LABELS

temp = tempfile.TemporaryDirectory()
class SmokeApp(ChineseApp):
    @property
    def user_data_dir(self):
        return temp.name

app = SmokeApp()
errors = []

def press(root, name):
    w = next(w for w in root.walk() if getattr(w, 'text', None) == name)
    w.dispatch('on_release')
    return w

def modal(title=None):
    p = app.answer_popup
    assert p is not None
    assert not p.auto_dismiss
    if title:
        assert p.title == title, p.title
    # Back cannot close the graded answer and leave a locked exercise.
    app.on_key(Window, 27)
    assert app.answer_popup is p
    assert any(getattr(w, 'text', '') == 'Tiếp theo  →' for w in p.walk())
    return p

def next_answer():
    p = modal()
    b = press(p, 'Tiếp theo  →')
    assert app.answer_popup is None
    b.dispatch('on_release')  # A stale/double tap must not move another question.

def smoke(dt):
    try:
        # All six vocabulary question types including read-aloud.
        w = next(w for _, w in app.word_index.words.values()
                 if len(select_word_questions(w)) == 6)
        questions = select_word_questions(w)
        app.start_quiz(questions, None, app.show_home)
        for i, q in enumerate(questions):
            assert app.quiz_index == i
            if q['type'] == 'speak_repeat':
                app.accept_quiz_speech(q['answer'])
            elif app.quiz_input is not None:
                app.quiz_input.text = q['answer']
            elif q['type'] == 'reorder':
                for token in q['tokens']:
                    j = next(j for j, t in enumerate(app.quiz_tokens)
                             if t == token and j not in app.quiz_selected)
                    app.toggle_quiz_token(j)
            else:
                app.choose_option(q['answer'])
            app.submit_quiz()
            p = modal('Chính xác!')
            assert any(getattr(x, 'text', '') == 'Đáp án: '+q['answer'] for x in p.walk())
            assert not any(getattr(x, 'text', '') == 'Đáp án: '+q['answer'] for x in app.shell.walk())
            score = app.quiz_score
            app.submit_quiz()
            assert app.quiz_score == score
            # Generic notifications (e.g. TTS unavailable) must not replace the answer.
            app.message('Phát âm', 'Thông báo thử')
            app.dismiss()
            assert app.answer_popup is p
            next_answer()
            assert app.quiz_index == i+1
        # Incorrect answer, listening, personal vocabulary, standalone pronunciation, tones.
        q = next(q for q in questions if q['type'] == 'multiple_choice')
        app.start_quiz([q], None, app.show_home)
        app.choose_option(next(x for x in q['options'] if x != q['answer']))
        app.submit_quiz()
        modal('Chưa chính xác')
        next_answer()
        for kind in ('choose', 'fill', 'reorder'):
            app.start_sentence_listening(kind, level='HSK1')
            q = app.listening_q
            if kind == 'choose':
                app.set_listen_answer(q['answer'])
            elif kind == 'fill':
                app.listen_input.text = q['answer']
            else:
                from listening_repository import PACKS
                from listening_sentence_repository import load_sentence_pack
                raw_id = q['id'].removeprefix('LIST-reorder-')
                original = next(x['tokens'] for x in load_sentence_pack(Path(__file__).resolve().parents[1]/'assets','HSK1') if x['id']==raw_id)
                for token in original:
                    app.pick_listen_token(next(j for j,t in enumerate(q['tokens']) if t==token and j not in app.listening_tokens))
            app.check_listening()
            modal('Chính xác! +10 điểm')
            next_answer()
            assert app.listening_index == 1
        app.listening_data = [dict(id='LIST-comprehension-ui-smoke',type='comprehension',
                                   level='HSK1',title='测试',question='Ai?',audio_text='我',
                                   answer='Tôi',options=['Tôi','Bạn'])]
        app.listening_kind='comprehension'
        app.listening_index=app.listening_score=0
        app.listening_dialogue_id=None
        app.show_listening_card()
        app.set_listen_answer('Bạn');app.check_listening();modal('Chưa chính xác');next_answer()
        app.show_personal_vocabulary()
        expected = app.session.answer(app.session.current)
        b = next(b for b, value in app.options if value == expected)
        app.pick(b, expected)
        modal('Chính xác!')
        next_answer()
        app.start_speaking('translate', level='HSK1')
        app.evaluate_speech(app.speak_items[0]['han'])
        modal('Chính xác!');next_answer()
        assert app.speak_index == 1
        app._tone_items = list(TONES[:8]); app._tone_pos = app._tone_score = 0
        app.tone_question()
        press(app.shell, TONE_LABELS[app._tone_items[0][3]])
        modal('Chính xác!');next_answer()
        assert app._tone_pos == 1
        # Long content remains inside a capped popup; footer is separate.
        panel = card()
        for i in range(50):
            panel.add_widget(label('Đáp án dài '+str(i)))
        app.show_answer_popup(True, panel, lambda: None)
        Clock.schedule_once(check_long, .5)
    except Exception as e:
        errors.append(e)
        app.stop()

def check_long(dt):
    try:
        p = modal()
        assert p.height <= Window.height * .86 + 1
        assert p.content.children[1].children[0].height > p.height
        next_answer()
    except Exception as e:
        errors.append(e)
    finally:
        app.stop()

Clock.schedule_once(smoke, 1)
app.run()
if errors:
    raise errors[0]
print('V0.53 answer modal UI smoke passed')
