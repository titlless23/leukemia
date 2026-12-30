import os,json,aiosqlite
from datetime import datetime,timezone
class DB:
 def __init__(self,path): self.path=path
 async def init(self):
  os.makedirs(os.path.dirname(self.path) or ".",exist_ok=True)
  async with aiosqlite.connect(self.path) as d:
   await d.executescript("""
   CREATE TABLE IF NOT EXISTS settings(gid INTEGER,k TEXT,v TEXT,PRIMARY KEY(gid,k));
   CREATE TABLE IF NOT EXISTS regs(id INTEGER PRIMARY KEY,gid INTEGER,event TEXT,uid INTEGER,username TEXT,at TEXT,status TEXT DEFAULT 'registered',slot TEXT NOT NULL DEFAULT 'main',UNIQUE(gid,event,uid));
   CREATE TABLE IF NOT EXISTS lists(id INTEGER PRIMARY KEY,gid INTEGER,event TEXT,snapshot TEXT,status TEXT,created TEXT,creator INTEGER,channel INTEGER,message INTEGER,approver INTEGER,approved TEXT,reason TEXT,published TEXT);
   CREATE TABLE IF NOT EXISTS notices(list_id INTEGER,uid INTEGER,kind TEXT,status TEXT,detail TEXT,PRIMARY KEY(list_id,uid,kind));
   CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,gid INTEGER,actor INTEGER,action TEXT,detail TEXT,at TEXT);
   """)
   # Миграция существующей базы: старые регистрации остаются в основном списке.
   c=await d.execute("PRAGMA table_info(regs)")
   cols={row[1] for row in await c.fetchall()}
   if "slot" not in cols:
    await d.execute("ALTER TABLE regs ADD COLUMN slot TEXT NOT NULL DEFAULT 'main'")
   await d.commit()
 async def setting(self,g,k):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("SELECT v FROM settings WHERE gid=? AND k=?",(g,k)); r=await c.fetchone(); return r[0] if r else None
 async def set(self,g,k,v):
  async with aiosqlite.connect(self.path) as d:
   await d.execute("INSERT INTO settings VALUES(?,?,?) ON CONFLICT(gid,k) DO UPDATE SET v=excluded.v",(g,k,str(v))); await d.commit()
 async def prefix(self,g,p):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("SELECT k,v FROM settings WHERE gid=? AND k LIKE ?",(g,p+"%")); return dict(await c.fetchall())
 async def register(self,g,e,u,name,slot="main"):
  async with aiosqlite.connect(self.path) as d:
   try:
    await d.execute("INSERT INTO regs(gid,event,uid,username,at,slot) VALUES(?,?,?,?,?,?)",(g,e,u,name,datetime.now(timezone.utc).isoformat(),slot))
    await d.commit(); return True
   except aiosqlite.IntegrityError:return False
 async def set_slot(self,g,e,u,slot):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("UPDATE regs SET slot=? WHERE gid=? AND event=? AND uid=? AND status='registered'",(slot,g,e,u))
   await d.commit(); return c.rowcount
 async def registration(self,g,e,u):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("SELECT slot FROM regs WHERE gid=? AND event=? AND uid=? AND status='registered'",(g,e,u))
   return await c.fetchone()
 async def registrations(self,g,e):
  async with aiosqlite.connect(self.path) as d:
   d.row_factory=aiosqlite.Row;c=await d.execute("SELECT * FROM regs WHERE gid=? AND event=? AND status='registered' ORDER BY at",(g,e));return [dict(x) for x in await c.fetchall()]
 async def clear_registrations(self,g,e):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("DELETE FROM regs WHERE gid=? AND event=?",(g,e));await d.commit();return c.rowcount
 async def remove(self,g,e,u):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("DELETE FROM regs WHERE gid=? AND event=? AND uid=?",(g,e,u));await d.commit();return c.rowcount
 async def create_list(self,g,e,snap,creator):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("INSERT INTO lists(gid,event,snapshot,status,created,creator) VALUES(?,?,?,'pending',?,?)",(g,e,json.dumps(snap),datetime.now(timezone.utc).isoformat(),creator));await d.commit();return c.lastrowid
 async def get_list(self,i):
  async with aiosqlite.connect(self.path) as d:
   d.row_factory=aiosqlite.Row;c=await d.execute("SELECT * FROM lists WHERE id=?",(i,));r=await c.fetchone()
   if not r:return None
   x=dict(r);x["snapshot"]=json.loads(x["snapshot"]);return x
 async def set_list_message(self,i,c,m):
  async with aiosqlite.connect(self.path) as d:await d.execute("UPDATE lists SET channel=?,message=? WHERE id=?",(c,m,i));await d.commit()
 async def update_snapshot(self,i,s):
  async with aiosqlite.connect(self.path) as d:await d.execute("UPDATE lists SET snapshot=? WHERE id=? AND status='pending'",(json.dumps(s),i));await d.commit()
 async def decide(self,i,status,uid,reason=None):
  async with aiosqlite.connect(self.path) as d:
   c=await d.execute("UPDATE lists SET status=?,approver=?,approved=?,reason=? WHERE id=? AND status='pending'",(status,uid,datetime.now(timezone.utc).isoformat(),reason,i));await d.commit();return c.rowcount==1
 async def pending(self):
  async with aiosqlite.connect(self.path) as d:
   d.row_factory=aiosqlite.Row;c=await d.execute("SELECT * FROM lists WHERE status='pending'");out=[]
   for r in await c.fetchall():
    x=dict(r);x["snapshot"]=json.loads(x["snapshot"]);out.append(x)
   return out
 async def notice(self,l,u,k,s,detail=""):
  async with aiosqlite.connect(self.path) as d:
   try:await d.execute("INSERT INTO notices VALUES(?,?,?,?,?)",(l,u,k,s,detail));await d.commit();return True
   except aiosqlite.IntegrityError:return False
 async def log(self,g,a,act,detail=""):
  async with aiosqlite.connect(self.path) as d:await d.execute("INSERT INTO audit(gid,actor,action,detail,at) VALUES(?,?,?,?,?)",(g,a,act,detail,datetime.now(timezone.utc).isoformat()));await d.commit()
