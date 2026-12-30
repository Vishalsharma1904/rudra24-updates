import subprocess,sys,time,re,os,shutil
api=int(sys.argv[1]); C=int(open('t/code').read()); O=f'out/{api}'; os.makedirs(O,exist_ok=True); P='com.rudra24.boost2'; W='/tmp/site/'; log=open(f'{O}/log.txt','w')
def adb(*a,t=90):
    try: r=subprocess.run(['adb',*a],capture_output=True,text=True,timeout=t); return (r.stdout+r.stderr).strip()
    except subprocess.TimeoutExpired: return 'TIMEOUT'
sh=lambda c,t=90: adb('shell',c,t=t)
def say(*a): s=' '.join(map(str,a)); print(s,flush=True); log.write(s+'\n'); log.flush()
n=[0]; H=2280
def shot(name):
    n[0]+=1; open(f'{O}/{n[0]:02d}-{name}.png','wb').write(subprocess.run(['adb','exec-out','screencap','-p'],capture_output=True).stdout)
def ver(): m=re.search(r'versionCode=(\d+)',sh(f'dumpsys package {P}')); return int(m[1]) if m else 0
def inst(f): return (adb('install','-r',W+f) or '?').splitlines()[-1]
def launch(): return sh(f'am start -W -n {P}/com.rudra24.boost.MainActivity').replace('\n',' ')[-160:]
def top(): m=re.findall(r'(?:mResumedActivity|topResumedActivity|ResumedActivity)[:=].*?(\S+/\S+)',sh('dumpsys activity activities')); return m[0] if m else ''
def nodes():
    sh('uiautomator dump /sdcard/u.xml',40); x=sh('cat /sdcard/u.xml')
    return [(m[1] or m[2],*map(int,m.group(3,4,5,6))) for m in re.finditer(r'text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"',x)]
def tap(rx,tries=6): # the lowest match: the tab bar, not a row of the same name
    for _ in range(tries):
        for t,a,b,c,d in sorted(nodes(),key=lambda x:-x[4]):
            if re.fullmatch(rx,t or '',re.I) and c>a and d>b and b<H-60 and d>120: sh(f'input tap {(a+c)//2} {(b+d)//2}'); return t
        time.sleep(2)
def wait(code,secs):
    t=time.time()
    while time.time()-t<secs:
        if ver()==code: return f'{time.time()-t:.0f}s'
        time.sleep(2)
def feed(f): shutil.copy(f'{W}{f}.json',W+'latest.json')
def fresh(f): adb('uninstall',P); say(f,inst(f)); [sh(f'pm grant {P} android.permission.{p}') for p in('POST_NOTIFICATIONS',)]; sh(f'appops set {P} REQUEST_INSTALL_PACKAGES allow')
def part(name,f):
    say('\n##',name); sh('logcat -c; logcat -b crash -c')
    try: f()
    except Exception as e: say('TEST ERROR',repr(e))
    say('crash:',[l[-200:] for l in sh('logcat -d -b crash').splitlines() if re.search('FATAL|Exception|Error|at com.rudra',l)][:12])
    say('js errors:',[l[-200:] for l in sh('logcat -d -s chromium').splitlines() if 'CONSOLE' in l and re.search('rror',l)][-8:])
def trust(): # the runner plays the update site: hosts entry and a certificate, in this throwaway emulator only
    adb('root'); time.sleep(4); adb('wait-for-device'); h=subprocess.run('openssl x509 -subject_hash_old -noout -in /tmp/tls.pem',shell=True,capture_output=True,text=True).stdout.strip()
    adb('push','/tmp/tls.pem','/data/local/tmp/c.pem'); CA='/system/etc/security/cacerts'
    say(sh(f'mkdir -p /data/local/tmp/ca; cp {CA}/* /data/local/tmp/ca/; mount -t tmpfs tmpfs {CA}; cp /data/local/tmp/ca/* {CA}/; cp /data/local/tmp/c.pem {CA}/{h}.0; chmod 644 {CA}/*; chcon u:object_r:system_file:s0 {CA} {CA}/*; '
     f'printf "127.0.0.1 localhost\\n10.0.2.2 rudra24-boost.vercel.app\\n" > /data/local/tmp/hosts; chmod 644 /data/local/tmp/hosts; chcon u:object_r:system_file:s0 /data/local/tmp/hosts; mount -o bind /data/local/tmp/hosts /system/etc/hosts; cat /etc/hosts; ls {CA} | wc -l')); say('nat',sh('iptables -t nat -A OUTPUT -d 10.0.2.2 -p tcp --dport 443 -j DNAT --to-destination 10.0.2.2:8443 && echo ok'))
