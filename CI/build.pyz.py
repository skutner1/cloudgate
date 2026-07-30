import os
import platform
import subprocess
import sys
from pathlib import Path

OUTPUT_DIR = Path("dist")
ENTRYPOINT = "cloudgate.main:main"
OUTPUT_FILE = OUTPUT_DIR / "cloudgate.pyz"


def prep_output_dir():
    OUTPUT_DIR.mkdir(exist_ok=True)
    if OUTPUT_FILE.exists():
        OUTPUT_FILE.unlink()
        print(f"✅ Removed old output: {OUTPUT_FILE}")
    print(f"🧹 Output directory clean: {OUTPUT_DIR}")


def configure_platform_env():
    env = os.environ.copy()
    osname = sys.platform
    arch = platform.machine()
    print(f"🖥️ Detected OS: {osname}, Architecture: {arch}")

    if osname == "darwin":
        print(f"⚙️ Building native macOS ({arch}) build.")
    elif osname.startswith("linux"):
        print(f"⚙️ Building native Linux ({arch}) build.")
    elif osname == "win32":
        print(f"⚙️ Building native Windows ({arch}) build.")
    else:
        print(f"⚠️ Unknown platform ({osname}/{arch}); using default env.")
    return env


def run_shiv_build(env):
    print(f"📦 Building {OUTPUT_FILE.name}…")
    cmd = [
        "shiv",
        "-c",
        "cloudgate",
        "-e",
        ENTRYPOINT,
        "-o",
        str(OUTPUT_FILE),
        ".",
    ]

    print("→ shiv command:")
    print("  " + " \\\n  ".join(cmd))

    try:
        subprocess.run(cmd, check=True, env=env)
        print("✅ Shiv build succeeded.")
    except subprocess.CalledProcessError as e:
        print(f"❌ Shiv build failed! Error: {e.stderr.strip() if e.stderr else e}")
        sys.exit(e.returncode)
    except FileNotFoundError:
        print("❌ 'shiv' not found; ensure it's installed in your Poetry environment.")
        sys.exit(1)


def build():
    prep_output_dir()
    env = configure_platform_env()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    run_shiv_build(env)


if __name__ == "__main__":
    build()
