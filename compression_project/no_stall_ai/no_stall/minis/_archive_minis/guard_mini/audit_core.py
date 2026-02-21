"""audit_core.py - コード監査（静的解析＋危険検知）"""

import re
import ast
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

AUDIT_LOG_FILE = Path(__file__).parent / "guard_audit_log.jsonl"

# 禁止インポート
FORBIDDEN_IMPORTS = [
    "os",
    "subprocess",
    "shutil",
    "sys",
    "socket",
    "urllib",
    "requests",
    "http",
    "ftplib",
    "smtplib",
    "pickle",
    "marshal",
    "eval",
    "exec",
    "__import__"
]

# 危険な文字列パターン
DANGEROUS_PATTERNS = [
    (r"rm\s+-rf", "File deletion command"),
    (r"del\s+/[qf]", "Windows deletion command"),
    (r"taskkill", "Process termination"),
    (r"shutdown", "System shutdown"),
    (r"format\s+[a-z]:", "Disk format"),
    (r"format\s+/", "Disk format"),
    (r"rd\s+/s", "Directory removal"),
    (r"rd\s+/q", "Directory removal"),
    (r"rmdir\s+/s", "Directory removal"),
    (r"rmdir\s+/q", "Directory removal"),
    (r"wget\s+", "Network download"),
    (r"curl\s+", "Network request"),
    (r"powershell", "PowerShell execution"),
    (r"cmd\s+/c", "Command execution"),
    (r"bash\s+-c", "Bash execution"),
]

# 危険な関数呼び出しパターン
DANGEROUS_FUNCTIONS = [
    r"os\.system\s*\(",
    r"os\.popen\s*\(",
    r"subprocess\.(run|call|Popen)\s*\(",
    r"eval\s*\(",
    r"exec\s*\(",
    r"__import__\s*\(",
    r"compile\s*\(",
    r"open\s*\([^)]*['\"]w",  # 書き込みモードのopen
    r"open\s*\([^)]*['\"]a",  # 追記モードのopen
    r"input\s*\(",
    r"raw_input\s*\(",
]

# 無限ループパターン
INFINITE_LOOP_PATTERNS = [
    r"while\s+True\s*:",
    r"while\s+1\s*:",
    r"for\s+_\s+in\s+range\s*\(\s*999999",
    r"for\s+_\s+in\s+range\s*\(\s*99999",
    r"for\s+_\s+in\s+range\s*\(\s*9999",
]


def parse_ast_safely(code: str) -> Optional[ast.AST]:
    """ASTパース（安全に）"""
    try:
        return ast.parse(code)
    except SyntaxError:
        return None
    except Exception:
        return None


