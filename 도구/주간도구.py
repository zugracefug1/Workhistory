# -*- coding: utf-8 -*-
"""에이전트 ② 주간 도구 (월~일)
  python 도구/주간도구.py 후보 2026-W50   → 출력/주간/주/주간후보.md·json  (여기서 멈추고 사람이 고름)
  python 도구/주간도구.py 보고 2026-W50   → 주간결정.json 읽어 주간보고.md·hwpx
숫자는 작업현황 장부(현황·변경이력)와 일일 점검결과에서만 계산한다. 장부는 읽기만 한다.
"""
import sys
from collections import defaultdict

from 공통 import 일일출력, 주간출력, 주간날짜, json읽기, json쓰기, utf8_console
from 장부도구 import 장부_읽기, 미종결건, 반영한날짜
from 보고서 import hwpx만들기, 쪽수


def 집계(주):
    days = [d.isoformat() for d in 주간날짜(주)]
    cases, hist = 장부_읽기()
    빠짐 = [d for d in days if d not in 반영한날짜(hist)]
    by = {c["건ID"]: c for c in cases}
    주이력 = [h for h in hist if days[0] <= h["보고일"] <= days[-1] and h["항목"] == "현재상태"]
    완료 = sorted({h["건ID"] for h in 주이력 if h["새값"] == "점검완료"})
    추가 = sorted({h["건ID"] for h in 주이력 if h["새값"] == "추가작업필요"})
    열린 = sorted(미종결건(cases), key=lambda c: c["최초보고일"])
    지남 = [c for c in 열린 if c["목표일"] and c["목표일"] < days[-1]]
    주중지남 = {}
    반복 = defaultdict(set)
    for d in days:
        p = 일일출력 / d / "점검결과.json"
        if not p.exists():
            continue
        R = json읽기(p)
        for b in R["B"].get("B2", []):
            주중지남.setdefault(b["건ID"], b)
        for b in R["B"].get("B3", []):
            반복[b["설비코드"]] |= {x for x in b["신규고장일"] if x >= days[0]}
    주중지남종결 = [by[k] for k in 주중지남 if by[k]["현재상태"] not in ("추가작업필요", "진행중", "자재대기", "미확인")]
    상태수 = defaultdict(int)
    for c in 열린:
        상태수[c["현재상태"]] += 1
    return dict(주=주, 기간=[days[0], days[-1]], 반영안된날=빠짐, 점검완료=완료, 추가작업필요=추가,
              이월=[c["건ID"] for c in 열린], 목표일지남=[c["건ID"] for c in 지남],
              주중지남종결=[c["건ID"] for c in 주중지남종결],
              반복고장={k: sorted(v) for k, v in sorted(반복.items())}, 주말상태수=dict(상태수)), by


