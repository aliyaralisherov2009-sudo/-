#!/usr/bin/env python3
"""Монтаж ролика 01 «Глоток воды»: 1080x1920, 30 fps.
assets/img/sNN.png  — картинки сцен (Higgsfield), assets/clips/cNN.mp4 — оживлённые сцены (Kling),
assets/vot/lNN.wav — фразы озвучки (обрезанные), assets/hero.png — портрет героя.
"""
import os, sys, json, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from multiprocessing import Pool

W, H, FPS = 1080, 1920, 30
A = 'assets'; B = 'build'
os.makedirs(B, exist_ok=True)
SR = 48000

LINES = [
 "Аллах простил ему все грехи… за один глоток воды.",
 "Но вода была не для него.",
 "Человек шёл через пустыню. Солнце жгло так, что темнело в глазах.",
 "Он нашёл старый колодец. Спустился вниз… и напился.",
 "Поднялся наверх — и замер.",
 "Собака. Язык наружу. Она лизала мокрую землю — так ей хотелось пить.",
 "Он подумал: «С ней сейчас то же самое, что было со мной».",
 "Ведра нет. Кружки нет. Он снова спускается в колодец.",
 "Наполняет водой свой кожаный носок… и держит его зубами, пока лезет наверх.",
 "И поит собаку. Молча. Никто этого не видел.",
 "Никто… кроме Аллаха.",
 "Аллах отблагодарил его — и простил ему.",
 "Люди спросили Пророка, мир ему: «Разве и за животных есть награда?»",
 "Он ответил: «За каждое живое существо есть награда».",
 "А кого сегодня напоил ты?",
]
KEY = {1, 7, 11, 14, 15}            # фразы, выделенные золотом
GAP_AFTER = {1: .7, 2: .5, 4: .4, 5: .9, 9: .4, 10: .8, 11: 1.0, 12: .6, 13: .5, 14: .9}
INTRO = 1.3
OUTRO_HOLD = 1.6    # после последней фразы до чернил
OUTRO = 3.2         # чернила + финальная карточка

# (сцена, доля фразы) ; 'c' = клип, 's' = картинка, 'h' = портрет героя
SHOTS = {
 1: [('c', 1, 1)], 2: [('s', 2, 1)], 3: [('c', 3, 1)], 4: [('s', 4, .45), ('c', 5, .55)],
 5: [('s', 6, 1)], 6: [('c', 7, 1)], 7: [('s', 8, 1)], 8: [('s', 9, 1)],
 9: [('s', 10, .4), ('c', 11, .6)], 10: [('c', 12, 1)], 11: [('c', 13, 1)], 12: [('s', 14, 1)],
 13: [('c', 15, 1)], 14: [('s', 16, 1)], 15: [('h', 0, 1)],
}

def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', p]).decode())

# ---------- таймлайн ----------
def timeline():
    t = INTRO; L = []
    for i in range(1, 16):
        d = dur(f'{A}/vot/l{i:02d}.wav')
        L.append(dict(i=i, start=t, end=t + d, text=LINES[i - 1]))
        t += d + GAP_AFTER.get(i, .35)
    end_speech = L[-1]['end']
    total = end_speech + OUTRO_HOLD + OUTRO
    shots = []
    for k, ln in enumerate(L):
        s0 = INTRO if k == 0 else ln['start']
        s0 = 0 if k == 0 else s0
        s1 = L[k + 1]['start'] if k + 1 < len(L) else total
        span = s1 - s0; a = s0
        for kind, sc, frac in SHOTS[ln['i']]:
            b = a + span * frac
            shots.append(dict(kind=kind, sc=sc, t0=a, t1=b, line=ln['i']))
            a = b
    return L, shots, total

