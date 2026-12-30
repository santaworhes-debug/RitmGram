"""RitmGram single-process browser gateway for a loopback-only GramSRV."""
import asyncio
import hashlib
import hmac
import io
import logging
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import quote

from aiohttp import web
from network import connect, signup, events, errors, functions, types, utils

os.umask(0o077)
log = logging.getLogger("ritmgram")
db = sqlite3.connect("accounts.db", isolation_level=None)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, login TEXT UNIQUE, name TEXT, salt BLOB, verifier BLOB, path TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS sessions(
 key TEXT PRIMARY KEY, uid INTEGER REFERENCES users(id), expires INTEGER);
CREATE TABLE IF NOT EXISTS prefs(
 uid INTEGER, peer INTEGER, pinned INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0, PRIMARY KEY(uid,peer));
""")
clients = {}
signals = {}
access = {}
locks = {}
authlock = asyncio.Lock()
uploadlock = asyncio.Semaphore(2)
routes = web.RouteTableDef()
cookie = "__Host-ritmgram"
maxsize = 8*1024*1024

class Problem(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status

def require(test, message):
    if not test:
        raise Problem(message)

def one(sql, *args):
    return db.execute(sql, args).fetchone()

def digest(token):
    return hashlib.sha256(token.encode()).digest()

def verify(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)

def account(req):
    return one("SELECT users.* FROM users JOIN sessions ON users.id=sessions.uid WHERE key=? AND expires>?",
               digest(req.cookies.get(cookie,'')), int(time.time()))

def profile(user):
    return dict(id=user['id'], name=user['name'], login=user['login'])

def bump(uid):
    if uid in signals:
        signals[uid].set()
    signals[uid] = asyncio.Event()

async def client(user):
    uid = user['id']
    async with locks.setdefault(uid, asyncio.Lock()):
        access[uid] = time.monotonic()
        if uid not in clients:
            c = await connect(user['path'])
            if not await c.is_user_authorized():
                await c.disconnect()
                raise Problem("Сессия GramSRV недоступна", 503)
            @c.on(events.Raw)
            async def update(event):
                if type(event).__name__.startswith(('UpdateNew','UpdateEdit','UpdateDelete','UpdateRead','UpdateChannel','UpdateMessageReactions')):
                    bump(uid)
            clients[uid] = c
        return clients[uid]

async def clean(app):
    async def sweep():
        while True:
            await asyncio.sleep(60)
            db.execute("DELETE FROM sessions WHERE expires<=?",(int(time.time()),))
            for uid in list(clients):
                if time.monotonic()-access[uid] > 300:
                    await clients.pop(uid).disconnect()
                    signals.pop(uid,None)
                    access.pop(uid,None)
    task = asyncio.create_task(sweep())
    yield
    task.cancel()
    await asyncio.gather(task,*[c.disconnect() for c in clients.values()], return_exceptions=True)
    db.close()

@web.middleware
async def handle(request, handler):
    try:
        if request.method == 'POST':
            require(request.headers.get('X-RitmGram') == '1', 'Обновите страницу')
            origin = request.headers.get('Origin')
            require(not origin or origin == 'https://'+request.host,'Неверный источник')
        if request.path != '/api/auth':
            user = account(request)
            if not user:
                raise Problem('Войдите в аккаунт',401)
            request['user'] = user
        async with asyncio.timeout(55):
            result = await handler(request)
        return result if isinstance(result,web.StreamResponse) else web.json_response(result)
    except Problem as e:
        return web.json_response(dict(error=e.message), status=e.status)
    except errors.FloodWaitError as e:
        return web.json_response(dict(error=f'Повторите через {e.seconds} сек.'),status=429)
    except web.HTTPException:
        raise
    except Exception as e:
        log.warning("Operation failed %s on %s",type(e).__name__,request.path)
        return web.json_response(dict(error="Не удалось выполнить действие. Повторите позже."),status=503)

@routes.post('/api/auth')
async def auth(req):
    data = await req.json()
    login = str(data['user']).lower().strip().lstrip('@')
    password = str(data['pass'])
    name = str(data.get('name','')).strip()
    require(re.fullmatch('[a-z][a-z0-9_]{3,23}', login), 'Логин должен начинаться с латинской буквы. Допустимы 4–24 символа.')
    require(10 <= len(password) <= 128, 'Используйте от 10 до 128 символов в пароле')
    if authlock.locked():
        raise Problem("Сервер занят, попробуйте через несколько секунд",429)
    async with authlock:
        user = one("SELECT * FROM users WHERE login=?",login)
        salt = user['salt'] if user else os.urandom(16)
        verifier = await asyncio.to_thread(verify,password,salt)
        if data.get('signup'):
            require(not user, "Это имя пользователя уже занято")
            require(1 <= len(name) <= 40, "Укажите имя до 40 символов")
            path = secrets.token_hex(18)
            c = await connect(path)
            try:
                me = await signup(c,name,'rg_'+login)
                db.execute("INSERT INTO users VALUES (?,?,?,?,?,?)",(me.id,login,name,salt,verifier,path))
                user = one("SELECT * FROM users WHERE id=?",me.id)
            except (errors.UsernameInvalidError,errors.UsernameOccupiedError):
                raise Problem("Попробуйте другое имя пользователя")
            finally:
                await c.disconnect()
        else:
            require(user and hmac.compare_digest(verifier,user['verifier']), "Неверное имя пользователя или пароль")
        key = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions VALUES (?,?,?)",(digest(key),user['id'],int(time.time())+30*86400))
        response=web.json_response(profile(user))
        response.set_cookie(cookie,key,path='/',max_age=30*86400,secure=True,httponly=True,samesite='Strict')
        return response

@routes.post('/api/logout')
async def logout(req):
    db.execute("DELETE FROM sessions WHERE key=?",(digest(req.cookies[cookie]),))
    uid=req["user"]["id"]
    if not one("SELECT 1 FROM sessions WHERE uid=? AND expires>?",uid,int(time.time())):
        async with locks.setdefault(uid,asyncio.Lock()):
            c=clients.pop(uid,None)
            if c:
                await c.disconnect()
            access.pop(uid,None)
            bump(uid)
    response=web.json_response({})
    response.del_cookie(cookie, path='/',secure=True,httponly=True,samesite="Strict")
    return response

@routes.get('/api/me')
async def me(req):
    return profile(req['user'])

@routes.get('/api/updates')
async def updates(req):
    user=req['user']
    uid=user['id']
    await client(user)
    event=signals.setdefault(uid,asyncio.Event())
    try:
        await asyncio.wait_for(event.wait(),timeout=20)
        return {'changed':True}
    except asyncio.TimeoutError:
        return {'changed':False}

@routes.get('/api/people')
async def people(req):
    term = req.query.get('q','').strip().lower().lstrip('@')
    if len(term)<2: return []
    return [profile(r) for r in db.execute("SELECT * FROM users WHERE id!=? AND instr(login,?)=1 ORDER BY login LIMIT 12",(req['user']['id'],term))]

def person(uid):
    return one("SELECT * FROM users WHERE id=?",uid)

async def peer(c, uid, pid):
    if uid==pid: return types.InputPeerSelf()
    if pid>0:
        u=person(pid)
        require(u, "Пользователь не найден")
        try: return await c.get_input_entity(types.PeerUser(pid))
        except ValueError:
            p=await c.get_input_entity('@rg_'+u['login'])
            require(utils.get_peer_id(p)==pid,'Не удалось найти пользователя')
            return p
    try:
        return await c.get_input_entity(pid)
    except ValueError:
        await c.get_dialogs(limit=100)
        return await c.get_input_entity(pid)

def text_of(m):
    if not m: return ''
    if m.message: return m.message
    if m.photo: return 'Фотография'
    if m.voice: return 'Голосовое сообщение'
    if m.file: return m.file.name or 'Файл'
    if m.action: return 'Событие чата'
    return ''

@routes.get('/api/chats')
async def chats(req):
    user=req['user']
    uid=user['id']
    c=await client(user)
    dialogs=await c.get_dialogs(limit=100)
    prefs={r['peer']:r for r in db.execute('SELECT * FROM prefs WHERE uid=?',(uid,))}
    items=[]
    for d in dialogs:
        pid=d.id
        if not pid: continue
        p=person(pid) if pid>0 else None
        if pid>0 and not p: continue
        pref=prefs.get(pid,{})
        title='Избранное' if pid==uid else p['name'] if p else d.name
        kind='saved' if pid==uid else 'dm' if d.is_user else 'group' if d.is_group else 'channel'
        items.append(dict(id=pid,name=title,kind=kind,login=p['login'] if p else '',
            time=int(d.date.timestamp()) if d.date else 0,last=text_of(d.message)[:96],
            unread=d.unread_count,read=d.dialog.read_outbox_max_id,
            pinned=bool(pref['pinned']) if pref else False,archived=bool(pref['hidden']) if pref else False,
            owner=bool(getattr(d.entity,'creator',False)),members=getattr(d.entity,'participants_count',0)))
    if not any(d['id']==uid for d in items):
        items.insert(0,dict(id=uid,name='Избранное',kind='saved',login=user['login'],last='Личные заметки и файлы'))
    return sorted(items,key=lambda d:not d.get('pinned'))

@routes.post('/api/pref')
async def pref(req):
    u=req['user']['id']
    data=await req.json()
    col='pinned' if data['field']=='pinned' else 'hidden'
    db.execute(f'INSERT INTO prefs(uid,peer,{col}) VALUES(?,?,?) ON CONFLICT(uid,peer) DO UPDATE SET {col}=excluded.{col}', (u,int(data['id']),int(bool(data['value']))))
    bump(u)
    return {}

@routes.post('/api/create')
async def create(req):
    user=req['user']
    c=await client(user)
    data=await req.json()
    title=str(data['title']).strip()
    require(1<=len(title)<=60,'Введите название')
    ids=set(map(int,data['people']))-{user['id']}
    require(len(ids)<=20,'Выберите до 20 участников')
    peers=[await peer(c,user['id'],pid) for pid in ids if pid>0]
    if data['kind']=='channel':
        r=await c(functions.channels.CreateChannelRequest(title=title,about='',broadcast=True))
        chat=r.chats[0]
        if peers: await c(functions.channels.InviteToChannelRequest(chat,peers))
    else:
        require(peers,'Добавьте участника')
        r=await c(functions.messages.CreateChatRequest(users=peers,title=title))
        chat=r.updates.chats[0]
    for uid in ids|{user['id']}: bump(uid)
    return dict(id=utils.get_peer_id(chat))
def message(m, uid):
    author=person(m.sender_id) if m.sender_id else None
    f=m.file
    return dict(id=m.id,body=m.message or '',mine=bool(m.out or m.sender_id==uid),
        sender=author['name'] if author else '',senderId=m.sender_id or 0,
        at=int(m.date.timestamp()),edited=bool(m.edit_date),
        reply=m.reply_to_msg_id,system=bool(m.action),
        file=(dict(name=f.name or ('Фото.jpg' if m.photo else 'Файл'),size=f.size or 0,
                   type='image' if m.photo or f.mime_type in ('image/png','image/jpeg','image/webp','image/gif') else
                   'audio' if f.mime_type in ('audio/ogg','audio/mpeg','audio/webm') else 'file') if f else None))

@routes.get('/api/messages/{pid}')
async def history(req):
    uid=req['user']['id']
    c=await client(req['user'])
    pid=int(req.match_info['pid'])
    dest=await peer(c,uid,pid)
    q=req.query.get('q','').strip()[:100]
    before=int(req.query.get('before',0))
    ms=await c.get_messages(dest,limit=50,offset_id=before,search=q or None)
    return [message(m,uid) for m in reversed(ms) if m and m.chat_id==pid]

@routes.post('/api/read')
async def seen(req):
    user=req['user']
    data=await req.json()
    pid=int(data['id'])
    c=await client(user)
    target=await peer(c,user['id'],pid)
    await c.send_read_acknowledge(target,max_id=int(data['mid']))
    if pid>0: bump(pid)
    return {}

async def lookup(c,dest,pid,mid):
    msg=await c.get_messages(dest,ids=int(mid))
    require(msg and msg.chat_id==pid,'Сообщение не найдено')
    return msg

@routes.post('/api/action')
async def action(req):
    user=req['user']
    data=await req.json()
    pid=int(data['id'])
    mid=int(data.get('mid') or 0)
    op=data['op']
    body=str(data.get('body','')).strip()
    c=await client(user)
    dest=await peer(c,user['id'],pid)
    if op in ('send','edit'):
        require(0<len(body)<=4000,'Сообщение должно содержать от 1 до 4000 символов')
    if op=='send':
        await c.send_message(dest,body,parse_mode=None,link_preview=False,reply_to=mid or None)
    else:
        m=await lookup(c,dest,pid,mid)
        if op=='forward':
            to=int(data['to'])
            target=await peer(c,user['id'],to)
            await c.forward_messages(target,m)
            if to>0: bump(to)
        elif op in ('delete','edit'):
            require(m.out or pid==user['id'],'Можно изменять только свои сообщения')
            if op=='delete': await c.delete_messages(dest,[m.id],revoke=True)
            else: await c.edit_message(dest,m.id,body,parse_mode=None,link_preview=False)
        else: raise Problem('Неизвестное действие')
    bump(user['id'])
    if pid>0: bump(pid)
    return {}

@routes.post('/api/file/{pid}')
async def upload(req):
    user=req['user']
    c=await client(user)
    pid=int(req.match_info['pid'])
    dest=await peer(c,user['id'],pid)
    async with uploadlock:
        name=Path(req.query['name']).name[:110]
        require(name and req.content_length and 0<req.content_length<=maxsize,'Выберите файл до 8 МБ')
        contents=io.BytesIO(await req.read())
        contents.name=name
        await c.send_file(dest,contents,force_document=True,parse_mode=None,
                          reply_to=int(req.query.get('reply',0)) or None)
    bump(user['id'])
    if pid>0: bump(pid)
    return {}

@routes.get('/api/file/{pid}/{mid}')
async def download(req):
    user=req['user']
    pid=int(req.match_info['pid'])
    c=await client(user)
    dest=await peer(c,user['id'],pid)
    m=await lookup(c,dest,pid,req.match_info['mid'])
    f=m.file
    require(f and f.size<=maxsize,'Файл недоступен')
    async with uploadlock:
        data=await c.download_media(m,bytes)
    allowed=('image/png','image/jpeg','image/webp','image/gif','audio/ogg','audio/mpeg','audio/webm')
    mime=f.mime_type if f.mime_type in allowed else 'application/octet-stream'
    filename=quote(f.name or 'file',safe='')
    mode='attachment' if 'save' in req.query or mime not in allowed else 'inline'
    return web.Response(body=data,content_type=mime,headers={'Content-Disposition':mode+"; filename*=UTF-8''"+filename})

app=web.Application(middlewares=[handle],client_max_size=maxsize+1)
app.cleanup_ctx.append(clean)
app.add_routes(routes)
if __name__=='__main__':
    web.run_app(app,host='127.0.0.1',port=19488,access_log=None)
