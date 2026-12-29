"""Private GramSRV transport. This process has no Internet access."""
import os
import secrets
from pathlib import Path
from telethon import TelegramClient, functions, types, errors, events, utils
from telethon.crypto import rsa
from telethon.network import ConnectionTcpAbridged

rsa.add_key(Path('/opt/ritmgram/server.pub').read_bytes(), old=False)

class LocalTransport(ConnectionTcpAbridged):
    def __init__(self, ip, port, *args, **kwargs):
        if ip != "127.0.0.1" or int(port) != 2398:
            raise ValueError("Unexpected data center")
        super().__init__(ip, port, *args, **kwargs)

async def connect(path):
    c = TelegramClient(str(path), 22501, os.environ["RG_APP_HASH"],
                       connection=LocalTransport, device_model="RitmGram Web",
                       system_version="Web", app_version="1.0",
                       lang_code="ru", system_lang_code="ru",
                       connection_retries=2, request_retries=1, flood_sleep_threshold=0)
    c.session.set_dc(2, '127.0.0.1', 2398)
    await c.connect()
    return c

async def signup(c, name, username):
    phone = '799' + ''.join(secrets.choice('0123456789') for _ in range(8))
    sent = await c.send_code_request('+' + phone)
    try:
        await c.sign_in(phone, os.environ["RG_CODE"], phone_code_hash=sent.phone_code_hash)
    except errors.PhoneNumberUnoccupiedError:
        pass
    else:
        await c.log_out()
        raise ValueError("Number unavailable")
    result = await c(functions.auth.SignUpRequest(
        phone_number=phone, phone_code_hash=sent.phone_code_hash,
        first_name=name, last_name=''))
    await c._on_login(result.user)
    await c(functions.account.UpdateUsernameRequest(username))
    return await c.get_me()
