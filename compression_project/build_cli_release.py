import os
import shutil
import subprocess
import argparse
from datetime import datetime
from pathlib import Path
import sys

# === 設定 ===
PROJECT_NAME = "compression_cli"
SOURCE_MAIN = "compression_cli.py"
DIST_DIR = Path("dist")
PYINSTALLER_CMD = [
    sys.executable, "-m", "PyInstaller", "--onefile", "--clean",
    "--name", PROJECT_NAME, SOURCE_MAIN
]


def run_pyinstaller():
    print(f" PyInstallerで {SOURCE_MAIN} をビルド中...")
    subprocess.run(PYINSTALLER_CMD, check=True)
    exe_path = Path("dist") / f"{PROJECT_NAME}.exe"
    if exe_path.exists():
        print(f" EXE生成完了: {exe_path}")
    else:
        raise FileNotFoundError("❌ EXEファイルが見つかりません。PyInstallerに失敗した可能性があります。")
    return exe_path


def create_release_folder(version: str, exe_path: Path, output_dir: Path):
    release_dir = output_dir / f"{PROJECT_NAME}_{version}"
    release_dir.mkdir(parents=True, exist_ok=True)

    # 配布に含めるファイルをコピー
    files_to_include = [
        exe_path,
        "README_ja.md",
        "requirements.txt",
        "sample_input.txt"
    ]
    for f in files_to_include:
        if Path(f).exists():
            shutil.copy(f, release_dir)
        else:
            print(f"⚠️  {f} が見つかりませんでした（スキップ）")

    print(f" 配布フォルダ作成完了: {release_dir}")
    return release_dir


def create_zip(release_dir: Path):
    zip_path = shutil.make_archive(str(release_dir), "zip", root_dir=release_dir)
    print(f" ZIP作成完了: {zip_path}")
    return zip_path


def main():
    parser = argparse.ArgumentParser(description="Build release package for compression_cli")
    parser.add_argument("--version", required=True, help="バージョン名 (例: v1.0.0)")
    parser.add_argument("--no-zip", action="store_true", help="ZIP作成をスキップ")
    parser.add_argument("--no-exe", action="store_true", help="EXE作成をスキップ")
    parser.add_argument("--output-dir", default="dist", help="出力ディレクトリを指定")
    args = parser.parse_args()

    version = args.version
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)

    print(f"\n Compression CLI リリースビルドを開始 ({version})")
    print(f"出力先: {output_dir.resolve()}\n")

    exe_path = None
    if not args.no_exe:
        exe_path = run_pyinstaller()

    release_dir = create_release_folder(version, exe_path, output_dir)

    if not args.no_zip:
        create_zip(release_dir)

    print("\nリリースパッケージ生成完了！")
    print(f"   - フォルダ: {release_dir}")
    print(f"   - ZIP: {release_dir}.zip\n")
    print("次のステップ:")
    print("   1. ZIPを note / Gumroad にアップロード")
    print("   2. README_ja.md の『実行例』を紹介に使用")


if __name__ == "__main__":
    main()