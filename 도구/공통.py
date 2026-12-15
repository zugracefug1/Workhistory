# -*- coding: utf-8 -*-
"""공통: 경로, 기준 자료, 입력 읽기(읽기 전용). 여기서는 아무 파일도 쓰지 않는다."""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
기준 = ROOT / "기준"
입력 = ROOT / "입력"
장부파일 = ROOT / "장부" / "작업현황장부.xlsx"
일일출력 = ROOT / "출력" / "일일"
주간출력 = ROOT / "출력" / "주간"
양식 = ROOT / "양식" / "팀장보고_양식.hwpx"

GROUPS = ["상주", "주간", "야간"]
COLS = ["일자", "근무조", "작성자", "작업구분", "설비코드", "설비명", "작업내용", "조치결과", "작업시간", "비고"]
필수 = COLS[:-1]  # 비고만 선택
작업구분값 = ["고장", "정기", "개선"]
조치결과값 = ["완료", "추가작업필요", "진행중", "자재대기"]
상태값 = ["점검완료", "추가작업필요", "진행중", "자재대기", "미확인", "제외"]
미종결 = {"추가작업필요", "진행중", "자재대기", "미확인"}
제안매핑 = {"완료": "점검완료", "추가작업필요": "추가작업필요", "진행중": "진행중", "자재대기": "자재대기"}


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def 날짜(s):
    if isinstance(s, date):
        return s if not isinstance(s, datetime) else s.date()
    return date.fromisoformat(str(s).strip())


def 빈칸(v):
    return v is None or (isinstance(v, str) and v.strip() == "")


def _시트(path):
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    return rows


def 팀원명부():
    rows = _시트(기준 / "팀원명부.xlsx")
    h = list(rows[0])
    return [dict(zip(h, r)) for r in rows[1:] if r and r[0]]


def 설비목록():
    rows = _시트(기준 / "설비목록.xlsx")
    h = list(rows[0])
    return {r[0]: dict(zip(h, r)) for r in rows[1:] if r and r[0]}


def 근무대상(사람, d):
    return 사람["근무일"] == "매일" or d.weekday() < 5


def 하루입력(d):
    """그날 입력 행 목록. 각 행에 _키('주간.xlsx:4'), _파일, _행 을 붙인다."""
    folder = 입력 / d.isoformat()
    rows, files = [], {}
    for g in GROUPS:
        p = folder / f"{g}.xlsx"
        files[g] = p.exists()
        if not p.exists():
            continue
        data = _시트(p)
        head = [str(x).strip() if x is not None else "" for x in data[0]]
        for i, r in enumerate(data[1:], start=2):
            if r is None or all(빈칸(v) for v in r):
                continue
            row = {c: (r[head.index(c)] if c in head and head.index(c) < len(r) else None) for c in COLS}
            for c in COLS:
                if isinstance(row[c], str):
                    row[c] = row[c].strip()
            row.update(_키=f"{g}.xlsx:{i}", _파일=f"{g}.xlsx", _행=i, _그룹=g)
            rows.append(row)
    return rows, files


def 주차(d):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def 주간날짜(주):
    y, w = 주.split("-W")
    mon = date.fromisocalendar(int(y), int(w), 1)
    return [mon + timedelta(days=i) for i in range(7)]


def json읽기(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def json쓰기(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
