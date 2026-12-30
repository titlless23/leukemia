import asyncio,logging,discord
from discord.ext import commands
from discord import app_commands
from config import *
from database import DB
from rosters import make_snapshot,preview
from views import ApprovalView
logging.basicConfig(level=logging.INFO)
intents=discord.Intents.default();intents.guilds=True;intents.members=True
class RosterBot(commands.Bot):
 def __init__(self):super().__init__(command_prefix="!",intents=intents);self.db=DB(DB_PATH)
 async def setup_hook(self):
  await self.db.init()
  for x in await self.db.pending():
   if x["message"]:self.add_view(ApprovalView(self,x["id"]),message_id=x["message"])
  if GUILD_ID:
   g=discord.Object(id=GUILD_ID);self.tree.copy_global_to(guild=g);await self.tree.sync(guild=g)
  else:await self.tree.sync()
 async def on_ready(self):logging.info("Bot ready: %s",self.user)
 async def rolemap(self,g,p):
  d=await self.db.prefix(g.id,p);return {k.split(":",1)[1]:int(v) for k,v in d.items()}
 async def can_approve(self,g,u):
  if u.guild_permissions.administrator:return True
  ids=await self.db.setting(g.id,"approval_roles")
  if ids:return any(r.id in {int(x) for x in ids.split(",")} for r in u.roles)
  rm=await self.rolemap(g,"rank");allow={rm[x] for x in ("OWNER","DEP.OWN","HIGH") if x in rm}
  c=await self.db.setting(g.id,"coller_role")
  if c:allow.add(int(c))
  return any(r.id in allow for r in u.roles)
 async def snapshot(self,g,e):
  return make_snapshot(g,e,await self.db.registrations(g.id,e),await self.rolemap(g,"rank"),await self.rolemap(g,"tier"))
 async def log_channel(self,g,msg):
  cid=await self.db.setting(g.id,"log_channel");ch=g.get_channel(int(cid)) if cid else None
  if ch:
   try:await ch.send(msg,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False))
   except discord.HTTPException:logging.exception("Log error")
 async def disable_list(self,lid):
  x=await self.db.get_list(lid)
  try:ch=self.get_channel(x["channel"]);m=await ch.fetch_message(x["message"]);await m.edit(view=None)
  except Exception:pass
 async def refresh_live_list(self,g,event):
  raw=await self.db.setting(g.id,"live_list:"+event)
  if not raw:return False
  x=await self.db.get_list(int(raw))
  if not x or x["status"]!="pending":return False
  snap=await self.snapshot(g,event)
  await self.db.update_snapshot(x["id"],snap)
  x=await self.db.get_list(x["id"])
  ch=g.get_channel(x["channel"]) if x.get("channel") else None
  if not isinstance(ch,discord.TextChannel):return False
  view=ApprovalView(self,x["id"])
  try:
   msg=await ch.fetch_message(x["message"])
   await msg.edit(embed=preview(x["id"],snap,x["created"]),view=view,allowed_mentions=discord.AllowedMentions.none())
  except discord.NotFound:
   msg=await ch.send(embed=preview(x["id"],snap,x["created"]),view=view,allowed_mentions=discord.AllowedMentions.none())
   await self.db.set_list_message(x["id"],ch.id,msg.id)
  return True
 async def create_live_list(self,g,event,creator):
  raw=await self.db.setting(g.id,"live_list:"+event)
  if raw:
   old=await self.db.get_list(int(raw))
   if old and old["status"]=="pending" and old.get("message"):
    await self.refresh_live_list(g,event)
    return old["id"]
  key={"capt":"channel_capt","vzm":"channel_vzm","mcl":"channel_mcl"}[event]
  cid=await self.db.setting(g.id,key)
  ch=g.get_channel(int(cid)) if cid else None
  if not isinstance(ch,discord.TextChannel):return None
  snap=await self.snapshot(g,event)
  lid=await self.db.create_list(g.id,event,snap,creator)
  x=await self.db.get_list(lid)
  view=ApprovalView(self,lid)
  msg=await ch.send(embed=preview(lid,snap,x["created"]),view=view,allowed_mentions=discord.AllowedMentions.none())
  await self.db.set_list_message(lid,ch.id,msg.id)
  await self.db.set(g.id,"live_list:"+event,lid)
  self.add_view(ApprovalView(self,lid),message_id=msg.id)
  return lid
