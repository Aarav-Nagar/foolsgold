"""Make a narrated 1080p walkthrough from the real app.
Requires Python with Playwright, Chromium, imageio-ffmpeg, and Piper TTS.
Set PIPER_PYTHON and PIPER_VOICE to a Piper interpreter and en_US-ljspeech-high.onnx.
The output is a video, timed captions and a plain text transcript.
"""
import functools, http.server, json, math, os, pathlib, socketserver, subprocess, sys
import tempfile, threading, wave
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
HERE = ROOT / 'video'
PIPER_PY = pathlib.Path(os.environ.get('PIPER_PYTHON', sys.executable))
PIPER_VOICE = pathlib.Path(os.environ.get('PIPER_VOICE', HERE / 'voices/en_US-ljspeech-high.onnx')).resolve()
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 25


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    handler = functools.partial(QuietHandler, directory=str(DOCS))
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f'http://127.0.0.1:{httpd.server_address[1]}/'


# Narration, short on-screen caption and page action.
SCENES = [
    ("These one hundred and ninety two trading strategies are all worthless. The market they trade is random numbers.",
     "192 trading strategies. All worthless: the market is random numbers.", "drop"),
    ("But try enough of them, and one will look brilliant. This one made one hundred and fifty five percent, and passes the usual test at ninety eight percent.",
     "One still looks brilliant: up 155%, and 98.4% on the usual test.", "all"),
    ("Real gold leaves a gold streak on a tile. Fool's gold leaves a dark one. So here is what it did on five years it had never seen.",
     "Real gold leaves a gold streak. Fool’s gold leaves a dark one.", "rub"),
    ("It lost twenty six percent. Fool's Gold saw that coming from the first ten years, because it counted all the tries.",
     "Fool’s gold: it lost 26% on fresh years. The count gave it away.", "verdict"),
    ("Now hide one strategy that really works among the same useless ones. Nothing marks it, and the test is not told.",
     "Now one real strategy is hidden among the useless ones.", "hide"),
    ("It stands far beyond the red line, which is what the best of that many scores on average, by luck.",
     "It lands far past the red line: what the best scores on average by luck.", "gold"),
    ("Rub it on the tile, and it leaves gold. It kept on earning through the five years it had never seen.",
     "Real gold: it kept earning on fresh years.", "goldrub"),
    ("Last month, this was a command line tool, and you had to log every try by hand. Here is what changed.",
     "Before: a command line, and every try logged by hand.", "before"),
    ("Now you can start your own script with foolsgold run. This is a real run on Google's share price. The script tried eighty nine rules, and reported only the winner, up five hundred and ninety five percent.",
     "New: “foolsgold run” counts every try in your own script.", "terminal"),
    ("The script never mentions foolsgold, but every try was counted. The verdict is, unproven.",
     "The script never mentions foolsgold. Verdict: unproven.", "terminal2"),
    ("You can also drop in a file of your own strategies. The real Python package runs inside your browser, so your file stays with you.",
     "New: check your own file. It stays in your browser.", "csv"),
    ("We also tried to break it. A losing account curve, read the wrong way, came out as real gold. So files are now checked for that first.",
     "Fixed: account values can no longer pass as daily returns.", "badfile"),
    ("Does it work? On three hundred random markets, judging the winner alone was fooled two hundred and twenty six times. Counting every try was never fooled.",
     "300 random markets: judging alone was fooled 226 times. Counting, 0.", "evidence"),
    ("It is strict, and it does miss some real ones. With five years of data, it passed one hundred and seventy one of three hundred.",
     "The cost: it passed only 171 of 300 real ones.", "limits"),
    ("Before you trust your best result, count the ones you threw away.",
     "Fool’s Gold   •   Aarav Nagar   •   Built with Claude Code, synthetic voice", "finish"),
]
TERMINAL = ROOT / 'video/run.txt'


def glide(p, selector, margin=40, steps=14):
    start, end = p.evaluate("""([s,m]) => [scrollY, Math.max(0, Math.min(document.body.scrollHeight - innerHeight,
        scrollY + document.querySelector(s).getBoundingClientRect().top - m))]""", [selector, margin])
    for i in range(1, steps + 1):
        p.evaluate("y => scrollTo({top: y, behavior: 'instant'})", start + (end - start) * (1 - math.cos(math.pi * i / steps)) / 2)
        yield 1


def button(p, words):
    p.locator('#actions button', has_text=words).first.evaluate('e => e.click()')


def play(p, frames, step=1):
    """Advance the page's own clock, so the animation is smooth however slow the pictures are."""
    for _ in range(frames):
        p.clock.run_for(40 * step)
        yield 1


