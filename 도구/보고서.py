# -*- coding: utf-8 -*-
"""마크다운 → HWPX (kordoc). 양식/팀장보고_양식.hwpx 를 만든 것과 같은 설정(보고서 프리셋·결재란 담당/팀장)을 쓴다.
--template 견본 방식은 표가 좁은 칸으로 눌려 쓰지 않는다(2026-12-15 렌더 확인)."""
import shutil
import subprocess


KORDOC = "kordoc@4.25.86"


def hwpx만들기(md_path, hwpx_path):
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        return False, "npx 없음 — HWPX 대신 마크다운만 만듦"
    cmd = [npx, "-y", KORDOC, "generate", str(md_path), "-o", str(hwpx_path), "--preset", "보고서", "--approval", "담당,팀장", "--no-page-numbers", "--pt", "10"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    ok = p.returncode == 0 and hwpx_path.exists()
    return ok, (p.stderr or p.stdout).strip().splitlines()[-1:] if not ok else "ok"


def 쪽수(hwpx_path):
    """kordoc render 로 SVG 쪽 수를 센다(1쪽 확인용). 실패하면 None."""
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    out = hwpx_path.with_suffix(".쪽확인")
    try:
        p = subprocess.run([npx, "-y", KORDOC, "render", str(hwpx_path), "--format", "png", "-d", str(out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        n = len(list(out.glob("*.png"))) if out.exists() else None
        return n if p.returncode == 0 else None
    finally:
        shutil.rmtree(out, ignore_errors=True)
