import ast
from pathlib import Path


def test_userupdate_is_top_level():
    p = Path(__file__).parents[1] / "models.py"
    src = p.read_text()
    tree = ast.parse(src)
    top_level_classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    assert 'UserUpdate' in top_level_classes, "UserUpdate must be defined at module level (not nested)"