def verdict(p):
    return p.locator('.verdict').count() > 0


def rub(p, start=40, limit=170):
    button(p, 'Rub it on the tile')
    yield from play(p, start)
    button(p, 'Rub it for me')
    for _ in range(limit):
        if verdict(p):
            break
        yield from play(p, 1)


def terminal(p, upto):
    """Show the saved output of a real run, in the page's own font and colours."""
    text = TERMINAL.read_text(encoding='utf-8').split('\n')
    p.evaluate("""([rows, upto]) => { let t = document.getElementById('term'); if (!t) { t = document.createElement('pre'); t.id = 'term';
        t.style.cssText = 'position:fixed;inset:0;z-index:99;margin:0;padding:34px 60px;background:#1d2f29;color:#eef4f0;font:500 19px/1.42 ui-monospace,Consolas,monospace;overflow:hidden'; document.body.append(t); }
        t.replaceChildren(...rows.slice(0, upto).map((r, i) => { const d = document.createElement('div'); d.textContent = r || ' ';
        if (i === 0) d.style.cssText = 'color:#f0d88a;font-weight:700'; if (/Verdict|Deflated|logged/.test(r)) d.style.cssText = 'color:#f0d88a;font-weight:700'; return d; })); }""", [text, upto])


def scene(p, key):
    if key == 'drop':
        yield from play(p, 90)
    elif key == 'all':
        button(p, 'Try the other')
        yield from play(p, 130)
    elif key == 'rub':
        yield from rub(p)
    elif key == 'verdict':
        yield from play(p, 10)
    elif key == 'hide':
        button(p, 'Now hide a real one')
        p.wait_for_function("document.querySelector('#headline').textContent.startsWith('One of these')", timeout=20000)
        yield from play(p, 75)
        button(p, 'Try the other')
        yield from play(p, 70)
    elif key == 'gold':
        yield from play(p, 60)
    elif key == 'goldrub':
        yield from rub(p, 25)
    elif key == 'before':
        yield from glide(p, '#new', 60)
    elif key == 'terminal':
        for n in (1, 3, 4, 6):
            terminal(p, n)
            yield 14
    elif key == 'terminal2':
        for n in range(8, len(TERMINAL.read_text(encoding='utf-8').split('\n')) + 1):
            terminal(p, n)
            yield 3
    elif key == 'csv':
        p.evaluate("document.getElementById('term').remove()")
        p.evaluate("document.querySelector('#check').scrollIntoView({behavior: 'instant'})")
        yield 40
        p.locator('#sample').evaluate('e => e.click()')
        p.wait_for_selector('#result h3', timeout=90000)
        yield from play(p, 8)
    elif key == 'badfile':
        value, rows = 1.0, ['day,my strategy']
        for i in range(300):
            value *= 1 + ((i * 7) % 11 - 5.2) / 1000
            rows.append('%d,%.4f' % (i + 1, value))
        p.set_input_files('#file', {'name': 'account.csv', 'mimeType': 'text/csv', 'buffer': '\n'.join(rows).encode()})
        p.wait_for_selector('#result .wrong', timeout=60000)
    elif key == 'evidence':
        yield from glide(p, '#often', 90)
    elif key == 'limits':
        yield from glide(p, '#how', 60)
    elif key == 'finish':
        p.evaluate("scrollTo({top: 0, behavior: 'instant'})")
    yield 1


def synth_audio(tmp: pathlib.Path):
    script = tmp / 'run_piper.py'
    lines_json = tmp / 'lines.json'
    dur_json = tmp / 'durations.json'
    lines_json.write_text(json.dumps([c for c, _, _ in SCENES]), encoding='utf-8')
    script.write_text(
        "import json, pathlib, wave\n"
        "from piper import PiperVoice\n"
        f"voice = PiperVoice.load(r'{PIPER_VOICE}')\n"
        f"lines = json.loads(pathlib.Path(r'{lines_json}').read_text(encoding='utf-8'))\n"
        "out = []\n"
        "for i, text in enumerate(lines):\n"
        f"    p = pathlib.Path(r'{tmp}') / f'line_{{i}}.wav'\n"
        "    with wave.open(str(p), 'wb') as f:\n"
        "        voice.synthesize_wav(text, f)\n"
        "    with wave.open(str(p), 'rb') as f:\n"
        "        out.append({'file': str(p), 'seconds': f.getnframes() / f.getframerate()})\n"
        f"pathlib.Path(r'{dur_json}').write_text(json.dumps(out), encoding='utf-8')\n",
        encoding='utf-8',
    )
    subprocess.run([str(PIPER_PY), str(script)], check=True, env={**os.environ, "PYTHONUTF8": "1"})
    return json.loads(dur_json.read_text(encoding='utf-8'))