def over(): # installed over 2.7, settings and app data stay
    fresh('old.apk'); say(launch()); time.sleep(22); shot('2.7'); say('new',inst('new.apk'),'version',ver()); say(launch()); time.sleep(25); shot('3.0-first'); say('top',top(),'alive',bool(sh(f'pidof {P}')))
    say('first install kept',re.findall(r'(?:firstInstallTime|lastUpdateTime)=\S+ \S+',sh(f'dumpsys package {P}'))[:2]); say('jobs',re.findall(rf'JOB #\S*?/(\d+):? .*?{P}/(\S+)',sh('dumpsys jobscheduler'))[:9]); say('texts',[t for t,*_ in nodes() if t][:25])
    say(sh(f'monkey -p {P} -s 7 --pct-syskeys 0 --throttle 100 300',120)[-200:]); shot('after-monkey'); sh('input keyevent 3'); say(launch()); time.sleep(8); shot('reopened')
def see(name,path,want): # tap through to a screen and look for what must stand there
    launch(); time.sleep(3)
    for x in path: 
        if not tap(x,4): shot('fail-'+name); return say('FAIL',name,': cannot find',x,[t for t,*_ in nodes() if t][:20])
        time.sleep(6)
    ts=[t for t,*_ in nodes() if t]; shot(name); say('PASS' if any(re.search(want,t) for t in ts) else 'FAIL',name,ts[:40])
def screens(): # every page from a fresh start, so that no sheet is left open from the page before
    fresh('new.apk'); sh(f'appops set {P} GET_USAGE_STATS allow'); launch(); time.sleep(22); shot('home')
    def one(name,path,want):
        sh(f'am force-stop {P}'); launch(); time.sleep(12); see(name,path,want)
        sh('input swipe 540 1700 540 600 500'); time.sleep(3); shot(name+'-lower')
    one('ram',['RAM'],'RAM clean'); one('cache',['Cache'],'Every cache'); one('storage',['Storage'],'Find and clear junk'); one('full-power',['See which app holds RAM.*'],'Turn on full power|.*3 steps.*|.*Wireless debugging.*')
    M=lambda t: ['More','.*'+t+'.*']
    for name,t,want in [('clean-page','Junk files, dup','.*(Clean|junk|Scan).*'),('security','Harmful apps','.*(Security|harm|Scan).*'),('internet','Speed, delay','.*(Internet|speed|DNS).*'),('app-sleep','Unused apps stop','App sleep needs full power, once|.*Android 11.*'),('boost','Speed tools','.*Boost.*'),('game','Quiet, ready','.*Game.*'),('apps','Size, cache, last','.*(Apps|uninstall).*'),('battery','Health, charge','Health'),('mind','What it learned|What I learned|learned','.*'),('history','Every clean|each clean|what and how much','.*All cleans.*'),('settings','widget, sound|live status, widget|Auto','.*(Settings|Language|Haptic).*')]: one(name,M('(?:'+t+')'),want)
    sh(f'am force-stop {P}'); launch(); time.sleep(12); see('clean',['Clean'],'.*deep clean.*|.*Cleaned.*|.*freed.*'); time.sleep(20); shot('clean-later'); say([t for t,*_ in nodes() if t][:25])
def ask(code): # Android 11 and older: one tap by the user
    t=tap('Update',4); say('tap',t); time.sleep(3); shot('update-page'); say('tap',tap('Update now|Install.*',4)); time.sleep(10); shot('confirm'); say('confirm',tap('Update|Install')); say(code,'after',wait(code,60)); shot('after')
def self_(src,f,code):
    def go():
        feed(f); fresh(src); say(launch()); time.sleep(25)
        if api<31: ask(code)
        else:
            sh('input keyevent 3'); w=wait(code,45); say(code,'by itself after leaving the app',w)
            if not w:
                j='4401' if src=='new.apk' else '4207'; say('job',sh(f'cmd jobscheduler run -f {P} {j}')); say(code,'by the background job after',wait(code,45))
        say('version',ver()); say(launch()); time.sleep(15); shot(f'opened-{code}'); say('log',[l[-180:] for l in sh('logcat -d').splitlines() if re.search('CertPath|SSLHandshake|INSTALL_FAILED',l)][-4:])
    return go
time.sleep(10); sh('echo "_ --disable-webgl --disable-gpu-rasterization --disable-accelerated-2d-canvas" > /data/local/tmp/webview-command-line; chmod 644 /data/local/tmp/webview-command-line')
feed('new'); say('api',api,sh('getprop ro.build.version.release'),sh('dumpsys webviewupdate | grep -i current'))
part('screens',screens); part('2.7, then 3.0 over it',over)
if api in(30,33): trust(); part('2.7 updates itself to 3.0',self_('old.apk','new',C)); part('3.0 updates itself to the next one',self_('new.apk','next',99))