# ---------- шрифты / текст ----------
F_SUB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
F_SER = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
F_REG = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
_fc = {}
def font(p, s):
    k = (p, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(p, s)
    return _fc[k]

def wrap(words, f, maxw, d):
    lines, cur = [], []
    for w in words:
        test = ' '.join(cur + [w])
        if cur and d.textlength(test, font=f) > maxw:
            lines.append(cur); cur = [w]
        else: cur.append(w)
    if cur: lines.append(cur)
    return lines

def draw_caption(img, text, prog, key, alpha=1.0):
    """Слова появляются по ходу речи (prog 0..1)."""
    d = ImageDraw.Draw(img)
    size = 84 if key else 70
    f = font(F_SUB, size)
    words = text.split()
    lines = wrap(text.replace(" — ", "\u00a0— ").split(" "), f, 980, d); words = [w for l in lines for w in l]
    nchar = sum(len(w) + 1 for w in words); shown = prog * nchar * 1.15 + 2
    lh = int(size * 1.22); y0 = int(H * 0.70) - len(lines) * lh // 2
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    c = 0
    for li, ln in enumerate(lines):
        lw = d.textlength(' '.join(ln), font=f); x = (W - lw) / 2; y = y0 + li * lh
        for w in ln:
            c += len(w) + 1
            vis = min(1.0, max(0.0, (shown - c + len(w)) / 6))
            if vis > 0:
                col = (255, 214, 120) if key else (255, 255, 255)
                a = int(255 * vis * alpha)
                ld.text((x, y + (1 - vis) * 10), w, font=f, fill=col + (a,),
                        stroke_width=6, stroke_fill=(0, 0, 0, int(a * .85)))
            x += d.textlength(w + ' ', font=f)
    sh = layer.filter(ImageFilter.GaussianBlur(10))
    sha = np.array(sh)[..., 3:4].astype(np.float32) / 255 * .55
    base = np.array(img).astype(np.float32)
    base = base * (1 - sha)
    img = Image.fromarray(base.clip(0, 255).astype(np.uint8))
    img.paste(layer, (0, 0), layer)
    return img

def small_text(img, text, y, size=38, col=(235, 225, 200), alpha=1.0, fpath=F_REG):
    d = ImageDraw.Draw(img); f = font(fpath, size)
    lw = d.textlength(text, font=f)
    d.text(((W - lw) / 2, y), text, font=f, fill=col, stroke_width=3, stroke_fill=(0, 0, 0))
    return img

# ---------- грейд ----------
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.42 * (((xx - W / 2) / (W * .62)) ** 2 + ((yy - H * .48) / (H * .6)) ** 2)).clip(0.35, 1)[..., None]
RNG = np.random.default_rng(7)
GRAIN = [RNG.normal(0, 1, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]

def grade(arr, fi):
    a = arr.astype(np.float32) / 255
    a = a * np.array([1.04, 1.0, .93], np.float32)            # тёплый
    a = a ** 1.05
    a = a * VIG
    g = GRAIN[fi % 6].repeat(2, 0).repeat(2, 1)[..., None]
    a = a + g * 0.018
    return (a.clip(0, 1) * 255).astype(np.uint8)

def cover(im):
    """Заполнить кадр 1080x1920 (crop по центру)."""
    w, h = im.size; s = max(W / w, H / h)
    return im.resize((int(w * s + .5), int(h * s + .5)), Image.LANCZOS)

# ---------- источники ----------
KB = {2: (1.0, 1.10, (0, -.02)), 4: (1.08, 1.0, (0, .02)), 6: (1.0, 1.12, (0, -.03)),
      8: (1.02, 1.12, (.02, -.02)), 9: (1.0, 1.08, (-.02, .03)), 10: (1.0, 1.1, (0, .03)),
      14: (1.0, 1.1, (0, -.03)), 16: (1.0, 1.12, (0, 0)), 0: (1.0, 1.1, (0, -.02))}

def still_frames(sc, n):
    src = Image.open(f'{A}/hero.png' if sc == 0 else f'{A}/img/s{sc:02d}.png').convert('RGB')
    src = cover(src); sw, sh = src.size
    z0, z1, (dx, dy) = KB.get(sc, (1, 1.08, (0, 0)))
    for k in range(n):
        p = k / max(1, n - 1); p = p * p * (3 - 2 * p) * .6 + p * .4
        z = z0 + (z1 - z0) * p
        cw, ch = sw / z, sh / z
        cx = sw / 2 + dx * sw * p; cy = sh / 2 + dy * sh * p
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        box = (max(0, box[0]), max(0, box[1]), min(sw, box[2]), min(sh, box[3]))
        yield np.array(src.resize((W, H), Image.BICUBIC, box=box))

def clip_frames(sc, n):
    """Клип 5 с → n кадров: если не хватает — плавно замедляем (до 1.6x), потом держим последний кадр."""
    path = f'{A}/clips/c{sc:02d}.mp4'; cd = dur(path)
    need = n / FPS; speed = min(1.0, max(cd / need, 1 / 1.6))
    vf = f"setpts={1/speed:.4f}*PTS,fps={FPS},scale={int(W*1.04)}:{int(H*1.04)}:flags=lanczos,crop={W}:{H}"
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', vf, '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    last = None; k = 0
    while k < n:
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        last = np.frombuffer(buf, np.uint8).reshape(H, W, 3); yield last; k += 1
    p.stdout.close(); p.wait()
    while k < n:
        yield last; k += 1

# ---------- чернила ----------
def ink_mask(r, seed, soft=18):
    """Круглое пятно чернил с рваным краем, радиус r (px), центр кадра."""
    rng = np.random.default_rng(seed)
    ang = np.arctan2(yy - H * .5, xx - W * .5)
    dist = np.sqrt((xx - W * .5) ** 2 + (yy - H * .5) ** 2)
    edge = np.zeros_like(ang)
    for f, amp in [(5, .06), (9, .04), (17, .025), (31, .015)]:
        ph = rng.uniform(0, 6.28); edge += amp * np.sin(f * ang + ph)
    rr = r * (1 + edge)
    return ((rr - dist) / soft).clip(0, 1)

# ---------- рендер одного шота ----------
def render_shot(args):
    idx, shot, L, total = args
    f0 = int(round(shot['t0'] * FPS)); f1 = int(round(shot['t1'] * FPS)); n = f1 - f0
    gen = clip_frames(shot['sc'], n) if shot['kind'] == 'c' else still_frames(shot['sc'], n)
    out = f'{B}/shot{idx:02d}.mp4'
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium',
                            '-crf', '17', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    end_speech = L[-1]['end']; ink_t = end_speech + OUTRO_HOLD
    for k, fr in enumerate(gen):
        fi = f0 + k; t = fi / FPS
        a = grade(fr, fi)
        # интро: капля и раскрытие кадра
        if t < INTRO:
            m = np.zeros((H, W, 1), np.float32)
            if t > .45:
                p = (t - .45) / (INTRO - .45); p = 1 - (1 - p) ** 3
                m = ink_mask(60 + p * 1400, 3, 30)[..., None]
            a = (a * m).astype(np.uint8)
            img = Image.fromarray(a); d = ImageDraw.Draw(img)
            if t < .5:
                y = H * .5 * (t / .45) ** 2 if t < .45 else H * .5
                d.ellipse((W / 2 - 14, y - 22, W / 2 + 14, y + 14), fill=(250, 225, 160))
            if .45 <= t < 1.1:
                q = (t - .45) / .65
                for rr in (q * 260, q * 180):
                    d.ellipse((W / 2 - rr, H / 2 - rr * .35, W / 2 + rr, H / 2 + rr * .35),
                              outline=(250, 225, 160, ), width=max(1, int(5 * (1 - q))))
        else:
            img = Image.fromarray(a)
        # субтитры
        for ln in L:
            if ln['start'] - .05 <= t < ln['end'] + GAP_AFTER.get(ln['i'], .35) - .05 and t < ink_t + .3:
                prog = (t - ln['start']) / (ln['end'] - ln['start'])
                fade = min(1, (ln['end'] + GAP_AFTER.get(ln['i'], .35) - .05 - t) / .2)
                if ln['i'] == 15: fade = 1
                img = draw_caption(img, ln['text'], max(0, min(1, prog)), ln['i'] in KEY, fade)
                if ln['i'] == 14 and t > ln['start'] + 1:
                    img = small_text(img, 'Сахих аль-Бухари 2363 · Сахих Муслим 2244', int(H * .80), 36)
        # аутро: чернила закрывают кадр, финальная карточка
        if t >= ink_t:
            p = min(1, (t - ink_t) / 1.1); p = 1 - (1 - p) ** 2
            m = ink_mask(40 + p * 1500, 11, 26)[..., None]
            ink = np.array([12, 10, 9], np.float32)
            arr = np.array(img).astype(np.float32)
            arr = arr * (1 - m) + ink * m
            img = Image.fromarray(arr.astype(np.uint8))
            if t > ink_t + 1.0:
                al = min(1, (t - ink_t - 1.0) / .5)
                d = ImageDraw.Draw(img)
                for txt, y, s, fp, col in [('А кого сегодня', 760, 92, F_SER, (255, 214, 120)),
                                           ('напоил ты?', 870, 92, F_SER, (255, 214, 120)),
                                           ('Напиши в комментариях', 1060, 46, F_REG, (235, 230, 215)),
                                           ('хадис: аль-Бухари 2363, Муслим 2244', 1640, 32, F_REG, (170, 160, 140))]:
                    f = font(fp, s); lw = d.textlength(txt, font=f)
                    c = tuple(int(12 + (cc - 12) * al) for cc in col)
                    d.text(((W - lw) / 2, y), txt, font=f, fill=c)
        enc.stdin.write(np.asarray(img.convert('RGB')).tobytes())
    enc.stdin.close(); enc.wait()
    return out

# ---------- звук ----------
def lp(x, a):
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)

