#!/usr/bin/env python3
"""Dry run: real release code, throwaway keys, a copy of the boost branch, a web server on this machine. Publishes nowhere.

BOOST_TREE = a checkout of the boost branch (only read).
"""
import contextlib, copy, http.server, io, json, os, pathlib, re, shutil, struct, subprocess, tempfile, threading, unittest, zipfile

import release as R

LIVE = pathlib.Path(os.environ['BOOST_TREE'])


def sh(*a, cwd=None):
    return subprocess.run([str(x) for x in a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def make_keys(d, cn):
    sh('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-keyout', d / f'{cn}.k', '-out', d / f'{cn}.c', '-days', '9', '-subj', f'/CN={cn}')
    sh('openssl', 'ecparam', '-name', 'prime256v1', '-genkey', '-noout', '-out', d / f'{cn}.e')
    k, c, e = ((d / f'{cn}.{x}').read_text() for x in 'kce')
    der = subprocess.run(['openssl', 'x509', '-outform', 'DER'], input=c.encode(), capture_output=True).stdout
    pub = subprocess.run(['openssl', 'pkey', '-pubout', '-outform', 'DER'], input=e.encode(), capture_output=True).stdout[-64:].hex()
    return dict(text=k + c + e, k=k, c=c, e=e, cert=R.sha(der), pub=pub)


def unsigned_apk(code=99, name='9.9.9', edit=lambda n, b: b, align=True):
    """The live app, unsigned again, with another version in it."""
    old, out = json.loads((LIVE / 'latest.json').read_text()), io.BytesIO()
    zi = zipfile.ZipFile(LIVE / old['apk'])
    with zipfile.ZipFile(out, 'w') as zo:
        for i in zi.infolist():
            if re.match(r'META-INF/[^/]+\.(RSA|SF|MF)$', i.filename):
                continue
            b = zi.read(i)
            if i.filename == 'AndroidManifest.xml':
                a = bytes.fromhex('08000010') + struct.pack('<I', old['versionCode'])
                assert b.count(a) == 1 and len(name) == len(old['version'])
                b = b.replace(a, a[:4] + struct.pack('<I', code)).replace(old['version'].encode('utf-16le'), name.encode('utf-16le'))
            n = zipfile.ZipInfo(i.filename)
            n.compress_type = 0 if i.filename == 'resources.arsc' else 8
            if n.compress_type == 0:
                pad = -(out.tell() + 30 + len(i.filename)) % 4 + (0 if align else 1)
                n.extra = b'\0' * pad
            zo.writestr(n, edit(i.filename, b))
    return out.getvalue()


def test_exe(pub, name='9.9.9'):
    b, old = (LIVE / 'Rudra24Boost.exe').read_bytes(), (LIVE / 'pc-latest.txt').read_text().split()[0]
    assert len(old) == len(name)
    return b.replace(old.encode('utf-16le'), name.encode('utf-16le')).replace(bytes.fromhex(R.PC_PUB), bytes.fromhex(pub))


class Dry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = pathlib.Path(tempfile.mkdtemp())
        cls.key, cls.other = make_keys(cls.t, 'throwaway'), make_keys(cls.t, 'other')
        cls.apk, cls.exe = unsigned_apk(), test_exe(cls.key['pub'])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.t)

    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(dir=self.t))
        self.base = self.d / 'in'
        self.base.mkdir()
        self.req = {}
        self.hand('phone', 'app.apk', self.apk, versionCode=99, version='9.9.9', notesEn='Test', notesHi='Test')
        self.hand('laptop', 'app.exe', self.exe, version='9.9.9')

    def hand(self, which, file, b, **kw):
        (self.base / file).write_bytes(b)
        self.req[which] = {**self.req.get(which, {}), 'file': file, 'size': len(b), 'sha256': R.sha(b), **kw}

    def refuse(self, why, f=None, *a, **kw):
        with self.assertRaisesRegex(R.Refused, why):
            f(*a, **kw) if f else R.check(self.req, self.base, LIVE, self.key['pub'])

    def signed(self):
        keys = R.Keys(self.key['text'], self.key['cert'], self.key['pub'])
        R.sign(self.req, self.base, self.d / 'out', keys)
        keys.close()
        self.assertFalse(os.path.exists(keys.dir), 'key files stay behind')
        return self.d / 'out'

    @contextlib.contextmanager
    def world(self, spoil=lambda name, b: b):
        """A stand-in for GitHub (bare repo) and for Vercel (serves whatever the repo's boost branch holds)."""
        hub, tree = self.d / 'hub.git', self.d / 'tree'
        seed = self.d / 'seed'
        shutil.copytree(LIVE, seed, ignore=shutil.ignore_patterns('.git'))
        g = lambda *a, cwd=seed: sh('git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a, cwd=cwd)
        g('init', '-qb', 'boost'); g('add', '-A'); g('commit', '-qm', 'live')
        sh('git', 'clone', '-q', '--bare', seed, hub)
        sh('git', 'clone', '-qb', 'boost', hub, tree)

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                n = s.path.split('?')[0][1:]
                r = subprocess.run(['git', 'show', f'boost:{n}'], cwd=hub, capture_output=True)
                s.send_response(404 if r.returncode else 200); s.end_headers()
                s.wfile.write(spoil(n, r.stdout))
            log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            self.hub = hub
            yield R.Site(tree, f'http://127.0.0.1:{srv.server_port}/', wait=1, every=.2)
        finally:
            srv.shutdown(); srv.server_close()

    def at(self, name):
        return subprocess.run(['git', 'show', f'boost:{name}'], cwd=self.hub, check=True, capture_output=True).stdout

    def publish(self, site, out):
        R.publish(self.req, out, self.base, site, self.key['cert'], self.key['pub'])

    # ----- the whole way -----
    def test_release_then_halt(self):
        R.check(self.req, self.base, LIVE, self.key['pub'])
        out = self.signed()
        (self.base / 'site').mkdir()
        (self.base / 'site' / 'new-picture.webp').write_bytes(b'x')
        with self.world() as site:
            before = self.at('latest.json'), self.at('pc-latest.txt'), self.at('Rudra24Boost.exe')
            self.publish(site, out)
            f = json.loads(site.get('latest.json'))  # as the phone app does it
            self.assertGreater(f['versionCode'], json.loads(before[0])['versionCode'])
            self.assertEqual(R.sha(site.get(f['apk'])), f['sha256'])
            self.assertEqual(site.get('Rudra24-Boost.apk'), site.get(f['apk']))
            R.verify_line(site.get('pc-latest.txt').decode(), site.get('Rudra24Boost.exe'), self.key['pub'])  # as the laptop app does it
            self.assertIn(b'Rudra24-Boost-9.9.9.apk', site.get('index.html'))
            self.assertEqual(site.get('new-picture.webp'), b'x')
            log = sh('git', 'log', '--reverse', '--name-only', '--format=#%s', cwd=site.tree).split('#')[2:]
            self.assertEqual(len(log), 2)
            self.assertNotIn('latest', log[0].split('\n', 1)[1])  # feed only in the second step
            R.halt(site, 'both')
            self.assertEqual((self.at('latest.json'), self.at('pc-latest.txt'), self.at('Rudra24Boost.exe')), before)
            self.assertIn(json.loads(before[0])['apk'].encode(), self.at('index.html'))
            self.refuse('no earlier', R.halt, site, 'both')

    def test_one_app_alone(self):
        for only in ('phone', 'laptop'):
            with self.subTest(only):
                self.setUp()
                self.req = {only: self.req[only]}
                out = self.signed()
                with self.world() as site:
                    self.publish(site, out)
                    other = 'pc-latest.txt' if only == 'phone' else 'latest.json'
                    self.assertEqual(self.at(other), (LIVE / other).read_bytes())

    def test_site_serves_wrong_bytes_no_feed(self):
        out = self.signed()
        with self.world(lambda n, b: b[:-1] if '9.9.9' in n else b) as site:
            self.refuse('does not show', self.publish, site, out)
            self.assertEqual(self.at('latest.json'), (LIVE / 'latest.json').read_bytes())
            self.assertEqual(self.at('pc-latest.txt'), (LIVE / 'pc-latest.txt').read_bytes())

    def test_broken_after_feed_goes_back_by_itself(self):
        out, bad = self.signed(), self.exe
        with self.world(lambda n, b: b[:-1] if n == 'Rudra24Boost.exe' and b == bad else b) as site:
            self.refuse('does not show', self.publish, site, out)
            self.assertEqual(self.at('latest.json'), (LIVE / 'latest.json').read_bytes())
            self.assertEqual(self.at('Rudra24Boost.exe'), (LIVE / 'Rudra24Boost.exe').read_bytes())

    def test_someone_else_pushed_meanwhile(self):
        out = self.signed()
        with self.world() as site:
            o = self.d / 'o'
            sh('git', 'clone', '-qb', 'boost', self.hub, o)
            sh('git', '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'x', cwd=o)
            sh('git', 'push', '-q', 'origin', 'boost', cwd=o)
            self.refuse('git failed', self.publish, site, out)
            self.assertEqual(self.at('latest.json'), (LIVE / 'latest.json').read_bytes())

    # ----- refusals: phone -----
    def test_phone_refusals(self):
        apk = lambda why, b, **kw: (self.hand('phone', 'app.apk', b, **kw), self.refuse(why))
        live = json.loads((LIVE / 'latest.json').read_text())['versionCode']
        apk('version code', unsigned_apk(code=live), versionCode=live)
        apk('version code 28', unsigned_apk(code=28), versionCode=28)
        apk('the request says', self.apk, versionCode=98)
        apk('the request says', self.apk, versionCode=99, version='9.9.8')
        self.req['phone']['version'] = '9.9.9'
        apk('not com.rudra24.boost2', unsigned_apk(edit=lambda n, b: b.replace('com.rudra24.boost2'.encode('utf-16le'), 'com.rudra24.boostX'.encode('utf-16le')) if n == 'AndroidManifest.xml' else b))
        apk('missing permission', unsigned_apk(edit=lambda n, b: b.replace('REQUEST_INSTALL_PACKAGES'.encode('utf-16le'), 'REQUEST_INSTALL_PACKAGEX'.encode('utf-16le')) if n == 'AndroidManifest.xml' else b))
        apk('update address', unsigned_apk(edit=lambda n, b: b.replace(b'vercel.app/latest', b'vercel.app/lates_') if n.endswith('.dex') else b))
        apk('4-byte aligned', unsigned_apk(align=False))
        apk('notesHi', self.apk, notesHi='')

    def test_handed_file_refusals(self):
        for k in ('phone', 'laptop'):
            good = copy.deepcopy(self.req)
            self.req[k]['sha256'] = '0' * 64
            self.refuse('sha256 differs')
            self.req = copy.deepcopy(good)
            self.req[k]['size'] += 1
            self.refuse('size is')
            self.req = copy.deepcopy(good)
            self.req[k]['file'] = '../in/../x'
            self.refuse('directly in')
            self.req = good
        os.symlink(self.base / 'app.apk', self.base / 'l.apk')
        self.req['phone']['file'] = 'l.apk'
        self.refuse('directly in')
        self.req = {}
        self.refuse('nothing')

    def test_site_file_refusal(self):
        (self.base / 'site').mkdir()
        (self.base / 'site' / 'latest.json').write_text('{}')
        self.refuse('may not go')

    # ----- refusals: laptop -----
    def test_laptop_refusals(self):
        exe = lambda why, b, **kw: (self.hand('laptop', 'app.exe', b, **kw), self.refuse(why))
        old = (LIVE / 'pc-latest.txt').read_text().split()[0]
        exe('must be above', test_exe(self.key['pub'], old), version=old)
        exe('in a loop', self.exe, version='9.9.8')
        exe('public half', test_exe(self.other['pub']), version='9.9.9')
        exe('update', self.exe.replace('pc-latest.txt'.encode('utf-16le'), 'pc-latest.tx_'.encode('utf-16le')))
        exe('64-bit', b'xx' + self.exe[2:])
        exe('size is outside', self.exe[:99_999])
        exe('not like', self.exe, version='9.9')

    # ----- refusals: keys -----
    def test_key_refusals(self):
        k, o = self.key, self.other
        load = lambda text: R.Keys(text, k['cert'], k['pub'])
        self.refuse('certificate in BOOST_KEYS is not', R.Keys, k['text'])  # a throwaway key can never pass as the real one
        self.refuse('certificate in BOOST_KEYS is not', load, o['text'])
        self.refuse('does not belong', load, o['k'] + k['c'] + k['e'])
        self.refuse('laptop key', load, k['k'] + k['c'] + o['e'])
        self.refuse('laptop key', load, k['k'] + k['c'])
        self.refuse('empty', load, '')
        self.refuse('empty', load, None)
        self.refuse('could not be read', load, k['k'].replace('MII', 'AAA', 1) + k['c'] + k['e'])
        enc = subprocess.run(['openssl', 'pkcs8', '-topk8', '-passout', 'pass:x'], input=k['k'].encode(), capture_output=True).stdout.decode()
        self.refuse('password', load, enc + k['c'] + k['e'])
        load(k['e'] + k['c'] + k['k']).close()  # any order
        load(k['text'].replace('\n', ' ')).close()  # line breaks lost while pasting

    def test_wrong_signature_never_goes_out(self):
        out = self.signed()
        with self.world() as site:
            self.refuse('phones would refuse', R.publish, self.req, out, self.base, site, R.CERT, self.key['pub'])
            line = (out / 'pc-latest.txt').read_text().split()
            line[3] = line[3][:-2] + ('00' if line[3][-2:] != '00' else '01')
            (out / 'pc-latest.txt').write_text(' '.join(line))
            self.refuse('signature is not valid', self.publish, site, out)
            self.assertEqual(self.at('latest.json'), (LIVE / 'latest.json').read_bytes())
            self.assertEqual(len(sh('git', 'log', '--format=%h', 'boost', cwd=self.hub).split()), 1)

    def test_no_key_in_output(self):
        """Run the real command line with good and bad keys: nothing it prints or leaves holds a piece of a key."""
        d = self.d / 'cli'
        shutil.copytree(self.base, d / 'in')
        shutil.copy(R.__file__, d)
        (d / 'request.json').write_text(json.dumps(self.req))
        for text in (self.key['text'], self.key['k'], self.key['k'].replace('MII', 'AAA', 1) + self.key['c']):
            r = subprocess.run(['python3', d / 'release.py', 'sign', d / 'out'], env={**os.environ, 'BOOST_KEYS': text}, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('REFUSED', r.stderr)
            self.assertFalse((d / 'out').exists())
            for line in text.split('\n'):
                if len(line) > 20 and 'PRIVATE KEY' not in line:
                    self.assertNotIn(line, r.stdout + r.stderr)
        blob = b''.join(p.read_bytes() for p in self.signed().iterdir())
        for line in (self.key['k'] + self.key['e']).split('\n'):
            if len(line) > 20 and '-----' not in line:
                self.assertNotIn(line.encode(), blob)

    def test_live_feeds_match_the_built_in_keys(self):
        """The two public halves in release.py are the ones the live files really use."""
        R.verify_apk(LIVE / json.loads((LIVE / 'latest.json').read_text())['apk'], R.CERT)
        b = (LIVE / 'Rudra24Boost.exe').read_bytes()
        R.verify_line((LIVE / 'pc-latest.txt').read_text(), b, R.PC_PUB)
        self.assertIn(bytes.fromhex(R.PC_PUB), b)


if __name__ == '__main__':
    unittest.main(verbosity=2)
