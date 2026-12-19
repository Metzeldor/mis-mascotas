#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Conecta Claude Code con las mascotas: conectar_claude.py [--quitar]

Añade a ~/.claude/settings.json unos avisos (hooks) que solo escriben una palabra
en una carpeta temporal. No leen la conversación ni cambian lo que hace Claude.
Con --quitar los elimina. El resto de la configuración no se toca.
"""
import json
import os
import shutil
import sys

MARCA = "/gato-escritorio"
AVISOS = (                       # evento de Claude Code, filtro, palabra
    ("UserPromptSubmit", None, "trabaja"),
    ("PostToolUse", None, "trabaja"),
    ("PostToolUseFailure", None, "trabaja"),
    ("PreToolUse", "AskUserQuestion|ExitPlanMode", "espera"),
    ("Notification", "permission_prompt|elicitation_dialog", "espera"),
    ("Notification", "idle_prompt", "reposo"),
    ("Stop", None, "termina"),
    ("StopFailure", None, "reposo"),
    ("SessionEnd", None, "reposo"),
)


def orden(palabra):
    """Si las mascotas están cerradas, la carpeta no existe y no hace nada."""
    return (f'd="$XDG_RUNTIME_DIR{MARCA}"; '
            f'[ -d "$d" ] && echo {palabra} 2>/dev/null > "$d/$PPID"; exit 0')


def quitar(cfg):
    ganchos = cfg.get("hooks") or {}
    for evento in list(ganchos):
        grupos = []
        for g in ganchos[evento]:
            otros = [h for h in g.get("hooks", [])
                     if f"XDG_RUNTIME_DIR{MARCA}" not in h.get("command", "")]
            if otros or not g.get("hooks"):
                grupos.append({**g, "hooks": otros} if g.get("hooks") else g)
        if grupos:
            ganchos[evento] = grupos
        else:
            del ganchos[evento]
    if not ganchos:
        cfg.pop("hooks", None)


def poner(cfg):
    quitar(cfg)                                  # repetirlo no los duplica
    ganchos = cfg.setdefault("hooks", {})
    for evento, filtro, palabra in AVISOS:
        grupo = {"matcher": filtro} if filtro else {}
        grupo["hooks"] = [{"type": "command", "command": orden(palabra), "timeout": 5}]
        ganchos.setdefault(evento, []).append(grupo)


def main(args):
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    ruta = os.path.realpath(os.path.join(base, "settings.json"))
    cfg = {}
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            cfg = json.load(f)                   # si está mal escrito, no lo toca
        shutil.copy2(ruta, ruta + ".antes-mascotas")
    elif not os.path.isdir(base):
        return "No encuentro Claude Code (~/.claude)."
    (quitar if "--quitar" in args else poner)(cfg)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if os.path.exists(ruta):
        shutil.copymode(ruta, tmp)
    os.replace(tmp, ruta)
    print("Avisos quitados." if "--quitar" in args else "Claude Code conectado.", ruta)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
