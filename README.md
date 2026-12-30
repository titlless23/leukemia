# Roster Discord Bot
Python 3.11+, discord.py 2.x, SQLite.

## Установка
1. Создайте приложение/бота в https://discord.com/developers/applications.
2. Включите **Server Members Intent** (Bot → Privileged Gateway Intents).
3. Пригласите с OAuth2 scopes `bot` и `applications.commands`.
4. Выдайте View Channels, Send Messages, Embed Links, Read Message History.
5. Скопируйте `.env.example` в `.env`, вставьте токен и при желании `GUILD_ID`.
6. Запустите:
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python bot.py
```

## Настройка
Администратор настраивает:
- `/set_rank_role` для OWNER, DEP.OWN, HIGH, MAIN, FAMQ, TEST.
- `/set_tier_role` для TIER 1, TIER 2, TIER 3.
- `/set_coller_role` для COLLER.
- `/set_approval_roles` — необязательная замена списка ролей утверждения ID через запятую.
- `/set_registration_role` — необязательное ограничение регистрации.
- `/set_capt_channel`, `/set_vzm_channel`, `/set_mcl_channel`.
- `/set_log_channel`.

Пользователи регистрируются через `/capt`, `/vzm`, `/mcl`. Администратор открывает/закрывает регистрацию и запускает `/generate_list event`.

## Алгоритм
TIER 1 → TIER 2 → TIER 3 → без тира; внутри каждого тира OWNER → DEP.OWN → HIGH → MAIN → FAMQ → TEST; при равенстве — раньше зарегистрировавшийся. Таким образом, тир всегда важнее ранга.

Список содержит до 35 основных и 5 запасных. Кнопка переформирования перечитывает текущие роли. При утверждении сохраняется утверждающий, публикуются упоминания (без @everyone/@here), затем отправляются ЛС участникам и тем, кто не попал в 40 мест. Ошибки ЛС сохраняются в таблице `notices`.

Persistent approval buttons are restored after restart for pending lists. The bot uses SQLite in `data/roster.sqlite3`.

**Примечание:** Discord называет команду `/VZM` в нижнем регистре `/vzm` (имена slash-команд Discord должны быть lowercase). Сначала проверьте проект на тестовом сервере. Не публикуйте `.env`; при утечке токена сбросьте его в Developer Portal.
