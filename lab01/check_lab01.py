#!/usr/bin/env python3
"""Checker for lab01 (VLSM). Two modes:

  Live (GNS3/EVE-NG, needs: pip install netmiko):
    python3 check_lab01.py --live --r1 127.0.0.1:5000 --r2 127.0.0.1:5001
    (host:port = the telnet console of each router; add --user/--password
     if you configured login, otherwise leave empty)

  Offline (also works with Packet Tracer): paste outputs into R1.txt / R2.txt
  (show running-config, then show ip interface brief, then show ip route):
    python3 check_lab01.py --offline R1.txt R2.txt
"""
import argparse, ipaddress, re, sys

EXPECTED = {
    "R1": {
        "ifaces": {"GigabitEthernet0/0": "192.168.10.1/26",
                   "GigabitEthernet0/1": "192.168.10.65/27",
                   "GigabitEthernet0/2": "192.168.10.121/30"},
        "routes": {"192.168.10.96/28": "192.168.10.122",
                   "192.168.10.112/29": "192.168.10.122"},
        "pings": [("GigabitEthernet0/0", "192.168.10.97"),
                  ("GigabitEthernet0/0", "192.168.10.113"),
                  ("GigabitEthernet0/1", "192.168.10.122")],
    },
    "R2": {
        "ifaces": {"GigabitEthernet0/0": "192.168.10.97/28",
                   "GigabitEthernet0/1": "192.168.10.113/29",
                   "GigabitEthernet0/2": "192.168.10.122/30"},
        "routes": {"192.168.10.0/26": "192.168.10.121",
                   "192.168.10.64/27": "192.168.10.121"},
        "pings": [("GigabitEthernet0/0", "192.168.10.1"),
                  ("GigabitEthernet0/1", "192.168.10.65"),
                  ("GigabitEthernet0/0", "192.168.10.121")],
    },
}

def norm_if(name):
    name = name.strip()
    m = re.match(r"(?i)^(gi|gig|gigabitethernet)\s*([\d/]+)$", name)
    return f"GigabitEthernet{m.group(2)}" if m else name

def parse_run(text):
    """interface -> 'ip/prefixlen' from show running-config."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^interface (\S+)", line)
        if m:
            cur = norm_if(m.group(1)); continue
        m = re.match(r"^\s+ip address (\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+)", line)
        if m and cur:
            out[cur] = str(ipaddress.ip_interface(f"{m.group(1)}/{m.group(2)}"))
        elif line.startswith("!"):
            cur = None
    return out

def parse_brief(text):
    """interface -> (status, protocol) from show ip interface brief."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^(\S+)\s+\S+\s+\w+\s+\w+\s+(up|down|administratively down)\s+(up|down)\s*$", line)
        if m:
            out[norm_if(m.group(1))] = (m.group(2), m.group(3))
    return out

def parse_routes(text):
    """prefix -> next hop for static routes in show ip route."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^S\S*\s+(\d+\.\d+\.\d+\.\d+/\d+)\s+\[\d+/\d+\]\s+via\s+(\d+\.\d+\.\d+\.\d+)", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out

def split_offline(text):
    """Split a pasted file into run-config / brief / route sections."""
    run = re.search(r"(?s)(Building configuration.*?|version .*?)(?=Interface\s+IP-Address|Codes:|\Z)", text)
    brief = re.search(r"(?s)(Interface\s+IP-Address.*?)(?=Codes:|\Z)", text)
    route = re.search(r"(?s)(Codes:.*)", text)
    return (run.group(1) if run else text, brief.group(1) if brief else "", route.group(1) if route else "")

def check_router(name, run, brief, route, ping_fn=None):
    exp, res = EXPECTED[name], []
    ok = lambda cond, msg, hint="": res.append((cond, msg, hint))
    ifs, br, rt = parse_run(run), parse_brief(brief), parse_routes(route)
    for ifn, want in exp["ifaces"].items():
        got = ifs.get(ifn)
        ok(got == want, f"{name} {ifn} = {want}",
           f"נמצא: {got or 'לא מוגדר IP'}" if got != want else "")
        st = br.get(ifn)
        if brief:
            ok(st == ("up", "up"), f"{name} {ifn} במצב up/up",
               f"נמצא: {'/'.join(st) if st else 'לא נמצא'} (בדוק no shutdown וכבל)" if st != ("up", "up") else "")
    for pfx, nh in exp["routes"].items():
        got = rt.get(pfx)
        ok(got == nh, f"{name} נתיב סטטי {pfx} via {nh}",
           f"נמצא: {'via ' + got if got else 'חסר נתיב'}" if got != nh else "")
    if ping_fn:
        for src, dst in exp["pings"]:
            r = ping_fn(src, dst)
            ok(r, f"{name} ping {dst} (מקור {src})", "נכשל - בדוק ניתוב/ממשקים" if not r else "")
    return res

def report(results):
    bad = 0
    for cond, msg, hint in results:
        print(("✅ " if cond else "❌ ") + msg + (f"   <- {hint}" if hint and not cond else ""))
        bad += not cond
    print(f"\n{len(results) - bad}/{len(results)} בדיקות עברו")
    return bad

def live(args):
    from netmiko import ConnectHandler
    results = []
    for name, target in (("R1", args.r1), ("R2", args.r2)):
        host, _, port = target.partition(":")
        dev = ConnectHandler(device_type="cisco_ios_telnet", host=host, port=int(port or 23),
                             username=args.user, password=args.password, secret=args.password)
        if args.password: dev.enable()
        def ping(src, dst):
            o = dev.send_command(f"ping {dst} source {src} repeat 3", read_timeout=30)
            return "Success rate is 100 percent" in o or re.search(r"Success rate is [1-9]\d* percent", o) is not None
        results += check_router(name, dev.send_command("show running-config"),
                                dev.send_command("show ip interface brief"),
                                dev.send_command("show ip route"), ping)
        dev.disconnect()
    return report(results)

def offline(args):
    results = []
    for name, path in (("R1", args.files[0]), ("R2", args.files[1])):
        run, brief, route = split_offline(open(path, encoding="utf-8").read())
        results += check_router(name, run, brief, route)
    print("(מצב לא מקוון: בדיקות ping לא נכללות - הרץ אותן ידנית)\n")
    return report(results)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--live", action="store_true")
    p.add_argument("--r1"); p.add_argument("--r2")
    p.add_argument("--user", default=""); p.add_argument("--password", default="")
    p.add_argument("--offline", dest="files", nargs=2, metavar=("R1.txt", "R2.txt"))
    a = p.parse_args()
    if a.live and a.r1 and a.r2: sys.exit(1 if live(a) else 0)
    elif a.files: sys.exit(1 if offline(a) else 0)
    else: p.print_help(); sys.exit(2)
