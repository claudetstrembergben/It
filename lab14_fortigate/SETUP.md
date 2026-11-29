# התקנה: מעבדת FortiGate

## להוריד
1. **FortiGate-VM (Evaluation)** - מחשבון בחינם באתר Fortinet (Support/FortiCloud). בדוק באתר מה כוללת גרסת ה-Eval כיום.
   בחר את הקובץ שמתאים להיפרוייזר שלך (VMware / Hyper-V / KVM).
2. **היפרוייזר:** VMware Workstation Player הוא הכי חלק. VirtualBox לפעמים עובד עם קובץ ה-VMware, אבל לא מובטח.
3. **שתי מכונות לינוקס קלות** (Ubuntu Server): אחת כלקוח ב-LAN ואחת כשרת Web (nginx) ב-DMZ.
4. **Python 3** + `pip install netmiko` (רק למצב חי).

## רשתות בהיפרוייזר (3 כרטיסי רשת ל-FortiGate)
| ממשק | רשת בהיפרוייזר |
|---|---|
| port1 (WAN) | NAT או Bridged |
| port2 (LAN) | רשת פנימית 1 (Host-only/Internal) |
| port3 (DMZ) | רשת פנימית 2 |

הלקוח מחובר לרשת פנימית 1, והשרת לרשת פנימית 2.

## כניסה ראשונה
משתמש `admin`, סיסמה ריקה. המערכת תבקש להגדיר סיסמה. את ה-IP של port1 תראה עם `get system interface physical`.
