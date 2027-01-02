#!/usr/bin/env python3
"""The spoken version of today's issue, in English and Arabic. Free: both voices run on this machine, no key and no account.
English: Kokoro. Arabic: Fasih-TTS-V1 by Yahya Elnawasany (NightPrince), a newsreader's voice for fusha, free for personal use only
(Coqui Public Model License). On 2 January 2027 he said of the first Arabic voice: "It sounds like a robot and does not sound good at all
and does not use علامات التشكيل as that what arabic is all about". So the Arabic has to come with every vowel mark, case endings included:
this voice says what the marks say.

  python3 brief/make_audio.py talk.json            makes brief/listen-en.mp3, brief/listen-ar.mp3 and brief/listen.json

talk.json: {"issue": 9, "date": "Saturday 2 January 2027",
            "parts": [{"s": "top", "items": [{"h": ["the exact English headline", ...], "en": "what is said", "ar": "the same in Arabic"}, ...]}, ...],
            "say": {"Name": "how to read it in plain English letters"}}      "say" is optional

A part is one section of the app, in the app's order: top, saudi, talk, world, money, football, motor, shows, sport.
An item is one stop: he can jump to it, and the app shows its first headline while it is spoken. "h" names every story and
one-liner that the item tells (h of a story, t of a one-liner), letter for letter as in issue.json.
The last part may be {"s": "story", "items": [{"title": {"en": "...", "ar": "..."}, "en": "...", "ar": "..."}]}: the one story that most
people around him won't know. It names no headline, so it has a title.
The Arabic needs its vowel marks on every word. It STOPS when a section, a story or a one-liner of the issue is missing. He said on 2 January 2027 that the sound must cover
all the news, with parts he can jump between, and not one long talk about the biggest story.

The app shows the Listen button only when listen.json has the same issue, date and "built" as issue.json.
So an issue that is corrected later the same day needs its sound made again. Arabic that hasn't changed is taken from the run before.
A language that fails is left out. If both fail, nothing is written and the app simply has no button.
"""
import difflib, gc, hashlib, json, os, re, shutil, subprocess, sys, threading, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get('LISTEN_WORK', '/tmp/listen')
PINNED = ['kokoro-onnx==0.7.0', 'soundfile==0.14.0', 'faster-whisper']
KOKORO = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
FILES = {'kokoro-v1.0.onnx': 325532387, 'voices-v1.0.bin': 28214398}
EN_VOICE = 'af_heart'
# the Arabic voice has its own corner, because it needs other versions of the same tools
FASIH = 'https://huggingface.co/NightPrince/Fasih-TTS-V1/resolve/348f715a4fe52fd4dd39240f420ace2ea29150a3/'
FASIH_FILES = {'model.pth': 1867864030, 'config.json': 4372, 'vocab.json': 361219, 'speaker_latents.pt': 134664}
AR_SPEED = 1.3          # gives about 108 words a minute. Measured on 2 January 2027: Saudi TV 100 to 107, Al Arabiya 115, Al Jazeera and Qatar TV 120
FASIH_TOOLS = ['torch==2.8.0+cpu', 'torchaudio==2.8.0+cpu', 'coqui-tts==0.27.5', 'transformers==4.57.6', 'six', 'numpy']
MIN_S, MAX_S = 180, 1200
AR_FLOW = 13            # words in a sentence, on average
AR_MOST = 8800          # letters, without the marks: about 19 minutes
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
        import kokoro_onnx, soundfile, faster_whisper  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', *PINNED], check=True)


def fetch(name, base=KOKORO, sizes=FILES):
    p = os.path.join(WORK, name)
    for n in range(5):
        size = os.path.getsize(p) if os.path.exists(p) else 0
        if size == sizes[name]:
            return p
        if size > sizes[name]:
            os.remove(p)
        if n == 4:
            break
        try:
            sh('curl', '-fsSL', '-C', '-', '--connect-timeout', '20', '--speed-limit', '50000', '--speed-time', '60', '--max-time', '1500', '-o', p, base + name)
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


MARKS, SUN = '\u064b-\u0652\u0670', 'تثدذرزسشصضطظلن'


def no_marks(text):
    """the Arabic words in which a letter that needs a vowel mark has none (a shadda alone isn't enough).
    Long vowels, the alif and the l of الشمس need none."""
    out = []
    for w in re.findall('[\u0621-\u063a\u0641-\u0652\u0670]+', text):
        L = [(m[0][0], m[0][1:]) for m in re.finditer('[\u0621-\u064a][%s]*' % MARKS, w)]
        for n, (c, m) in enumerate(L):
            before = L[n - 1][1] if n else ''
            after = L[n + 1] if n + 1 < len(L) else ('', '')
            if not (re.search('[\u064b-\u0650\u0652\u0670]', m) or c in 'اىآ' or c == 'و' and '\u064f' in before or c == 'ي' and '\u0650' in before
                    or c == 'ل' and after[0] and after[0] in SUN and '\u0651' in after[1]):
                out.append(w)
                break
    return out