def stamp(sec: float) -> str:
    ms = max(0, round(sec * 1000))
    return f'{ms // 3600000:02}:{(ms // 60000) % 60:02}:{(ms // 1000) % 60:02},{ms % 1000:03}'


def prepare_sound(tmp):
    spoken = synth_audio(tmp)
    lengths, captions, t = [], [], 0
    with wave.open(str(tmp / 'track.wav'), 'wb') as out:
        for i, (_, label, _) in enumerate(SCENES):
            with wave.open(spoken[i]['file'], 'rb') as line:
                sr = line.getframerate()
                assert line.getsampwidth() == 2 and line.getnchannels() == 1
                if i == 0:
                    out.setparams(line.getparams())
                n = math.ceil((spoken[i]['seconds'] + (1.35 if i == len(SCENES)-1 else 0.6)) * FPS)
                before = int(sr * 0.16)
                after = int(sr * n / FPS) - line.getnframes() - before
                out.writeframes(b'\0\0' * before + line.readframes(line.getnframes()) + b'\0\0' * after)
                lengths.append(n)
                captions.append(f'{i+1}\n{stamp(t)} --> {stamp(t+n/FPS-.04)}\n{label}\n')
                t += n / FPS
    (tmp / 'labels.srt').write_text('\n'.join(captions), encoding='utf-8')
    return lengths


def capture(tmp, lengths):
    httpd, url = serve()
    frames = []
    try:
        with sync_playwright() as p:
            exe = pathlib.Path(os.environ.get('LOCALAPPDATA', '')) / 'ms-playwright/chromium-1255/chrome-win64/chrome.exe'
            browser = p.chromium.launch(executable_path=str(exe) if exe.exists() else None, args=[])
            page = browser.new_page(viewport={'width': 1440, 'height': 720}, device_scale_factor=4/3)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.clock.install()
            page.goto(url, timeout=90000)
            page.clock.pause_at(page.evaluate('Date.now() + 1500'))
            page.wait_for_selector('#actions button')
            page.add_style_tag(content='.grip{outline:0!important}')
            for i, ((_, _, key), n) in enumerate(zip(SCENES, lengths)):
                print(f'[{i+1}/{len(SCENES)}] {key} {n/FPS:.2f}s', flush=True)
                remaining = n
                for hold in scene(page, key):
                    name = f'view-{len(frames):04}.png'
                    page.screenshot(path=str(tmp / name), timeout=60000)
                    frames.append([name, hold])
                    remaining -= hold
                assert remaining >= 0, f'{key} exceeds narration by {-remaining/FPS:.2f}s'
                frames[-1][1] += remaining
            assert not errors, errors
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    lines = ['ffconcat version 1.0']
    for name, ticks in frames:
        lines += [f"file '{name}'", f'duration {ticks/FPS:.3f}']
    lines.append(f"file '{frames[-1][0]}'")
    (tmp / 'shots.ffconcat').write_text('\n'.join(lines)+'\n', encoding='ascii')


def main():
    assert PIPER_VOICE.is_file(), 'Set PIPER_VOICE to a Piper model'
    with tempfile.TemporaryDirectory(prefix='walkthrough_') as directory:
        tmp = pathlib.Path(directory)
        lengths = prepare_sound(tmp)
        capture(tmp, lengths)
        style = ('FontName=Segoe UI,Fontsize=11.4,PrimaryColour=&H00FFFFFF,Bold=1,'
                 'Outline=0,Shadow=0,Alignment=2,MarginV=10,MarginL=8,MarginR=8')
        vf = (f"fps={FPS},scale=1920:960:flags=lanczos,pad=1920:1080:0:0:color=0x1d2f29,"
              f"subtitles=labels.srt:force_style='{style}',format=yuv420p")
        subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'shots.ffconcat',
                        '-i', 'track.wav', '-vf', vf, '-af', 'loudnorm=I=-16:TP=-1.8:LRA=9', '-ar', '48000',
                        '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', '-threads', '5', '-c:a', 'aac',
                        '-b:a', '160k', '-movflags', '+faststart', '-t', f'{sum(lengths)/FPS:.3f}',
                        str(HERE / 'foolsgold-demo.mp4')], cwd=tmp, check=True)
        (HERE / 'captions.srt').write_bytes((tmp / 'labels.srt').read_bytes())
        (HERE / 'transcript.txt').write_text('\n\n'.join(s[0] for s in SCENES)+'\n', encoding='utf-8')
        print(f'Created {HERE / "foolsgold-demo.mp4"} ({sum(lengths)/FPS:.2f} seconds).')


if __name__ == '__main__':
    main()
