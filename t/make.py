# old (2.7), new (3.0.0) and next (3.0.0 with a higher code), all signed with one throwaway key
import glob,hashlib,io,json,os,re,struct,subprocess as s,zipfile
bt=sorted(glob.glob(os.environ['ANDROID_HOME']+'/build-tools/3[3-6]*'))[-1]
os.makedirs('/tmp/site/f',exist_ok=True); W='/tmp/site/'; C=int(open('t/code').read())
s.run(f"cd /tmp && openssl req -x509 -newkey rsa:2048 -nodes -keyout k -out c.pem -days 9 -subj /CN=throwaway && openssl pkcs8 -topk8 -nocrypt -in k -outform DER -out k.der"
 " && openssl req -x509 -newkey rsa:2048 -nodes -keyout tls.key -out tls.pem -days 30 -subj /CN=rudra24-boost.vercel.app -addext subjectAltName=DNS:rudra24-boost.vercel.app",shell=True,check=True)
def sign(b,out):
    open('/tmp/u.apk','wb').write(b); s.run([bt+'/zipalign','-f','4','/tmp/u.apk','/tmp/a.apk'],check=True)
    s.run([bt+'/apksigner','sign','--key','/tmp/k.der','--cert','/tmp/c.pem','--out',W+out,'/tmp/a.apk'],check=True)
def recode(src,a,b):
    zi=zipfile.ZipFile(src); o=io.BytesIO()
    with zipfile.ZipFile(o,'w') as zo:
        for i in zi.infolist():
            if re.match(r'META-INF/[^/]+\.(RSA|SF|MF)$',i.filename): continue
            d=zi.read(i)
            if i.filename=='AndroidManifest.xml' and a!=b:
                p=bytes.fromhex('08000010')+struct.pack('<I',a); assert d.count(p)==1; d=d.replace(p,p[:4]+struct.pack('<I',b))
            n=zipfile.ZipInfo(i.filename); n.compress_type=i.compress_type; zo.writestr(n,d)
    return o.getvalue()
sign(recode('live/Rudra24-Boost-2.7.apk',27,27),'old.apk'); sign(recode('t/new.apk',C,C),'new.apk'); sign(recode('t/new.apk',C,99),'next.apk')
for f,c in(('new',C),('next',99)):
    b=open(W+f+'.apk','rb').read(); json.dump(dict(versionCode=c,version='3.0.0',apk=f+'.apk',sha256=hashlib.sha256(b).hexdigest(),size=len(b),notesEn='Test',notesHi='Test'),open(f'{W}{f}.json','w'))
