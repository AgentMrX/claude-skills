"""Headless Chrome without Node: DevTools over a pipe, the network mapped to nowhere, and a small local server for a page folder.

    with serve('page') as url, Browser((1000, 1000)) as b:
        b.open(url)
        b.ev('face3d.test.set({mood: "smile"})')
        b.shot('x.png')
"""
import base64, contextlib, functools, http.server, json, os, shutil, subprocess, sys, tempfile, threading, time

APPS = ('Google Chrome', 'Chromium', 'Microsoft Edge', 'Brave Browser')
NAMES = ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge')


def chrome():
    """path of the first Chrome, Chromium, Edge or Brave on this computer, or None; CHROME=/path wins"""
    for p in [os.environ.get('CHROME')] + [f'/Applications/{n}.app/Contents/MacOS/{n}' for n in APPS] + [shutil.which(n) for n in NAMES]:
        if p and os.path.exists(p):
            return p
    return None


class Quiet(http.server.SimpleHTTPRequestHandler):
    """file server that writes no log and lets nothing be cached"""

    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.bin': 'application/octet-stream'}

    def log_message(s, *a):
        """keep the terminal clean"""

    def end_headers(s):
        """a page that was packed again must never show old data"""
        s.send_header('Cache-Control', 'no-store')
        super().end_headers()


@contextlib.contextmanager
def serve(folder, port=0):
    """address of a local web server for one folder, reachable from this computer only"""
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(Quiet, directory=os.path.abspath(folder)))
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield f'http://127.0.0.1:{s.server_address[1]}/index.html'
    finally:
        s.shutdown()
        s.server_close()


def graphics():
    """switches for the graphics card of this system; without one the slow software path is used"""
    if sys.platform == 'darwin':
        return ['--use-angle=metal']
    return ['--use-angle=gl-egl'] if os.path.exists('/dev/dri') else ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']


class Browser:
    """one tab of a headless browser. errors: messages of the page; requests: web addresses it asked for (this computer not counted)"""

    def __init__(s, size=(1000, 1000), phone=False):
        exe = chrome()
        if not exe:
            raise SystemExit('No Chrome, Chromium or Edge found. Install one, or set CHROME=/path/to/it')
        s.prof = tempfile.mkdtemp(prefix='face3d-')
        r3, w3 = os.pipe()
        r4, w4 = os.pipe()
        cmd = [exe, '--headless=new', '--remote-debugging-pipe', '--user-data-dir=' + s.prof, '--no-first-run', '--disable-extensions',
               '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1', '--ignore-gpu-blocklist', '--mute-audio', '--hide-scrollbars']
        shell = ['/bin/sh', '-c', f'exec "$@" 3<&{r3} 4>&{w4}', 'sh']
        quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        s.p = subprocess.Popen(shell + cmd + graphics() + ['about:blank'], pass_fds=(r3, w4), **quiet)
        os.close(r3)
        os.close(w4)
        s.w, s.r, s.n, s.buf, s.sid, s.errors, s.requests = w3, r4, 0, b'', None, [], []
        tab = s.send('Target.createTarget', url='about:blank')['targetId']
        s.sid = s.send('Target.attachToTarget', targetId=tab, flatten=True)['sessionId']
        for d in ('Page', 'Runtime', 'Log', 'Network'):
            s.send(d + '.enable')
        s.size(*size, 3 if phone else 1, phone)
        if phone:
            s.send('Emulation.setTouchEmulationEnabled', enabled=True)

    def size(s, w, h, dpr=1, phone=False):
        """set the window size in CSS pixels"""
        s.send('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=dpr, mobile=phone)

    def note(s, m):
        """keep errors and outside requests from an event of the browser"""
        q = m.get('params', {})
        if m.get('method') == 'Runtime.exceptionThrown':
            e = q['exceptionDetails']
            s.errors.append(e.get('exception', {}).get('description') or e['text'])
        elif m.get('method') == 'Log.entryAdded' and q['entry']['level'] == 'error':
            s.errors.append(q['entry']['text'])
        elif m.get('method') == 'Runtime.consoleAPICalled' and q['type'] == 'error':
            s.errors.append(' '.join(str(a.get('value') or a.get('description')) for a in q['args']))
        elif m.get('method') == 'Network.requestWillBeSent':
            u = q['request']['url']
            if u.startswith(('http', 'ws')) and not u.startswith('http://127.0.0.1:'):
                s.requests.append(u)

    def send(s, method, **params):
        """one DevTools command; waits for its answer"""
        s.n += 1
        o = dict(id=s.n, method=method, params=params)
        if s.sid:
            o['sessionId'] = s.sid
        d = json.dumps(o).encode() + b'\0'
        while d:
            d = d[os.write(s.w, d):]
        while True:
            while b'\0' in s.buf:
                k, s.buf = s.buf.split(b'\0', 1)
                m = json.loads(k)
                if m.get('id') == s.n:
                    if 'error' in m:
                        raise RuntimeError(f"{method}: {m['error']}")
                    return m['result']
                s.note(m)
            d = os.read(s.r, 1 << 20)
            if not d:
                raise RuntimeError('the browser closed')
            s.buf += d

    def ev(s, js):
        """run JavaScript in the page and return its value (promises are awaited)"""
        r = s.send('Runtime.evaluate', expression=js, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            e = r['exceptionDetails']
            raise RuntimeError(e.get('exception', {}).get('description') or e['text'])
        return r['result'].get('value')

    def open(s, url, ready='window.face3d && window.face3d.test.ready', wait=90):
        """load a file or an address and wait until the expression is true; returns seconds"""
        s.send('Page.navigate', url=url if '://' in url else 'file://' + os.path.abspath(url))
        t = time.time()
        while not s.ev(f'!!({ready})'):
            if time.time() - t > wait:
                raise RuntimeError(f'page not ready after {wait} s\n' + '\n'.join(s.errors))
            time.sleep(.1)
        return round(time.time() - t, 1)

    def shot(s, file):
        """save what the window shows as PNG"""
        with open(file, 'wb') as f:
            f.write(base64.b64decode(s.send('Page.captureScreenshot', format='png')['data']))

    def picture(s, file, w, h):
        """the head alone without panel, drawn by the page itself at any size; needs face3d.test"""
        with open(file, 'wb') as f:
            f.write(base64.b64decode(s.ev(f'face3d.test.render({w},{h})').split(',', 1)[1]))

    def close(s):
        """end this browser and remove its profile"""
        s.p.terminate()
        s.p.wait(10)
        os.close(s.w)
        os.close(s.r)
        shutil.rmtree(s.prof, ignore_errors=True)

    def __enter__(s):
        return s

    def __exit__(s, *a):
        s.close()
