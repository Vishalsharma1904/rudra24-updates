#!/usr/bin/env python3
"""Rudra24 Boost release: check -> sign -> publish -> (if needed) halt. Standard library, openssl, git, Android build-tools.

Only `sign` and `key-check` ever see the keys (env BOOST_KEYS). They write no key to a log, an artifact or the repo.
"""
import glob, hashlib, json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, time, urllib.request, zipfile

SITE = 'https://rudra24-boost.vercel.app/'
PKG = 'com.rudra24.boost2'
FLOOR = 28  # 2.8 (code 28) was built outside this repo, so a release must be above it
MIN_SDK, TARGET_SDK = 26, 35  # a higher minimum would cut users off, a lower target would end silent updates
PERMS = {'INTERNET', 'REQUEST_INSTALL_PACKAGES', 'UPDATE_PACKAGES_WITHOUT_USER_ACTION'}
# Public halves of the two keys, read out of the live apps (2.7 and 2.5.1). Not secret.
CERT = '4f02dd9308799139934bd34169c81db510788f666d1549f6c80328c1e6722114'
PC_PUB = ('328c4fced1c7a5a9b4407854935f9a1c574e6039fc806e5e82c2664e1654872d'
          '4d1c8aa1c713548dae39533ab14fa2bafafdfb46825eb67633265588c39357dc')
VERSION = re.compile(r'(0|[1-9]\d{0,2})\.(0|[1-9]\d{0,2})\.(0|[1-9]\d{0,2})')
PAGE_FILES = {'.html', '.webp', '.png', '.jpg', '.svg', '.ttf', '.woff2', '.css', '.js'}


