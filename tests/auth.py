"""Isolated HTTP session checks, using a local fake transport. No credentials or network needed."""
import asyncio
import os
from pathlib import Path
import secrets
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiohttp.test_utils import TestClient,TestServer

async def main():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    os.chdir(tempfile.mkdtemp(dir=os.environ.get('TMPDIR')))
    transport=MagicMock()
    transport.connect=AsyncMock(return_value=AsyncMock())
    transport.signup=AsyncMock(return_value=SimpleNamespace(id=1))
    sys.modules['network']=transport
    import server
    async with TestClient(TestServer(server.app)) as client:
        user={'user':'example','name':'Анна','pass':secrets.token_urlsafe(16),'signup':True}
        header={'X-RitmGram':'1'}
        assert (await client.get('/api/me')).status==401
        assert (await client.post('/api/auth',json=user)).status==400
        assert (await client.post('/api/auth',json=user,headers={**header,'Origin':'https://elsewhere.invalid'})).status==400
        r=await client.post('/api/auth',json=user,headers=header)
        assert r.status==200,await r.text()
        assert 'Secure' in r.headers['Set-Cookie'] and 'HttpOnly' in r.headers['Set-Cookie']
        assert (await client.post('/api/auth',headers=header,json=user)).status==400
        user['signup']=False
        assert (await client.post('/api/auth',headers=header,json={**user,'pass':'incorrect_password'})).status==400
        r=await client.post('/api/auth',headers=header,json=user)
        assert r.status==200
        header['Cookie']=server.cookie+'='+r.cookies[server.cookie].value
        assert (await (await client.get('/api/me',headers=header)).json())=={'id':1,'name':'Анна','login':'example'}
        assert (await client.post('/api/logout',headers=header,json={})).status==200
        assert (await client.get('/api/me',headers=header)).status==401
        print("HTTP session tests OK")

asyncio.run(main())
