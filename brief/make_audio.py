#!/usr/bin/env python3
"""The spoken version of today's issue, in English and Arabic. Free: both voices run on this machine, no key and no account.

  python3 brief/make_audio.py talk.json            makes brief/listen-en.mp3, brief/listen-ar.mp3 and brief/listen.json

talk.json: {"issue": 9, "date": "Saturday 2 January 2027",
            "parts": [{"s": "top", "items": [{"h": ["the exact English headline", ...], "en": "what is said", "ar": "the same in Arabic"}, ...]}, ...],
            "say": {"Name": "how to read it in plain English letters"}}      "say" is optional

A part is one section of the app, in the app's order: top, saudi, talk, world, money, football, motor, shows, sport.
An item is one stop: he can jump to it, and the app shows its first headline while it is spoken. "h" names every story and
one-liner that the item tells (h of a story, t of a one-liner), letter for letter as in issue.json.
The last part may be {"s": "story", "items": [{"title": {"en": "...", "ar": "..."}, "en": "...", "ar": "..."}]}: the one story that most
people around him won't know. It names no headline, so it has a title.
It STOPS when a section, a story or a one-liner of the issue is missing. He said on 2 January 2027 that the sound must cover
all the news, with parts he can jump between, and not one long talk about the biggest story.

The app shows the Listen button only when listen.json has the same issue, date and "built" as issue.json.
So an issue that is corrected later the same day needs its sound made again.
A language that fails is left out. If both fail, nothing is written and the app simply has no button.
"""
import hashlib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get('LISTEN_WORK', '/tmp/listen')
PINNED = ['kokoro-onnx==0.7.0', 'supertonic==1.3.1', 'soundfile==0.14.0', 'faster-whisper']
KOKORO = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
FILES = {'kokoro-v1.0.onnx': 325532387, 'voices-v1.0.bin': 28214398}
EN_VOICE, AR_VOICE = 'af_heart', os.environ.get('LISTEN_AR_VOICE', 'F2')
MIN_S, MAX_S = 180, 1200
ORDER = ['top', 'saudi', 'talk', 'world', 'money', 'football', 'motor', 'shows', 'sport']

