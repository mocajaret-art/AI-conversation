"""
crew/__init__.py
CrewAI 导入修复 —— 仅负责 patch 存储路径
"""

from pathlib import Path

_WORKSPACE = Path(__file__).resolve().parent.parent

def _apply_patches():
    import crewai_core.paths as cr_paths
    cr_paths.db_storage_path = lambda: str(_WORKSPACE / ".crewai_storage")
    import crewai_core.token_manager as tm
    @staticmethod
    def _patched_secure_path():
        p = _WORKSPACE / ".crewai_creds"
        p.mkdir(parents=True, exist_ok=True)
        return p
    tm.TokenManager._get_secure_storage_path = _patched_secure_path
    (_WORKSPACE / ".crewai_storage").mkdir(parents=True, exist_ok=True)

_apply_patches()