def letters(t):
    t = re.sub('[%s\u0640]' % MARKS, '', t)
    return ''.join(re.findall('[\u0621-\u064a]', re.sub('[إأآ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')))


def pieces(p, most=145):
    """The Arabic voice takes at most 166 signs at a time, marks included, and can swallow the end of a long piece. So a stop is cut where a reader
    breathes: after a sentence if possible, else at a comma. Gives [(text, pause after it)]. Very short pieces are avoided."""
    U, p = [], re.sub(r'\s+', ' ', p).strip()
    for q in re.findall(r'[^.؟!،؛:]+[.؟!،؛:]*', p):
        q = q.strip()
        while len(q) > most:
            i = max(q.rfind(' و', 0, most), q.rfind(' ', 0, most - 40))
            U.append(q[:i].strip())
            q = q[i:].strip()
        if q:
            U.append(q)
    best = [(0, None)] + [(1e9, None)] * len(U)
    for j in range(1, len(U) + 1):
        for i in range(j):
            t = ' '.join(U[i:j])
            if len(t) <= most:
                c = best[i][0] + 1 + 4 * (len(letters(t)) < 22) + (0 if t[-1] in '.؟!' else 1.5 if t[-1] in '،؛:' else 4)
                if c < best[j][0]:
                    best[j] = (c, i)
    out, j = [], len(U)
    while j:
        i = best[j][1]
        t = ' '.join(U[i:j])
        out.insert(0, (t, .34 if t[-1] in '.؟!' else .14 if t[-1] in '،؛:' else .04))
        j = i
    return out


def stopped(t):
    """the last word of a sentence, the way a reader stops on it: المنزلَ becomes المنزلْ, and صباحًا becomes صباحَا"""
    def f(m):
        x = re.sub('\u064b(\u0651?)([\u0627\u0649])$|(?<!\u0621)\u0627\u064b$', lambda k: '\u064e' + (k[1] or '') + (k[2] or '\u0627'), m[1])
        x = re.sub('\u0627\u0621\u064b$', '\u0627\u0621\u064e\u0627', x)
        return re.sub('[\u064b-\u0650](\u0651?)$', '\\1\u0652', x) + m[2]
    return re.sub('([\u0621-\u0652\u0670]+)([.؟!])', f, t)


def written_out(ear):
    """the speech reader has to write numbers in words, or they count as not heard"""
    V = ear.hf_tokenizer.get_vocab()
    return [-1] + [i for w, i in V.items() if re.search('[0-9\u0660-\u0669%]', w) and not w.startswith('<|')]


