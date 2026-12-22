"""Kivy screens for speaking (two reveal-on-demand modes) and listening."""
from pathlib import Path
from listening_repository import available_levels, load_dialogues, matching_dialogues
from listening_sentence_repository import available_sentence_levels, load_sentence_pack, review_sentence_items, prepare_sentence_question
from dialogue_voice import speech_preferences, update_speech_preferences, voice_options, DEFAULT_VOICE, RATES, GAPS
from progress_rows import result, save_result
from vocab_navigation import COMPANY_LEVEL, level_key
from vocab_study import word_id
import random
import time
from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from answer_field import answer_field
from kivy.utils import platform
from grammar import review_answer
from practice_engine import collect_items, listening_question, answer_ok, speech_match, chinese_only, SPEECH_PASS_SCORE

LISTEN_TYPES = [
    ('choose', 'Nghe chọn nghĩa'),
    ('fill', 'Nghe điền từ'),
    ('reorder', 'Nghe sắp xếp câu'),
    ('comprehension', 'Nghe hiểu')
]

class SpeakingListeningUI:
    def lesson_items(self):
        items=collect_items(self.grammar, self.entries)
        for lesson in self.vocab_lessons:
            if level_key(lesson)!=COMPANY_LEVEL:continue
            for word in lesson['words']:
                # Read the original example only (from lightweight index metadata).
                sentence=''.join(word['tokens'])
                items.append({'id':'COMPANY-SENT-'+word_id(lesson,word),'level':COMPANY_LEVEL,
                    'han':sentence,'pinyin':'','vi':word['translation'],
                    'speech_answers':word.get('original_speech_answers',[])})
        return items

    def safe_tts(self, han):
        if platform == 'android':
            self.play_answer(han)
        else:
            self.message('Nghe mẫu', 'Âm thanh mẫu sử dụng Android TTS; Windows chỉ kiểm tra được giao diện và bài tập.')

    def open_pronunciation(self, *_):
        from main import button, label, card
        body = self.page('Phát âm', self.show_home, 'Chọn một cách luyện nói tiếng Trung.', active='practice')
        c = card('#F1E8FC')
        c.add_widget(label('1. Nhìn tiếng Việt → Nói tiếng Trung', 19))
        c.add_widget(label('Chỉ hiển thị nghĩa tiếng Việt. Đọc tiếng Trung bằng micro; mở chữ Hán khi cần gợi ý.', 14))
        c.add_widget(button('Chọn cấp độ / chủ đề', lambda *_: self.speaking_levels('translate'), True))
        body.add_widget(c)
        c = card('#FFF1E3')
        c.add_widget(label('2. Nghe tiếng Trung → Nói lại', 19))
        c.add_widget(label('Mặc định ẩn cả chữ Hán và Pinyin. Nghe mẫu, ghi âm rồi đối chiếu khi cần.', 14))
        c.add_widget(button('Chọn cấp độ / chủ đề', lambda *_: self.speaking_levels('repeat'), True))
        body.add_widget(c)
        body.add_widget(button('Luyện 4 thanh điệu và ghi âm',lambda *_:self.show_tones(),True))
        body.add_widget(label('Lưu ý: điểm nói dựa trên văn bản nhận dạng, không đánh giá chính xác thanh điệu.', 13))

    def speaking_levels(self, mode):
        from main import button, label, card, list_row
        body=self.page('Chọn cấp phát âm', self.open_pronunciation,
                       'Nhìn Việt → Nói Trung' if mode=='translate' else 'Nghe Trung → Nói lại', active='practice')
        body.add_widget(button('Tất cả cấp độ', lambda *_: self.start_speaking(mode), True))
        for level in self.grammar.get('levels', []):
            name=level['name'];score,done=result(self.study,'speaking_rows',mode+'|'+name)
            body.add_widget(list_row(name,lambda _,n=name:self.start_speaking(mode,level=n),'Điểm nhận dạng',score,done))
        score,done=result(self.study,'speaking_rows',mode+'|'+COMPANY_LEVEL)
        body.add_widget(list_row(COMPANY_LEVEL,lambda *_:self.start_speaking(mode,level=COMPANY_LEVEL),'Điểm nhận dạng',score,done))

    def start_speaking(self, mode, review_ids=None, level=None):
        items = self.lesson_items()
        if review_ids is not None:
            items = [x for x in items if x['id'] in review_ids]
        if level is not None:
            items = [x for x in items if x['level'] == level]
        if not items:
            self.message('Chưa có dữ liệu', 'Cần nhập dữ liệu từ vựng hoặc ngữ pháp có ví dụ.'); return
        self.speak_level = level
        self.speak_mode = mode
        self.speak_items = items[:]
        random.shuffle(self.speak_items)
        self.speak_items = self.speak_items[:10]
        self.speak_index = 0
        self.speak_points = 0
        self.speak_item_points = 0
        self.speak_recognizer = None
        self._speak_event = None
        self.show_speak_card()

    def stop_recognition(self):
        if getattr(self, '_speak_event', None) is not None:
            self._speak_event.cancel(); self._speak_event = None
        if getattr(self, 'speak_recognizer', None):
            try: self.speak_recognizer.cancel()
            except Exception: pass
        self.speak_recognizer = None
        self._speech_callback = None

    def show_speak_card(self):
        from main import button, label, card
        self.stop_recognition()
        item = self.speak_items[self.speak_index]
        self.speak_item_points = 0
        mode = self.speak_mode
        title = 'Nhìn Việt → Nói Trung' if mode == 'translate' else 'Nghe Trung → Nói lại'
        body = self.page(title, self.open_pronunciation, f'Câu {self.speak_index+1}/{len(self.speak_items)} • {item["level"]}', active='practice')
        box = card(); body.add_widget(box)
        if mode == 'translate':
            box.add_widget(label('Hãy nói câu tiếng Trung có nghĩa:', 14))
            box.add_widget(label(item['vi'], 23))
            box.add_widget(label('Không hiện chữ Hán trước khi bạn muốn xem gợi ý.', 12))
        else:
            box.add_widget(label('Nghe mẫu tiếng Trung và đọc lại bằng micro.', 17))
            box.add_widget(button('Nghe câu tiếng Trung', lambda *_: self.safe_tts(item['han']), True))
        self.speak_hint = card('#FFF1E3')
        self.speak_hint.add_widget(label(item['han'], 27))
        self.speak_hint.add_widget(label(item['pinyin'], 17))
        if mode == 'repeat': self.speak_hint.add_widget(label(item['vi'], 14))
        self.hint_shown = False
        self.hint_container = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(0))
        self.hint_button = button('Hiện chữ Hán / Pinyin', lambda *_: self.toggle_speak_hint())
        body.add_widget(self.hint_button)
        body.add_widget(self.hint_container)
        self._speaking_hint_widget = self.speak_hint
        body.add_widget(button('Bấm micro để nói tiếng Trung', lambda *_: self.begin_speech(), True))
        self.speak_status = label('Microphone nhận dạng tiếng Trung (zh-CN).', 14)
        body.add_widget(self.speak_status)
        body.add_widget(label('Nhận dạng sai có thể do micro, tiếng ồn hoặc thiếu bộ nhận dạng; bạn vẫn có thể luyện lại.', 12))
        body.add_widget(button('Bỏ qua câu này', lambda *_: self.next_speak_card()))

    def toggle_speak_hint(self):
        self.hint_shown = not self.hint_shown
        self.hint_container.clear_widgets()
        if self.hint_shown:
            self.hint_container.add_widget(self._speaking_hint_widget)
            self.hint_container.height = self._speaking_hint_widget.height
            # Height is bound via minimum_height in card(); use fixed minimum after render.
            self._speaking_hint_widget.bind(height=lambda w,v: setattr(self.hint_container, 'height', v))
        else: self.hint_container.height = 0
        self.hint_button.text = 'Ẩn chữ Hán / Pinyin' if self.hint_shown else 'Hiện chữ Hán / Pinyin'

    def begin_speech(self, on_result=None, status=None):
        if platform != 'android':
            self.message('Windows Test Mode', 'Nhận dạng tiếng Trung cần Android. Các màn hình và dữ liệu vẫn có thể kiểm tra trên Windows.')
            return
        self.stop_recognition()
        if status is not None:
            self.speak_status = status
        self._speech_callback = on_result or self.evaluate_speech
        self._speech_deadline = time.monotonic() + 30
        try:
            if self.speech: self.speech.stop()
            from android_recognition import MandarinRecognizer
            self.speak_recognizer = MandarinRecognizer()
            if not self.speak_recognizer.start():
                self.speak_status.text = 'Hãy cấp quyền Microphone và bấm lại nút nói.'
                self.stop_recognition()
                return
            self.speak_status.text = 'Đang nghe... hãy đọc rõ tiếng Trung.'
            self._speak_event = Clock.schedule_interval(self.poll_speech, .3)
        except Exception as exc:
            self.speak_status.text = 'Microphone không khả dụng. Kiểm tra quyền và dịch vụ nhận dạng.'
            self.stop_recognition()

    def poll_speech(self, dt):
        if self.speak_recognizer is None: return False
        if time.monotonic() >= self._speech_deadline:
            self.speak_status.text = 'Hết thời gian nhận dạng. Hãy thử lại.'
            self.stop_recognition(); return False
        try: state, result = self.speak_recognizer.poll()
        except Exception:
            self.speak_status.text = 'Lỗi nhận dạng tiếng Trung.'
            self.stop_recognition(); return False
        if state == 'result':
            callback = self._speech_callback
            self.stop_recognition()
            if callback: callback(result)
            return False
        if state == 'error':
            self.speak_status.text = result
            self.stop_recognition()
            return False
        return True

    def evaluate_speech(self, heard):
        from main import button, label, card
        item = self.speak_items[self.speak_index]
        score = max(speech_match(expected,heard) for expected in [item['han'],*item.get('speech_answers',[])])
        ok = score >= SPEECH_PASS_SCORE
        self.speak_points += max(0, score - self.speak_item_points)
        self.speak_item_points = max(self.speak_item_points, score)
        self.speak_status.text = 'Đã có kết quả nhận dạng.'
        record = {'id':'SPEAK-'+self.speak_mode+'-'+item['id'], 'question':item['vi'],
                  'answer':item['han'], 'type':'speaking'}
        review_answer(self.study, record, heard, ok)
        self.log_skill('speaking',ok)
        best = self.study.setdefault('pronunciation_best', {})
        best[record['id']] = max(best.get(record['id'], 0), score)
        self.persist_study()
        panel = card('#E7F5EB' if ok else '#FFF1E3')
        panel.add_widget(label(f'Bạn đã nói: {heard}', 17))
        panel.add_widget(label(f'Mức khớp chữ Hán: {score}/100 (không phải điểm thanh điệu).', 15))
        panel.add_widget(label('Câu chuẩn: ' + item['han'], 20))
        panel.add_widget(label('Pinyin: ' + item['pinyin'], 15))
        panel.add_widget(button('Nghe mẫu lại', lambda *_: self.safe_tts(item['han'])))
        self.show_answer_popup(ok, panel, self.next_speak_card, on_retry=self.begin_speech)

    def next_speak_card(self):
        self.stop_recognition()
        self.speak_index += 1
        if self.speak_index >= len(self.speak_items):
            from main import button, label, card
            save_result(self.study,'speaking_rows',self.speak_mode+'|'+(self.speak_level or '*'),self.speak_points/len(self.speak_items));self.persist_study()
            body = self.page('Hoàn thành phát âm', self.open_pronunciation, active='practice')
            c = card(); c.add_widget(label(f'Điểm nhận dạng trung bình: {round(self.speak_points / len(self.speak_items))}/100', 19))
            c.add_widget(label('Kết quả này chưa đo độ chuẩn thanh điệu.', 14)); body.add_widget(c)
            body.add_widget(button('Luyện tiếp', lambda *_: self.start_speaking(self.speak_mode), True))
        else: self.show_speak_card()

    def open_listening(self, *_):
        from main import button, label, card, list_row
        body = self.page('Luyện nghe', self.show_home, 'Chọn một dạng luyện nghe HSK.', active='practice')
        body.add_widget(button('Cài đặt giọng đọc A/B', lambda *_: self.dialogue_voice_settings(self.open_listening)))
        for typ, name in LISTEN_TYPES:
            body.add_widget(list_row(name,lambda _,t=typ:self.listening_levels(t),'Nghe hội thoại và trả lời' if typ=='comprehension' else 'Nghe câu tiếng Trung và làm bài'))

    def listening_levels(self, kind):
        from main import button, label, card, list_row
        body=self.page('Chọn cấp luyện nghe', self.open_listening,
                       dict(LISTEN_TYPES).get(kind,'Luyện nghe'), active='practice')
        if kind == 'comprehension':
            names = available_levels(Path(__file__).parent / 'assets')
        else:
            names = available_sentence_levels(Path(__file__).parent / 'assets')
            if not names:
                names = [level['name'] for level in self.grammar.get('levels', [])]
        for name in names:
            score,done=result(self.study,'listening_rows',kind+'|'+name)
            if kind=='comprehension':
                from progress_rows import aggregate
                score,done=aggregate(self.study,'listening_rows',['dialogue|'+d['id'] for d in load_dialogues(Path(__file__).parent/'assets',name)])
            body.add_widget(list_row(name.replace('Level ','HSK '),lambda _,n=name:self.start_listening(kind,level=n),'Tiến độ hội thoại' if kind=='comprehension' else 'Điểm cao nhất',score,done))

    def dialogue_menu(self, review_ids=None, level=None, page_index=0):
        from main import button, label, list_row
        if level is None and review_ids is None:
            return self.listening_levels('comprehension')
        dialogues = load_dialogues(Path(__file__).parent / 'assets', level)
        matching = matching_dialogues(dialogues, review_ids)
        page_size = 20
        page_count = max(1, (len(matching)+page_size-1)//page_size)
        page_index = max(0,min(page_index,page_count-1))
        body = self.page('Chọn hội thoại', lambda *_: self.listening_levels('comprehension'),
                         f'{level or "Ôn lại"} · {len(matching)} hội thoại · Trang {page_index+1}/{page_count}',
                         active='practice')
        for dialogue, questions in matching[page_index*page_size:(page_index+1)*page_size]:
            score,done=result(self.study,'listening_rows','dialogue|'+dialogue['id'])
            body.add_widget(list_row(dialogue['title'],lambda _,d=dialogue,qs=questions:self.open_dialogue(d,qs),f"{dialogue.get('topic','Tổng hợp')} · {len(questions)} câu hỏi",score,done))
        if page_index > 0:
            body.add_widget(button('Trang trước', lambda *_:self.dialogue_menu(review_ids,level,page_index-1)))
        if page_index+1 < page_count:
            body.add_widget(button('Trang sau', lambda *_:self.dialogue_menu(review_ids,level,page_index+1),True))
        available = bool(matching)
        if review_ids:
            old_ids = review_ids.intersection(item['id'] for item in self.lesson_items())
            if old_ids:
                available = True
                body.add_widget(button('Ôn câu nghe đã lưu', lambda *_:
                    self.start_sentence_listening('comprehension', old_ids)))
        if not available:
            body.add_widget(label('Chưa có hội thoại cho lựa chọn này.'))

    def dialogue_voice_settings(self, back):
        from main import button, label, StudyOption
        from kivy.uix.spinner import Spinner
        body=self.page('Giọng đọc hội thoại', back, active='practice')
        body.add_widget(label('Chọn và nghe thử hai giọng tiếng Trung. A ưu tiên giọng nam, B ưu tiên giọng nữ. Android không luôn cung cấp thông tin giới tính.', 14))
        pref=speech_preferences(self.study)
        def spinner(text,values):
            return Spinner(text=text,values=values,font_name='StudyFont',option_cls=StudyOption,size_hint_y=None,height=dp(48))
        def save(**changes):
            update_speech_preferences(self.study,**changes)
            self.persist_study()
        speed=spinner(pref['rate'],RATES)
        pause=spinner(pref['gap'],GAPS)
        body.add_widget(label('Tốc độ đọc (x)',14));body.add_widget(speed)
        speed.bind(text=lambda _,v:save(rate=v))
        body.add_widget(label('Khoảng nghỉ A/B (mili giây)',14));body.add_widget(pause)
        pause.bind(text=lambda _,v:save(gap=v))
        options={DEFAULT_VOICE:''}; updating=[False]
        selectors=[]
        for key,role,title in [('voice_a',0,'Giọng A — chọn giọng nam'),('voice_b',1,'Giọng B — chọn giọng nữ')]:
            body.add_widget(label(title,16))
            dropdown=spinner(DEFAULT_VOICE,[DEFAULT_VOICE]);selectors.append((key,dropdown))
            body.add_widget(dropdown)
            def pick(_,value,k=key):
                if not updating[0] and value in options:
                    save(**{k:options[value]})
            dropdown.bind(text=pick)
            body.add_widget(button('Nghe thử '+('A' if role==0 else 'B'),
                lambda _,r=role:self.play_dialogue(['你好，很高兴认识你。 我们一起学习中文吧。'],start_role=r)))
        body.add_widget(button('Dừng phát',lambda *_: self.stop_dialogue_audio()))
        status=label('Đang tìm giọng TTS tiếng Trung trên thiết bị…',14);body.add_widget(status)
        body.add_widget(label('* Ngoại tuyến: engine báo không yêu cầu mạng; có thể vẫn cần tải gói giọng trước. Nếu chỉ có một giọng, A/B sẽ dùng cao độ khác nhau, không phải hai giọng nam/nữ thật.',12))
        def load_catalog(*_):
            if getattr(self,'_dialogue_voice_poll',None):
                self._dialogue_voice_poll.cancel();self._dialogue_voice_poll=None
            if platform!='android':
                status.text='Danh sách giọng chỉ có trên điện thoại Android. Các thiết lập tốc độ/khoảng nghỉ vẫn lưu được.'
                return
            try:
                speech=self.ensure_mandarin_speech();speech.prepare()
            except Exception:
                status.text='Không thể khởi tạo TTS. Hãy kiểm tra cài đặt giọng tiếng Trung.';return
            deadline=time.monotonic()+12
            status.text='Đang tìm giọng TTS…'
            def poll(dt):
                try:catalog=speech.voice_catalog()
                except Exception:catalog={'status':'error','voices':[]}
                if catalog.get('status')=='ready':
                    options.clear();options.update(voice_options(catalog))
                    updating[0]=True
                    current=speech_preferences(self.study)
                    missing=[]
                    for key,dropdown in selectors:
                        dropdown.values=list(options)
                        selected=next((k for k,v in options.items() if v==current[key]),None)
                        dropdown.text=selected or DEFAULT_VOICE
                        if selected is None:missing.append(key)
                    updating[0]=False
                    if missing:save(**{k:'' for k in missing})
                    count=len(options)-1
                    status.text=(f'Tìm thấy {count} giọng tiếng Trung. Nghe thử để xác định giọng nam/nữ phù hợp.'
                                 if count>=2 else 'Chỉ có tối đa một giọng khả dụng. Ứng dụng dùng cao độ A/B khác nhau nếu cần.')
                    if missing:status.text+=' Giọng đã lưu không còn khả dụng; đã chuyển về Tự động.'
                    self._dialogue_voice_poll=None
                    return False
                if catalog.get('status')=='error' or time.monotonic()>=deadline:
                    status.text='Chưa lấy được danh sách giọng. Hãy kiểm tra dịch vụ TTS, cài giọng tiếng Trung rồi tải lại.'
                    self._dialogue_voice_poll=None
                    return False
                return True
            self._dialogue_voice_poll=Clock.schedule_interval(poll,.25)
        body.add_widget(button('Tải lại danh sách giọng',load_catalog,True))
        load_catalog()

    def open_dialogue(self, dialogue, questions):
        from main import button, label, StudyOption, vertical
        from kivy.uix.spinner import Spinner
        audio = ' '.join(dialogue['lines'])
        body = self.page(dialogue['title'], lambda *_:self.dialogue_menu(level=dialogue['level']), active='practice')
        pref=speech_preferences(self.study)
        speed=Spinner(text=pref['rate'],values=RATES,font_name='StudyFont',option_cls=StudyOption,size_hint_y=None,height=dp(48))
        def change_speed(_,value):
            update_speech_preferences(self.study,rate=value);self.persist_study()
        speed.bind(text=change_speed)
        body.add_widget(label('Tốc độ đọc (x)',14));body.add_widget(speed)
        body.add_widget(button('Nghe toàn bộ hội thoại A/B', lambda *_: self.play_dialogue(dialogue['lines'],float(speed.text)), True))
        body.add_widget(button('Dừng phát', lambda *_: self.stop_dialogue_audio()))
        body.add_widget(button('Cài đặt / nghe thử giọng A và B', lambda *_:
            self.dialogue_voice_settings(lambda *_:self.open_dialogue(dialogue,questions))))
        transcript=vertical();shown=[False]
        def toggle(*_):
            shown[0]=not shown[0];transcript.clear_widgets()
            if shown[0]:
                for i,line in enumerate(dialogue['lines']):
                    transcript.add_widget(label(('A: ' if i%2==0 else 'B: ')+line,19))
                    if i<len(dialogue.get('translations',[])):transcript.add_widget(label(dialogue['translations'][i],14))
                    transcript.add_widget(button(f'Nghe câu {i+1} · '+('A' if i%2==0 else 'B'),
                        lambda _,t=line,r=i%2:self.play_dialogue([t],float(speed.text),start_role=r)))
            reveal.text='Ẩn lời thoại' if shown[0] else 'Hiện lời thoại'
        reveal=button('Hiện lời thoại',toggle);body.add_widget(reveal);body.add_widget(transcript)
        def begin(*_):
            self.listening_data = []
            for question in questions:
                options = question['options'][:]
                random.shuffle(options)
                self.listening_data.append(dict(question, id='LIST-comprehension-' + question['id'],
                    level=dialogue['level'], title=dialogue['title'], audio_text=audio,
                    dialogue_lines=dialogue['lines'][:],type='comprehension', options=options, rate=float(speed.text)))
            self.listening_dialogue_id=dialogue['id'] if len(questions)==len(dialogue['questions']) else None
            self.listening_kind = 'comprehension'
            self.listening_level = dialogue['level']
            self.listening_index = self.listening_score = 0
            self.show_listening_card()
        body.add_widget(button('Trả lời câu hỏi', begin,True))

    def start_listening(self, kind, review_ids=None, level=None):
        if kind == 'comprehension':
            return self.dialogue_menu(review_ids, level)
        if review_ids is None and level is None:
            return self.listening_levels(kind)
        self.start_sentence_listening(kind, review_ids, level)

    def start_sentence_listening(self, kind, review_ids=None, level=None):
        assets=Path(__file__).parent / 'assets'
        if review_ids is not None:
            records=review_sentence_items(assets,review_ids) if kind!='comprehension' else []
        else:
            records=load_sentence_pack(assets,level) if kind!='comprehension' else []
        random.shuffle(records)
        questions=[prepare_sentence_question(item,kind,random) for item in records[:10]]
        # Retain old saved question IDs and support projects without the new packs.
        if (review_ids is not None and len(questions)<10) or (not questions and not records):
            pool=self.lesson_items()
            remaining=set(review_ids or ())-{item['id'] for item in records}
            if review_ids is not None:
                data=[x for x in pool if x['id'] in remaining]
            else:
                data=[x for x in pool if level is None or x['level']==level]
            if kind in ('fill','reorder'):
                data=[x for x in data if len(chinese_only(x['han']))>=(2 if kind=='fill' else 3)]
            random.shuffle(data)
            for item in data[:10-len(questions)]:
                try:
                    q=listening_question(item,pool,kind,random.randrange(1000000))
                    q['level']=item['level']
                    questions.append(q)
                except ValueError:continue
        if not questions:
            self.message('Thiếu dữ liệu','Chưa có câu nghe phù hợp với cấp độ hoặc câu ôn này.');return
        random.shuffle(questions)
        self.listening_dialogue_id=None
        self.listening_kind=kind;self.listening_level=level;self.listening_data=questions
        self.listening_index=0;self.listening_score=0
        self.show_listening_card()

    def show_listening_card(self):
        from main import button, label, card
        item = self.listening_data[self.listening_index]
        q = item
        self.listening_q = q
        self.listening_answer = ''; self.listening_tokens = []; self.listening_locked = False
        body = self.page('Luyện nghe', self.open_listening,
                         f'Câu {self.listening_index+1}/{len(self.listening_data)} · {item["level"]}', active='practice')
        box = card();body.add_widget(box)
        box.add_widget(label(q['question'], 19))
        def replay(*_):
            if q.get('dialogue_lines'):
                self.play_dialogue(q['dialogue_lines'],q.get('rate',1.0))
            else:
                self.play_answer(q['audio_text'],float(speech_preferences(self.study)['rate']))
        box.add_widget(button('Nghe / nghe lại', replay, True))
        box.add_widget(button('Dừng phát', lambda *_: self.stop_dialogue_audio()))
        self.listen_input = None
        if q['type'] in ('choose', 'comprehension'):
            for opt in q['options']:
                box.add_widget(button(opt, lambda _, value=opt: self.set_listen_answer(value)))
            self.listen_answer_label = label('Chưa chọn đáp án.', 13)
            box.add_widget(self.listen_answer_label)
        elif q['type'] == 'fill':
            self.listen_input = answer_field(font_name='StudyFont',font_size=sp(20),size_hint_y=None,
                                          height=dp(60),multiline=False,hint_text='Nhập từ tiếng Trung còn thiếu')
            box.add_widget(self.listen_input)
        else:
            self.listen_answer_label = label('Thứ tự đã chọn: ', 16)
            box.add_widget(self.listen_answer_label)
            bank=GridLayout(cols=4, spacing=dp(5), size_hint_y=None)
            bank.bind(minimum_height=bank.setter('height'))
            for i, token in enumerate(q['tokens']):
                bank.add_widget(button(token, lambda _, n=i:self.pick_listen_token(n)))
            box.add_widget(bank)
            box.add_widget(button('Xóa câu đã xếp', lambda *_: self.clear_listen_tokens()))
        self.listen_check = button('Kiểm tra', lambda *_: self.check_listening(), True)
        box.add_widget(self.listen_check)

    def set_listen_answer(self, value):
        if self.listening_locked: return
        self.listening_answer = value
        self.listen_answer_label.text = 'Đã chọn: ' + value

    def pick_listen_token(self, idx):
        if self.listening_locked or idx in self.listening_tokens: return
        self.listening_tokens.append(idx)
        self.listen_answer_label.text = 'Thứ tự đã chọn: ' + ''.join(self.listening_q['tokens'][i] for i in self.listening_tokens)

    def clear_listen_tokens(self):
        if self.listening_locked: return
        self.listening_tokens=[]
        self.listen_answer_label.text='Thứ tự đã chọn: '

    def check_listening(self):
        from main import button, label, card
        if self.listening_locked: return
        q = self.listening_q
        answer = (self.listen_input.text if self.listen_input is not None else
                  ''.join(q['tokens'][i] for i in self.listening_tokens) if q['type']=='reorder' else
                  self.listening_answer)
        if not answer.strip():
            self.message('Chưa có đáp án', 'Hãy chọn, nhập hoặc sắp xếp đáp án trước.');return
        self.listening_locked = True
        self.listen_check.disabled = True
        if self.listen_input is not None:
            if hasattr(self.listen_input, "focus"):self.listen_input.focus = False
            self.listen_input.disabled = True
        ok = answer_ok(q,answer)
        if ok: self.listening_score += 10
        rec={'id':q['id'], 'question':q['question']+' ('+q['audio_text']+')',
             'answer':q['answer'],'type':'listening'}
        review_answer(self.study,rec,answer,ok)
        self.log_skill('listening',ok)
        self.persist_study()
        panel = card('#E7F5EB' if ok else '#FCE4E2')
        panel.add_widget(label('Đáp án: ' + q['answer'], 19))
        if not ok:
            panel.add_widget(label('Bạn trả lời: ' + answer, 16))
            panel.add_widget(label('Đã lưu để ôn tập.', 13))
        if 'title' not in q:
            panel.add_widget(label('Câu nghe: '+q['audio_text'], 20))
            if q.get('pinyin'):panel.add_widget(label('Pinyin: '+q['pinyin'], 15))
            panel.add_widget(label('Nghĩa: '+q['meaning'], 15))
        def replay(*_):
            if q.get('dialogue_lines'):
                self.play_dialogue(q['dialogue_lines'], q.get('rate', 1.0))
            else:
                self.play_answer(q['audio_text'], float(speech_preferences(self.study)['rate']))
        panel.add_widget(button('Nghe lại', replay))
        self.show_answer_popup(ok, panel, self.next_listening, title='Chính xác! +10 điểm' if ok else 'Chưa chính xác')

    def next_listening(self):
        self.listening_index += 1
        if self.listening_index >= len(self.listening_data):
            from main import button, label, card
            body = self.page('Kết quả luyện nghe', self.open_listening, active='practice')
            c=card(); c.add_widget(label(f'Bạn đạt {self.listening_score}/{len(self.listening_data)*10} điểm',21));body.add_widget(c)
            best=self.study.setdefault('listening_best',{})
            best[self.listening_kind]=max(best.get(self.listening_kind,0),self.listening_score)
            score=100*self.listening_score/(len(self.listening_data)*10)
            if self.listening_kind!='comprehension':save_result(self.study,'listening_rows',self.listening_kind+'|'+(self.listening_level or '*'),score)
            elif getattr(self,'listening_dialogue_id',None):save_result(self.study,'listening_rows','dialogue|'+self.listening_dialogue_id,score)
            self.persist_study()
            body.add_widget(button('Luyện tiếp',lambda *_:self.start_listening(self.listening_kind,level=getattr(self,'listening_level',None)),True))
        else: self.show_listening_card()
