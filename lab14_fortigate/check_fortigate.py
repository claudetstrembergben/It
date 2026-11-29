#!/usr/bin/env python3
"""Automatic grader for lab14 (FortiGate basic firewall). Score out of 100.

Live (needs: pip install netmiko):
  python3 check_fortigate.py --live --host 192.168.56.10 --user admin --password YOURPASS \
      --wan port1 --lan port2 --dmz port3

Offline (paste the output of these 4 commands into one file):
  show system global / show system interface / show firewall policy / show firewall vip
  python3 check_fortigate.py --offline fg.txt --wan port1 --lan port2 --dmz port3
"""
import argparse, ipaddress, re, shlex, sys

def parse_forti(text):
    """Parse FortiOS 'show' output -> {section: {edit_name: {key: [values]}}}.
    'set' lines outside an 'edit' are stored under the name ''."""
    sections, path, depth, edit = {}, None, 0, None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("config "):
            if depth == 0:
                path = line[7:].strip()
                sections.setdefault(path, {})
                edit = None
            depth += 1
            continue
        if depth == 0:
            continue
        if line == "end":
            depth -= 1
            if depth == 0:
                path, edit = None, None
            continue
        if depth > 1:          # ignore nested sub-tables (ipv6, secondaryip, ...)
            continue
        try:
            parts = shlex.split(line)
        except ValueError:
            parts = line.split()
        if line.startswith("edit "):
            edit = parts[1]
            sections[path].setdefault(edit, {})
        elif line == "next":
            edit = None
        elif line.startswith("set ") and len(parts) >= 2:
            sections[path].setdefault(edit if edit is not None else "", {})[parts[1]] = parts[2:]
    return sections

def get_ip(cfg, port):
    e = cfg.get("system interface", {}).get(port, {})
    ip = e.get("ip")
    if ip and len(ip) >= 2:
        try:
            return ipaddress.ip_interface(f"{ip[0]}/{ip[1]}")
        except ValueError:
            return None
    return None

def policies(cfg):
    """Enabled policies with defaults applied (as 'show' hides default values)."""
    out = []
    for pid, p in cfg.get("firewall policy", {}).items():
        if p.get("status") == ["disable"]:
            continue
        out.append({
            "id": pid, "name": " ".join(p.get("name", [pid])),
            "src": p.get("srcintf", []), "dst": p.get("dstintf", []),
            "action": (p.get("action") or ["deny"])[0],
            "dstaddr": p.get("dstaddr", []), "srcaddr": p.get("srcaddr", []),
            "service": p.get("service", []),
            "nat": p.get("nat") == ["enable"],
            "log": (p.get("logtraffic") or ["utm"])[0],
        })
    return out

def accepts(cfg, src, dst):
    return [p for p in policies(cfg) if p["action"] == "accept" and src in p["src"] and dst in p["dst"]]

