import discord
async def notify(bot,guild,list_id,snap):
 chosen={x["user_id"]:("ОСНОВНОЙ",i,x) for i,x in enumerate(snap["main"],1)}
 chosen.update({x["user_id"]:("ЗАПАСНОЙ",i+35,x) for i,x in enumerate(snap["backup"],1)})
 for r in await bot.db.registrations(guild.id,snap["event"]):
  uid=r["uid"]
  if uid in chosen:
   group,pos,x=chosen[uid];kind="selected"
   text=f"🏆 Регистрация на {snap['event'].upper()} утверждена!\nМесто: №{pos}\nСостав: {group}\nРанг: {x['rank'] or 'БЕЗ РАНГА'}\nТир: {x['tier'] or 'БЕЗ ТИРА'}"
  else:kind="not_selected";text=f"По мероприятию {snap['event'].upper()}: вы не попали в основной или запасной состав."
  user=guild.get_member(uid)
  if user is None:
   try:user=await bot.fetch_user(uid)
   except discord.HTTPException:user=None
  if user is None:await bot.db.notice(list_id,uid,kind,"failed","Пользователь не найден");continue
  try:await user.send(text);await bot.db.notice(list_id,uid,kind,"sent")
  except discord.Forbidden:
   await bot.db.notice(list_id,uid,kind,"failed","ЛС закрыты");await bot.log_channel(guild,f"⚠️ Не удалось отправить ЛС <@{uid}> по списку #{list_id}.")
  except discord.HTTPException as e:await bot.db.notice(list_id,uid,kind,"failed",str(e))