# names that the English voice would read wrongly, in its own sound letters
NAMES = {
    'riyals': 'ɹiːjˈɑːlz', 'riyal': 'ɹiːjˈɑːl', 'Riyadh': 'ɹiːjˈɑːd', 'Al-Hilal': 'ælhɪlˈɑːl', 'Hilal': 'hɪlˈɑːl',
    'Al-Nassr': 'ɑːnˈæsəɹ', 'Nassr': 'nˈæsəɹ', 'Al-Ittihad': 'ælɪttɪhˈɑːd', 'Ittihad': 'ɪttɪhˈɑːd', 'Al-Ahli': 'ælˈɑːhli', 'Ahli': 'ˈɑːhli',
    'Inzaghi': 'ɪnzˈɑːɡi', 'Hamdallah': 'hæmdˈælɑː', 'Abdullah': 'æbdˈʊlɑː', 'Abdulrahman': 'ˌæbdʊɹəhmˈɑːn', 'Majed': 'mˈɑːdʒɪd',
    'Khalid': 'kˈɑːlɪd', 'Ibrahim': 'ˌɪbɹɑːhˈiːm', 'Saad': 'sˈæəd', 'Al-Sowayan': 'ˌæssuːwˈeɪjɑːn', 'Al-Furayan': 'ælfʊɹˈeɪjɑːn',
    'Unaizah': 'uːnˈeɪzə', 'Qassim': 'kɑːsˈiːm', 'Jeddah': 'dʒˈɛdə', 'Makkah': 'mˈækə', 'Madinah': 'mədˈiːnə', 'Tabuk': 'tɑːbˈuːk', 'Abha': 'ˈæbhɑː',
    'Tadawul': 'tɑːdˈɑːwʊl', 'Hormuz': 'hɔːɹmˈuːz', 'Tehran': 'tɛɹˈɑːn', 'Nordschleife': 'nˈɔːɹtʃlˌaɪfə', 'Houthis': 'hˈuːθiz', 'Houthi': 'hˈuːθi',
    'Al-Kharj': 'ælkˈɑːɹdʒ', 'Mojtaba': 'mˌoʊdʒtəbˈɑː', 'Khamenei': 'kˌɑːmeɪnˈeɪ', 'bin Salman': 'bɪn sælmˈɑːn', 'bin Talal': 'bɪn tælˈɑːl', 'Alwaleed': 'ælwɑːlˈiːd',
    'Saudia': 'saʊdˈiːə', 'Abdulaziz': 'ˌæbdʊləzˈiːz', 'Al-Bahah': 'ælbˈɑːhə', 'Hail': 'hˈɑːɪl', 'Duba': 'dˈuːbə', 'Taiz': 'tɑːˈɪz', 'Al-Ahsa': 'ælˈɑːsə', 'Al-Badayea': 'ælbədˈeɪə',
    'Dammam': 'dæmˈæm', 'Jadarat': 'dʒˌædɑːɹˈɑːt', 'Absher': 'ˈæbʃəɹ', 'Al-Aqsa': 'ælˈæksə', 'Neom': 'nˈiːɑːm', 'Al-Qadsiah': 'ælkɑːdsˈiːə', 'Al-Shabab': 'æʃʃəbˈɑːb', 'Diriyah': 'dɪɹˈiːə',
    'Mandash': 'mˈændæʃ', 'Sultan': 'sʊltˈɑːn', 'Martinelli': 'mˌɑːɹtɪnˈɛli', 'Al-Bulaihi': 'ælbʊlˈeɪhi', 'Turki Al-Sheikh': 'tˈʊɹki æʃʃˈeɪk', 'Besiktas': 'bˈɛʃɪktɑːʃ',
    'Musiala': 'mˌuːsiˈɑːlə', 'Lamine Yamal': 'læmˈiːn jæmˈɑːl', 'Mamelodi': 'mˌæmɛlˈoʊdi', 'Bild': 'bˈɪlt', 'Anis': 'ænˈiːs', 'Hadj Moussa': 'hˈɑːdʒ mˈuːsə', 'Quiñones': 'kiːnjˈoʊnɛs',
}


def sh(*a):
    return subprocess.run(a, capture_output=True, check=True).stdout


def setup():
    os.makedirs(WORK, exist_ok=True)
    try:
        import kokoro_onnx, supertonic, soundfile  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', *PINNED], check=True)


def fetch(name):
    p = os.path.join(WORK, name)
    for n in range(4):
        if os.path.exists(p) and os.path.getsize(p) == FILES[name]:
            return p
        try:
            sh('curl', '-fsSL', '--connect-timeout', '20', '--max-time', '240', '-o', p, KOKORO + name)
        except Exception as e:
            print('download again:', name, e)
            time.sleep(10 * (n + 1))
    raise RuntimeError('could not get ' + name)


def sentences(p):
    return [x.strip() for x in re.findall(r'[^.?!؟]+[.?!؟]+|[^.?!؟]+$', p) if x.strip()]


