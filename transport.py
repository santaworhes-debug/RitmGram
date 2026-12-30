"""MTProto RSA_PAD for Telethon 1.45, https://core.telegram.org/mtproto/auth_key (4.1)."""
from hashlib import sha256
from pathlib import Path
from secrets import token_bytes
from telethon.crypto import AES, rsa

def install():
    rsa._server_keys.clear()
    rsa.add_key(Path('/opt/ritmgram/server.pub').read_bytes(), old=False)
    rsa.encrypt = encrypt

def encrypt(fingerprint, data, *, use_old=False):
    if use_old or fingerprint not in rsa._server_keys:
        return None
    key, _ = rsa._server_keys[fingerprint]
    if len(data)>144 or key.n.bit_length()!=2048:
        raise ValueError('Unexpected public key or payload size')
    padded = data + token_bytes(192-len(data))
    while True:
        temp = token_bytes(32)
        block = padded[::-1] + sha256(temp+padded).digest()
        encrypted = AES.encrypt_ige(block,temp,bytes(32))
        prefix = bytes(a^b for a,b in zip(temp,sha256(encrypted).digest()))
        value = int.from_bytes(prefix+encrypted,'big')
        if value<key.n:
            return pow(value,key.e,key.n).to_bytes(256,'big')
