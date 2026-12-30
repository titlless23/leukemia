import discord
from sorting import split
def make_snapshot(guild,event,regs,rankmap,tiermap):
 out=[]
 for r in regs:
  m=guild.get_member(r["uid"])
  if m:
   out.append({"user_id":m.id,"username":str(m),"rank":next((x for x in ["OWNER","DEP.OWN","HIGH","MAIN","FAMQ","TEST"] if rankmap.get(x) in [z.id for z in m.roles]),None),
   "tier":next((x for x in ["TIER 1","TIER 2","TIER 3"] if tiermap.get(x) in [z.id for z in m.roles]),None),"registered_at":r["at"],"slot":r.get("slot", "main")})
 main,backup,waiting=split(out)
 return {"event":event,"total":len(regs),"main":main,"backup":backup,"waiting":waiting}
TIER_EMOJIS = {
 "TIER 1": "🥇",
 "TIER 2": "🥈",
 "TIER 3": "🥉",
 None: "❌",
}
RANK_EMOJIS = {
 "OWNER": "👑",
 "DEP.OWN": "😈",
 "HIGH": "🤍",
 "MAIN": "🔫",
 # FAMQ и TEST выше тиров в порядке приоритета, но без эмодзи.
}

# Ранги идут выше тиров: если у участника есть ранг, эмодзи тира не показывается.
# FAMQ и TEST также перекрывают тир, но сами не добавляют эмодзи.
def lines(entries,start=1):
 def format_entry(i,x):
  mention = f"{i}. <@{x['user_id']}>"
  rank = x.get("rank")
  if rank in ("FAMQ", "TEST"):
   return mention
  if rank in RANK_EMOJIS:
   return f"{mention} {RANK_EMOJIS[rank]}"
  tier_emoji = TIER_EMOJIS.get(x.get("tier"), "❌")
  return f"{mention} {tier_emoji}"
 return "\n".join(format_entry(i,x) for i,x in enumerate(entries,start)) or "—"

def preview(i,s,created):
 e=discord.Embed(title=f"📋 {s['event'].upper()} — список #{i}",color=discord.Color.gold())
 e.add_field(name=f"🥇 Основной ({len(s['main'])}/35)",value=lines(s["main"])[:1024],inline=False)
 e.add_field(name=f"🛡️ Запасной ({len(s['backup'])}/5)",value=lines(s["backup"],36)[:1024],inline=False)
 e.add_field(name="Всего регистраций",value=str(s["total"]),inline=True);e.add_field(name="Сформирован",value=created[:19]+" UTC",inline=True)
 return e
def finals(i,s,approver,when):
 out=[]
 for label,arr,start in [("🥇 ОСНОВНОЙ СОСТАВ",s["main"],1),("🛡️ ЗАПАСНОЙ СОСТАВ",s["backup"],36)]:
  chunks=[];cur=[]
  for line in (lines(arr,start).splitlines() if arr else ["—"]):
   if len("\n".join(cur+[line]))>950:chunks.append("\n".join(cur));cur=[line]
   else:cur.append(line)
  if cur:chunks.append("\n".join(cur))
  for n,chunk in enumerate(chunks):
   e=discord.Embed(title=f"🏆 {s['event'].upper()} — УТВЕРЖДЁННЫЙ СОСТАВ",description=f"**{label}**\n{chunk}",color=discord.Color.green());e.set_footer(text=f"Список #{i} • Утвердил ID {approver} • {when[:19]} UTC");out.append(e)
 e=discord.Embed(title="📊 Итог",color=discord.Color.green())
 e.add_field(name="Регистраций",value=str(s["total"]));e.add_field(name="Основной",value=f"{len(s['main'])}/35");e.add_field(name="Запасной",value=f"{len(s['backup'])}/5");e.add_field(name="Утвердил",value=f"<@{approver}>");e.add_field(name="Статус",value="✅ Утверждено");out.append(e)
 return out
