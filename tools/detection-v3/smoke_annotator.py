"""Optional actual Chromium UI test; line args accept an installed binary path."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image
from playwright.sync_api import expect, sync_playwright


if __name__=="__main__":
    with TemporaryDirectory() as temp,sync_playwright() as pw:
        source=Path(temp)/"fixture.jpg"
        Image.new("RGB",(500,430),"white").save(source)
        digest=sha256(source.read_bytes()).hexdigest()
        browser=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None,
                                   headless=True,args=["--no-sandbox"])
        page=browser.new_page(accept_downloads=True)
        network=[]
        page.on("request",lambda r:network.append(r.url) if r.url.startswith(("http:","https:")) else None)
        page.goto(Path(__file__).with_name("annotate.html").resolve().as_uri())
        page.locator("#photo").set_input_files(source)
        expect(page.locator("#digest")).to_contain_text(digest)
        p=Path(temp)/"proposals.json"
        q=[[.1,.1],[.5,.1],[.5,.6],[.1,.6]]
        p.write_text(json.dumps({"sha256":"0"*64,"quads":[q]}))
        page.locator("#proposals").set_input_files(p)
        expect(page.locator("#message")).to_contain_text("no corresponden")
        p.write_text(json.dumps({"sha256":digest,"quads":[q]}))
        page.locator("#proposals").set_input_files(p)
        expect(page.locator("#regions")).to_contain_text("no verificada")
        page.get_by_text("Ajustar región 1").click()
        canvas=page.locator("#canvas")
        x=canvas.bounding_box()
        page.mouse.move(x["x"]+x["width"]*.1,x["y"]+x["height"]*.1)
        page.mouse.down()
        page.mouse.move(x["x"]+x["width"]*.15,x["y"]+x["height"]*.14,steps=4)
        page.mouse.up()
        page.locator('#f [name=role]').select_option('main')
        page.locator('#f [name=layout]').select_option('stack')
        page.locator('#f [name=partial]').check()
        page.locator('#f [name=qty]').fill('2')
        page.locator('#f [name=verified]').check()
        page.locator('#f button:not([type]), #f [type=submit]').first.click()
        for k in ("player_group","photo_group","variant_group","consent_ref"):
            page.locator(f'#save [name={k}]').fill(k)
        page.locator('#save [name=complete]').check()
        page.locator('#save input[type=checkbox]:not([name])').check()
        with page.expect_download() as downloaded:
            page.locator('#save button:not([type]), #save [type=submit]').first.click()
        result=json.loads(downloaded.value.path().read_text())
        region=result["regions"][0]
        assert result["sha256"]==digest and len(result["regions"])==1
        assert .145<region["quad"][0][0]<.16 and .134<region["quad"][0][1]<.145,region
        assert region["visually_verified"] and region["visible_quantity"]==2
        assert region["visibility"]=="partial" and region["layout"]=="stack"
        assert not network,network
        print("Chromium: SHA reject, unverified import, drag/edit, human check, NDJSON, no network.")
