# -*- coding: utf-8 -*-
"""작업현황 장부. 장부 파일을 쓰는 곳은 이 파일의 `장부_반영()` 하나뿐이다.

- 장부는 하나로 계속 이어진다. 행을 지우지 않고, 바뀔 때마다 변경이력을 덧붙인다.
- 엑셀 조치결과는 제안일 뿐이다. 사람이 말하지 않은 건은 '미확인'이 된다.
- 추가작업필요 목표일: 사람이 정하면 그 값, 아니면 (이미 있으면 유지) 보고일+3일.
"""
import os
from datetime import datetime, timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from 공통 import (상태값, 미종결, 일일출력, 장부파일, json읽기, 날짜, 빈칸)

현황열 = ["건ID", "설비코드", "설비명", "구역", "작업구분", "신규고장", "최초보고일", "최초작업내용",
         "최종보고일", "최종작업내용", "현재상태", "목표일", "목표일출처", "관련행"]
이력열 = ["기록시각", "보고일", "건ID", "항목", "이전값", "새값", "근거"]


class 장부오류(Exception):
    pass


def 장부_읽기():
    """(건 목록, 변경이력 목록). 장부가 없으면 둘 다 빈 목록. 읽기만 한다."""
    if not 장부파일.exists():
        return [], []
    wb = load_workbook(장부파일, read_only=True, data_only=True)
    def rows(name, cols):
        data = list(wb[name].iter_rows(values_only=True))[1:]
        return [{c: ("" if v is None else str(v)) for c, v in zip(cols, r)} for r in data if r and r[0]]
    cases, hist = rows("현황", 현황열), rows("변경이력", 이력열)
    wb.close()
    return cases, hist


def 반영한날짜(hist):
    return sorted({h["보고일"] for h in hist if h["항목"] == "일일반영"})


def 미종결건(cases):
    return [c for c in cases if c["현재상태"] in 미종결]


def _저장(cases, hist):
    장부파일.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    for ws, cols, data in ((wb.active, 현황열, cases), (wb.create_sheet(), 이력열, hist)):
        ws.title = "현황" if cols is 현황열 else "변경이력"
        ws.append(cols)
        for r in data:
            ws.append([r.get(c, "") for c in cols])
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="DDEBF7")
        ws.freeze_panes = "A2"
    tmp = 장부파일.with_suffix(".tmp.xlsx")
    wb.save(tmp)
    os.replace(tmp, 장부파일)


