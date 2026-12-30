"""Build the contact APK with Android SDK 35; signing material stays outside the checkout."""

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SDK = Path(os.environ["ANDROID_SDK_ROOT"])
TOOLS = SDK / "build-tools" / "35.0.0"
JAVA = Path(os.environ["JAVA_HOME"]) / "bin"
EXT = ".exe" if os.name == "nt" else ""


def run(*args):
    subprocess.run(args, check=True)


def build(out, keystore):
    if out.exists() or not keystore.is_file():
        raise ValueError("请选择新的输出位置和有效签名文件")
    with tempfile.TemporaryDirectory() as d:
        before = Path.cwd()
        try:
            os.chdir(d)
            shutil.copyfile(SDK / "platforms/android-35/android.jar", "android.jar")
            shutil.copyfile(ROOT / "dialer/AndroidManifest.xml", "AndroidManifest.xml")
            run(
                TOOLS / ("aapt" + EXT),
                "package",
                "-f",
                "-M",
                "AndroidManifest.xml",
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
                "-bootclasspath",
                "android.jar" + os.pathsep + str(TOOLS / "core-lambda-stubs.jar"),
                "-d",
                ".",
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
            )
            with zipfile.ZipFile("base.apk", "a") as z:
                z.write("classes.dex")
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
