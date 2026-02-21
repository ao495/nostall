import json
from pathlib import Path

from .base_template import MiniTemplate


class TemplateLoader:
    BASE_DIR = Path(__file__).resolve().parent.parent / "mini_templates"

    def load(self, template_name: str) -> MiniTemplate:
        folder = self.BASE_DIR / template_name
        if not folder.exists():
            raise FileNotFoundError(f"Template '{template_name}' not found")

        logic_path = folder / "logic.py"
        if not logic_path.exists():
            raise FileNotFoundError(f"{logic_path} missing")

        spec = {}
        exec(logic_path.read_text(encoding="utf-8"), spec)

        if "Template" not in spec:
            raise RuntimeError("Template logic must define Template class")

        TemplateClass = spec["Template"]
        return TemplateClass({})
