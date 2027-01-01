"""Diagnose: Wem gehören die Bytes, die Android unter der Kennung von Nyala zählt?"""
import re, subprocess, time
def adb(*a, t=60):
    try: return subprocess.run(['adb', *a], capture_output=True, timeout=t).stdout.decode('utf8', 'replace')
    except subprocess.TimeoutExpired: return ''
sh = lambda c, t=60: adb('shell', c, t=t)
def zahl():
    sh('cmd netstats force-update; dumpsys netstats --poll'); d = sh('dumpsys netstats detail', t=90); s, u = {}, None
    for z in d.split('Xt stats:')[-1].split('\n'):
        m = re.search(r'\buid=(-?\d+) set=(\w+) tag=(0x[0-9a-f]+)', z)
        if m: u = (int(m[1]), m[2], m[3])
        elif 'ident=' in z: u = None
        m = re.search(r'\brb=(\d+).*\btb=(\d+)', z)
        if m and u: a = s.setdefault(u, [0, 0]); a[0] += int(m[1]); a[1] += int(m[2])
    return s
def an(k):
    print('   root:', adb('root').strip()); time.sleep(4); adb('wait-for-device')
    print('   Werkzeuge:', sh('which tcpdump ss; id -u').split())
    sh('rm -f /data/local/tmp/n_*'); sh('logcat -G 16M')
    sh("nohup sh -c 'while true; do echo T $(date +%T); cat /proc/net/tcp /proc/net/tcp6 /proc/net/udp /proc/net/udp6 | grep -v local_address; sleep 1; done' > /data/local/tmp/n_sock 2>/dev/null &", 5)
    sh("nohup sh -c 'while true; do echo T $(date +%T); ss -tnpie; sleep 2; done' > /data/local/tmp/n_ss 2>&1 &", 5)
    sh("nohup tcpdump -i any -n -l 'udp port 53' > /data/local/tmp/n_dns 2>&1 &", 5)
def ip(h):
    a = h.split(':')[0]; b = bytes.fromhex(a); b = b''.join(b[i:i+4][::-1] for i in range(0, len(b), 4))
    import ipaddress; x = ipaddress.ip_address(b); return str(getattr(x, 'ipv4_mapped', None) or x) + ':' + str(int(h.split(':')[1], 16))
def bericht(was, k, vor):
    nach = zahl(); pk = {}
    for l in sh('cmd package list packages -U').split('\n'):
        m = re.match(r'package:(\S+) uid:(\d+)', l)
        if m: pk.setdefault(int(m[2]), m[1])
    d = {x: [nach[x][0] - vor.get(x, [0, 0])[0], nach[x][1] - vor.get(x, [0, 0])[1]] for x in nach}
    print(f'== {was}: Nyala', k, {x[1:]: v for x, v in d.items() if x[0] == k and sum(v)} or '0 Bytes')
    for x, v in sorted(d.items(), key=lambda y: -sum(y[1]))[:10]: print('      ', x, pk.get(x[0]), v)
    eig = {}
    for l in sh('cat /data/local/tmp/n_sock', 120).split('\n'):
        f = l.split()
        if len(f) > 8 and f[7] == str(k):
            try: eig[(ip(f[1]), ip(f[2]), f[3])] = eig.get((ip(f[1]), ip(f[2]), f[3]), 0) + 1
            except ValueError: pass
    print('   Verbindungen, die wirklich dem Programm gehören:', eig or 'keine')
    s = sh('cat /data/local/tmp/n_ss', 120); v = sorted(set(re.findall(r'(\S+:\d+)\s+(\S+:\d+)\s+users:\(\("([^"]+)"[^)]*\)\)[^\n]*?uid:(\d+)', s)))
    print('   ss, Programme mit Kennung', len(v)); [print('      ', x) for x in v if x[3] == str(k) or 'nyala' in x[2].lower()]
    n = re.findall(r'\? (\S+)\. \(', sh('cat /data/local/tmp/n_dns', 60)); print('   Namen:', sorted(set(n))[:60])
    l = sh("logcat -d", 90).split('\n'); print('   Protokoll:')
    for z in [z for z in l if re.search(r'etw16|nyala|10209|setThreadStatsUid|DownloadManager', z, re.I) and re.search(r'http|download|stats|network|traffic|update|gms|vending|webview|finsky|fetch|uid', z, re.I)][-40:]: print('      ', z[:260])
    return nach
if __name__ == '__main__':
    import sys
    aus = sys.argv[1] == 'aus'
    print(adb('install', '-r', 'Nyala-Test.apk', t=180).strip()); A = 'de.nyala.app.test'
    k = int(re.search(r'uid:(\d+)', sh(f'cmd package list packages -U {A}'))[1]); an(k)
    sh('svc wifi enable; svc data enable'); time.sleep(120)
    print('   Schriften bei Google vorher:', sh('ls -laR /data/data/com.google.android.gms/files/fonts').replace('\n', ' | ')[:900])
    sh('rm -rf /data/data/com.google.android.gms/files/fonts/*; am force-stop com.google.android.gms'); time.sleep(40)
    if aus: print('   ', sh(f'pm disable {A}/androidx.startup.InitializationProvider').strip())
    sh('logcat -c'); vor = zahl(); sh(f'am start -W -n {A}/de.nyala.app.MainActivity'); time.sleep(100)
    nach = zahl(); print('ERGEBNIS Anforderung', sys.argv[1], {x[1:]: [a - b for a, b in zip(v, vor.get(x, [0, 0]))] for x, v in nach.items() if x[0] == k} or '0 Bytes')
    print('   Nyala läuft als', sh(f'pidof {A}').strip(), '| Google:', sh('ps -A -o PID,NAME | grep gms').replace('\n', ' | '))
    for z in sh('logcat -d', 90).split('\n'):
        if 'tagSocket' in z and 'statsUid' in z or re.search(r'FontsProvider|FontProvider|Noto|FontDisk|FontsContract|EmojiCompat|ServeFont', z): print('      ', z[:300])
    print('   Schriften bei Google nachher:', sh('ls -laR /data/data/com.google.android.gms/files/fonts').replace('\n', ' | ')[:900])
