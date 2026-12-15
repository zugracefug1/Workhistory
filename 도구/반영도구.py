# -*- coding: utf-8 -*-
"""에이전트 ② 일일 도구: python 도구/반영도구.py YYYY-MM-DD

출력/일일/날짜/결정.json 을 읽어
 1) 장부도구.장부_반영() 으로 장부 반영 (장부를 직접 쓰지 않음)
 2) 일일보고.md → 일일보고.hwpx
 3) 재제출 요청이 있으면 재제출메일_초안.md (발송하지 않음)
결정.json 형식은 장부도구.장부_반영 설명 + 아래 두 키:
  이슈선정: ["Q2", ...]  또는 [{"유형": "반복 고장", "설비코드": "AN-301"}, ...]
  재제출요청: ["박하은", ...]
"""
import sys
from collections import Counter

from 공통 import 일일출력, json읽기, json쓰기, utf8_console, 날짜
from 장부도구 import 장부_반영, 장부_읽기, 미종결건, 장부오류
from 보고서 import hwpx만들기, 쪽수


def 이슈찾기(후보, 선택):
    out = []
    for s in 선택:
        if isinstance(s, str):
            hit = [q for q in 후보 if q["번호"] == s]
        else:
            hit = [q for q in 후보 if q["유형"] == s.get("유형") and q["설비코드"] == s.get("설비코드", q["설비코드"])]
        if len(hit) != 1:
            raise 장부오류(f"이슈 후보를 하나로 찾을 수 없음: {s} (찾은 수 {len(hit)})")
        out.append(hit[0])
    return out


def 실행(ds):
    ds = 날짜(ds).isoformat()
    folder = 일일출력 / ds
    점검 = json읽기(folder / "점검결과.json")
    결정 = json읽기(folder / "결정.json")
    선정 = 이슈찾기(점검["이슈후보"], 결정.get("이슈선정", []))       # 장부 쓰기 전에 검증
    미제출 = [a["작성자"] for a in 점검["A"].get("A1", [])]
    요청 = 결정.get("재제출요청", [])
    for n in 요청:
        if n not in 미제출:
            raise 장부오류(f"재제출 요청 대상 {n} 은 오늘 미제출자가 아님")

    결과 = 장부_반영(ds, 결정)
    cases, _ = 장부_읽기()
    열린 = 미종결건(cases)
    B1 = {b["건ID"] for b in 점검["B"].get("B1", [])}

    구분 = Counter(r["작업구분"] if r["작업구분"] in ("고장", "정기", "개선") else "기타" for r in 점검["행"])
    상태 = Counter(v["상태"] for v in 결과["행상태"].values())
    미선정 = [q for q in 점검["이슈후보"] if q not in 선정]
    L = ["# 정비팀 일일 정비 보고", "",
         f"> {ds} 정비내역 점검 결과와 선정 이슈를 보고하고자 함(작성: 에이전트 ② 초안, 검토: 담당자)", "", "## 개요", "",
         f"- 제출 현황: 제출 {점검['제출인원']}명 / 대상 {점검['대상인원']}명" + (f" (미제출: {', '.join(미제출)})" if 미제출 else ""),
         f"- 작업 건수: 전체 {len(점검['행'])}행 (고장 {구분['고장']} · 정기 {구분['정기']} · 개선 {구분['개선']}" + (f" · 기타 {구분['기타']}" if 구분['기타'] else "") + ")",
         f"- 오늘 상태: 점검완료 {상태['점검완료']} · 추가작업필요 {상태['추가작업필요']} · 진행중 {상태['진행중']} · 자재대기 {상태['자재대기']} · 미확인 {상태['미확인']} · 제외 {상태['제외']}",
         "", "## 주요 이슈", ""]
    if 선정:
        for i, q in enumerate(선정, 1):
            L.append(f"- 이슈 {i}: [{q['유형']}] {q['내용']}")
    else:
        L.append("- 선정 이슈 없음")
    if 미선정:
        L.append(f"- 미선정 후보 {len(미선정)}건: " + ", ".join(f"{q['유형']} {q['설비코드']}".strip() for q in 미선정))
    L += ["", "## 진행 중·이월 건", ""]
    if 열린:
        L += ["| 설비 | 작업내용 | 상태 | 목표일 | 비고 |", "|---|---|---|---|---|"]
        for c in sorted(열린, key=lambda c: c["최초보고일"]):
            비고 = []
            if c["목표일"] and c["목표일"] < ds:
                비고.append("목표일 지남")
            if c["건ID"] in B1:
                비고.append("오늘 보고 없음")
            L.append(f"| {c['설비코드'] or '(빈칸)'} {c['설비명']} | {c['최종작업내용']} | {c['현재상태']} | {c['목표일'] or '-'} | {', '.join(비고) or '-'} |")
    else:
        L.append("- 없음")
    L += ["", "## 요청·조치 사항", "",
          (f"- 재제출 요청: {', '.join(요청)}(메일 초안 작성, 미발송)" if 요청 else "- 재제출 요청: 없음")
          + f", 파일 점검 지적 {sum(len(v) for k, v in 점검['A'].items() if k != 'A1')}건(점검표 참고)"]
    L += [f"- 기타: {m}" for m in 결정.get("메모", [])]
    L += ["",
          "> ※ 숫자·이름은 작업현황 장부와 점검표에서만 가져옴. 미확인·미선정은 그대로 표기."]
    md = folder / "일일보고.md"
    md.write_text("\n".join(L) + "\n", encoding="utf-8")
    ok, msg = hwpx만들기(md, folder / "일일보고.hwpx")
    pages = 쪽수(folder / "일일보고.hwpx") if ok else None

    if 요청:
        M = [f"# 재제출 요청 메일 초안 (발송하지 않음)", "",
             f"- 받는 사람: {', '.join(요청)} (메일 주소는 명부에 없음, 담당자가 입력)",
             f"- 제목: [정비팀] {ds} 정비내역 재제출 요청", "", "---", "",
             f"{', '.join(요청)} 님, 안녕하세요.", "",
             f"{ds} 근무일 정비내역이 아직 취합되지 않았습니다.",
             "작업한 내용을 정비내역 엑셀 양식에 적어 다시 보내 주시기 바랍니다.",
             "작업이 없었다면 그 사실만 회신해 주셔도 됩니다.", "", "감사합니다.", "정비팀 담당자 드림"]
        (folder / "재제출메일_초안.md").write_text("\n".join(M) + "\n", encoding="utf-8")

    요약 = dict(보고일=ds, 장부=결과["요약"], 선정=[q["번호"] for q in 선정], 미선정=[q["번호"] for q in 미선정],
              재제출요청=요청, hwpx=ok, hwpx메시지=msg, 쪽수=pages)
    json쓰기(folder / "반영결과.json", 요약)
    return 요약


if __name__ == "__main__":
    utf8_console()
    if len(sys.argv) != 2:
        sys.exit("사용법: python 도구/반영도구.py YYYY-MM-DD")
    try:
        print(실행(sys.argv[1]))
    except 장부오류 as e:
        sys.exit(f"반영 중단(장부 변경 없음): {e}")