bot=RosterBot()
def admin():return app_commands.default_permissions(administrator=True)
async def register(i,event):
 if not i.guild:return await i.response.send_message("Только на сервере.",ephemeral=True)
 allowed=await bot.db.setting(i.guild.id,"registration_roles")
 if allowed and not any(r.id in {int(x) for x in allowed.split(",")} for r in i.user.roles):return await i.response.send_message("Нет роли для регистрации.",ephemeral=True)
 if await bot.db.setting(i.guild.id,"closed:"+event)=="1":return await i.response.send_message("Регистрация закрыта.",ephemeral=True)
 ok=await bot.db.register(i.guild.id,event,i.user.id,str(i.user))
 if not ok:return await i.response.send_message("Вы уже зарегистрированы.",ephemeral=True)
 await bot.db.log(i.guild.id,i.user.id,"register",event)
 try:
  refreshed=await bot.refresh_live_list(i.guild,event)
  if not refreshed:
   await bot.create_live_list(i.guild,event,i.user.id)
 except discord.HTTPException:logging.exception("Не удалось обновить/создать живой список")
 await i.response.send_message(f"Вы зарегистрированы на **{EVENTS[event]}**.",ephemeral=True)
@bot.tree.command(name="capt",description="Регистрация на CAPT")
async def capt(i):await register(i,"capt")
@bot.tree.command(name="vzm",description="Регистрация на ВЗМ / ВЗЗ")
async def vzm(i):await register(i,"vzm")
@bot.tree.command(name="mcl",description="Регистрация на МСЛ")
async def mcl(i):await register(i,"mcl")
@bot.tree.command(name="set_rank_role",description="Назначить роль ранга")
@admin()
@app_commands.choices(rank=[app_commands.Choice(name=x,value=x) for x in RANKS])
async def set_rank_role(i,rank:app_commands.Choice[str],role:discord.Role):
 await bot.db.set(i.guild_id,"rank:"+rank.value,role.id);await i.response.send_message(f"{rank.value}: {role.mention}",ephemeral=True)
@bot.tree.command(name="set_tier_role",description="Назначить роль тира")
@admin()
@app_commands.choices(tier=[app_commands.Choice(name=x,value=x) for x in TIERS])
async def set_tier_role(i,tier:app_commands.Choice[str],role:discord.Role):
 await bot.db.set(i.guild_id,"tier:"+tier.value,role.id);await i.response.send_message(f"{tier.value}: {role.mention}",ephemeral=True)
@bot.tree.command(name="set_coller_role",description="Назначить роль COLLER")
@admin()
async def set_coller_role(i,role:discord.Role):
 await bot.db.set(i.guild_id,"coller_role",role.id);await i.response.send_message(f"COLLER: {role.mention}",ephemeral=True)
@bot.tree.command(name="set_approval_roles",description="Указать ID ролей утверждения через запятую")
@admin()
async def set_approval_roles(i,role_ids:str):
 try:
  ids=[int(x.strip()) for x in role_ids.split(",") if x.strip()]
  if not ids or any(i.guild.get_role(x) is None for x in ids):raise ValueError
  await bot.db.set(i.guild_id,"approval_roles",",".join(map(str,ids)));await i.response.send_message("Роли утверждения сохранены.",ephemeral=True)
 except ValueError:await i.response.send_message("Неверные ID ролей.",ephemeral=True)
@bot.tree.command(name="set_registration_role",description="Роли, которым разрешена регистрация")
@admin()
async def set_registration_role(i,role_ids:str):
 try:
  ids=[int(x.strip()) for x in role_ids.split(",") if x.strip()]
  if not ids or any(i.guild.get_role(x) is None for x in ids):raise ValueError
  await bot.db.set(i.guild_id,"registration_roles",",".join(map(str,ids)));await i.response.send_message("Роли регистрации сохранены.",ephemeral=True)
 except ValueError:await i.response.send_message("Неверные ID ролей.",ephemeral=True)
async def channel_setting(i,key,ch):
 await bot.db.set(i.guild_id,key,ch.id);await i.response.send_message(f"Сохранено: {ch.mention}",ephemeral=True)
@bot.tree.command(name="set_capt_channel",description="Канал CAPT")
@admin()
async def set_capt_channel(i,channel:discord.TextChannel):await channel_setting(i,"channel_capt",channel)
@bot.tree.command(name="set_vzm_channel",description="Канал ВЗМ")
@admin()
async def set_vzm_channel(i,channel:discord.TextChannel):await channel_setting(i,"channel_vzm",channel)
@bot.tree.command(name="set_mcl_channel",description="Канал МСЛ")
@admin()
async def set_mcl_channel(i,channel:discord.TextChannel):await channel_setting(i,"channel_mcl",channel)
@bot.tree.command(name="set_log_channel",description="Канал логов")
@admin()
async def set_log_channel(i,channel:discord.TextChannel):await channel_setting(i,"log_channel",channel)
@bot.tree.command(name="open_registration",description="Открыть регистрацию")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def open_registration(i,event:app_commands.Choice[str]):
 e=event.value
 key={"capt":"channel_capt","vzm":"channel_vzm","mcl":"channel_mcl"}[e]
 cid=await bot.db.setting(i.guild_id,key)
 if not cid or not isinstance(i.guild.get_channel(int(cid)),discord.TextChannel):
  return await i.response.send_message("Сначала настройте канал мероприятия соответствующей командой set_*_channel.",ephemeral=True)
 await bot.db.set(i.guild_id,"closed:"+e,"0")
 try:
  lid=await bot.create_live_list(i.guild,e,i.user.id)
 except discord.HTTPException:
  logging.exception("Не удалось создать автоматический список")
  return await i.response.send_message("Регистрация открыта, но не удалось создать список. Проверьте права бота в канале.",ephemeral=True)
 await i.response.send_message(f"Регистрация открыта: **{EVENTS[e]}**. Автоматический список #{lid} создан и будет обновляться после каждой регистрации.",ephemeral=True)
