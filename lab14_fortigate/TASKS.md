# משימות: FortiGate Firewall בסיסי

**אסור לפתוח `tests/` לפני שסיימת. יש שם פתרון.**

טופולוגיה: port1=WAN, port2=LAN, port3=DMZ. (אפשר לשנות עם `--wan/--lan/--dmz`.)

| # | משימה | נק' |
|---|---|---|
| 1 | שם המכשיר: `FW-LAB` | 8 |
| 2 | LAN = `192.168.1.1/24`, DMZ = `192.168.2.1/24`, ול-WAN כתובת תקפה | 15 |
| 3 | לקוח LAN יוצא לאינטרנט (Allow LAN→WAN עם NAT) | 15 |
| 4 | לקוח LAN מגיע לשרת DMZ | 10 |
| 5 | **DMZ לא יכול להגיע ל-LAN בשום צורה** | 15 |
| 6 | שרת ה-Web ב-DMZ (`192.168.2.10`) נגיש מבחוץ בפורט 80 בלבד (VIP + מדיניות) | 17 |
| 7 | כל מדיניות Allow רושמת לוג מלא | 10 |
| 8 | אבטחה: ב-WAN אין ניהול HTTP/Telnet, ואין מדיניות "הכול לכול" מה-WAN | 10 |

## בדיקה
```
python3 check_fortigate.py --live --host <IP של port1> --user admin --password <סיסמה> \
   --lan-host 192.168.1.10 --dmz-host 192.168.2.10
```
או מצב לא מקוון: הדבק את הפלט של `show system global`, `show system interface`, `show firewall policy`, `show firewall vip` לקובץ והרץ `--offline fg.txt`.

הסקריפט נותן רמז לכל ❌ אבל לא מתקן. **ציון 100 = סיימת.**

## בדיקות ידניות (חובה, הסקריפט לא יכול לעשות אותן)
1. מהלקוח: `ping 8.8.8.8`, `curl http://192.168.2.10`
2. משרת ה-DMZ: `ping 192.168.1.10` צריך להיכשל
3. מחוץ ל-FortiGate: `curl http://<IP של port1>` מגיע לשרת
4. ב-GUI: Log & Report → Forward Traffic, ומצא איזו מדיניות תפסה כל חיבור

## שבור ותקן
שנה את סדר המדיניות, כבה NAT, הוסף Deny עם לוג מעל Allow. אבחן מה השתנה, ותקן.
