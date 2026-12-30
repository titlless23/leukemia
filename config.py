import os
from dotenv import load_dotenv
load_dotenv()
TOKEN=os.getenv("DISCORD_TOKEN","").strip()
GUILD_ID=int(os.getenv("GUILD_ID","0") or 0)
DB_PATH=os.getenv("DATABASE_PATH","data/roster.sqlite3")
if not TOKEN: raise RuntimeError("Укажите DISCORD_TOKEN в .env")
EVENTS={"capt":"CAPT","vzm":"ВЗМ / ВЗЗ","mcl":"МСЛ"}
RANKS=["OWNER","DEP.OWN","HIGH","MAIN","FAMQ","TEST"]
TIERS=["TIER 1","TIER 2","TIER 3"]