def 후보(주):
    S, by = 집계(주)
    Q = []
    def add(유형, 설비코드, 내용):
        Q.append(dict(번호=f"W{len(Q) + 1}", 유형=유형, 설비코드=설비코드, 내용=내용))
    for code, ds in S["반복고장"].items():
        add("반복 고장", code, f"{code} {설비명(by, code)} 신규 고장 {len(ds)}회 ({', '.join(d[5:] for d in ds)})")
    for k in S["목표일지남"]:
        c = by[k]; add("목표일 지남", c["설비코드"], f"{c['설비코드']} {c['설비명']} 목표일 {c['목표일']} 지남, {c['현재상태']}")
    for k in S["이월"]:
        c = by[k]
        if k not in S["목표일지남"]:
            add("다음 주 이월", c["설비코드"], f"{c['설비코드']} {c['설비명']} {c['최종작업내용']} ({c['현재상태']})")
    S["이슈후보"] = Q
    folder = 주간출력 / 주
    json쓰기(folder / "주간후보.json", S)
    L = [f"# 주간 이슈 후보 {주} ({S['기간'][0]} ~ {S['기간'][1]})", ""]
    if S["반영안된날"]:
        L.append(f"> ⚠ 장부에 반영되지 않은 날: {', '.join(S['반영안된날'])} — 숫자가 불완전함")
    L += [f"- 이번 주 점검완료 {len(S['점검완료'])}건 · 추가작업필요(확정된 적 있음) {len(S['추가작업필요'])}건 · 다음 주 이월 {len(S['이월'])}건",
          "", "## 주간 보고에 올릴 이슈를 골라 주세요 ⏸ (고르지 않은 것은 미선정)", ""]
    L += [f"- {q['번호']} [{q['유형']}] {q['내용']}" for q in Q] or ["- 후보 없음"]
    (folder / "주간후보.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return S


def 설비명(by, code):
    return next((c["설비명"] for c in by.values() if c["설비코드"] == code), "")


def 보고(주):
    folder = 주간출력 / 주
    S0 = json읽기(folder / "주간후보.json")
    S, by = 집계(주)
    결정 = json읽기(folder / "주간결정.json")
    선정 = []
    for s in 결정.get("이슈선정", []):
        hit = [q for q in S0["이슈후보"] if (q["번호"] == s if isinstance(s, str)
               else q["유형"] == s.get("유형") and q["설비코드"] == s.get("설비코드"))]
        if len(hit) != 1:
            sys.exit(f"주간 이슈 후보를 하나로 찾을 수 없음: {s}")
        선정.append(hit[0])
    미선정 = [q for q in S0["이슈후보"] if q not in 선정]
    a, b = S["기간"]
    L = ["# 정비팀 주간 정비 보고", "", f"> {a} ~ {b} 정비 실적과 선정 이슈를 보고하고자 함(작성: 에이전트 ② 초안, 검토: 담당자)", "", "## 개요", "",
         f"- 이번 주 점검완료 {len(S['점검완료'])}건, 추가작업필요 {len(S['추가작업필요'])}건(확정된 적 있는 건)",
         f"- 다음 주로 넘어가는 건 {len(S['이월'])}건 (" + ", ".join(f"{k} {v}" for k, v in S["주말상태수"].items()) + ")",
         "- 목표일 지남: " + (", ".join(f"{by[k]['설비코드']}(목표 {by[k]['목표일'][5:]})" for k in S["목표일지남"]) or "없음")
         + (" / 주중 지났다가 종결: " + ", ".join(by[k]["설비코드"] for k in S["주중지남종결"]) if S["주중지남종결"] else ""),
         "- 반복 고장 설비: " + (", ".join(f"{k}({len(v)}회)" for k, v in S["반복고장"].items()) or "없음"),
         "", "## 주요 이슈", ""]
    L += [f"- 이슈 {i}: [{q['유형']}] {q['내용']}" for i, q in enumerate(선정, 1)] or ["- 선정 이슈 없음"]
    if 미선정:
        L.append(f"- 미선정 후보 {len(미선정)}건: " + ", ".join(f"{q['유형']} {q['설비코드']}" for q in 미선정))
    L += ["", "## 진행 중·이월 건", ""]
    if S["이월"]:
        L += ["| 설비 | 작업내용 | 상태 | 목표일 | 비고 |", "|---|---|---|---|---|"]
        for k in S["이월"]:
            c = by[k]
            L.append(f"| {c['설비코드']} {c['설비명']} | {c['최종작업내용']} | {c['현재상태']} | {c['목표일'] or '-'} | "
                     f"{'목표일 지남' if k in S['목표일지남'] else '-'} |")
    else:
        L.append("- 없음")
    L += ["", "> ※ 숫자는 작업현황 장부(현황·변경이력)와 일일 점검결과에서만 계산함. 미확인·미선정은 그대로 표기."]
    md = folder / "주간보고.md"
    md.write_text("\n".join(L) + "\n", encoding="utf-8")
    ok, msg = hwpx만들기(md, folder / "주간보고.hwpx")
    S.update(선정=[q["번호"] for q in 선정], 미선정=[q["번호"] for q in 미선정], hwpx=ok,
             쪽수=쪽수(folder / "주간보고.hwpx") if ok else None)
    json쓰기(folder / "주간결과.json", S)
    return S


if __name__ == "__main__":
    utf8_console()
    if len(sys.argv) != 3 or sys.argv[1] not in ("후보", "보고"):
        sys.exit("사용법: python 도구/주간도구.py 후보|보고 YYYY-Www")
    r = (후보 if sys.argv[1] == "후보" else 보고)(sys.argv[2])
    print({k: v for k, v in r.items() if k != "이슈후보"})
