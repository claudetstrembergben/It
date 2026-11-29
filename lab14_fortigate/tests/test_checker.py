# Self-test for the grader. NOTE: contains a full solution (spoiler) - don't open before finishing the lab.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from check_fortigate import parse_forti, grade

FULL = '''
config system global
    set hostname "FW-LAB"
end
config system interface
    edit "port1"
        set vdom "root"
        set ip 10.0.0.5 255.255.255.0
        set allowaccess ping https ssh
        config ipv6
            set ip6-address ::/0
        end
    next
    edit "port2"
        set ip 192.168.1.1 255.255.255.0
        set allowaccess ping https ssh
    next
    edit "port3"
        set ip 192.168.2.1 255.255.255.0
        set allowaccess ping
    next
end
config firewall vip
    edit "WEB-DMZ"
        set extintf "port1"
        set portforward enable
        set extip 10.0.0.5
        set mappedip "192.168.2.10"
        set extport 80
        set mappedport 80
    next
end
config firewall policy
    edit 1
        set name "LAN-WAN"
        set srcintf "port2"
        set dstintf "port1"
        set action accept
        set srcaddr "all"
        set dstaddr "all"
        set schedule "always"
        set service "ALL"
        set logtraffic all
        set nat enable
    next
    edit 2
        set name "LAN-DMZ"
        set srcintf "port2"
        set dstintf "port3"
        set action accept
        set srcaddr "all"
        set dstaddr "all"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
    edit 3
        set name "WAN-WEB"
        set srcintf "port1"
        set dstintf "port3"
        set action accept
        set srcaddr "all"
        set dstaddr "WEB-DMZ"
        set schedule "always"
        set service "HTTP"
        set logtraffic all
    next
end
'''
BAD = FULL.replace('"FW-LAB"', '"FortiGate-VM64"') \
          .replace("set ip 192.168.2.1 255.255.255.0", "set ip 192.168.2.1 255.255.255.128") \
          .replace('set service "HTTP"', 'set service "ALL"') \
          .replace("set allowaccess ping https ssh\n        config ipv6", "set allowaccess ping http ssh\n        config ipv6") \
          .replace("set nat enable\n", "") \
          + '''
config firewall policy
    edit 9
        set name "OOPS-DMZ-LAN"
        set srcintf "port3"
        set dstintf "port2"
        set action accept
        set srcaddr "all"
        set dstaddr "all"
        set service "ALL"
    next
end
'''
def score(t): return sum(p for p, ok, *_ in grade(parse_forti(t), "port1", "port2", "port3") if ok)
def failed(t): return [x[2] for x in grade(parse_forti(t), "port1", "port2", "port3") if not x[1]]

assert score(FULL) == 100, failed(FULL)
b = score(BAD); print("bad score:", b); print("\n".join(failed(BAD)))
assert b < 70
for key in ("hostname", "DMZ", "NAT", "ALL", "HTTP", "ל-LAN"):
    assert any(key in f for f in failed(BAD)), key
print("OK")
