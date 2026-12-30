import discord,logging
from rosters import preview,finals
from notifications import notify
class RejectModal(discord.ui.Modal,title="Причина отклонения"):
 reason=discord.ui.TextInput(label="Причина",style=discord.TextStyle.paragraph,max_length=700)
 def __init__(self,bot,lid):super().__init__();self.bot=bot;self.lid=lid
 async def on_submit(self,i):
  if not await self.bot.can_approve(i.guild,i.user):return await i.response.send_message("Недостаточно прав.",ephemeral=True)
  if not await self.bot.db.decide(self.lid,"rejected",i.user.id,str(self.reason)):return await i.response.send_message("Список уже обработан.",ephemeral=True)
  await i.response.send_message("Список отклонён.",ephemeral=True);await self.bot.log_channel(i.guild,f"❌ Список #{self.lid} отклонён. Причина: {self.reason}")
  await self.bot.disable_list(self.lid)
class ApprovalView(discord.ui.View):
 def __init__(self,bot,lid):
  super().__init__(timeout=None);self.bot=bot;self.lid=lid
  for c in self.children:c.custom_id=f"roster:{lid}:{c.custom_id}"
 async def check(self,i):
  if not await self.bot.can_approve(i.guild,i.user):await i.response.send_message("Нет прав на утверждение.",ephemeral=True);return False
  x=await self.bot.db.get_list(self.lid)
  if not x or x["status"]!="pending":await i.response.send_message("Список уже обработан.",ephemeral=True);return False
  return True
 async def registration_action(self,i,slot):
  x=await self.bot.db.get_list(self.lid)
  if not x or x["status"]!="pending":
   return await i.response.send_message("Регистрация на это мероприятие уже завершена.",ephemeral=True)
  event=x["event"]
  if await self.bot.db.setting(i.guild.id,"closed:"+event)=="1":
   return await i.response.send_message("Регистрация закрыта.",ephemeral=True)
  allowed=await self.bot.db.setting(i.guild.id,"registration_roles")
  if allowed and not any(r.id in {int(v) for v in allowed.split(",")} for r in i.user.roles):
   return await i.response.send_message("У вас нет роли для регистрации.",ephemeral=True)
  current=await self.bot.db.registration(i.guild.id,event,i.user.id)
  if slot is None:
   if not current:
    return await i.response.send_message("Вы ещё не записаны.",ephemeral=True)
   await self.bot.db.remove(i.guild.id,event,i.user.id)
   msg="Вы выписались из списка."
   action="withdraw"
  elif current:
   if current[0]==slot:
    msg="Вы уже находитесь в этом списке."
    return await i.response.send_message(msg,ephemeral=True)
   await self.bot.db.set_slot(i.guild.id,event,i.user.id,slot)
   msg="Вы переведены в запасной список." if slot=="backup" else "Вы переведены в основной список."
   action="move_to_backup" if slot=="backup" else "move_to_main"
  else:
   ok=await self.bot.db.register(i.guild.id,event,i.user.id,str(i.user),slot)
   if not ok:
    return await i.response.send_message("Не удалось добавить регистрацию. Попробуйте ещё раз.",ephemeral=True)
   msg="Вы добавлены в основной список." if slot=="main" else "Вы добавлены в запасной список."
   action="register_main" if slot=="main" else "register_backup"
  await self.bot.db.log(i.guild.id,i.user.id,action,event)
  try:
   await self.bot.refresh_live_list(i.guild,event)
  except discord.HTTPException:
   logging.exception("Не удалось обновить список после нажатия кнопки")
  await i.response.send_message(msg,ephemeral=True)
 @discord.ui.button(label="Записаться",emoji="📝",style=discord.ButtonStyle.success,custom_id="signup_main")
 async def signup_main(self,i,b):
  await self.registration_action(i,"main")
 @discord.ui.button(label="В запасной список",emoji="🛡️",style=discord.ButtonStyle.primary,custom_id="signup_backup")
 async def signup_backup(self,i,b):
  await self.registration_action(i,"backup")
 @discord.ui.button(label="Выписаться",emoji="✖️",style=discord.ButtonStyle.danger,custom_id="signup_remove")
 async def signup_remove(self,i,b):
  await self.registration_action(i,None)
 @discord.ui.button(label="Утвердить",emoji="✅",style=discord.ButtonStyle.success,custom_id="approve")
 async def approve(self,i,b):
  if await self.check(i):await i.response.send_message(f"Утвердить список #{self.lid}?",view=ConfirmView(self.bot,self.lid),ephemeral=True)
 @discord.ui.button(label="Переформировать",emoji="🔄",style=discord.ButtonStyle.primary,custom_id="refresh")
 async def refresh(self,i,b):
  if not await self.check(i):return
  await i.response.defer(ephemeral=True);x=await self.bot.db.get_list(self.lid);s=await self.bot.snapshot(i.guild,x["event"]);await self.bot.db.update_snapshot(self.lid,s)
  ch=i.guild.get_channel(x["channel"]);m=await ch.fetch_message(x["message"]);await m.edit(embed=preview(self.lid,s,x["created"]),view=self);await i.followup.send("Список обновлён.",ephemeral=True)
 @discord.ui.button(label="Отклонить",emoji="❌",style=discord.ButtonStyle.danger,custom_id="reject")
 async def reject(self,i,b):
  if await self.check(i):await i.response.send_modal(RejectModal(self.bot,self.lid))