def make_audio(L, total):
    from scipy.signal import lfilter, butter
    N = int(total * SR) + SR; rng = np.random.default_rng(1)
    mix = np.zeros(N, np.float32); vo = np.zeros(N, np.float32)
    for ln in L:
        import wave
        w = wave.open(f'{A}/vot/l{ln["i"]:02d}.wav'); x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
        s = int(ln['start'] * SR); vo[s:s + len(x)] += x[:N - s]
    # ветер
    n = rng.normal(0, 1, N)
    b, a = butter(2, [150 / (SR / 2), 1400 / (SR / 2)], 'band'); wind = lfilter(b, a, n)
    t = np.arange(N) / SR
    env = .55 + .25 * np.sin(2 * np.pi * t / 7.3) + .2 * np.sin(2 * np.pi * t / 3.1 + 1)
    wind = wind / np.abs(wind).max() * env * .10
    mix += wind
    # капля с эхом
    def drop(at, gain=.5):
        d = int(.35 * SR); tt = np.arange(d) / SR
        f = 1500 * np.exp(-tt * 9) + 500
        ph = 2 * np.pi * np.cumsum(f) / SR
        s = np.sin(ph) * np.exp(-tt * 18)
        tail = np.zeros(int(1.8 * SR)); tail[:d] = s
        for k, (dl, g) in enumerate([(.11, .45), (.23, .3), (.37, .2), (.55, .12), (.78, .07)]):
            o = int(dl * SR); tail[o:o + d] += s * g
        st = int(at * SR); mix[st:st + len(tail)] += (tail * gain)[:N - st]
    drop(.45, .6); drop(INTRO + 1.1, .25)
    # вода (плеск)
    def splash(at, ln=1.2, gain=.12):
        d = int(ln * SR); x = rng.normal(0, 1, d)
        b, a = butter(2, [700 / (SR / 2), 6000 / (SR / 2)], 'band'); x = lfilter(b, a, x)
        e = np.abs(np.sin(np.linspace(0, 9 * np.pi, d))) ** 3 * np.exp(-np.linspace(0, 2, d))
        st = int(at * SR); mix[st:st + d] += (x / np.abs(x).max() * e * gain)[:N - st]
    def at(i, off=0): return L[i - 1]['start'] + off
    splash(at(4, 3.0)); splash(at(9, .3), 1.5); splash(at(10, .2), 2.5, .14)
    # шаги по песку
    def steps(t0, t1, gain=.08):
        tt = t0
        while tt < t1:
            d = int(.12 * SR); x = rng.normal(0, 1, d); x = lp(x, .7) * np.exp(-np.linspace(0, 6, d))
            st = int(tt * SR); mix[st:st + d] += (x / np.abs(x).max() * gain)[:N - st]; tt += .58
    steps(at(3), at(3) + 5.5); steps(at(13), at(13) + 7, .06)
    # тихий удар-сердце на «замер»
    for k in range(2):
        d = int(.25 * SR); tt = np.arange(d) / SR; x = np.sin(2 * np.pi * 52 * tt) * np.exp(-tt * 14)
        st = int((at(5, 1.6) + k * .45) * SR); mix[st:st + d] += x * .35
    # duck под голос
    from scipy.ndimage import uniform_filter1d
    env = uniform_filter1d(np.abs(vo), int(.25 * SR)); env = (env / (env.max() + 1e-9)).clip(0, 1)
    duck = 1 - .45 * (env > .02)
    duck = uniform_filter1d(duck.astype(np.float32), int(.3 * SR))
    out = vo * 1.0 + mix * duck
    # конец — затухание
    fe = int((total - 1.2) * SR); out[fe:] *= np.linspace(1, 0, N - fe)
    out = out[:int(total * SR)]
    out = out / np.abs(out).max() * .9
    import wave
    w = wave.open(f'{B}/mix_raw.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((out * 32767).astype(np.int16).tobytes()); w.close()

if __name__ == '__main__':
    L, shots, total = timeline()
    json.dump(dict(lines=L, shots=shots, total=total), open(f'{B}/timeline.json', 'w'), ensure_ascii=False, indent=1)
    print('total', round(total, 2), 's; shots', len(shots))
    make_audio(L, total)
    todo = [(i, s, L, total) for i, s in enumerate(shots)]
    if '--only' in sys.argv:
        keep = [int(x) for x in sys.argv[sys.argv.index('--only') + 1].split(',')]
        todo = [x for x in todo if x[0] in keep]
    with Pool(4) as p:
        outs = p.map(render_shot, todo, chunksize=1)
    with open(f'{B}/list.txt', 'w') as f:
        for i in range(len(shots)): f.write(f"file 'shot{i:02d}.mp4'\n")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{B}/list.txt',
                    '-i', f'{B}/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:v', 'libx264', '-preset', 'slow', '-crf', '21', '-maxrate', '7M', '-bufsize', '14M', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                    '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest', 'video01_voda.mp4'], check=True)
    print('done', dur('video01_voda.mp4'))
