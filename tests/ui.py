from playwright.sync_api import sync_playwright
import time,os
from threading import Thread
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
os.chdir(Path(__file__).resolve().parents[1]/"public")
server=ThreadingHTTPServer(('127.0.0.1',8800),SimpleHTTPRequestHandler)
Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome')
 page=b.new_page(viewport={'width':1220,'height':766})
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_default_timeout(5000)
 page.goto('http://127.0.0.1:8800')
 assert page.locator('#auth').is_visible()
 page.click('#signup')
 page.set_viewport_size(dict(width=375,height=725))
 assert page.locator('#enter').bounding_box()['y'] < 700
 def respond(r):
  x=r.request.url.split('/api/')[1]
  me=dict(id=134,name='Анна',login='anna')
  users=[dict(id=12,name='Виктор Смирнов',login='victor',kind='dm',last='Хорошо, до встречи!',time=time.time()),dict(id=15,name='Команда проекта',kind='group',members=12,last='Спасибо за помощь!',unread=2,time=time.time()-400),dict(id=134,name='Избранное',kind='saved',last='Заметки')]
  if x=='auth': v=me
  elif x=='chats': v=users
  elif x.startswith('messages/'): v=[dict(id=i+1,mine=i%2==1,at=time.time()-10,body=t) for i,t in enumerate(['Привет! Как насчёт кофе завтра утром?','Давай в 10 на Пушкинской ☕','Хорошо, до встречи!'])]
  elif x=='updates':return r.abort()
  else:v={}
  r.fulfill(json=v)
 page.route('**/api/**',respond)
 page.fill('[name=name]','Анна')
 page.fill('[name=user]','anna')
 page.fill('[name=pass]','samplepassword')
 page.click('#enter')
 page.locator('.row').first.click()
 page.wait_for_selector('.bubble')
 assert not page.locator('aside').is_visible()
 assert page.locator('#send').bounding_box()['x']<345
 page.set_viewport_size(dict(width=1220,height=766))
 assert page.locator('aside').is_visible()
 page.locator('.bubble').last.click()
 page.get_by_text('Ответить',exact=True).click()
 page.fill('textarea','Привет')
 page.click('#send')
 page.click('#new')
 page.get_by_text('Создать группу',exact=True).click()
 page.wait_for_selector('#title')
 assert not errors,errors
 b.close()
 server.shutdown()