class Refused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Refused(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(*a, cwd=None):
    r = subprocess.run([str(x) for x in a], cwd=cwd, capture_output=True, text=True)
    need(r.returncode == 0, f'{pathlib.Path(str(a[0])).name} failed: {(r.stderr or r.stdout).strip()[-400:]}')
    return r.stdout


def tool(name):
    if os.environ.get(name.upper()):
        return os.environ[name.upper()]
    found = glob.glob(os.path.join(os.environ.get('ANDROID_HOME', '/none'), 'build-tools', '*', name))
    need(found, f'{name} not found')
    return max(found, key=lambda p: [int(x) for x in re.findall(r'\d+', p.split('build-tools')[1])])


def parts(v):
    need(isinstance(v, str) and VERSION.fullmatch(v), f'version {v!r} is not like 3.0.0')
    return tuple(map(int, v.split('.')))


# ---------- check ----------
def handed(base, item):
    """The handed-in file, only if it is the exact file the request describes."""
    p = pathlib.Path(base, str(item['file']))
    need(p.parent.resolve() == pathlib.Path(base).resolve() and p.is_file() and not p.is_symlink(), 'file must sit directly in boost/in')
    b = p.read_bytes()
    need(len(b) == item['size'], f'size is {len(b)}, the request says {item["size"]}')
    need(sha(b) == item['sha256'], 'sha256 differs from the request')
    return p, b


def badging(p):
    t = run(tool('aapt2'), 'dump', 'badging', p)
    one = lambda rx: (re.search(rx, t, re.M) or [None, ''])[1]
    return dict(pkg=one(r"^package: name='([^']*)'"), code=int(one(r"versionCode='(\d+)'") or 0), name=one(r"versionName='([^']*)'"),
                min=int(one(r"^(?:minSdkVersion|sdkVersion):'(\d+)'") or 0), target=int(one(r"^targetSdkVersion:'(\d+)'") or 0),
                perms=set(re.findall(r"^uses-permission: name='android\.permission\.(\w+)'", t, re.M)),
                test=bool(re.search(r'^(application-debuggable|testOnly)', t, re.M)))


def check_apk(p, it, live):
    a = badging(p)
    need(a['pkg'] == PKG, f'package is {a["pkg"]}, not {PKG}')
    need(a['code'] == it['versionCode'] and a['name'] == it['version'], f'APK says {a["name"]} ({a["code"]}), the request says {it["version"]} ({it["versionCode"]})')
    parts(it['version'])
    need(a['code'] > max(live['versionCode'], FLOOR), f'version code {a["code"]} must be above {max(live["versionCode"], FLOOR)}: phones never install a lower one')
    need(not a['test'], 'this is a debug or test build')
    need(0 < a['min'] <= MIN_SDK, f'minSdk {a["min"]} would cut off phones that have the app now')
    need(a['target'] >= TARGET_SDK, f'targetSdk {a["target"]} is below {TARGET_SDK}')
    need(PERMS <= a['perms'], f'missing permission {sorted(PERMS - a["perms"])}: later updates would stop')
    need(p.stat().st_size <= 52_428_800, 'above 50 MB, the app on phones refuses that')
    z = zipfile.ZipFile(p)
    need(any((SITE + 'latest.json').encode() in z.read(n) for n in z.namelist() if re.fullmatch(r'classes\d*\.dex', n)), 'the update address is not in the app: later updates would stop')
    r = z.getinfo('resources.arsc')
    with open(p, 'rb') as f:
        f.seek(r.header_offset + 26)
        n, m = struct.unpack('<HH', f.read(4))
    need(r.compress_type == 0 and (r.header_offset + 30 + n + m) % 4 == 0, 'resources.arsc must be stored and 4-byte aligned, or Android 11+ refuses to install')
    for k in ('notesEn', 'notesHi'):
        need(isinstance(it.get(k), str) and 0 < len(it[k]) <= 600, f'{k} missing or too long')


def exe_version(b):
    out = set()
    for k in ('FileVersion', 'ProductVersion'):
        i = b.find((k + '\0').encode('utf-16le'))
        need(i > 0, f'the EXE has no {k}')
        s = b[i + 2 * len(k):i + 2 * len(k) + 80].decode('utf-16le', 'ignore').lstrip('\0')
        out.add(s.split('\0')[0])
    need(len(out) == 1, f'the EXE carries two versions: {sorted(out)}')
    return out.pop()


def check_exe(b, it, live, pub):
    need(parts(it['version']) > parts(live), f'version {it["version"]} must be above {live}')
    need(100_000 <= len(b) <= 67_000_000, 'size is outside what the app on laptops accepts')
    pe = struct.unpack_from('<I', b, 60)[0] if b[:2] == b'MZ' else 0
    need(pe and b[pe:pe + 6] == b'PE\0\0\x64\x86', 'not a 64-bit Windows program')
    v = exe_version(b)
    need(v == it['version'], f'the EXE says {v}, the request says {it["version"]}: laptops would update in a loop')
    for s in ('rudra24-boost.vercel.app', 'pc-latest.txt'):
        need(s.encode() in b or s.encode('utf-16le') in b, f'{s} is not in the EXE: later updates would stop')
    need(bytes.fromhex(pub) in b, 'the laptop update key (public half) is not in the EXE: later updates would stop')


def live_feeds(site):
    return json.loads(pathlib.Path(site, 'latest.json').read_text()), pathlib.Path(site, 'pc-latest.txt').read_text().split()[0]


def check(req, base, site, pub=PC_PUB):
    need(req.get('phone') or req.get('laptop'), 'nothing to release')
    phone, pc = live_feeds(site)
    if req.get('phone'):
        p, _ = handed(base, req['phone'])
        check_apk(p, req['phone'], phone)
    if req.get('laptop'):
        _, b = handed(base, req['laptop'])
        check_exe(b, req['laptop'], pc, pub)
    for f in pages(base):
        need(f.suffix in PAGE_FILES and not f.is_symlink() and f.is_file(), f'{f.name} may not go on the site this way')


def pages(base):
    return sorted(pathlib.Path(base, 'site').glob('*'))


# ---------- keys ----------
class Keys:
    """BOOST_KEYS is one text: Android private key + its certificate + laptop private key, all PEM, in any order."""

    def __init__(self, text, cert=CERT, pub=PC_PUB):
        self.cert, self.pub = cert, pub
        self.dir = tempfile.mkdtemp(dir='/dev/shm' if os.path.isdir('/dev/shm') else None)
        try:
            self._load(text or '')
        except BaseException:
            self.close()
            raise

    def _ssl(self, *a, data=None):  # never repeats what openssl printed
        r = subprocess.run(['openssl', *map(str, a)], input=data, capture_output=True)
        need(r.returncode == 0, 'a key in BOOST_KEYS could not be read')
        return r.stdout

    def _load(self, text):
        found = re.findall(r'-----BEGIN ([A-Z ]+)-----(.*?)-----END \1-----', text, re.S)
        need(found, 'BOOST_KEYS is empty or not PEM text')
        certs, keys = [], []
        for kind, body in found:
            need('ENCRYPTED' not in kind and 'Proc-Type' not in body, 'BOOST_KEYS holds a key that still has a password')
            body = re.sub(r'\s+', '', body)  # a phone may turn line breaks into spaces
            pem = f'-----BEGIN {kind}-----\n' + '\n'.join(body[i:i + 64] for i in range(0, len(body), 64)) + f'\n-----END {kind}-----\n'
            if kind == 'CERTIFICATE':
                certs.append(pem)
            elif kind.endswith('PRIVATE KEY'):
                keys.append(pem)
        good = [c for c in certs if sha(self._ssl('x509', '-outform', 'DER', data=c.encode())) == self.cert]
        need(good, 'the Android certificate in BOOST_KEYS is not the one the live app has')
        want = self._ssl('pkey', '-pubin', '-outform', 'DER', data=self._ssl('x509', '-pubkey', '-noout', data=good[0].encode()))
        self.apk = self.pc = None
        for n, k in enumerate(keys):
            der = self._ssl('pkey', '-pubout', '-outform', 'DER', data=k.encode())
            f = pathlib.Path(self.dir, f'{n}')
            f.touch(0o600)
            f.write_bytes(self._ssl('pkcs8', '-topk8', '-nocrypt', '-outform', 'DER', data=k.encode()))
            if der == want:
                self.apk = f
            elif der.endswith(b'\x04' + bytes.fromhex(self.pub)):
                self.pc = f
        need(self.apk, 'the Android private key in BOOST_KEYS does not belong to that certificate')
        need(self.pc, 'the laptop key in BOOST_KEYS is missing or is not the one the live app trusts')
        self.crt = pathlib.Path(self.dir, 'c.pem')
        self.crt.write_text(good[0])

    def sign_apk(self, src, dst):
        run(tool('apksigner'), 'sign', '--key', self.apk, '--cert', self.crt, '--out', dst, src)
        verify_apk(dst, self.cert)

    def sign_line(self, version, b):
        msg = f'{version} {len(b)} {sha(b)}'
        der = self._ssl('dgst', '-sha256', '-keyform', 'DER', '-sign', self.pc, data=msg.encode())
        line = msg + ' ' + der_to_raw(der).hex()
        verify_line(line, b, self.pub)
        return line + '\n'

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def der_to_raw(d):
    i, out = 2, b''
    for _ in range(2):
        n = d[i + 1]
        out += int.from_bytes(d[i + 2:i + 2 + n], 'big').to_bytes(32, 'big')
        i += 2 + n
    return out


def verify_line(line, b, pub):
    """The same test the laptop app makes before it installs."""
    v, size, h, sig = line.split()
    need(int(size) == len(b) and h == sha(b), 'laptop file and its feed line do not match')
    ints = b''
    for x in (sig[:64], sig[64:]):
        x = bytes.fromhex(x).lstrip(b'\0')
        x = (b'\0' if x[0] > 127 else b'') + x
        ints += b'\x02' + bytes([len(x)]) + x
    with tempfile.TemporaryDirectory() as t:
        spki = bytes.fromhex('3059301306072a8648ce3d020106082a8648ce3d03010703420004' + pub)
        pathlib.Path(t, 'p').write_bytes(spki)
        pathlib.Path(t, 's').write_bytes(b'\x30' + bytes([len(ints)]) + ints)
        r = subprocess.run(['openssl', 'dgst', '-sha256', '-keyform', 'DER', '-verify', t + '/p', '-signature', t + '/s'],
                           input=f'{v} {size} {h}'.encode(), capture_output=True)
    need(r.returncode == 0, 'laptop feed signature is not valid')


def verify_apk(p, cert):
    got = set(re.findall(r'certificate SHA-256 digest: ([0-9a-f]{64})', run(tool('apksigner'), 'verify', '--print-certs', p)))
    need(got == {cert}, f'APK is signed by {sorted(x[:8] for x in got)}, not {cert[:8]}: phones would refuse it')


def sign(req, base, out, keys):
    out = pathlib.Path(out)
    out.mkdir(parents=True)
    if req.get('phone'):
        it, (p, _) = req['phone'], handed(base, req['phone'])
        apk = out / f'Rudra24-Boost-{it["version"]}.apk'
        keys.sign_apk(p, apk)
        b = apk.read_bytes()
        (out / 'latest.json').write_text(json.dumps(dict(versionCode=it['versionCode'], version=it['version'], apk=apk.name, sha256=sha(b), size=len(b),
                                                         notesEn=it['notesEn'], notesHi=it['notesHi']), indent=1, ensure_ascii=False) + '\n')
    if req.get('laptop'):
        it, (_, b) = req['laptop'], handed(base, req['laptop'])
        (out / f'Rudra24Boost-{it["version"]}.exe').write_bytes(b)
        (out / 'pc-latest.txt').write_text(keys.sign_line(it['version'], b))


# ---------- publish ----------
class Site:
    """A checkout of the boost branch, and the address where Vercel shows it."""

    def __init__(self, tree, url=SITE, wait=600, every=5):
        self.tree, self.url, self.wait, self.every = pathlib.Path(tree), url, wait, every

    def push(self, msg):
        run('git', 'add', '-A', cwd=self.tree)
        run('git', '-c', 'user.name=Boost release', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com', 'commit', '-qm', msg, cwd=self.tree)
        run('git', 'push', '-q', 'origin', 'HEAD:boost', cwd=self.tree)  # never forced: a newer push there makes this stop

    def get(self, name):
        q = urllib.request.Request(f'{self.url}{name}?t={time.time_ns()}', headers={'User-Agent': 'Rudra24Boost'})
        with urllib.request.urlopen(q, timeout=30) as r:
            return r.read()

    def shows(self, names):
        end, left = time.time() + self.wait, list(names)
        while True:
            for n in list(left):
                try:
                    if self.get(n) == (self.tree / n).read_bytes():
                        left.remove(n)
                except OSError:
                    pass
            if not left:
                return
            need(time.time() < end, f'the site does not show the right {left}')
            time.sleep(self.every)


def link(tree, name):
    """Point the download page at the phone file."""
    f = pathlib.Path(tree, 'index.html')
    f.write_text(re.sub(r'Rudra24-Boost-[\d.]+\.apk', name, f.read_text(encoding='utf-8')), encoding='utf-8')


def publish(req, signed, base, site, cert=CERT, pub=PC_PUB):
    signed, tree = pathlib.Path(signed), site.tree
    check(req, base, tree, pub)  # again, on the branch as it is now
    new, feeds = [], []
    if req.get('phone'):
        feed = json.loads((signed / 'latest.json').read_text())
        apk = signed / f'Rudra24-Boost-{req["phone"]["version"]}.apk'
        verify_apk(apk, cert)
        need((feed['versionCode'], feed['version'], feed['apk'], feed['sha256'], feed['size']) ==
             (req['phone']['versionCode'], req['phone']['version'], apk.name, sha(apk.read_bytes()), apk.stat().st_size), 'phone feed and file do not match')
        need(badging(apk)['code'] == feed['versionCode'], 'signed APK has another version code')
        new.append(apk)
        feeds.append(('latest.json', apk, 'Rudra24-Boost.apk'))
    if req.get('laptop'):
        exe = signed / f'Rudra24Boost-{req["laptop"]["version"]}.exe'
        verify_line((signed / 'pc-latest.txt').read_text(), exe.read_bytes(), pub)
        need(sha(exe.read_bytes()) == req['laptop']['sha256'], 'laptop file is not the one handed in')
        new.append(exe)
        feeds.append(('pc-latest.txt', exe, 'Rudra24Boost.exe'))
    what = ' + '.join(p.stem for p in new)
    # 1. The files alone. Nobody is told yet. If the site can't serve them byte for byte, it ends here.
    for p in new:
        shutil.copy(p, tree)
    site.push(f'{what}: files, not announced yet')
    site.shows(p.name for p in new)
    # 2. The feeds, in one commit with the fixed-name files, so no user can get an old feed with a new file.
    for f in pages(base):
        shutil.copy(f, tree)
    for feed, p, fixed in feeds:
        shutil.copy(signed / feed, tree)
        shutil.copy(p, tree / fixed)
    if req.get('phone'):
        link(tree, new[0].name)
    site.push(f'{what}: release')
    try:
        site.shows([x for f, _, fixed in feeds for x in (f, fixed)])
    except Refused:
        halt(site, 'both' if len(feeds) == 2 else 'phone' if req.get('phone') else 'laptop')
        raise


def halt(site, which):
    """Stop a bad release: the feeds go back to the version before. Whoever already has the new one keeps it until a higher build comes."""
    tree, done = site.tree, []
    need(which in ('phone', 'laptop', 'both'), 'halt what?')
    for name, feed, fixed, ver in (('phone', 'latest.json', 'Rudra24-Boost.apk', lambda t: json.loads(t)['versionCode']),
                                   ('laptop', 'pc-latest.txt', 'Rudra24Boost.exe', lambda t: parts(t.split()[0]))):
        if which not in (name, 'both'):
            continue
        now = ver((tree / feed).read_text())
        for c in run('git', 'log', '--format=%H', '--', feed, cwd=tree).split():
            if ver(run('git', 'show', f'{c}:{feed}', cwd=tree)) < now:
                break
        else:
            raise Refused(f'no earlier {name} version to go back to')
        files = [feed, fixed]
        if name == 'phone':
            files.append(json.loads(run('git', 'show', f'{c}:{feed}', cwd=tree))['apk'])
        run('git', 'checkout', c, '--', *files, cwd=tree)
        if name == 'phone':
            link(tree, files[2])
        done += files
    site.push(f'Halt {which}: feed back to the version before')
    site.shows(done)


def main():
    here = pathlib.Path(__file__).resolve().parent
    req = json.loads((here / 'request.json').read_text())
    cmd, base = sys.argv[1], here / 'in'
    text = os.environ.pop('BOOST_KEYS', None)  # no child process inherits it
    if cmd == 'check':
        check(req, base, sys.argv[2])
    elif cmd in ('sign', 'key-check'):
        keys = Keys(text)
        try:
            if cmd == 'sign':
                sign(req, base, sys.argv[2], keys)
        finally:
            keys.close()
    elif cmd == 'publish':
        publish(req, sys.argv[3], base, Site(sys.argv[2]))
    elif cmd == 'halt':
        halt(Site(sys.argv[2]), req['halt'])
    else:
        sys.exit('unknown command')
    print(f'{cmd}: OK')


if __name__ == '__main__':
    try:
        main()
    except Refused as e:
        sys.exit(f'REFUSED: {e}')