def grade(cfg, wan, lan, dmz):
    R = []   # (points, ok, title, hint)
    add = lambda pts, ok, title, hint: R.append((pts, bool(ok), title, hint))
    pol = policies(cfg)
    acc = [p for p in pol if p["action"] == "accept"]

    host = (cfg.get("system global", {}).get("", {}).get("hostname") or [""])[0]
    add(8, host.lower() == "fw-lab", "שם המכשיר (hostname) הוא FW-LAB",
        f"כרגע: '{host or 'לא הוגדר'}'. חפש system global")

    for port, want, title in ((lan, "192.168.1.1/24", "LAN"), (dmz, "192.168.2.1/24", "DMZ")):
        ip = get_ip(cfg, port)
        add(5, ip is not None and str(ip) == want, f"ממשק {title} ({port}) = {want}",
            f"כרגע: {ip or 'אין IP'}")
    wip = get_ip(cfg, wan)
    add(5, wip is not None and str(wip.ip) != "0.0.0.0", f"ממשק WAN ({wan}) מוגדר עם כתובת IP",
        "חסרה כתובת IP (סטטית או DHCP שכבר קיבל)")

    lw = accepts(cfg, lan, wan)
    add(8, lw, "יש מדיניות Allow מ-LAN ל-WAN", "לא נמצאה מדיניות מתאימה (בדוק כיוון ו-action)")
    add(7, any(p["nat"] for p in lw), "במדיניות LAN→WAN מופעל NAT", "בלי NAT הכתובות הפנימיות לא ייצאו לאינטרנט")

    add(10, accepts(cfg, lan, dmz), "יש מדיניות Allow מ-LAN ל-DMZ", "לא נמצאה מדיניות מתאימה")
    bad = accepts(cfg, dmz, lan)
    add(15, not bad, "אין שום מדיניות Allow מ-DMZ ל-LAN",
        "נמצאה מדיניות שמאפשרת DMZ→LAN: " + ", ".join(p["name"] for p in bad))

    vips = {n: v for n, v in cfg.get("firewall vip", {}).items()
            if (v.get("mappedip") or [""])[0].strip('"') == "192.168.2.10"}
    good_vip = [n for n, v in vips.items()
                if v.get("extintf") == [wan] and v.get("portforward") == ["enable"]
                and v.get("extport") == ["80"] and v.get("mappedport") == ["80"]]
    add(7, good_vip, "VIP: פורט 80 מה-WAN אל 192.168.2.10 פורט 80 (Port Forward)",
        "בדוק mappedip, extintf, portforward, extport, mappedport" if vips else "לא נמצא VIP לשרת 192.168.2.10")
    wd = [p for p in accepts(cfg, wan, dmz) if any(v in p["dstaddr"] for v in good_vip)]
    add(5, wd, "יש מדיניות Allow מ-WAN ל-DMZ שמשתמשת ב-VIP כיעד", "המדיניות צריכה להפנות ל-VIP כ-destination")
    add(5, wd and all("ALL" not in p["service"] and p["service"] for p in wd),
        "המדיניות מאפשרת רק שירות Web ולא ALL", "מאפשר יותר מדי? הגבל לשירות הנדרש בלבד")

    nolog = [p["name"] for p in acc if p["log"] != "all"]
    add(10, acc and not nolog, "בכל מדיניות Allow מוגדר לוג של כל התעבורה",
        "חסר לוג מלא ב: " + ", ".join(nolog))

    wa = (cfg.get("system interface", {}).get(wan, {}).get("allowaccess") or [])
    add(5, not ({"http", "telnet"} & set(wa)), "בממשק ה-WAN אין גישת ניהול HTTP/Telnet לא מוצפנת",
        f"כרגע מותר: {' '.join(wa) or 'כלום'}")
    anyany = [p["name"] for p in acc if wan in p["src"] and "all" in p["dstaddr"] and "ALL" in p["service"]]
    add(5, not anyany, "אין מדיניות 'הכול לכול' שנכנסת מה-WAN",
        "מדיניות מסוכנת מה-WAN: " + ", ".join(anyany))
    return R

def report(R):
    score = sum(p for p, ok, *_ in R if ok)
    for pts, ok, title, hint in R:
        print(("✅ " if ok else "❌ ") + f"[{pts:>2}] " + title + (f"\n      <- {hint}" if not ok and hint else ""))
    print(f"\nציון: {score}/100" + ("  🎉 עברת!" if score == 100 else ""))
    return score

def live(a):
    from netmiko import ConnectHandler
    dev = ConnectHandler(device_type="fortinet", host=a.host, port=a.port, username=a.user, password=a.password)
    text = "\n".join(dev.send_command(c) for c in
                     ("show system global", "show system interface", "show firewall policy", "show firewall vip"))
    for tag, ip in (("LAN", a.lan_host), ("DMZ", a.dmz_host)):
        if ip:
            o = dev.send_command(f"execute ping {ip}", read_timeout=30)
            print(f"(מידע) ping מה-FortiGate אל {tag} {ip}: " + ("עובד" if "bytes from" in o else "לא ענה"))
    dev.disconnect()
    return text

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--live", action="store_true"); p.add_argument("--offline")
    p.add_argument("--host"); p.add_argument("--port", type=int, default=22)
    p.add_argument("--user", default="admin"); p.add_argument("--password", default="")
    p.add_argument("--wan", default="port1"); p.add_argument("--lan", default="port2"); p.add_argument("--dmz", default="port3")
    p.add_argument("--lan-host"); p.add_argument("--dmz-host")
    a = p.parse_args()
    if a.live and a.host: text = live(a)
    elif a.offline: text = open(a.offline, encoding="utf-8").read()
    else: p.print_help(); sys.exit(2)
    sys.exit(0 if report(grade(parse_forti(text), a.wan, a.lan, a.dmz)) == 100 else 1)
