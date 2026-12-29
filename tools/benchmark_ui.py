"""Run from the repo root after bun run build. Argument: previous checkout."""
import gzip
import json
import mimetypes
import os
import shutil
import statistics
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

BEFORE = Path(sys.argv[1])
AFTER = Path('dist')
SELECTOR = '#community'
API = {'catalog': {}, 'feed': {'posts': [], 'prints': 0, 'meta': []},
       'stats': {'scans': 0, 'corrections': 0}}
CATALOG_SIZE = int(os.getenv("CATALOG_SIZE","0"))
if CATALOG_SIZE:
    API['catalog'] = {
        f"OP{i//100:02d}-{i%100:03d}": dict(name=f"Sample {i}", kind="Character", color="Blue",
                                              cost=i%10, copyLimit=4, key=f"OP{i//100:02d}-{i%100:03d}")
        for i in range(CATALOG_SIZE)
    }


def serve(root):
    # Serve both revisions with the same network and compression policy.
    files = {}
    extensions = {'.js','.css','.html','.svg','.png','.jpeg','.webp','.jpg','.woff2'}
    for path in (root/'static').rglob('*'):
        if not path.is_file() or path.suffix not in extensions:
            continue
        if any(part.startswith('.') or part == 'node_modules' for part in path.relative_to(root).parts):
            continue
        data = path.read_bytes()
        if path.name == "index.html":
            data = data.replace(b'href="/api/catalog"', b'href="/api/catalog?rev=fixture"')
        mime = mimetypes.guess_type(path.name)[0]
        files['/'+path.relative_to(root).as_posix()] = (mime, gzip.compress(data, 6))
    files['/'] = files['/static/index.html']
    catalog_requests = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == '/api/catalog':
                catalog_requests.append(self.path)
            if path.startswith('/api/'):
                mime = 'application/json'
                body = gzip.compress(json.dumps(API.get(path[5:], {})).encode())
            elif path in files:
                mime, body = files[path]
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(body)))
            dynamic = path == '/' or path.startswith('/api/')
            cacheable = self.path == '/api/catalog?rev=fixture' or not dynamic
            self.send_header('Cache-Control', 'max-age=3600' if cacheable else 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.send_response(204)
            self.end_headers()

    server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return 'http://127.0.0.1:%s/' % server.server_port, catalog_requests


def run(browser, url):
    context = browser.new_context(viewport={'width':390,'height':844}, reduced_motion='reduce')
    page = context.new_page()
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_default_timeout(7000)
    cdp = context.new_cdp_session(page)
    cdp.send('Network.enable')
    cdp.send('Network.setBlockedURLs', {'urls':['https://*']})
    cdp.send('Network.emulateNetworkConditions', dict(offline=False,latency=60,
             downloadThroughput=500000,uploadThroughput=250000))
    page.add_init_script("""new MutationObserver((_,o)=>{
        if(document.querySelector('%s')){window.readyTime=performance.now();o.disconnect()}
    }).observe(document,{subtree:true,attributes:true,childList:true})""" % SELECTOR)
    row=[]
    for _ in range(2):
        page.goto(url,wait_until='domcontentloaded')
        page.wait_for_selector(SELECTOR)
        row.extend(page.evaluate("""()=>{
          const files=performance.getEntriesByType('resource').filter(x=>/\\.(js|css)$/.test(new URL(x.name).pathname))
          return [Math.round(readyTime), files.length, files.reduce((s,x)=>s+x.encodedBodySize,performance.getEntriesByType('navigation')[0].encodedBodySize)]
        }"""))
    page.select_option('#language','ja')
    assert page.locator('html').get_attribute('lang')=='ja'
    page.locator('a[href="#torneos"]').first.click()
    page.wait_for_selector('#gallery')
    assert not errors,errors
    context.close()
    return row


urls=[serve(BEFORE),serve(AFTER)]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    print(browser.version,flush=True)
    samples=[[],[]]
    for i in range(int(os.getenv('SAMPLES','7'))+1):
        for j in ([1,0] if i%2 else [0,1]):
            url,requests=urls[j]
            requests.clear()
            row=run(browser,url)
            row.append(len(requests))
            print(i,j,row,flush=True)
            if i:
                samples[j].append(row)
    for rows in samples:
        print('median',list(map(statistics.median,zip(*rows))))
    browser.close()
