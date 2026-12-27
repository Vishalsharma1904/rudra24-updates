import subprocess,sys,time,re,os
api=int(sys.argv[1]); O=f'out/{api}'; os.makedirs(O,exist_ok=True); P='com.rudra24.boost2'; log=open(f'{O}/log.txt','w')
def sh(c,t=90):
    try: return subprocess.run(['adb','shell',c],capture_output=True,text=True,timeout=t).stdout.strip()
    except subprocess.TimeoutExpired: return 'TIMEOUT'
def say(*a):
    s=' '.join(map(str,a)); print(s,flush=True); log.write(s+'\n'); log.flush()
n=[0]
def shot(name):
    n[0]+=1; b=subprocess.run(['adb','exec-out','screencap','-p'],capture_output=True).stdout; f=f'{O}/{n[0]:02d}-{name}.png'; open(f,'wb').write(b)
def ver(): m=re.search(r'versionCode=(\d+)',sh(f'dumpsys package {P}')); return int(m.group(1)) if m else 0
def inst(f): r=subprocess.run(['adb','install','-r',f],capture_output=True,text=True); return (r.stdout+r.stderr).strip().splitlines()[-1]
def launch(): sh(f'am start -W -n {P}/com.rudra24.boost.MainActivity')
def top(): 
    m=re.findall(r'(?:mResumedActivity|topResumedActivity|ResumedActivity)[:=].*?(\S+/\S+)',sh('dumpsys activity activities')); return m[0] if m else ''
def crashes(): return [l for l in sh('logcat -d -b crash').splitlines() if 'FATAL' in l or 'Exception' in l or 'Process:' in l][:8]
def nodes():
    sh('uiautomator dump /sdcard/u.xml',40); x=sh('cat /sdcard/u.xml')
    return [(m.group(1) or m.group(2),*map(int,m.group(3,4,5,6))) for m in re.finditer(r'text="([^"]*)"[^>]*?content-desc="([^"]*)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"',x)]
def tap(rx,tries=6):
    for i in range(tries):
        for t,a,b,c,d in nodes():
            if re.fullmatch(rx,t or '',re.I) and c>a and d>b: sh(f'input tap {(a+c)//2} {(b+d)//2}'); return t
        time.sleep(2)
    return None
def wait(code,secs):
    t=time.time()
    while time.time()-t<secs:
        if ver()==code: return round(time.time()-t)
        time.sleep(2)
    return None
def part(name,f):
    say('\n##',name)
    try: f()
    except Exception as e: say('TEST ERROR',repr(e))
    say('crashes',crashes()); say('died',[l[-150:] for l in sh('logcat -d -b events').splitlines() if ('am_proc_died' in l or 'am_kill' in l or 'am_anr' in l) and 'boost2' in l][-6:]); sh('logcat -b crash -c; logcat -b events -c')
def upgrades():
    for f in('r25','r26','r27'):
        say(f,inst(f'test/{f}.apk')); launch(); time.sleep(28); say(' version',ver(),'top',top(),'alive',bool(sh(f'pidof {P}'))); shot(f)
def button():
    sh(f'pm uninstall {P}'); subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); launch(); time.sleep(28); shot('t27-home'); say('texts',[t for t,*_ in nodes() if t][:30])
    say('tap',tap('Update')); time.sleep(3); shot('update-page'); say('tap',tap('Update now',2) or (sh('input tap 540 1045'),'by place')[1]); time.sleep(5); say('top',top()); shot('allow-page')
    if 'boost' not in top():
        sw=tap('Allow from this source') ; say('switch',sw); time.sleep(3); shot('allowed'); say('appop',sh(f'appops get {P} REQUEST_INSTALL_PACKAGES'),'alive',bool(sh(f'pidof {P}')))
        sh('input keyevent 4'); time.sleep(2); say('top after back',top())
        if 'boost' not in top(): launch(); say('reopened by hand')
    time.sleep(2); shot('running')
    if api<31: time.sleep(4); shot('button-back'); say('again',tap('Update now')); time.sleep(8); shot('confirm'); say('confirm',tap('Install'))
    say('28 after s',wait(28,90)); time.sleep(6); shot('after'); say('version',ver(),'top',top()); say('note',re.findall(r'android.title=\S+ \(([^)]*)\)',sh('dumpsys notification --noredact'))[:3])
def second(): # permission is there already: a single tap
    subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); sh(f'appops set {P} REQUEST_INSTALL_PACKAGES allow'); sh(f'pm grant {P} android.permission.POST_NOTIFICATIONS'); launch(); time.sleep(25)
    say('tap',tap('Update')); time.sleep(3); say('tap',tap('Update now',2) or (sh('input tap 540 1045'),'by place')[1]); 
    if api<31: time.sleep(8); say('confirm',tap('Update|Install'))
    say('28 after s',wait(28,90)); time.sleep(5); shot('one-tap-after'); say('top',top()); say('note',re.findall(r'android.title=\S+ \(([^)]*)\)',sh('dumpsys notification --noredact'))[:3])
    launch(); time.sleep(9); shot('reopened'); say('texts',[t for t,*_ in nodes() if t][:12])
