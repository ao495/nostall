# GitHub Integration - Optional Paid Version

GitHub READMEに埋め込むためのセクションです。

## 推奨配置位置

READMEの最後（使用例・ライセンスの前）に配置。

## パターンA：ミニマル版（推奨・GitHub README向け）

```markdown
## Optional Paid Version (License Guard CLI)

An optional helper tool is available on Gumroad for those who want lightweight automated decision assistance.

- **Price**: ¥300 (one-time)
- **Platform**: Gumroad
- **Details & Purchase**: https://kuroneko74.gumroad.com/l/pwpvo

*This tool provides decision advice based on your CLI logs — it does NOT modify your workflows.*
```

**配置位置**: READMEの最後（「将来の拡張候補」の後）

## パターンB：やや詳しい版

```markdown
## Optional Paid Version (License Guard CLI)

An optional helper tool is available on Gumroad for those who want lightweight automated decision assistance for CLI operations.

**What it does:**
- Provides decision advice based on execution logs
- Completely offline-capable (after initial license setup)
- Does NOT modify your existing workflows

**What it does NOT do:**
- Execute commands
- Modify files
- Generate code
- Replace your decision-making

- **Price**: ¥300 (one-time)
- **Platform**: Gumroad
- **Details & Purchase**: https://kuroneko74.gumroad.com/l/pwpvo
```

## パターンC：技術寄り版

```markdown
## Optional Paid Version (License Guard CLI)

A paid version with enhanced license management and usage tracking is available on Gumroad.

**Key Features:**
- Local license validation (fully offline after setup)
- Monthly usage limits (5,000 judgments/month)
- Production-ready license management

**Technical Details:**
- Standard library only (no dependencies)
- Works with any CLI tool
- Exit code-based integration

- **Price**: ¥300 (one-time)
- **Platform**: Gumroad
- **Details & Purchase**: https://kuroneko74.gumroad.com/l/pwpvo

*This is an optional enhancement. The core functionality is available for free in this repository.*
```

## パターンD：実例寄り版

```markdown
## Optional Paid Version (License Guard CLI)

**Use Case Example:**

```bash
# Generate logs
logrun.py "your_command"

# Get decision advice
python judge.py logs/logrun_bundled.jsonl

# Output: {"decision": "observe", "reason": "...", "confidence": 0.8}
```

For production use with license management and usage tracking, see:

- **Price**: ¥300 (one-time)
- **Platform**: Gumroad  
- **Details & Purchase**: https://kuroneko74.gumroad.com/l/pwpvo
```

## 設計思想

### GitHub READMEの原則

1. **売り込み色を消す** - 「選択肢」として提示
2. **Optionalを強調** - 必須ではないことを明示
3. **価格を明示** - 透明性で信頼を構築
4. **リンクは外部** - Gumroadページで詳細を完結

### なぜこの構成が強いか

- GitHubユーザーは「売るためのREADME」を嫌う
- 一方で「選択肢としての外部リンク」は歓迎される
- 価格が明示されていると安心感が出る

このバランスが、実売率を下げずに導線を強化する。

## 選択ガイド

- **ミニマル版**: 技術者向け・シンプル重視
- **やや詳しい版**: 機能説明も欲しい場合
- **技術寄り版**: 開発者向け・技術的詳細重視
- **実例寄り版**: 使い方が見たい場合

## カスタマイズ

価格やリンクは環境に応じて変更してください：

```markdown
- **Price**: ¥300 (one-time)  # 価格を変更
- **Details & Purchase**: YOUR_GUMROAD_LINK  # リンクを変更
```

