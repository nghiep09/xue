"""Optional graphical route/answer smoke test for company lessons (Kivy needed)."""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kivy.clock import Clock
from main import ChineseApp
from vocab_navigation import COMPANY_LEVEL,select_word_questions
from progress_rows import word_result

with tempfile.TemporaryDirectory() as root:
    class SmokeApp(ChineseApp):
        @property
        def user_data_dir(self):return root
    app=SmokeApp();errors=[]
    def tap(title,root=None):
        root=root or app.shell
        w=next(w for w in root.walk() if getattr(w,'text','')==title)
        while not hasattr(w,'on_release') and w.parent:
            w=w.parent
        w.dispatch('on_release')
    def smoke(dt):
        try:
            app.show_vocabulary()
            tap('Từ vựng công ty điện tử')
            group=next(l for l in app.vocab_lessons if l['id'].startswith('COMPANY-'))
            tap(group['group_title'])
            tap(group['title'])
            w=group['words'][0];k=app.word_index.by_lesson[group['id']][0]
            tap(w['hanzi'])
            assert len(app.quiz)==6
            for q in app.quiz:
                if q['type']=='speak_repeat':app.accept_quiz_speech(q['answer'])
                elif app.quiz_input is not None:app.quiz_input.text=q['answer']
                elif q['type']=='reorder':
                    for token in q['tokens']:
                        app.toggle_quiz_token(next(i for i,t in enumerate(app.quiz_tokens) if t==token and i not in app.quiz_selected))
                else:app.choose_option(q['answer'])
                app.submit_quiz()
                assert app.answer_popup is not None and app.answer_popup.title=='Chính xác!'
                tap('Tiếp theo  →',app.answer_popup)
            assert word_result(app.study,k)==(100,True)
            app.app_vocab_lesson(group['id'])
            app.page_back()
            assert any(getattr(x,'text',None)==group['title'] for x in app.shell.walk())
            app.show_word_detail(k,app.show_company_vocabulary)
            app.start_flashcards([k],app.show_company_vocabulary)
            app.flip_flashcard();app.rate_flashcard(2)
            assert k in app.word_index.search(w['hanzi'],COMPANY_LEVEL)
            app.start_speaking('translate',level=COMPANY_LEVEL)
            assert app.speak_items and all(x['level']==COMPANY_LEVEL for x in app.speak_items)
            app.show_vocabulary();tap('Từ vựng HSK')
            assert any(getattr(x,'text',None)=='HSK1' for x in app.shell.walk())
        except Exception as e:errors.append(e)
        finally:app.stop()
    Clock.schedule_once(smoke,1);app.run()
    if errors:raise errors[0]
print('V0.54 company vocabulary UI smoke passed')
