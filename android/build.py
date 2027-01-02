"""Build the contact APK with Android SDK 35; signing material stays outside the checkout."""

import hashlib
import ipaddress
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SDK = Path(os.environ["ANDROID_SDK_ROOT"])
TOOLS = SDK / "build-tools" / "35.0.0"
JAVA = Path(os.environ["JAVA_HOME"]) / "bin"
EXT = ".exe" if os.name == "nt" else ""
LIBS = {
    "okhttp3/okhttp/3.14.9/okhttp-3.14.9.jar": "2570fab55515cbf881d7a4ceef49fc515490bc027057e666776a2832465aeca0",
    "okio/okio/1.17.2/okio-1.17.2.jar": "f80ce42d2ffac47ad4c47e1d6f980d604d247ceb1a886705cf4581ab0c9fe2b8",
}


def dependencies():
    folder = Path(os.getenv("BJA_LIBS", SDK.parent / "voice-libs")).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, digest in LIBS.items():
        target = folder / Path(name).name
        if target.exists():
            data = target.read_bytes()
        else:
            url = "https://repo.maven.apache.org/maven2/com/squareup/" + name
            with urllib.request.urlopen(url, timeout=30) as r:
                data = r.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("依赖校验失败 " + target.name)
        if not target.exists():
            target.write_bytes(data)
        paths.append(target)
    return paths


def run(*args):
    subprocess.run(args, check=True)


def build(out, keystore):
    if out.exists() or not keystore.is_file():
        raise ValueError("请选择新的输出位置和有效签名文件")
    libs = dependencies()
    lab = os.getenv("BJA_USB_CERT")
    field = os.getenv("BJA_FIELD_HOST")
    host, port = "127.0.0.1", 18443
    if field:
        host = str(ipaddress.IPv4Address(field))
        if not lab or not any(ipaddress.ip_address(host) in ipaddress.ip_network(net)
                              for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            raise ValueError("无线联测仅接受带独立证书的内网地址")
        port = 18446 if host == "10.0.2.2" else 18447
    with tempfile.TemporaryDirectory() as d:
        before = Path.cwd()
        try:
            os.chdir(d)
            shutil.copyfile(SDK / "platforms/android-35/android.jar", "android.jar")
            manifest = (ROOT / "dialer/AndroidManifest.xml").read_text("utf8")
            shutil.copytree(ROOT / "res", "res")
            if lab:
                manifest = manifest.replace(
                    'package="cn.baijiaan.dialer.lab"',
                    'package="cn.baijiaan.dialer.lab.isolated"',
                ).replace(
                    "<application ",
                    '<application android:networkSecurityConfig="@xml/usb" ',
                )
                Path("res/xml").mkdir(exist_ok=True)
                Path("res/raw").mkdir(exist_ok=True)
                cert = Path(lab).read_bytes()
                if (
                    not cert.startswith(b"-----BEGIN CERTIFICATE-----")
                    or b"PRIVATE" in cert
                ):
                    raise ValueError("仅接受公开测试证书")
                Path("res/raw/local.pem").write_bytes(cert)
                Path("res/xml/usb.xml").write_text(
                    '<network-security-config><domain-config cleartextTrafficPermitted="false">'
                    f'<domain>{host}</domain><trust-anchors><certificates src="@raw/local"/>'
                    "</trust-anchors></domain-config></network-security-config>",
                    "utf8",
                )
            if field:
                manifest = manifest.replace('lab.isolated"', 'lab.field"').replace(
                    'android:label="百家安"', 'android:label="百家安·联测"')
            Path("LabConfig.java").write_text(
                'package cn.baijiaan.dialer; final class LabConfig {'
                f'static final boolean FIELD={str(bool(field)).lower()};'
                f'static final String BASE="https://{host}:{port}/link18/";'
                '}', "utf8")
            Path("AndroidManifest.xml").write_text(manifest, "utf8")
            run(
                TOOLS / ("aapt" + EXT),
                "package",
                "-f",
                "-M",
                "AndroidManifest.xml",
                "-S",
                "res",
                "-I",
                "android.jar",
                "-F",
                "base.apk",
            )
            run(
                JAVA / ("javac" + EXT),
                "-encoding",
                "UTF-8",
                "-source",
                "8",
                "-target",
                "8",
                "-classpath",
                os.pathsep.join(map(str, libs)),
                "-bootclasspath",
                "android.jar" + os.pathsep + str(TOOLS / "core-lambda-stubs.jar"),
                "-d",
                ".",
                "LabConfig.java",
                *sorted((ROOT / "dialer").glob("*.java")),
            )
            run(
                JAVA / ("java" + EXT),
                "-cp",
                TOOLS / "lib/d8.jar",
                "com.android.tools.r8.D8",
                "--min-api",
                "26",
                "--lib",
                "android.jar",
                "--output",
                ".",
                *sorted(Path("cn").rglob("*.class")),
                *libs,
            )
            with zipfile.ZipFile("base.apk", "a") as z:
                z.write("classes.dex")
                z.write(
                    ROOT.parent / "frontend/stage/assets/poses.png", "assets/poses.png"
                )
                z.write(ROOT.parent / "LICENSE", "assets/LICENSE")
                z.writestr(
                    "assets/NOTICE",
                    "OkHttp 3.14.9 and Okio 1.17.2, Copyright Square, Inc. Apache License 2.0.",
                )
                with zipfile.ZipFile(libs[0]) as lib:
                    name = "okhttp3/internal/publicsuffix/publicsuffixes.gz"
                    z.writestr(name, lib.read(name))
            run(TOOLS / ("zipalign" + EXT), "-f", "4", "base.apk", "aligned.apk")
            signer = [JAVA / ("java" + EXT), "-jar", TOOLS / "lib/apksigner.jar"]
            run(
                *signer,
                "sign",
                "--ks",
                keystore,
                "--ks-pass",
                "env:BJA_SIGN_PASS",
                "--out",
                "app.apk",
                "aligned.apk",
            )
            run(*signer, "verify", "--verbose", "app.apk")
            shutil.copyfile("app.apk", out)
        finally:
            os.chdir(before)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(), Path(os.environ["BJA_SIGN_STORE"]).resolve())
