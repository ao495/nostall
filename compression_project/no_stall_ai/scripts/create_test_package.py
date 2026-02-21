"""
create_test_package.py
テストパッケージ作成スクリプト

Phase 1.5の検証用に最小限のPythonパッケージを作成
"""
import os
import sys
from pathlib import Path
from datetime import datetime

# プロジェクトルートを取得
BASE = Path(__file__).resolve().parents[1]
TEST_PACKAGES_DIR = BASE / "test_packages"
TEST_PACKAGE_NAME = "test_mini"
TEST_PACKAGE_DIR = TEST_PACKAGES_DIR / TEST_PACKAGE_NAME


def create_test_package():
    """テストパッケージを作成"""
    print(f"[CreateTestPackage] Creating test package: {TEST_PACKAGE_NAME}")
    
    # ディレクトリを作成
    TEST_PACKAGES_DIR.mkdir(exist_ok=True)
    TEST_PACKAGE_DIR.mkdir(exist_ok=True)
    
    # __init__.py
    init_file = TEST_PACKAGE_DIR / "__init__.py"
    init_file.write_text('"""Test Mini Package"""\n__version__ = "0.1.0"\n')
    print(f"[CreateTestPackage] Created: {init_file}")
    
    # main.py
    main_file = TEST_PACKAGE_DIR / "main.py"
    main_content = '''"""
Test Mini - Main module
"""
def hello():
    """Hello world function"""
    return "Hello from Test Mini!"


if __name__ == "__main__":
    print(hello())
'''
    main_file.write_text(main_content, encoding="utf-8")
    print(f"[CreateTestPackage] Created: {main_file}")
    
    # README.md
    readme_file = TEST_PACKAGE_DIR / "README.md"
    readme_content = f"""# Test Mini

Test package for NoStall Factory Layer verification.

## Installation

```bash
pip install -i https://test.pypi.org/simple/ test-mini
```

## Usage

```python
from test_mini import hello

print(hello())
```

## Version

0.1.0

## Created

{datetime.now().isoformat()}
"""
    readme_file.write_text(readme_content, encoding="utf-8")
    print(f"[CreateTestPackage] Created: {readme_file}")
    
    # pyproject.toml
    pyproject_file = TEST_PACKAGE_DIR / "pyproject.toml"
    pyproject_content = '''[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "test-mini"
version = "0.1.0"
description = "Test package for NoStall Factory Layer verification"
readme = "README.md"
requires-python = ">=3.8"
authors = [
    {name = "NoStall", email = "test@nostall.ai"}
]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.8",
    "Programming Language :: Python :: 3.9",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
]
dependencies = []

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "black>=22.0",
]

[project.urls]
Homepage = "https://github.com/nostall/test-mini"
Documentation = "https://github.com/nostall/test-mini"
Repository = "https://github.com/nostall/test-mini"
'''
    pyproject_file.write_text(pyproject_content, encoding="utf-8")
    print(f"[CreateTestPackage] Created: {pyproject_file}")
    
    # setup.cfg (後方互換性のため)
    setup_cfg_file = TEST_PACKAGE_DIR / "setup.cfg"
    setup_cfg_content = '''[metadata]
name = test-mini
version = 0.1.0
author = NoStall
author_email = test@nostall.ai
description = Test package for NoStall Factory Layer verification
long_description = file: README.md
long_description_content_type = text/markdown
url = https://github.com/nostall/test-mini
classifiers =
    Development Status :: 3 - Alpha
    Intended Audience :: Developers
    License :: OSI Approved :: MIT License
    Programming Language :: Python :: 3
    Programming Language :: Python :: 3.8
    Programming Language :: Python :: 3.9
    Programming Language :: Python :: 3.10
    Programming Language :: Python :: 3.11

[options]
packages = find:
python_requires = >=3.8
install_requires =

[options.packages.find]
where = .
'''
    setup_cfg_file.write_text(setup_cfg_content, encoding="utf-8")
    print(f"[CreateTestPackage] Created: {setup_cfg_file}")
    
    # LICENSE (MIT)
    license_file = TEST_PACKAGE_DIR / "LICENSE"
    license_content = '''MIT License

Copyright (c) 2024 NoStall

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''
    license_file.write_text(license_content, encoding="utf-8")
    print(f"[CreateTestPackage] Created: {license_file}")
    
    print(f"\n[CreateTestPackage] [OK] Test package created successfully!")
    print(f"[CreateTestPackage] Location: {TEST_PACKAGE_DIR}")
    print(f"\n[CreateTestPackage] Next steps:")
    print(f"  1. Review the package structure")
    print(f"  2. Set up authentication (.pypirc, GITHUB_TOKEN, STRIPE_SECRET_KEY)")
    print(f"  3. Run verification commands (see docs/PHASE_1_5_VERIFICATION_GUIDE.md)")


if __name__ == "__main__":
    try:
        create_test_package()
    except Exception as e:
        print(f"[CreateTestPackage] [ERROR] Error: {e}", file=sys.stderr)
        sys.exit(1)