def fasih_worker():
    """runs in the corner of the Arabic voice: reads {"text", "seed", "to"} line by line and writes the sound"""
    say, sys.stdout = sys.stdout, sys.stderr
    import torch
    import numpy as np
    from TTS.tts.configs.xtts_config import XttsConfig
    from TTS.tts.models.xtts import Xtts
    from transformers.pytorch_utils import Conv1D
    torch.set_num_threads(os.cpu_count() or 2)
    load = torch.load

    def lean(f, *a, **k):       # the file stays on the disk while it is read: that takes half the memory
        name = getattr(f, 'name', f)
        return load(name, *a, **{**k, 'mmap': True}) if isinstance(name, str) and os.path.exists(name) else load(f, *a, **k)
    torch.load = lean
    c = XttsConfig()
    c.load_json(os.path.join(WORK, 'config.json'))
    m = Xtts.init_from_config(c)
    m.load_checkpoint(c, checkpoint_path=os.path.join(WORK, 'model.pth'), vocab_path=os.path.join(WORK, 'vocab.json'), use_deepspeed=False)
    torch.load = load
    m.eval()

    def small(x):       # the heavy part in 8 bits: almost twice as fast
        for n, ch in x.named_children():
            if isinstance(ch, Conv1D):
                q = torch.nn.Linear(*ch.weight.shape)
                q.weight.data, q.bias.data = ch.weight.data.t().contiguous(), ch.bias.data
                setattr(x, n, q)
            else:
                small(ch)
    small(m.gpt)
    torch.ao.quantization.quantize_dynamic(m.gpt, {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
    v = torch.load(os.path.join(WORK, 'speaker_latents.pt'), map_location='cpu')
    print('ready', file=say, flush=True)
    for line in sys.stdin:
        q = json.loads(line)
        torch.manual_seed(q['seed'])
        with torch.inference_mode():
            o = m.inference(q['text'], 'ar', v['gpt_cond_latent'], v['speaker_embedding'], temperature=.65, repetition_penalty=2.0, enable_text_splitting=False, speed=AR_SPEED)
        np.save(q['to'], np.asarray(o['wav'], dtype='float32'))
        print('ok', file=say, flush=True)


def arabic(paras):
    import numpy as np
    from faster_whisper import WhisperModel
    # NFC puts a vowel and a shadda in the one order that this voice has learned
    sr, cuts = 24000, [[(stopped(t), gap) for t, gap in pieces(unicodedata.normalize('NFC', p))] for p in paras]
    keep = os.path.join(WORK, 'ar')
    os.makedirs(keep, exist_ok=True)
    where = lambda t: os.path.join(keep, hashlib.sha256((FASIH + str(AR_SPEED) + t).encode()).hexdigest()[:20] + '.npy')
    todo = sorted({t for c in cuts for t, _ in c if not os.path.exists(where(t))}, key=len)
    poor, made = [], {}
    if todo:
        home = os.path.join(WORK, 'fasih')
        py, done = os.path.join(home, 'bin', 'python'), os.path.join(home, 'ready')
        if not os.path.exists(done):
            sh(sys.executable, '-m', 'venv', '--clear', home)
            for n in range(3):
                r = subprocess.run([py, '-m', 'pip', 'install', '-q', '--extra-index-url', 'https://download.pytorch.org/whl/cpu', *FASIH_TOOLS], capture_output=True, text=True, timeout=1500)
                if not r.returncode:
                    open(done, 'w').close()
                    break
                time.sleep(20)
            else:
                raise RuntimeError('could not set up the Arabic voice: ' + r.stderr[-300:])
        for f in FASIH_FILES:
            fetch(f, FASIH, FASIH_FILES)
        ear = WhisperModel('small', device='cpu', compute_type='int8')
        words, takes, take = written_out(ear), 0, os.path.join(WORK, 'take-%d.npy' % os.getpid())
        like = lambda x, y: difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
        log = open(os.path.join(WORK, 'fasih.log'), 'w')
        w = subprocess.Popen([py, os.path.abspath(__file__), '--arabic-voice'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True,
                             env={**os.environ, 'LISTEN_WORK': WORK, 'COQUI_TOS_AGREED': '1'})

        def answer(what, seconds):
            late = threading.Timer(seconds, w.kill)     # a voice that hangs must not hold up the rest
            late.start()
            got = w.stdout.readline().strip()
            late.cancel()
            if got != what:
                time.sleep(1)
                raise RuntimeError('the Arabic voice stopped (%s): %s' % (w.poll(), open(log.name).read()[-300:]))
        try:
            answer('ready', 600)
            for n, t in enumerate(todo):
                best, L = (-9, None), letters(t)
                for seed in (7, 8, 9):
                    w.stdin.write(json.dumps({'text': t, 'seed': seed, 'to': take}) + '\n')
                    w.stdin.flush()
                    answer('ok', 300)
                    a, takes = np.load(take), takes + 1
                    if len(a) < sr / 4 or np.abs(a).max() < .05:
                        continue
                    pace = len(L) / (len(a) / sr)
                    # this voice can swallow or repeat words now and then. So every piece is heard back at once, and said again if it isn't right
                    x = np.interp(np.arange(0, len(a), 1.5), np.arange(len(a)), a).astype('float32')
                    seg, _ = ear.transcribe(x, language='ar', beam_size=2, condition_on_previous_text=False, suppress_tokens=words)
                    H = letters(' '.join(q.text for q in seg))
                    # a swallowed beginning or end is worse than a letter heard wrongly somewhere
                    got = like(L, H) - .15 * (like(L[:8], H[:8]) < .5) - .15 * (like(L[-8:], H[-8:]) < .5) - .3 * (not 6 <= pace <= 18)
                    if got > best[0]:
                        best = (got, a)
                    if got >= .92:
                        break
                if best[1] is None:
                    raise RuntimeError('no sound for: ' + t)
                if best[0] >= .75:
                    with open(take + '.new', 'wb') as f:        # only a whole and good piece is kept for a next run
                        np.save(f, best[1])
                    os.replace(take + '.new', where(t))
                else:
                    made[t] = best[1]
                    poor.append('%d%% of: %s' % (100 * best[0], t))
                if n % 20 == 0:
                    print('Arabic: %d of %d pieces' % (n, len(todo)), flush=True)
        finally:
            w.kill()
            log.close()
        print('Arabic: %d pieces, %d takes' % (len(todo), takes), flush=True)
    if poor:
        print('Arabic pieces that did not come back clearly, after 3 takes:', *poor, sep='\n  ', flush=True)
        if len(poor) > max(4, sum(map(len, cuts)) / 12):
            raise RuntimeError('too many pieces that are not clear')
    parts, first = [], []
    for c in cuts:
        first.append(len(parts))
        parts += [(made[t] if t in made else np.load(where(t)), .6 if n == len(c) - 1 else gap) for n, (t, gap) in enumerate(c)]
    a, at = join(parts, sr, .01, .04, .1)
    return a, sr, [at[i] for i in first]


def plain(t):
    t = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', t.lower())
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
        if lang == 'ar' and n % 5 and n < len(paras) - 1:
            heard.append('')        # every Arabic piece was heard when it was made, so here a few stops are enough
            continue
        cut = a[int(max(0, at[n] - .1) * 16000):int((at[n + 1] - .1) * 16000) if n + 1 < len(at) else None]
        seg, _ = m.transcribe(cut, language=lang, beam_size=2, condition_on_previous_text=False, suppress_tokens=written_out(m) if lang == 'ar' else [-1])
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
            odd = set(re.findall('[^\u0621-\u063a\u0641-\u0652 .،؛:؟!]', i.get('ar') or ''))
            if odd:
                wrong.append('signs that the Arabic voice cannot say: %s in: %s' % (sorted(odd), i['ar'][:60]))
            if no_marks(i.get('ar') or ''):
                wrong.append('Arabic words without all their vowel marks: ' + ' '.join(no_marks(i['ar'])[:12]))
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
    n = sum(len(letters(i.get('ar') or '')) for q in talk.get('parts') or [] for i in q.get('items') or [])
    if n > AR_MOST:
        wrong.append('the Arabic is too long: %d letters, and %d is the most' % (n, AR_MOST))
    # the channels speak in flowing sentences of about 20 words. The first try had 9, and that is half of what sounded like a robot
    S = [len(x.split()) for q in talk.get('parts') or [] for i in q.get('items') or [] for x in re.findall('[^.؟!]+[.؟!]*', i.get('ar') or '') if x.strip()]
    if S and sum(S) / len(S) < AR_FLOW:
        wrong.append('the Arabic is chopped up: %.1f words a sentence, and a bulletin has about 20. At least %d: join what belongs together (وذلك، فيما، بينما، بعد أن، حيث), see "how" in talk_example.json' % (sum(S) / len(S), AR_FLOW))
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
        return print('talk.json is complete:', sum(len(q['items']) for q in talk['parts']), 'stops in', len(talk['parts']), 'parts. Now run it without --check, in the background, and look once every nine minutes: every look costs him usage.')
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
            pace = len(re.sub('[%s]' % MARKS, '', ' '.join(paras))) / s
            if not (8 if lang == 'en' else 6.5) <= pace <= 22:
                raise RuntimeError('%.1f letters a second: part of the text is missing or repeated' % pace)
            if not np.isfinite(a).all():
                raise RuntimeError('broken sound')
            wav, mp3 = os.path.join(WORK, lang + '.wav'), os.path.join(WORK, 'listen-%s.mp3' % lang)
            sf.write(wav, a, sr)
            sh('ffmpeg', '-y', '-v', 'error', '-i', wav, '-af', 'highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', '24000', '-ac', '1', '-b:a', '40k' if lang == 'en' else '48k', '-write_xing', '0', '-map_metadata', '-1', mp3)
            try:
                score, heard, weak = listen_back(mp3, lang, paras, at)
                open(os.path.join(WORK, lang + '-heard.txt'), 'w').write(heard)
                print(lang, 'heard back: %d%% of the words' % (100 * score), '| weak:' if weak else '', *weak, sep='\n  ' if weak else ' ')
                if len(weak) > sum(1 for x in heard.split('\n') if x) / 5:
                    raise ValueError('%d stops could not be understood' % len(weak))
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
            continue
        # written at once: if the Arabic fails or is cut off, the English is there
        out['v'] = h.hexdigest()[:12]
        for name, what in (('listen-%s.mp3' % lang, data), ('listen.json', json.dumps(out, ensure_ascii=False, indent=1).encode())):
            with open(os.path.join(WORK, 'new'), 'wb') as f:
                f.write(what)
            shutil.copyfile(os.path.join(WORK, 'new'), os.path.join(HERE, name))
        print('WRITTEN', lang, [(q['s'], len(q['i']), q['i'][0][0]) for q in P], flush=True)
        gc.collect()
    if 'en' not in out and 'ar' not in out:
        sys.exit('STOP: no sound today. Nothing was written.')


if __name__ == '__main__':
    fasih_worker() if '--arabic-voice' in sys.argv else main(sys.argv[1])
