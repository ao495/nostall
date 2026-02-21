"""
generate_service_ids.py
NoStall OS - サービスID自動生成ツール

全サービス（Commander / Hub / Boot / Mini）に一意のIDを自動付与
"""
import os
import json
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]  # no_stall_ai

SERVICE_GROUPS = {
    "commander": "S-0001",
    "hub": "S-0002",
    "boot": "S-0003",
    # Mini 系
    "clarify_mini": "S-0101",
    "fix_mini": "S-0102",
    "check_mini": "S-0103",
    "generate_mini": "S-0104",
    "github_mini": "S-0105",
    "port_watch_mini": "S-0201",
    "network_watch_mini": "S-0202",
    "recovery_mini": "S-0301",
    "recovery_analyzer_mini": "S-0302",
    "error_detect_mini": "S-0401",
    "self_audit_mini": "S-0501",
    "reasoning_log_mini": "S-0601",
    "aggregator_mini": "S-0701",
    "meta_autoheal_optimizer": "S-1001",
}


def generate_instance_id():
    """ランダムな Instance ID を発行"""
    return "I-" + uuid.uuid4().hex[:8].upper()


def write_service_info(path: Path, service_type: str):
    """service_info.json を生成"""
    info_file = path / "service_info.json"
    instance_id = generate_instance_id()
    
    data = {
        "service_type": service_type,
        "instance_id": instance_id,
        "version": "1.0.0",
    }
    
    with open(info_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"[OK] {path.name}: service_info.json 生成 (type={service_type}, id={instance_id})")


def main():
    """メイン処理"""
    minis_dir = BASE / "no_stall" / "minis"
    
    print("=" * 60)
    print("  NoStall OS - Service ID Generator")
    print("=" * 60)
    print()
    
    # Commander / Hub / Boot
    system_services = {
        "commander": BASE / "no_stall",
        "hub": BASE / "no_stall",
        "boot": BASE / "no_stall" / "boot",
    }
    
    print("[1] System Services...")
    for name, folder in system_services.items():
        if name == "commander":
            # Commanderはno_stall直下にservice_info.jsonを配置
            info_file = folder / "service_info.json"
            if SERVICE_GROUPS.get(name):
                instance_id = generate_instance_id()
                data = {
                    "service_type": SERVICE_GROUPS[name],
                    "instance_id": instance_id,
                    "version": "1.0.0",
                }
                with open(info_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                print(f"[OK] Commander: service_info.json 生成 (type={SERVICE_GROUPS[name]}, id={instance_id})")
        
        elif name == "hub":
            # Hubもno_stall直下にservice_info.jsonを配置
            info_file = folder / "service_info.json"
            if SERVICE_GROUPS.get(name):
                instance_id = generate_instance_id()
                data = {
                    "service_type": SERVICE_GROUPS[name],
                    "instance_id": instance_id,
                    "version": "1.0.0",
                }
                with open(info_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                print(f"[OK] Hub: service_info.json 生成 (type={SERVICE_GROUPS[name]}, id={instance_id})")
        
        elif folder.exists() and SERVICE_GROUPS.get(name):
            write_service_info(folder, SERVICE_GROUPS[name])
    
    # Mini 系
    print()
    print("[2] Mini Services...")
    mini_count = 0
    for folder in minis_dir.iterdir():
        if not folder.is_dir():
            continue
        
        service_name = folder.name
        stype = SERVICE_GROUPS.get(service_name)
        
        if stype:
            # service.pyがあるMiniのみ
            service_file = folder / "service.py"
            if service_file.exists():
                write_service_info(folder, stype)
                mini_count += 1
    
    print()
    print("=" * 60)
    print(f"Complete! {mini_count} Mini services have been assigned IDs.")
    print("=" * 60)


if __name__ == "__main__":
    main()