@bot.tree.command(name="close_registration",description="Закрыть регистрацию")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def close_registration(i,event:app_commands.Choice[str]):
 await bot.db.set(i.guild_id,"closed:"+event.value,"1");await i.response.send_message(f"Закрыта регистрация: {EVENTS[event.value]}",ephemeral=True)
@bot.tree.command(name="generate_list",description="Сформировать список на утверждение")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def generate_list(i,event:app_commands.Choice[str]):
 await i.response.defer(ephemeral=True);e=event.value;s=await bot.snapshot(i.guild,e)
 key={"capt":"channel_capt","vzm":"channel_vzm","mcl":"channel_mcl"}[e];cid=await bot.db.setting(i.guild.id,key);ch=i.guild.get_channel(int(cid)) if cid else None
 if not isinstance(ch,discord.TextChannel):return await i.followup.send("Сначала настройте канал мероприятия.",ephemeral=True)
 lid=await bot.db.create_list(i.guild.id,e,s,i.user.id);x=await bot.db.get_list(lid)
 m=await ch.send(embed=preview(lid,s,x["created"]),view=ApprovalView(bot,lid),allowed_mentions=discord.AllowedMentions.none())
 await bot.db.set_list_message(lid,ch.id,m.id);bot.add_view(ApprovalView(bot,lid),message_id=m.id)
 await i.followup.send(f"Предварительный список #{lid} отправлен в {ch.mention}.",ephemeral=True)
@bot.tree.command(name="remove_registration",description="Удалить регистрацию участника")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def remove_registration(i,event:app_commands.Choice[str],member:discord.Member):
 n=await bot.db.remove(i.guild_id,event.value,member.id)
 if n:await bot.refresh_live_list(i.guild,event.value)
 await i.response.send_message("Удалено." if n else "Регистрация не найдена.",ephemeral=True)
@bot.tree.command(name="add_registration",description="Добавить участника вручную")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def add_registration(i,event:app_commands.Choice[str],member:discord.Member):
 ok=await bot.db.register(i.guild_id,event.value,member.id,str(member))
 if ok:await bot.refresh_live_list(i.guild,event.value)
 await i.response.send_message("Добавлен." if ok else "Уже зарегистрирован.",ephemeral=True)
@bot.tree.command(name="list_registrations",description="Количество регистраций")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def list_registrations(i,event:app_commands.Choice[str]):
 r=await bot.db.registrations(i.guild_id,event.value);await i.response.send_message(f"{EVENTS[event.value]}: {len(r)} регистраций.",ephemeral=True)
@bot.tree.command(name="registration_status",description="Статус регистрации участника")
@admin()
@app_commands.choices(event=[app_commands.Choice(name=v,value=k) for k,v in EVENTS.items()])
async def registration_status(i,event:app_commands.Choice[str],member:discord.Member):
 r=await bot.db.registrations(i.guild_id,event.value);yes=any(x["uid"]==member.id for x in r);await i.response.send_message(f"{member.mention}: {'зарегистрирован' if yes else 'не зарегистрирован'}.",ephemeral=True)
@bot.tree.command(name="cancel_list",description="Отменить предварительный список")
@admin()
async def cancel_list(i,list_id:int):
 ok=await bot.db.decide(list_id,"cancelled",i.user.id,"Отменён администратором")
 if ok:await bot.disable_list(list_id)
 await i.response.send_message("Отменён." if ok else "Не найден или уже обработан.",ephemeral=True)
@bot.tree.command(name="approved_lists",description="Показать последние списки")
@admin()
async def approved_lists(i):
 # compact audit view
 await i.response.send_message("История списков хранится в SQLite (таблица lists).",ephemeral=True)
@bot.tree.command(name="registration_stats",description="Статистика регистраций")
@admin()
async def registration_stats(i):
 lines=[]
 for k,v in EVENTS.items():lines.append(f"{v}: **{len(await bot.db.registrations(i.guild_id,k))}**")
 await i.response.send_message("\n".join(lines),ephemeral=True)
async def main():
 async with bot:await bot.start(TOKEN)
if __name__=="__main__":asyncio.run(main())
