"""Optional desktop UI check. Run from repository root with Kivy installed."""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kivy.clock import Clock
from main import ChineseApp, GREEN, RED, color

temp = tempfile.TemporaryDirectory()


class SmokeApp(ChineseApp):
    @property
    def user_data_dir(self):
        return temp.name


app = SmokeApp()
errors = []
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(temp.name)
out.mkdir(parents=True, exist_ok=True)


def capture_vocab(dt):
    try:
        personal = app.session
        app.show_vocabulary()
        def tap_named(title):
            next(w for w in app.shell.walk() if getattr(w, 'text', '') == title).dispatch('on_release')
        app.app_vocab_levels()
        app.app_vocab_topics('HSK1')
        from vocab_navigation import group_lessons
        app.app_vocab_lesson(group_lessons(app.vocab_lessons)['HSK1'][0]['id'])
        tap_named('Bắt đầu luyện tập')
        order = ['multiple_choice', 'fill_blank', 'reorder', 'zh_to_vi', 'vi_to_zh', 'speak_repeat']
        assert [q['type'] for q in app.quiz] == order * (len(app.quiz) // 6)
        for q in app.quiz:
            if q['type']=='speak_repeat':
                app.accept_quiz_speech(q['answer'])  # simulated recognition callback
            elif app.quiz_input is not None:
                app.quiz_input.text = q['answer']
            elif q['type'] == 'reorder':
                for token in q['tokens']:
                    app.toggle_quiz_token(next(i for i, t in enumerate(app.quiz_tokens)
                                               if t == token and i not in app.quiz_selected))
            else:
                app.choose_option(q['answer'])
            app.submit_quiz()
            next(w for w in app.answer_popup.walk() if getattr(w, "text", "") == "Tiếp theo  →").dispatch("on_release")
        assert 100 in app.study['app_vocab_best'].values()
        app.show_vocabulary()
        app.show_personal_vocabulary()
        assert app.session is personal and app.vocab_root.parent is app.shell
        assert len(app.options) == 4
        app.root.export_to_png(str(out/'01_vocabulary.png'))
        expected = app.session.answer(app.session.current)
        wrong, value = next((b, v) for b, v in app.options if v != expected)
        app.pick(wrong, value)
        assert app.session.total == 1 and app.session.correct == 0
        assert list(wrong.background_color) == color(RED)
        good = next(b for b, v in app.options if v == expected)
        assert list(good.background_color) == color(GREEN)
        app.pick(good, expected)
        assert app.session.total == 1
        assert any('Hán Việt:' in w.text for w in app.answer_popup.walk() if hasattr(w, 'text'))
        Clock.schedule_once(capture_result, .5)
    except Exception as exc:
        errors.append(exc)
        app.stop()


def capture_result(dt):
    try:
        app.answer_popup.export_to_png(str(out/'02_result.png'))
        next(w for w in app.answer_popup.walk() if getattr(w, 'text', '') == 'Tiếp theo  →').dispatch('on_release')
        app.mode = 'sentence'
        app.entries, app.deck_title = app.sample_data()
        app.restart()
        app.toggle_part(0)
        app.toggle_part(0)
        assert app.selected == []
        app.clear_sentence()
        from learning import tokens
        for token in tokens(app.session.current.hanzi):
            index = next(i for i, value in enumerate(app.parts) if value == token and i not in app.selected)
            app.toggle_part(index)
        Clock.schedule_once(capture_sentence, .5)
    except Exception as exc:
        errors.append(exc)
        app.stop()


def capture_sentence(dt):
    try:
        app.root.export_to_png(str(out/'03_sentence.png'))
        app.check_sentence()
        assert app.session.correct == 1
        app.check_sentence()
        assert app.session.total == 1
        next(w for w in app.answer_popup.walk() if getattr(w, "text", "") == "Tiếp theo  →").dispatch("on_release")
        app.settings()
        Clock.schedule_once(finish, .5)
    except Exception as exc:
        errors.append(exc)
        app.stop()


def finish(dt):
    try:
        assert app.popup is not None
        app.dismiss()
    except Exception as exc:
        errors.append(exc)
    app.stop()


Clock.schedule_once(capture_vocab, 1)
app.run()
if errors:
    raise errors[0]
print('UI SMOKE PASS: wrong/right colors, lock scoring, Han Viet, sentence tokens, settings.')