class ConfirmView(discord.ui.View):
 def __init__(self,bot,lid):super().__init__(timeout=60);self.bot=bot;self.lid=lid
 @discord.ui.button(label="Да, утвердить",style=discord.ButtonStyle.success)
 async def yes(self,i,b):
  if not await self.bot.can_approve(i.guild,i.user):return await i.response.send_message("Недостаточно прав.",ephemeral=True)
  x=await self.bot.db.get_list(self.lid)
  if not x or x["status"]!="pending":return await i.response.send_message("Уже обработан.",ephemeral=True)
  if not await self.bot.db.decide(self.lid,"approved",i.user.id):return await i.response.send_message("Уже утверждён.",ephemeral=True)
  x=await self.bot.db.get_list(self.lid);key={"capt":"channel_capt","vzm":"channel_vzm","mcl":"channel_mcl"}[x["event"]];cid=await self.bot.db.setting(i.guild.id,key);ch=i.guild.get_channel(int(cid)) if cid else None
  if not isinstance(ch,discord.TextChannel):return await i.response.send_message("Список утверждён, но канал публикации не настроен.",ephemeral=True)
  try:
   ids=[]
   for e in finals(self.lid,x["snapshot"],i.user.id,x["approved"]):
    m=await ch.send(embed=e,allowed_mentions=discord.AllowedMentions(users=True,roles=False,everyone=False));ids.append(m.id)
   await notify(self.bot,i.guild,self.lid,x["snapshot"])
   # После утверждения архивируем результат в lists, а активные регистрации очищаем,
   # чтобы следующий период регистрации начинался с нуля.
   await self.bot.db.clear_registrations(i.guild.id,x["event"])
   await self.bot.db.set(i.guild.id,"live_list:"+x["event"],"")
   await i.response.edit_message(content="Список утверждён и опубликован. Регистрации очищены — следующий список начнётся с новых записей.",view=None)
   await self.bot.disable_list(self.lid)
   await self.bot.log_channel(i.guild,f"✅ Список #{self.lid} утверждён {i.user.mention}. Регистрации для следующего состава очищены.")
  except discord.HTTPException as e:await i.response.send_message(f"Ошибка публикации: {e}",ephemeral=True)
 @discord.ui.button(label="Отмена",style=discord.ButtonStyle.secondary)
 async def no(self,i,b):await i.response.edit_message(content="Отменено.",view=None)