def silent(): # nobody touches anything after leaving the app
    subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); sh(f'appops set {P} REQUEST_INSTALL_PACKAGES allow'); launch(); time.sleep(8); sh('input keyevent 3'); say('28 after s',wait(28,75)); time.sleep(4); say('job kept',bool(re.search(r'JOB #\S*/4207',sh('dumpsys jobscheduler')))); shot('silent')
def job(): # app closed, only the scheduled check runs; permission missing, so it must tell instead
    subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); sh(f'pm grant {P} android.permission.POST_NOTIFICATIONS'); launch(); time.sleep(8); sh('input keyevent 3'); time.sleep(3); sh(f'am kill {P}'); say(sh(f'cmd jobscheduler run -f {P} 4207')); time.sleep(15); say('version',ver()); sh('cmd statusbar expand-notifications'); time.sleep(3); shot('note'); say('note',re.findall(r'android.title=\S+ \(([^)]*)\)',sh('dumpsys notification --noredact'))[:3]); say('tap',tap('Update 2.8.0 is ready',3)); time.sleep(4); say('top',top()); shot('from-note')
    subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); launch(); time.sleep(12); sh('input keyevent 3'); time.sleep(2); sh(f'am kill {P}'); time.sleep(1); sh(f'appops set {P} REQUEST_INSTALL_PACKAGES allow'); say('before',ver(),'alive',bool(sh(f'pidof {P}'))); say(sh(f'cmd jobscheduler run -f {P} 4207')); say('by job alone, 28 after s',wait(28,60))
sh('settings put global package_verifier_enable 1'); sh('settings put global window_animation_scale 0'); time.sleep(20); say('api',api,sh('getprop ro.build.version.release'))
if api!=31:
    sh('echo "_ --disable-webgl --disable-gpu-rasterization --disable-accelerated-2d-canvas" > /data/local/tmp/webview-command-line'); sh('chmod 644 /data/local/tmp/webview-command-line')
def native(): # the notification and the small sheet, which don't use the web view
    subprocess.run(['adb','uninstall',P],capture_output=True); say(inst('test/t27.apk')); sh(f'pm grant {P} android.permission.POST_NOTIFICATIONS'); launch(); time.sleep(12); sh('input keyevent 3'); time.sleep(3); sh(f'am kill {P}'); sh(f'cmd jobscheduler run -f {P} 4207'); time.sleep(12); sh('cmd statusbar expand-notifications'); time.sleep(3); say('tap',tap('Update 2.8.0 is ready',3)); time.sleep(4); say('switch',tap('Allow from this source')); time.sleep(3); sh('input keyevent 4'); time.sleep(2 if api<31 else 0); shot('sheet'); say('sheet',[t for t,*_ in nodes() if t][:8])
    if api<31: say('confirm',tap('Update|Install'))
    say('28 after s',wait(28,60)); time.sleep(5); shot('sheet-after'); say('note',re.findall(r'android.title=\S+ \(([^)]*)\)',sh('dumpsys notification --noredact'))[:3]); launch(); time.sleep(25); shot('open-after'); say('note after opening',re.findall(r'android.title=\S+ \(([^)]*)\)',sh('dumpsys notification --noredact'))[:3])
    say('console',[l[-160:] for l in sh('logcat -d -s chromium').splitlines() if 'CONSOLE' in l][-8:])
def live(): # the real 2.5 and the real site: nobody presses anything
    sha=subprocess.run("curl -s https://rudra24-boost.vercel.app/latest.json; for f in Rudra24-Boost-2.7.apk Rudra24-Boost.apk; do curl -sL https://rudra24-boost.vercel.app/$f | sha256sum; done",shell=True,capture_output=True,text=True).stdout; say(sha)
    say(inst('test/r25.apk')); sh(f'appops set {P} REQUEST_INSTALL_PACKAGES allow'); sh(f'pm grant {P} android.permission.POST_NOTIFICATIONS'); launch(); time.sleep(20); say('before',ver()); shot('live-25')
    if api>=31: sh('input keyevent 3')
    else: say('tap',tap('Update')); time.sleep(8); say('confirm',tap('Install'))
    say('27 after s',wait(27,90)); launch(); time.sleep(25); shot('live-27'); say('top',top(),'alive',bool(sh(f'pidof {P}')))
    say('tap',tap('Update')); time.sleep(2); say('tap',tap('Update now')); time.sleep(3); shot('newest'); say('texts',[t for t,*_ in nodes() if t][:6])
part('live site',live)
