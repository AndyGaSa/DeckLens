"""Optional headless interaction test: python smoke_annotator.py /path/to/chromium."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from PIL import Image
from playwright.sync_api import expect, sync_playwright
import sys
path=Path(__file__).with_name('annotate_real.html').resolve()
with TemporaryDirectory() as d,sync_playwright() as pw:
    fixture=Path(d)/'fixture.jpg'
    Image.new("RGB",(350,400),"red").save(fixture)
    b=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None,headless=True,args=["--no-sandbox"])
    p=b.new_page(accept_downloads=True)
    external=[]
    p.on("request",lambda req: external.append(req.url) if req.url.startswith(("http:","https:")) else None)
    p.goto(path.as_uri())
    p.locator('#file').set_input_files(fixture)
    expect(p.locator("#report")).to_contain_text("Copia local:")
    p.locator('#photo').click(position={'x':40,'y':60})
    p.locator('#photo').click(position={'x':180,'y':260})
    for k in ('id','photo_group','player_group','variant_group','reviewer_group','consent_ref'):
        p.locator(f'[name={k}]').fill(k)
    p.locator('[name=copies]').fill('2')
    p.locator('[name=orientation]').select_option('horizontal')
    p.locator('[name=sleeves]').select_option('clear')
    p.locator('[name=reflection]').select_option('mild')
    p.locator('[name=overlap_percent]').fill('55')
    p.locator('[name=verified]').check()
    p.locator('button[type=submit],button:not([type])').click()
    assert p.locator('#download').is_disabled()
    p.locator('[name=permission]').check()
    p.locator('button[type=submit],button:not([type])').click()
    with p.expect_download() as downloaded:
        p.locator('#download').click()
    row=json.loads(downloaded.value.path().read_text())
    assert row['sha256']==sha256(fixture.read_bytes()).hexdigest()
    assert row['copies']==2 and row['overlap_percent']==55 and all(0<=x<=1 for x in row['box'])
    assert not external
    print("Chromium: bloquea sin permiso; exportación JSONL correcta; cero peticiones de red.")
