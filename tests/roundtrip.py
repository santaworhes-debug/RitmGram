"""Integration test for the private gateway. Run only on a test instance."""
import asyncio, secrets, aiohttp, os, sqlite3
from pathlib import Path
from network import connect, functions

async def main():
    db=sqlite3.connect('accounts.db',isolation_level=None)
    async with aiohttp.ClientSession(headers={'X-RitmGram':'1'},cookie_jar=aiohttp.DummyCookieJar()) as http:
        async def call(client, path, body=None, raw=None):
            async with http.request('POST' if body is not None or raw else 'GET',
                    os.getenv('RG_URL','http://127.0.0.1:19488/api/')+path, json=body, data=raw,
                    cookies=client.get('cookies',{})) as r:
                if r.status!=200:
                    print('Failed',path.split('/')[0],r.status,(await r.text())[:120])
                    r.raise_for_status()
                if path=='auth':
                    client['cookies']={k:v.value for k,v in r.cookies.items()}
                return await r.json() if 'json' in r.content_type else await r.read()
        a,b={},{}
        created=[]
        try:
            for n,x in enumerate((a,b)):
                data=dict(user='qa'+secrets.token_hex(4),name='Тест '+str(n),signup=True,**{'pass':secrets.token_urlsafe(16)})
                created.append(data['user'])
                x.update(await call(x,'auth',data))
                print('Signed up',n)
                assert (await call(x,'me'))['login']==data['user']
                if x is a:
                    await call(x,'logout',{})
                    await call(x,'auth',{**data,'signup':False})
                    print('Login OK')
            assert (await call(a,'people?q='+b['login']))[0]['id']==b['id']
            await call(a,'action',dict(op='send',id=a['id'],body='Заметка'))
            assert (await call(a,'messages/'+str(a['id'])))[-1]['body']=='Заметка'
            print('Saved OK')
            await call(b,'chats')
            waiter=asyncio.create_task(call(b,'updates'))
            await asyncio.sleep(.2)
            await call(a,'action',dict(op='send',id=b['id'],body='Привет!'))
            print('Realtime',await asyncio.wait_for(waiter,8))
            inbox='messages/'+str(a['id'])
            m=(await call(b,inbox))[-1]
            assert m['body']=='Привет!'
            await call(b,'read',dict(id=a['id'],mid=m['id']))
            print('DM and read OK')
            await call(b,'action',dict(op='send',id=a['id'],body='Ответ',mid=m['id']))
            out='messages/'+str(b['id'])
            pair=await call(a,out)
            assert pair[-1]['reply']==pair[0]['id']
            print("Reply OK")
            async def test(kind):
                if kind in ('group','channel'):
                    d=await call(a,'create',dict(title='Проверка',kind=kind,people=[b['id']]))
                    await call(a,'action',dict(op='send',id=d['id'],body='Публикация'))
                    assert any(x['id']==d['id'] for x in await call(b,'chats'))
                    assert (await call(b,'messages/'+str(d['id'])))[-1]['body']=='Публикация'
                elif kind=='edit':
                    await call(a,'action',dict(op='edit',id=b['id'],mid=pair[0]['id'],body='Проверка'))
                    assert (await call(b,inbox))[0]['body']=='Проверка'
                elif kind=='search':
                    assert len(await call(a,out+'?q=Ответ'))==1
                elif kind=='file':
                    await call(a,'file/'+str(b['id'])+'?name=test.txt',raw=b'RitmGram')
                    doc=(await call(b,inbox))[-1]
                    assert doc['file']['name']=='test.txt'
                    assert await call(b,'file/'+str(a['id'])+'/'+str(doc['id']))==b'RitmGram'
                elif kind=='delete':
                    await call(a,'action',dict(op='delete',id=b['id'],mid=pair[0]['id']))
                    assert not any(x['id']==m['id'] for x in await call(b,inbox))
            failed=[]
            for kind in ('edit','search','file','group','channel','delete'):
                try:
                    await test(kind)
                    print(kind,'OK')
                except Exception as e:
                    print(kind,type(e).__name__)
                    failed.append(kind)
            assert not failed,failed
        finally:
            for x in (a,b):
                if 'cookies' in x:
                    await call(x,'logout',{})
            for login in created:
                row=db.execute('SELECT id,path FROM users WHERE login=?',(login,)).fetchone()
                if not row:continue
                uid,p=row
                try:
                    # Delete only the newly generated test account through its own client.
                    c=await connect(p)
                    try:
                        if (await c.get_me()).id==uid:
                            await c(functions.account.DeleteAccountRequest(reason='Test finished'))
                    finally:
                        await c.disconnect()
                except Exception as e:
                    print('Cleanup',type(e).__name__)
                    raise
                db.execute('DELETE FROM sessions WHERE uid=?',(uid,))
                db.execute('DELETE FROM users WHERE id=?',(uid,))
                for f in Path('.').glob(p+'.session*'): f.unlink()
asyncio.run(main())
