#!/usr/bin/env python3
"""The spoken version of today's issue, in English and Arabic. Free: both voices run on this machine, no key and no account.

  python3 brief/make_audio.py talk.json            makes brief/listen-en.mp3, brief/listen-ar.mp3 and brief/listen.json

talk.json: {"issue": 9, "date": "Saturday 2 January 2027",
            "en": ["a paragraph", ...], "ar": ["a paragraph", ...],
            "say": {"Name": "how to read it in plain English letters"}}      "say" is optional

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
MIN_S, MAX_S = 90, 420

# names that the English voice would read wrongly, in its own sound letters
NAMES = {
    'riyals': 'ɹiːjˈɑːlz', 'riyal': 'ɹiːjˈɑːl', 'Riyadh': 'ɹiːjˈɑːd', 'Al-Hilal': 'ælhɪlˈɑːl', 'Hilal': 'hɪlˈɑːl',
    'Al-Nassr': 'ɑːnˈæsəɹ', 'Nassr': 'nˈæsəɹ', 'Al-Ittihad': 'ælɪttɪhˈɑːd', 'Ittihad': 'ɪttɪhˈɑːd', 'Al-Ahli': 'ælˈɑːhli', 'Ahli': 'ˈɑːhli',
    'Inzaghi': 'ɪnzˈɑːɡi', 'Hamdallah': 'hæmdˈælɑː', 'Abdullah': 'æbdˈʊlɑː', 'Abdulrahman': 'ˌæbdʊɹəhmˈɑːn', 'Majed': 'mˈɑːdʒɪd',
    'Khalid': 'kˈɑːlɪd', 'Ibrahim': 'ˌɪbɹɑːhˈiːm', 'Saad': 'sˈæəd', 'Al-Sowayan': 'ˌæssuːwˈeɪjɑːn', 'Al-Furayan': 'ælfʊɹˈeɪjɑːn',
    'Unaizah': 'uːnˈeɪzə', 'Qassim': 'kɑːsˈiːm', 'Jeddah': 'dʒˈɛdə', 'Makkah': 'mˈækə', 'Madinah': 'mədˈiːnə', 'Tabuk': 'tɑːbˈuːk', 'Abha': 'ˈæbhɑː',
    'Tadawul': 'tɑːdˈɑːwʊl', 'Hormuz': 'hɔːɹmˈuːz', 'Tehran': 'tɛɹˈɑːn', 'Nordschleife': 'nˈɔːɹtʃlˌaɪfə', 'Houthis': 'hˈuːθiz', 'Houthi': 'hˈuːθi',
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
    """parts: [(sound, pause after it)]. Trims the silence at both ends, so the pauses are the ones we set."""
    import numpy as np
    out = [np.zeros(int(sr * .35), 'float32')]
    for a, gap in parts:
        a = np.squeeze(a).astype('float32')
        i = np.where(np.abs(a) > quiet)[0]
        if not len(i):
            raise RuntimeError('a sentence came out silent')
        a = a[max(0, i[0] - int(sr * before)):i[-1] + int(sr * after)].copy()
        f = min(len(a) // 4, int(sr * .008))
        a[:f] *= np.linspace(0, 1, f)
        a[-f:] *= np.linspace(1, 0, f)
        out += [a, np.zeros(int(sr * gap), 'float32')]
    return np.concatenate(out)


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

    parts = []
    for p in paras:
        S = sentences(p)
        for n, s in enumerate(S):
            a, _ = k.create(sounds(s), voice=EN_VOICE, speed=1.0, is_phonemes=True)
            parts.append((a, .6 if n == len(S) - 1 else .26))
    return join(parts, 24000), 24000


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
    return join(parts, t.sample_rate, .004, .08, .12), t.sample_rate


def plain(t):
    t = re.sub(r'[\u064B-\u0652\u0640]', '', t.lower())
    t = re.sub('[إأآ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    return re.findall(r'[a-z\u0600-\u06FF]{3,}', t)


def listen_back(path, lang, paras):
    """A speech reader writes down what it hears. Enough of the words must come back, or the sound isn't used."""
    import numpy as np
    from faster_whisper import WhisperModel
    m = WhisperModel('small' if lang == 'ar' else 'base', device='cpu', compute_type='int8')
    a = np.frombuffer(sh('ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'), np.float32)
    seg, _ = m.transcribe(a, language=lang, beam_size=2)
    heard = ' '.join(s.text for s in seg)
    H, W = set(plain(heard)), plain(' '.join(paras))
    return sum(w in H for w in W) / max(1, len(W)), heard


def main(src):
    talk = json.load(open(src, encoding='utf8'))
    issue = json.load(open(os.path.join(HERE, 'issue.json'), encoding='utf8'))
    if (talk.get('issue'), talk.get('date')) != (issue['issue'], issue['date']):
        sys.exit('STOP: the talk is for issue %s, %s, but the app shows issue %s, %s' % (talk.get('issue'), talk.get('date'), issue['issue'], issue['date']))
    setup()
    import numpy as np, soundfile as sf
    out, h = {'issue': issue['issue'], 'date': issue['date'], 'built': issue.get('built')}, hashlib.sha256()
    for lang in ('en', 'ar'):
        paras = [p.strip() for p in talk.get(lang) or [] if p.strip()]
        if not paras:
            print(lang, 'LEFT OUT: no text')
            continue
        try:
            t0 = time.time()
            a, sr = english(paras, talk.get('say')) if lang == 'en' else arabic(paras)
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
            sh('ffmpeg', '-y', '-v', 'error', '-i', wav, '-af', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', '24000', '-ac', '1', '-b:a', '40k', '-map_metadata', '-1', mp3)
            try:
                score, heard = listen_back(mp3, lang, paras)
                open(os.path.join(WORK, lang + '-heard.txt'), 'w').write(heard)
                print(lang, 'heard back: %d%% of the words' % (100 * score))
                if score < .7:
                    raise ValueError('only %d%% of the words could be understood' % (100 * score))
            except ValueError:
                raise
            except Exception as e:
                print(lang, 'could not be listened back to:', e)
            data = open(mp3, 'rb').read()
            h.update(data)
            out[lang] = {'f': 'listen-%s.mp3' % lang, 's': round(s), 'bytes': len(data)}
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
    print('WRITTEN', json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1])
