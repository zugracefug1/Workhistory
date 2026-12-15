# -*- coding: utf-8 -*-
"""에이전트 ① 점검 도구: python 도구/점검도구.py YYYY-MM-DD

입력/·기준/·장부는 읽기만 한다. 출력/일일/날짜/점검결과.json, 점검표.md 만 쓴다.
판단(상태 확정·이슈 선정·재제출 요청)은 하지 않는다. 제안과 질문만 만든다.
"""
import sys
from collections import defaultdict
from datetime import timedelta

from 공통 import (GROUPS, 필수, 작업구분값, 조치결과값, 제안매핑, 일일출력, 근무대상, 날짜, 빈칸,
                팀원명부, 설비목록, 하루입력, json쓰기, utf8_console)
from 장부도구 import 장부_읽기, 미종결건, 반영한날짜


def 시간값(v):
    if 빈칸(v):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return "숫자아님"


def 점검(ds):
    d = 날짜(ds)
    ds = d.isoformat()
    명부 = 팀원명부()
    설비 = 설비목록()
    rows, files = 하루입력(d)
    cases, hist = 장부_읽기()
    done = 반영한날짜(hist)
    경고 = []
    if ds in done:
        sys.exit(f"{ds} 는 이미 장부에 반영됨. 반영에 쓴 점검결과를 덮어쓰지 않도록 다시 점검하지 않음.")
    if done and done[-1] != (d - timedelta(days=1)).isoformat():
        경고.append(f"장부 마지막 반영일이 {done[-1]} 이다. 전날({d - timedelta(days=1)})이 반영되지 않아 B 점검이 틀릴 수 있다.")
    열린 = [c for c in 미종결건(cases)] if ds not in done else []

    # ── A 파일 점검
    A = defaultdict(list)
    제출자 = {r["작성자"] for r in rows if not 빈칸(r["작성자"])}
    대상 = [p for p in 명부 if 근무대상(p, d)]
    for p in 대상:
        if p["작성자"] not in 제출자:
            A["A1"].append(dict(작성자=p["작성자"], 근무조=p["근무조"],
                                사유=f"{p['근무조']}.xlsx 파일 없음" if not files[p["근무조"]] else "행 없음"))
    명부조 = {p["작성자"]: p["근무조"] for p in 명부}
    묶음 = defaultdict(list)
    for r in rows:
        k = r["_키"]
        for c in 필수:
            if 빈칸(r[c]):
                A["A2"].append(dict(키=k, 열=c))
        code = r["설비코드"]
        if not 빈칸(code):
            if code not in 설비:
                A["A3"].append(dict(키=k, 종류="설비목록에 없는 설비코드", 값=code, 설비명=r["설비명"]))
            elif not 빈칸(r["설비명"]) and r["설비명"] != 설비[code]["설비명"]:
                A["A3"].append(dict(키=k, 종류="설비명 불일치", 값=r["설비명"], 목록설비명=설비[code]["설비명"]))
        if not 빈칸(r["일자"]):
            try:
                if 날짜(r["일자"]) != d:
                    A["A4"].append(dict(키=k, 값=날짜(r["일자"]).isoformat()))
            except ValueError:
                A["A4"].append(dict(키=k, 값=str(r["일자"])))
        if not 빈칸(code) and not 빈칸(r["작업내용"]):
            묶음[(code, r["작업내용"])].append(k)
        t = 시간값(r["작업시간"])
        if t == "숫자아님" or (t is not None and (t <= 0 or t > 12)):
            A["A6"].append(dict(키=k, 값=r["작업시간"]))
        if not 빈칸(r["작업구분"]) and r["작업구분"] not in 작업구분값:
            A["A7"].append(dict(키=k, 열="작업구분", 값=r["작업구분"]))
        if not 빈칸(r["조치결과"]) and r["조치결과"] not in 조치결과값:
            A["A7"].append(dict(키=k, 열="조치결과", 값=r["조치결과"]))
        if r["작성자"] in 명부조 and not 빈칸(r["근무조"]) and r["근무조"] != 명부조[r["작성자"]]:
            A["A8"].append(dict(키=k, 값=r["근무조"], 명부=명부조[r["작성자"]]))
        elif not 빈칸(r["작성자"]) and r["작성자"] not in 명부조:
            A["A8"].append(dict(키=k, 값=r["작성자"], 명부="명부에 없는 작성자"))
    for (code, work), ks in 묶음.items():
        if len(ks) > 1:
            A["A5"].append(dict(키들=ks, 설비코드=code, 작업내용=work))

    # ── 행별 신규/후속·상태 제안
    오늘코드 = {r["설비코드"] for r in rows if not 빈칸(r["설비코드"])}
    열린코드 = defaultdict(list)
    for c in 열린:
        열린코드[c["설비코드"]].append(c)
    out = []
    for r in rows:
        code = r["설비코드"]
        if 빈칸(code) or code not in 설비:
            분류, cid = "확인 필요", ""
        elif len(열린코드.get(code, [])) == 1:
            분류, cid = "후속", 열린코드[code][0]["건ID"]
        elif len(열린코드.get(code, [])) > 1:
            분류, cid = "확인 필요", ""
        else:
            분류, cid = "신규", ""
        out.append(dict(키=r["_키"], 파일=r["_파일"], 행=r["_행"], 작성자=r["작성자"], 근무조=r["근무조"],
                        일자=str(r["일자"])[:10] if r["일자"] else "", 작업구분=r["작업구분"], 설비코드=code,
                        설비명=r["설비명"], 구역=설비.get(code, {}).get("구역", ""), 작업내용=r["작업내용"],
                        조치결과=r["조치결과"], 작업시간=r["작업시간"], 비고=r["비고"],
                        분류=분류, 후속건ID=cid, 상태제안=제안매핑.get(r["조치결과"], "확인 필요")))

    # ── B 장부 대조
    B = defaultdict(list)
    for c in 열린:
        if c["설비코드"] not in 오늘코드:
            B["B1"].append(dict(건ID=c["건ID"], 설비코드=c["설비코드"], 설비명=c["설비명"],
                                현재상태=c["현재상태"], 최종보고일=c["최종보고일"], 목표일=c["목표일"]))
        if c["목표일"] and c["목표일"] < ds:
            B["B2"].append(dict(건ID=c["건ID"], 설비코드=c["설비코드"], 설비명=c["설비명"],
                                현재상태=c["현재상태"], 목표일=c["목표일"]))
    lo = (d - timedelta(days=6)).isoformat()
    과거고장 = defaultdict(set)
    for c in cases:
        if c["신규고장"] == "Y" and c["현재상태"] != "제외" and lo <= c["최초보고일"] < ds:
            과거고장[c["설비코드"]].add(c["최초보고일"])
    for code in sorted({r["설비코드"] for r in out if r["분류"] == "신규" and r["작업구분"] == "고장"}):
        days = sorted(과거고장[code] | {ds})
        if len(days) >= 2:
            B["B3"].append(dict(설비코드=code, 설비명=설비[code]["설비명"], 신규고장일=days,
                                오늘행=[r["키"] for r in out if r["설비코드"] == code and r["분류"] == "신규" and r["작업구분"] == "고장"]))

    # ── 팀장 보고 이슈 후보 (사람이 고른다)
    후보 = []
    def add(유형, 설비코드, 내용):
        후보.append(dict(번호=f"Q{len(후보) + 1}", 유형=유형, 설비코드=설비코드, 내용=내용))
    for b in B["B3"]:
        add("반복 고장", b["설비코드"], f"{b['설비코드']} {b['설비명']} 신규 고장 {len(b['신규고장일'])}회({', '.join(x[5:] for x in b['신규고장일'])})")
    for b in B["B2"]:
        add("목표일 지남", b["설비코드"], f"{b['설비코드']} {b['설비명']} 목표일 {b['목표일']} 지남, 현재 {b['현재상태']}")
    for b in B["B1"]:
        add("후속 누락", b["설비코드"], f"{b['설비코드']} {b['설비명']} {b['현재상태']} 건, 오늘 보고 없음(최종 {b['최종보고일']})")
    if A["A1"]:
        add("미제출", "", "미제출 " + ", ".join(f"{a['작성자']}({a['근무조']})" for a in A["A1"]))
    for r in out:
        if r["분류"] == "신규" and r["상태제안"] in ("추가작업필요", "자재대기", "진행중") and r["작업구분"] == "고장":
            add("신규 미결 고장", r["설비코드"], f"{r['설비코드']} {r['설비명']} {r['작업내용']} ({r['조치결과']})")
    for r in out:
        if r["분류"] == "후속" and r["조치결과"] == "완료":
            add("후속 완료 보고", r["설비코드"], f"{r['설비코드']} {r['설비명']} {r['작업내용']}")

    결과 = dict(보고일=ds, 파일=files, 대상인원=len(대상), 제출인원=len(대상) - len(A["A1"]),
              행=out, A={k: A[k] for k in sorted(A)}, B={k: B[k] for k in sorted(B)}, 이슈후보=후보, 경고=경고)
    folder = 일일출력 / ds
    json쓰기(folder / "점검결과.json", 결과)
    (folder / "점검표.md").write_text(점검표(결과), encoding="utf-8")
    return 결과