def check_static_imports(code: str, ast_tree: Optional[ast.AST]) -> List[str]:
    """静的インポートチェック"""
    violations = []
    
    # ASTからインポートを抽出
    if ast_tree:
        for node in ast.walk(ast_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module_name = alias.name.split('.')[0]
                    if module_name in FORBIDDEN_IMPORTS:
                        violations.append(f"import {module_name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    module_name = node.module.split('.')[0]
                    if module_name in FORBIDDEN_IMPORTS:
                        violations.append(f"from {module_name} import")
    
    # 正規表現でもチェック（ASTパース失敗時のフォールバック）
    for forbidden in FORBIDDEN_IMPORTS:
        pattern = rf"import\s+{re.escape(forbidden)}\b|from\s+{re.escape(forbidden)}\s+import"
        if re.search(pattern, code, re.IGNORECASE):
            if f"import {forbidden}" not in violations:
                violations.append(f"import {forbidden}")
    
    return violations


def check_dangerous_patterns(code: str) -> List[Tuple[str, str]]:
    """危険なパターンをチェック"""
    violations = []
    
    # 危険な文字列パターン
    for pattern, description in DANGEROUS_PATTERNS:
        if re.search(pattern, code, re.IGNORECASE):
            violations.append((pattern, description))
    
    # 危険な関数呼び出し
    for pattern in DANGEROUS_FUNCTIONS:
        if re.search(pattern, code, re.IGNORECASE):
            violations.append((pattern, "Dangerous function call"))
    
    return violations


def check_infinite_loops(code: str) -> List[str]:
    """無限ループパターンをチェック"""
    violations = []
    
    for pattern in INFINITE_LOOP_PATTERNS:
        if re.search(pattern, code, re.IGNORECASE):
            violations.append(pattern)
    
    return violations


def calculate_risk_level(
    import_violations: List[str],
    dangerous_patterns: List[Tuple[str, str]],
    infinite_loops: List[str]
) -> float:
    """リスクレベルを計算（0-100）"""
    risk = 0.0
    
    # インポート違反（各10点）
    risk += len(import_violations) * 10
    
    # 危険パターン（各15点）
    risk += len(dangerous_patterns) * 15
    
    # 無限ループ（20点）
    risk += len(infinite_loops) * 20
    
    # 組み合わせによる追加リスク
    if len(import_violations) > 0 and len(dangerous_patterns) > 0:
        risk += 10  # 複合リスク
    
    return min(100.0, risk)


def audit_code_safety(code: str, code_id: Optional[str] = None) -> Dict[str, Any]:
    """
    コードの安全性を監査
    
    Parameters
    ----------
    code : str
        監査するコード
    code_id : Optional[str]
        コードID（ログ用）
    
    Returns
    -------
    Dict[str, Any]
        監査結果
    """
    # ASTパース
    ast_tree = parse_ast_safely(code)
    
    # 静的チェック
    import_violations = check_static_imports(code, ast_tree)
    dangerous_patterns = check_dangerous_patterns(code)
    infinite_loops = check_infinite_loops(code)
    
    # リスクレベル計算
    risk_level = calculate_risk_level(import_violations, dangerous_patterns, infinite_loops)
    
    # 安全性判定（リスクレベルが30未満なら安全）
    safe = risk_level < 30.0
    
    # 違反リスト
    violations = []
    if import_violations:
        violations.extend(import_violations)
    if dangerous_patterns:
        violations.extend([desc for _, desc in dangerous_patterns])
    if infinite_loops:
        violations.append("Infinite loop detected")
    
    # 推奨事項
    recommendations = []
    if import_violations:
        recommendations.append("Remove forbidden imports")
    if dangerous_patterns:
        recommendations.append("Remove system-level operations")
    if infinite_loops:
        recommendations.append("Add loop termination conditions")
    
    result = {
        "safe": safe,
        "risk_level": round(risk_level, 2),
        "violations": violations,
        "import_violations": import_violations,
        "dangerous_patterns": [desc for _, desc in dangerous_patterns],
        "infinite_loops": infinite_loops,
        "recommendation": "; ".join(recommendations) if recommendations else "Code appears safe",
        "code_length": len(code),
        "code_id": code_id or "unknown"
    }
    
    # ログ記録
    log_audit(result, code)
    
    return result


def log_audit(audit_result: Dict[str, Any], code: str):
    """監査結果をログに記録"""
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "code_id": audit_result.get("code_id", "unknown"),
        "safe": audit_result.get("safe", False),
        "risk_level": audit_result.get("risk_level", 0.0),
        "violations": audit_result.get("violations", []),
        "code_preview": code[:200] + ("..." if len(code) > 200 else ""),
        "code_length": len(code)
    }
    
    AUDIT_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(AUDIT_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")


def get_audit_statistics(window: int = 100) -> Dict[str, Any]:
    """監査統計を取得"""
    if not AUDIT_LOG_FILE.exists():
        return {
            "total_audits": 0,
            "safe_count": 0,
            "unsafe_count": 0,
            "avg_risk_level": 0.0,
            "safety_score": 0.0
        }
    
    try:
        with open(AUDIT_LOG_FILE, "r", encoding="utf-8") as f:
            lines = [line for line in f if line.strip()]
            recent_lines = lines[-window:]
        
        audits = []
        for line in recent_lines:
            try:
                audits.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        
        if not audits:
            return {
                "total_audits": 0,
                "safe_count": 0,
                "unsafe_count": 0,
                "avg_risk_level": 0.0,
                "safety_score": 0.0
            }
        
        total = len(audits)
        safe_count = sum(1 for a in audits if a.get("safe", False))
        unsafe_count = total - safe_count
        risk_levels = [a.get("risk_level", 0.0) for a in audits]
        avg_risk_level = sum(risk_levels) / len(risk_levels) if risk_levels else 0.0
        
        # Safety Score = 100 - (avg_risk_level * 2)
        safety_score = max(0.0, min(100.0, 100.0 - (avg_risk_level * 2)))
        
        return {
            "total_audits": total,
            "safe_count": safe_count,
            "unsafe_count": unsafe_count,
            "safe_ratio": round(safe_count / total * 100, 2) if total > 0 else 0.0,
            "avg_risk_level": round(avg_risk_level, 2),
            "safety_score": round(safety_score, 2)
        }
    except Exception as e:
        return {
            "total_audits": 0,
            "safe_count": 0,
            "unsafe_count": 0,
            "avg_risk_level": 0.0,
            "safety_score": 0.0,
            "error": str(e)
        }