def join(parts, sr, quiet=.008, before=.025, after=.075):
    """parts: [(sound, pause after it)]. Trims the silence at both ends, so the pauses are the ones we set.
    Gives the sound, and the second at which each part begins."""
    import numpy as np
    out, n, at = [np.zeros(int(sr * .35), 'float32')], int(sr * .35), []
    for a, gap in parts:
        a = np.squeeze(a).astype('float32')
        i = np.where(np.abs(a) > quiet)[0]
        if not len(i):
            raise RuntimeError('a sentence came out silent')
        a = a[max(0, i[0] - int(sr * before)):i[-1] + int(sr * after)].copy()
        f = min(len(a) // 4, int(sr * .008))
        a[:f] *= np.linspace(0, 1, f)
        a[-f:] *= np.linspace(1, 0, f)
        at.append(n / sr)
        out += [a, np.zeros(int(sr * gap), 'float32')]
        n += len(a) + len(out[-1])
    return np.concatenate(out), at


def english(paras, extra):
    from kokoro_onnx import Kokoro
    k = Kokoro(fetch('kokoro-v1.0.onnx'), fetch('voices-v1.0.bin'))
    P = dict(NAMES)
    for name, how in (extra or {}).items():
        P[name] = k.tokenizer.phonemize(how, 'en-us').strip()
    rx = re.compile(r'(?<![\w-])(' + '|'.join(re.escape(x) for x in sorted(P, key=len, reverse=True)) + r')(?![\w])')

    def sounds(t):
        out, i = '', 0
        for m in rx.finditer(t):
            a = t[i:m.start()]
            if a.strip():
                out += ' ' + k.tokenizer.phonemize(a, 'en-us').strip()
            out += ' ' + P[m[0]]
            i = m.end()
            if t[i:i + 2] in ("'s", '’s'):
                out += 'z'
                i += 2
        if t[i:].strip():
            out += ' ' + k.tokenizer.phonemize(t[i:], 'en-us').strip()
        return re.sub(r'\s+([.,?!:;])', r'\1', re.sub(r' +', ' ', out)).strip()

    parts, first = [], []
    for p in paras:
        S = sentences(p)
        first.append(len(parts))
        for n, s in enumerate(S):
            a, _ = k.create(sounds(s), voice=EN_VOICE, speed=1.0, is_phonemes=True)
            parts.append((a, .6 if n == len(S) - 1 else .26))
    a, at = join(parts, 24000)
    return a, 24000, [at[i] for i in first]


def arabic(paras):
    from supertonic import TTS
    for n in range(3):
        try:
            t = TTS(auto_download=True)
            break
        except Exception as e:
            print('download again: the Arabic voice', e)
            time.sleep(45)
    else:
        raise RuntimeError('could not get the Arabic voice')
    v, parts = t.get_voice_style(voice_name=AR_VOICE), []
    for p in paras:
        # a whole paragraph in one go: short sentences alone sound cut off, and their first letter gets lost
        a, _ = t.synthesize(p, voice_style=v, lang='ar', total_steps=12, speed=1.08, silence_duration=.25)
        parts.append((a, .5))
    a, at = join(parts, t.sample_rate, .004, .08, .12)
    return a, t.sample_rate, at


def plain(t):
    t = re.sub(r'[\u064B-\u0652\u0640]', '', t.lower())
    t = re.sub('[،؛؟]', ' ', t)
    t = re.sub('[إأآ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    return re.findall(r'[a-z\u0600-\u06FF]{3,}', t)


def listen_back(path, lang, paras, at):
    """A speech reader writes down what it hears, one stop at a time. Enough of the words must come back, or the sound
    isn't used. It also shows that every jump lands on the right story."""
    import numpy as np
    from faster_whisper import WhisperModel
    m = WhisperModel('small' if lang == 'ar' else 'base', device='cpu', compute_type='int8')
    a = np.frombuffer(sh('ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'), np.float32)
    good = every = 0
    heard, weak = [], []
    for n, p in enumerate(paras):
        cut = a[int(max(0, at[n] - .1) * 16000):int((at[n + 1] - .1) * 16000) if n + 1 < len(at) else None]
        seg, _ = m.transcribe(cut, language=lang, beam_size=2, condition_on_previous_text=False)
        heard.append(' '.join(s.text.strip() for s in seg))
        H, W = set(plain(heard[-1])), plain(p)
        g = sum(w in H for w in W)
        good, every = good + g, every + len(W)
        if g < .5 * len(W):
            weak.append('%d%% of: %s' % (100 * g / max(1, len(W)), p[:60]))
    return good / max(1, every), '\n'.join(heard), weak


def check(talk, issue):
    """every section, story and one-liner of the issue has to be told. Gives the list of what is wrong."""
    wrong, have, may, lines = [], {}, {}, set()
    old = {'Motorsport': 'motor', 'Football': 'football', 'Saudi business': 'money'}
    for n, q in enumerate(issue['sections']):
        for g in q.get('groups') or []:
            for t in g.get('stories') or []:
                have[t['h']] = t.get('s') or old.get(g.get('name')) or ('top', 'talk', 'saudi')[min(n, 2)]
        for t in q.get('trends') or []:
            may[t['t']] = t.get('s') or 'talk'
    for t in issue.get('also') or []:
        have[t['t']] = t.get('s') or ('saudi' if t.get('ksa') else 'world')
        lines.add(t['t'])
    for t in issue.get('unsure') or []:
        t = {'t': t} if isinstance(t, str) else t
        may[t['t']] = t.get('s') or 'saudi'
    stem = lambda t: {w[:5] for w in re.findall(r'[a-z]{4,}', t.lower())} - {'after', 'their', 'today', 'this', 'that', 'with', 'from', 'says', 'more', 'than', 'have', 'will', 'been', 'into', 'over', 'they', 'when', 'about', 'there', 'year'}
    told, S = {}, [q.get('s') for q in talk.get('parts') or []]
    must = [s for s in ORDER if s in set(have.values())]
    if [s for s in S if s in must] != must or S != [s for s in ORDER + ['story'] if s in S] or set(S) - set(must) - set(may.values()) - {'story'}:
        wrong.append('the parts are %s, but the sections of this issue are %s' % (S, must))
    for q in talk.get('parts') or []:
        for i in q.get('items') or []:
            if q.get('s') == 'story':
                if i.get('h') or not all((i.get('title') or {}).get(l) for l in ('en', 'ar')):
                    wrong.append('the story to bring has a title in both languages and no headline')
            elif not i.get('h'):
                wrong.append('an item in %s names no headline: %s' % (q['s'], i.get('en', '')[:60]))
            for l in ('en', 'ar'):
                if not (i.get(l) or '').strip():
                    wrong.append('no %s text: %s' % (l, (i.get('h') or ['?'])[0][:70]))
            if re.search(r'[0-9\u0600-\u06FF]', i.get('en') or ''):
                wrong.append('a digit or an Arabic letter in the English: ' + i['en'][:80])
            if re.search(r'[0-9A-Za-z\u0660-\u0669]', i.get('ar') or ''):
                wrong.append('a digit or a Latin letter in the Arabic: ' + i['ar'][:80])
            need, text = 0, i.get('en') or ''
            for h in i.get('h') or []:
                need += 0 if h in may else 7 if h in lines else 20
                if h in have and stem(h) and not stem(h) & stem(text):
                    wrong.append('the text does not seem to tell this headline: ' + h[:90])
                if h not in have and h not in may:
                    wrong.append('not a headline of this issue: ' + h[:90])
                elif h in told:
                    wrong.append('told twice: ' + h[:90])
                elif have.get(h, q['s']) != q['s']:
                    wrong.append('belongs in the part %s, not %s: %s' % (have[h], q['s'], h[:80]))
                told[h] = 1
            if len(text.split()) < need:
                wrong.append('too short for what it should tell (%d words): %s' % (len(text.split()), text[:80]))
    wrong += ['not told (%s): %s' % (s, h[:110]) for h, s in have.items() if h not in told]
    left = [h for h in may if h not in told]
    if left and not wrong:
        print('not spoken, and that is allowed: %d trends or unconfirmed lines' % len(left))
    return wrong


def main(src):
    talk = json.load(open(src, encoding='utf8'))
    issue = json.load(open(os.path.join(HERE, 'issue.json'), encoding='utf8'))
    if (talk.get('issue'), talk.get('date')) != (issue['issue'], issue['date']):
        sys.exit('STOP: the talk is for issue %s, %s, but the app shows issue %s, %s' % (talk.get('issue'), talk.get('date'), issue['issue'], issue['date']))
    wrong = check(talk, issue)
    if wrong:
        sys.exit('STOP: correct talk.json first.\n' + '\n'.join(wrong))
    if '--check' in sys.argv:
        return print('talk.json is complete:', sum(len(q['items']) for q in talk['parts']), 'stops in', len(talk['parts']), 'parts')
    setup()
    import numpy as np, soundfile as sf
    out, h = {'issue': issue['issue'], 'date': issue['date'], 'built': issue.get('built')}, hashlib.sha256()
    for lang in ('en', 'ar'):
        items = [(q['s'], [i['h'][0]] if i.get('h') else ['', i['title'][lang]], i[lang].strip()) for q in talk['parts'] for i in q['items']]
        paras = [x[2] for x in items]
        try:
            t0 = time.time()
            a, sr, at = english(paras, talk.get('say')) if lang == 'en' else arabic(paras)
            s = len(a) / sr
            if not MIN_S <= s <= MAX_S:
                raise RuntimeError('%d seconds is too short or too long' % s)
            pace = len(' '.join(paras)) / s
            if not 8 <= pace <= 22:
                raise RuntimeError('%.1f letters a second: part of the text is missing or repeated' % pace)
            if not np.isfinite(a).all():
                raise RuntimeError('broken sound')
            wav, mp3 = os.path.join(WORK, lang + '.wav'), os.path.join(WORK, 'listen-%s.mp3' % lang)
            sf.write(wav, a, sr)
            sh('ffmpeg', '-y', '-v', 'error', '-i', wav, '-af', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', '24000', '-ac', '1', '-b:a', '40k', '-write_xing', '0', '-map_metadata', '-1', mp3)
            try:
                score, heard, weak = listen_back(mp3, lang, paras, at)
                open(os.path.join(WORK, lang + '-heard.txt'), 'w').write(heard)
                print(lang, 'heard back: %d%% of the words' % (100 * score), '| weak:' if weak else '', *weak, sep='\n  ' if weak else ' ')
                if len(weak) > len(paras) / 5:
                    raise ValueError('%d of %d stops could not be understood' % (len(weak), len(paras)))
                if score < .7:
                    raise ValueError('only %d%% of the words could be understood' % (100 * score))
            except ValueError:
                raise
            except Exception as e:
                print(lang, 'could not be listened back to:', e)
            data = open(mp3, 'rb').read()
            h.update(data)
            # the stops: a jump lands a tenth of a second before the first word
            P = []
            for (sec, head, _), t in zip(items, at):
                if not P or P[-1]['s'] != sec:
                    P.append({'s': sec, 'i': []})
                P[-1]['i'].append([round(max(0, t - .1), 2), *head])
            out[lang] = {'f': 'listen-%s.mp3' % lang, 's': round(s), 'bytes': len(data), 'p': P}
            print(lang, 'ready: %d seconds, %.1f MB, made in %d seconds' % (s, len(data) / 1e6, time.time() - t0))
        except Exception as e:
            print(lang, 'LEFT OUT:', e)
    if 'en' not in out and 'ar' not in out:
        sys.exit('STOP: no sound today. Nothing was written.')
    for lang in ('en', 'ar'):
        if lang in out:
            open(os.path.join(HERE, 'listen-%s.mp3' % lang), 'wb').write(open(os.path.join(WORK, 'listen-%s.mp3' % lang), 'rb').read())
    out['v'] = h.hexdigest()[:12]
    json.dump(out, open(os.path.join(HERE, 'listen.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('WRITTEN', {l: [(q['s'], len(q['i']), q['i'][0][0]) for q in out[l]['p']] for l in ('en', 'ar') if l in out})


if __name__ == '__main__':
    main(sys.argv[1])
