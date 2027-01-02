"""Desktop peer for an isolated USB family. No credential in the address bar or logs."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

URL = "https://127.0.0.1:18443/link18/"
PANEL = """
([digits,device])=>{
 const card=document.createElement("section");
 card.innerHTML='<h2>百家安 · USB 隔离验收</h2><p id="guide">在手机上输入一次性配对码</p><h1 id="pair"></h1>'+
   '<small>先在手机开启接收，再从电脑发起测试。只连接本机，不接触真实设备。</small>'+
   '<button id="sos">12 秒后模拟求助</button><p id="sent" role="status"></p>';
 document.querySelector("header").after(card);
 document.querySelector("#pair").textContent=digits;
 if(!digits)document.querySelector("#guide").textContent="已保留家庭绑定，手机开启接收后即可测试。";
 const b=card.querySelector("button"), status=card.querySelector("#sent");
 const wait=t=>new Promise(r=>setTimeout(r,t));
 b.onclick=async()=>{
   b.disabled=true;
   try{
    for(let n=12;n>0;n--){status.textContent="请锁屏，电脑将在 "+n+" 秒后发送";await wait(1000)}
    const id=crypto.getRandomValues(new Uint32Array(1))[0];
    let got=0,stamp="";
    for(let n=0;n<45;n++){
      const r=await fetch("../send",{method:"POST",headers:{Authorization:"Bearer "+device,"Content-Type":"application/json"},
        body:JSON.stringify({id,s:4,src:1,got,live:1,fresh:1}),signal:AbortSignal.timeout(4000)});
      if(r.status===409){status.textContent="请先在手机确认上一条求助已读。";return}
      if(!r.ok)throw Error();
      if(!stamp)stamp=new Date().toLocaleTimeString();
      if(got){status.textContent=stamp+" 发出，已收到手机回执。";return}
      got=Number((await r.text()).trim()==="1");
      status.textContent=stamp+" 已发出，等待手机确认。";
      await wait(3000)
    }
    status.textContent=stamp+" 已发送，本轮未收到回执。";
   }catch{status.textContent="本机服务未连接，请重新检查。"}
   finally{b.disabled=false}
 };
}
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--paired", action="store_true")
    parser.add_argument("--field", action="store_true")
    args = parser.parse_args()
    root = args.directory.resolve()
    url = URL
    if args.field:
        addr = (root / "endpoint").read_text(encoding="ascii")
        url = URL.replace("18443", "18446" if addr == "10.0.2.2" else "18447")
    data = json.loads((root / "current.private").read_text())
    cert = x509.load_pem_x509_certificate((root / "local.pem").read_bytes())
    public = cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    spki = base64.b64encode(hashlib.sha256(public).digest()).decode()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=args.check,
            args=[
                "--ignore-certificate-errors-spki-list=" + spki,
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
                "--disable-background-networking",
            ],
        )
        page = browser.new_page(no_viewport=True)
        page.route(
            "**/*",
            lambda route: (
                route.continue_()
                if route.request.url.startswith(url)
                else route.abort()
            ),
        )
        page.goto(url + "care/")
        page.evaluate("value=>sessionStorage.setItem('care',value)", data["elder"])
        page.reload()
        page.locator("#join").wait_for(state="visible", timeout=10000)
        code = "" if args.paired else data["code"]
        panel = PANEL
        if args.field:
            panel = panel.replace("USB 隔离验收", "无线隔离验收").replace("开启接收", "开启 75 分钟接收").replace(
                "只连接本机，不接触真实设备。", "仅供隔离测试。配对码用后失效。")
        page.evaluate(panel, [code, data["device"]])
        if args.field and not args.check:
            page.evaluate("""() => setTimeout(() => {
                document.querySelector('#pair').textContent='';
                document.querySelector('#guide').textContent='如已配对，请在手机开启接收。';
            }, 900000)""")
        if args.check:
            assert page.locator("#pair").inner_text() == code
            assert page.locator("#sos").is_enabled()
            print(
                "PASS local certificate, elder, private pairing panel, manual controls"
            )
        else:
            try:
                if args.field:
                    import time
                    until = time.monotonic() + 7200
                    while not page.is_closed() and time.monotonic() < until:
                        page.wait_for_timeout(1000)
                        if not (root / "current.private").exists():
                            break
                        if code and not json.loads((root / "current.private").read_text())["code"]:
                            code = ""
                            page.locator("#pair").evaluate("el=>el.textContent=''")
                            page.locator("#guide").evaluate("el=>el.textContent='已配对，请在手机开启接收。'")
                else:
                    page.wait_for_event("close", timeout=7200000)
            except BrowserError:
                if not page.is_closed():
                    print("本轮测试已结束")
        browser.close()


if __name__ == "__main__":
    main()