def 장부_반영(보고일, 결정):
    """그날 결정을 장부에 반영한다. 장부를 쓰는 유일한 함수.

    결정(dict, 출력/일일/날짜/결정.json):
      행별: [{"키": "주간.xlsx:4", "상태": "...", "목표일"?: "YYYY-MM-DD", "건ID"?: 후속으로 붙일 건}]
      건별: [{"건ID" 또는 "설비코드": "...", "상태"?: "...", "목표일"?: "..."}]   # 오늘 보고에 없는 장부 건
      완료_정기개선_점검완료: true/false   # 사람이 "완료인 정기·개선은 모두 점검완료"라고 말했을 때만 true
      근거: "결정.md" 등
    """
    d = 날짜(보고일)
    ds = d.isoformat()
    cases, hist = 장부_읽기()
    done = 반영한날짜(hist)
    if ds in done:
        raise 장부오류(f"{ds} 는 이미 장부에 반영됨 (다시 반영하지 않음)")
    if done and done[-1] > ds:
        raise 장부오류(f"{done[-1]} 까지 반영된 장부에 더 이른 날짜 {ds} 를 반영할 수 없음")
    점검 = json읽기(일일출력 / ds / "점검결과.json")
    행들 = {r["키"]: r for r in 점검["행"]}
    근거 = 결정.get("근거", f"출력/일일/{ds}/결정.md")
    시각 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    byid = {c["건ID"]: c for c in cases}

    # ── 결정 검증(하나라도 틀리면 아무것도 쓰지 않음)
    행결정 = {}
    for x in 결정.get("행별", []):
        if x["키"] not in 행들:
            raise 장부오류(f"점검결과에 없는 행: {x['키']}")
        if x["상태"] not in 상태값:
            raise 장부오류(f"허용되지 않는 상태: {x['상태']}")
        if x.get("건ID") and x["건ID"] not in byid:
            raise 장부오류(f"장부에 없는 건ID: {x['건ID']}")
        if x.get("목표일"):
            날짜(x["목표일"])
        행결정[x["키"]] = x
    건결정 = []
    for x in 결정.get("건별", []):
        if x.get("건ID"):
            c = byid.get(x["건ID"])
        else:
            hits = [c for c in 미종결건(cases) if c["설비코드"] == x.get("설비코드")]
            if len(hits) != 1:
                raise 장부오류(f"설비코드 {x.get('설비코드')} 의 미종결 건이 {len(hits)}개 — 건ID로 지정 필요")
            c = hits[0]
        if c is None:
            raise 장부오류(f"장부에 없는 건: {x}")
        if x.get("상태") and x["상태"] not in 상태값:
            raise 장부오류(f"허용되지 않는 상태: {x['상태']}")
        건결정.append((c["건ID"], x))

    def log(cid, 항목, old, new, why=근거):
        if str(old) != str(new):
            hist.append(dict(기록시각=시각, 보고일=ds, 건ID=cid, 항목=항목, 이전값=old, 새값=new, 근거=why))

    def 설정(c, 항목, new, why=근거):
        log(c["건ID"], 항목, c.get(항목, ""), new, why)
        c[항목] = new

    def 목표일처리(c, 상태, 사람목표):
        if 사람목표:
            설정(c, "목표일", 날짜(사람목표).isoformat()); 설정(c, "목표일출처", "사람")
        elif 상태 == "추가작업필요" and not c.get("목표일"):
            설정(c, "목표일", (d + timedelta(days=3)).isoformat(), "기본값: 보고일+3일")
            설정(c, "목표일출처", "기본", "기본값: 보고일+3일")

    seq = sum(1 for c in cases if c["최초보고일"] == ds)
    요약 = {"신규": 0, "후속": 0, "상태": {}}
    행상태 = {}
    for r in 점검["행"]:
        x = 행결정.get(r["키"])
        if x:
            상태, why = x["상태"], 근거
        elif 결정.get("완료_정기개선_점검완료") and r["조치결과"] == "완료" and r["작업구분"] in ("정기", "개선"):
            상태, why = "점검완료", 근거 + " (완료인 정기·개선 일괄)"
        else:
            상태, why = "미확인", "기본값: 사람이 말하지 않음"
        cid = (x or {}).get("건ID") or r.get("후속건ID")
        if cid:
            c = byid[cid]
            요약["후속"] += 1
            설정(c, "최종보고일", ds); 설정(c, "최종작업내용", r["작업내용"] or "")
            c["관련행"] = (c["관련행"] + ", " if c["관련행"] else "") + f"{ds} {r['키']}"
        else:
            seq += 1
            cid = f"W-{d:%Y%m%d}-{seq:03d}"
            c = dict(건ID=cid, 설비코드=r["설비코드"] or "", 설비명=r["설비명"] or "", 구역=r.get("구역", ""),
                     작업구분=r["작업구분"] or "", 신규고장="Y" if r["작업구분"] == "고장" else "",
                     최초보고일=ds, 최초작업내용=r["작업내용"] or "", 최종보고일=ds,
                     최종작업내용=r["작업내용"] or "", 현재상태="", 목표일="", 목표일출처="",
                     관련행=f"{ds} {r['키']}")
            cases.append(c); byid[cid] = c
            요약["신규"] += 1
            log(cid, "신규등록", "", f"{r['키']} {c['설비코드']} {c['최초작업내용']}", "점검결과.json")
        설정(c, "현재상태", 상태, why)
        목표일처리(c, 상태, (x or {}).get("목표일"))
        행상태[r["키"]] = dict(건ID=cid, 상태=상태)
        요약["상태"][상태] = 요약["상태"].get(상태, 0) + 1

    for cid, x in 건결정:
        c = byid[cid]
        if x.get("상태"):
            설정(c, "현재상태", x["상태"])
        목표일처리(c, c["현재상태"], x.get("목표일"))

    hist.append(dict(기록시각=시각, 보고일=ds, 건ID="", 항목="일일반영", 이전값="",
                     새값=f"행 {len(점검['행'])} · 신규 {요약['신규']} · 후속 {요약['후속']}", 근거=근거))
    _저장(cases, hist)
    return dict(보고일=ds, 요약=요약, 행상태=행상태)