A이름 = {"A1": "미제출", "A2": "필수칸 빈칸", "A3": "설비코드·설비명", "A4": "일자 불일치", "A5": "중복 기재",
        "A6": "작업시간 이상", "A7": "작업구분·조치결과 값 이상", "A8": "근무조·작성자 불일치"}


def 점검표(R):
    ds = R["보고일"]
    L = [f"# 점검표 {ds} ({'월화수목금토일'[날짜(ds).weekday()]})", ""]
    for w in R["경고"]:
        L.append(f"> ⚠ {w}")
    L += [f"- 파일: " + " · ".join(f"{g} {'있음' if R['파일'][g] else '없음'}" for g in GROUPS),
          f"- 제출: {R['제출인원']}/{R['대상인원']}명 · 행 {len(R['행'])}개", "", "## 1. 파일 점검", ""]
    문제 = defaultdict(list)
    any_a = False
    for k, name in A이름.items():
        items = R["A"].get(k, [])
        if not items:
            continue
        any_a = True
        for it in items:
            if k == "A1":
                txt = f"{it['작성자']}({it['근무조']}) {it['사유']}"
            elif k == "A2":
                txt = f"{it['키']} {it['열']} 빈칸"; 문제[it["키"]].append(f"{it['열']} 빈칸")
            elif k == "A3":
                txt = f"{it['키']} {it['종류']}: {it['값']}" + (f" (목록: {it['목록설비명']})" if "목록설비명" in it else "")
                문제[it["키"]].append(it["종류"])
            elif k == "A4":
                txt = f"{it['키']} 일자 {it['값']} ≠ 보고일"; 문제[it["키"]].append("일자 불일치")
            elif k == "A5":
                txt = f"{' / '.join(it['키들'])} 같은 설비·작업: {it['설비코드']} {it['작업내용']}"
                for x in it["키들"]:
                    문제[x].append("중복")
            elif k == "A6":
                txt = f"{it['키']} 작업시간 {it['값']}"; 문제[it["키"]].append("작업시간 이상")
            elif k == "A7":
                txt = f"{it['키']} {it['열']} '{it['값']}'"; 문제[it["키"]].append(f"{it['열']} 값 이상")
            else:
                txt = f"{it['키']} 근무조/작성자 '{it['값']}' (명부: {it['명부']})"; 문제[it["키"]].append("근무조 불일치")
            L.append(f"- **{k} {name}**: {txt}")
    if not any_a:
        L.append("- 지적 없음")
    L += ["", "## 2. 작업현황 장부 대조", ""]
    if not any(R["B"].values()):
        L.append("- 지적 없음")
    for b in R["B"].get("B1", []):
        L.append(f"- **B1 후속 누락**: {b['건ID']} {b['설비코드']} {b['설비명']} ({b['현재상태']}, 최종 {b['최종보고일']})")
    for b in R["B"].get("B2", []):
        L.append(f"- **B2 목표일 지남**: {b['건ID']} {b['설비코드']} {b['설비명']} 목표일 {b['목표일']} ({b['현재상태']})")
    for b in R["B"].get("B3", []):
        L.append(f"- **B3 반복 고장**: {b['설비코드']} {b['설비명']} 신규 고장일 {', '.join(b['신규고장일'])}")
    L += ["", "## 3. 건별 제안 (확정 아님)", "",
          "| 키 | 작성자 | 구분 | 설비 | 작업내용 | 조치결과 | 시간 | 신규/후속 | 상태 제안 | 지적 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in R["행"]:
        nf = r["분류"] + (f" {r['후속건ID']}" if r["후속건ID"] else "")
        L.append(f"| {r['키']} | {r['작성자']} | {r['작업구분'] or ''} | {r['설비코드'] or '(빈칸)'} {r['설비명'] or ''} | "
                 f"{r['작업내용'] or ''} | {r['조치결과'] or '(빈칸)'} | {'' if r['작업시간'] is None else r['작업시간']} | {nf} | "
                 f"{r['상태제안']} | {', '.join(문제.get(r['키'], []))} |")
    L += ["", "## 4. 결정해 주세요 ⏸", "",
          "**질문 1. 건별 상태** (점검완료 / 추가작업필요 / 진행중 / 자재대기 / 미확인 / 제외)",
          "- 말하지 않은 건은 **미확인**으로 기록됩니다. 엑셀의 '완료'는 제안일 뿐입니다.",
          "- \"완료인 정기·개선은 모두 점검완료\"처럼 묶어서 말해도 됩니다.",
          "- 추가작업필요 목표일을 말하지 않으면 보고일+3일입니다.", ""]
    확인 = [r for r in R["행"] if not (r["상태제안"] == "점검완료" and r["작업구분"] in ("정기", "개선")
                                    and r["분류"] != "확인 필요" and not 문제.get(r["키"]))]
    for r in 확인:
        L.append(f"  - {r['키']} {r['설비코드'] or '(빈칸)'} {r['작업내용']} → 제안 {r['상태제안']} ({r['분류']})"
                 + (f" ⚠ {', '.join(문제[r['키']])}" if 문제.get(r["키"]) else ""))
    if R["B"].get("B1") or R["B"].get("B2"):
        L += ["", "**질문 2. 오늘 보고에 없거나 목표일이 지난 장부 건** — 상태를 바꿀지, 그대로 둘지"]
        seen = set()
        for b in R["B"].get("B1", []) + R["B"].get("B2", []):
            if b["건ID"] not in seen:
                seen.add(b["건ID"])
                L.append(f"  - {b['건ID']} {b['설비코드']} 현재 {b['현재상태']}" + (f", 목표일 {b['목표일']}" if b.get("목표일") else ""))
    L += ["", "**질문 3. 팀장 보고 이슈** — 올릴 번호를 골라 주세요 (고르지 않은 것은 미선정)"]
    for q in R["이슈후보"]:
        L.append(f"  - {q['번호']} [{q['유형']}] {q['내용']}")
    if not R["이슈후보"]:
        L.append("  - 후보 없음")
    if R["A"].get("A1"):
        L += ["", "**질문 4. 재제출 요청** — 요청할 사람 (말하지 않으면 요청 안 함, 메일은 초안만)"]
        for a in R["A"]["A1"]:
            L.append(f"  - {a['작성자']}({a['근무조']})")
    L += ["", "---", "⏸ 에이전트 ①은 여기서 멈춥니다. 결정 전에는 장부와 보고서를 바꾸지 않습니다."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    utf8_console()
    if len(sys.argv) != 2:
        sys.exit("사용법: python 도구/점검도구.py YYYY-MM-DD")
    r = 점검(sys.argv[1])
    print(f"점검표: 출력/일일/{r['보고일']}/점검표.md")
    print(f"A {sum(len(v) for v in r['A'].values())}건 · B {sum(len(v) for v in r['B'].values())}건 · 이슈 후보 {len(r['이슈후보'])}건")
