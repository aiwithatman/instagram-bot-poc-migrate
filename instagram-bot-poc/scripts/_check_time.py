import sys; sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from datetime import datetime, timezone, timedelta
IST = timezone(timedelta(hours=5, minutes=30))
now = datetime.now(IST)
print(f"Current IST: {now.strftime('%H:%M')}")
print(f"Date: {now.strftime('%Y-%m-%d')}")
print(f"Next slot: ", end="")
h = now.hour
if h < 8: print("08:00 morning")
elif h < 12: print("12:00 afternoon")
elif h < 17: print("17:00 evening")
elif h < 21: print("21:00 late")
else: print("Tomorrow 08:00 morning")
