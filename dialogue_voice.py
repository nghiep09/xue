"""Persist only validated dialogue voice preferences (voice names are device-specific)."""
DEFAULT_VOICE = 'Tự động'
RATES = ('0.5','0.75','1.0','1.25','1.5')
GAPS = ('250','500','750','1000','1500')

def speech_preferences(study):
    raw = study.get('dialogue_voice', {})
    if not isinstance(raw,dict):raw={}
    def voice(key):
        v=raw.get(key,'')
        return v if isinstance(v,str) and len(v)<=300 and '\n' not in v else ''
    rate=str(raw.get('rate','1.0'))
    gap=str(raw.get('gap','500'))
    return {'voice_a':voice('voice_a'),'voice_b':voice('voice_b'),
            'rate':rate if rate in RATES else '1.0',
            'gap':gap if gap in GAPS else '500'}

def update_speech_preferences(study, **changes):
    pref=speech_preferences(study)
    pref.update({k:v for k,v in changes.items() if k in pref})
    study['dialogue_voice']=pref
    study['dialogue_voice']=speech_preferences(study)
    return study['dialogue_voice']

def voice_options(catalog):
    """Return stable UI labels -> engine voice identifiers."""
    options={DEFAULT_VOICE:''}
    for voice in catalog.get('voices',[]):
        name=voice.get('name','')
        if not isinstance(name,str) or not name or len(name)>300:continue
        locale=voice.get('locale','zh')
        mode='Cần mạng' if voice.get('network') else 'Ngoại tuyến*'
        label=f'{name} · {locale} · {mode}'
        options[label]=name
    return options
