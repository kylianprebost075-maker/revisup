"""Pause IA partagée entre les projets du PC (protocole : D:\\yt ia\\GPU_PAUSE_PROTOCOL.md).

Plusieurs nuits par semaine, le Studio YT-IA lance BeamNG.drive et a besoin de toute la carte graphique : il pose
un fichier `<pid>.flag` dans ~/.ai_pause/ (et dans Downloads/windows/logs/ai_pause/, le dossier du bot crypto),
arrête le serveur LM Studio, puis remet tout comme avant. Tant qu'un drapeau d'un processus VIVANT existe, RevisUP
n'appelle pas LM Studio et ne le redémarre pas : il passe par Claude ou par le tri par mots-clés, et reporte sa
synchronisation automatique. Un drapeau d'un processus mort est ignoré (et supprimé).
"""
from __future__ import annotations

import ctypes
import json
import time
from pathlib import Path

DOSSIERS = (Path.home() / ".ai_pause", Path.home() / "Downloads" / "windows" / "logs" / "ai_pause")
MESSAGE = "IA en pause (BeamNG)"
_cache: tuple[float, str | None] = (0.0, None)


class IAEnPause(RuntimeError):
    """Levée au lieu d'appeler LM Studio pendant une pause IA."""


def _vivant(pid: int) -> bool:
    """Processus encore en vie ? (API Windows, sans psutil ; ne JAMAIS utiliser os.kill(pid, 0) sous Windows)."""
    if pid <= 0:
        return False
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5  # accès refusé : le processus existe
    try:
        code = ctypes.c_ulong()
        return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
    finally:
        k.CloseHandle(h)


def ai_paused() -> str | None:
    """Raison de la pause si un programme a demandé toute la carte graphique, sinon None (résultat gardé 5 s)."""
    global _cache
    if time.monotonic() - _cache[0] < 5:
        return _cache[1]
    raison = None
    for dossier in DOSSIERS:
        if not dossier.is_dir():
            continue
        for drapeau in dossier.glob("*.flag"):
            try:
                pid = int(drapeau.stem)
            except ValueError:
                continue
            if _vivant(pid):
                try:
                    raison = json.loads(drapeau.read_text(encoding="utf-8")).get("reason") or MESSAGE
                except Exception:
                    raison = MESSAGE
                break
            try:
                drapeau.unlink()  # drapeau périmé (processus mort)
            except OSError:
                pass
        if raison:
            break
    _cache = (time.monotonic(), raison)
    return raison
