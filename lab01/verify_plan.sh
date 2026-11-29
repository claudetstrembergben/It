#!/bin/bash
# Simulates lab01 topology with Linux namespaces to verify the addressing plan.
set -e
N="A1 B1 C1 D1 R1 R2"
for n in $N; do ip netns del $n 2>/dev/null || true; ip netns add $n; ip netns exec $n ip link set lo up; done
link(){ # ns1 if1 ip1/len ns2 if2 ip2/len
  ip link add $2 netns $1 type veth peer name $5 netns $4
  ip -n $1 addr add $3 dev $2; ip -n $4 addr add $6 dev $5
  ip -n $1 link set $2 up; ip -n $4 link set $5 up; }
link R1 g0-0 192.168.10.1/26   A1 eth0 192.168.10.2/26
link R1 g0-1 192.168.10.65/27  B1 eth0 192.168.10.66/27
link R2 g0-0 192.168.10.97/28  C1 eth0 192.168.10.98/28
link R2 g0-1 192.168.10.113/29 D1 eth0 192.168.10.114/29
link R1 g0-2 192.168.10.121/30 R2 g0-2 192.168.10.122/30
for r in R1 R2; do ip netns exec $r sysctl -qw net.ipv4.ip_forward=1; done
ip -n A1 route add default via 192.168.10.1
ip -n B1 route add default via 192.168.10.65
ip -n C1 route add default via 192.168.10.97
ip -n D1 route add default via 192.168.10.113
ip -n R1 route add 192.168.10.96/28  via 192.168.10.122
ip -n R1 route add 192.168.10.112/29 via 192.168.10.122
ip -n R2 route add 192.168.10.0/26   via 192.168.10.121
ip -n R2 route add 192.168.10.64/27  via 192.168.10.121
fail=0
for s in "A1 192.168.10.66" "A1 192.168.10.98" "A1 192.168.10.114" "B1 192.168.10.98" "C1 192.168.10.114" "D1 192.168.10.2"; do
  set -- $s
  if ip netns exec $1 ping -c1 -W1 $2 >/dev/null 2>&1; then echo "OK   $1 -> $2"; else echo "FAIL $1 -> $2"; fail=1; fi
done
for n in $N; do ip netns del $n; done
exit $fail
