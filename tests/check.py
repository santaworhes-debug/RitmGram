import asyncio, tempfile, secrets
from pathlib import Path
from network import connect, signup, functions

async def main():
    with tempfile.TemporaryDirectory() as work:
        c = await connect(Path(work)/'check')
        try:
            print("Connected")
            me = await signup(c, "Проверка", 'check'+secrets.token_hex(4))
            print("Account ready", bool(me.username))
            sent = await c.send_message('me', "Проверка сети")
            print("Round trip", (await c.get_messages('me',limit=1))[0].id == sent.id)
            print("Dialogs", len(await c.get_dialogs(limit=15)))
        finally:
            if await c.is_user_authorized():
                await c(functions.account.DeleteAccountRequest(reason="RitmGram test complete"))
            await c.disconnect()
asyncio.run(main())
