"""Build one plugin per skill, each holding only that skill, to eval a single-skill install.

claude plugin eval loads every skill in the plugin under test and has no way to hide one,
so a case about a skill installed without its partner needs a plugin without the partner.
Each folder next to this script is named after a skill and holds that skill's cases.

    python evals-single-skill/build.py       # prints the path of each plugin it built
    claude plugin eval <printed path> --scaffold ...

The skill is copied, not symlinked: the eval runner leaves symlinked skills out of the
skill list, though `claude plugin validate` accepts them. A rebuild replaces each plugin
it makes, so the copies can't drift from the source. The plugins are built outside the
repo, because `claude plugin eval .` also loads plugins nested inside it.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_OUT = Path(tempfile.gettempdir()) / "single-skill-plugins"
IGNORE = shutil.ignore_patterns("__pycache__")


def skills() -> list[str]:
    """The folders next to this script that are named after a skill in the repo."""
    return sorted(
        p.name
        for p in HERE.iterdir()
        if p.is_dir() and (ROOT / p.name / "SKILL.md").is_file()
    )


def build(out: Path) -> list[Path]:
    if out.resolve().is_relative_to(ROOT):
        raise ValueError(f"build the plugins outside the repo, not in {out}")
    plugins = []
    for skill in skills():
        plugin = out / f"{skill}-only"
        shutil.rmtree(plugin, ignore_errors=True)
        shutil.copytree(ROOT / skill, plugin / skill, ignore=IGNORE)
        shutil.copytree(HERE / skill, plugin / "evals", ignore=IGNORE)
        manifest = {
            "name": f"{skill}-only",
            "version": "0.0.0",
            "description": f"{skill} on its own, to eval a single-skill install",
            "skills": [f"./{skill}"],
        }
        (plugin / ".claude-plugin").mkdir()
        (plugin / ".claude-plugin/plugin.json").write_text(
            json.dumps(manifest, indent=2) + "\n"
        )
        plugins.append(plugin)
    return plugins


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    for plugin in build(out):
        print(plugin)
