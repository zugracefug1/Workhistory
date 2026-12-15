# -*- coding: utf-8 -*-
"""장부 읽기 전용 조회: python 도구/현황도구.py [설비코드]"""
import sys

from 공통 import utf8_console
from 장부도구 import 장부_읽기, 미종결건, 반영한날짜

utf8_console()
cases, hist = 장부_읽기()
if not cases:
    sys.exit("장부가 아직 없습니다. /점검 → /결정반영 을 먼저 하세요.")
code = sys.argv[1] if len(sys.argv) > 1 else None
done = 반영한날짜(hist)
print(f"장부 반영일: {done[0]} ~ {done[-1]} ({len(done)}일) · 전체 건 {len(cases)}")
열린 = [c for c in 미종결건(cases) if not code or c["설비코드"] == code]
print(f"\n끝나지 않은 건 {len(열린)}" + (f" (설비 {code})" if code else ""))
last = done[-1]
for c in 열린:
    지남 = " ⚠목표일 지남" if c["목표일"] and c["목표일"] < last else ""
    print(f"- {c['건ID']} {c['설비코드']} {c['설비명']} | {c['현재상태']} | 목표 {c['목표일'] or '-'}({c['목표일출처'] or '-'}){지남} | 최종 {c['최종보고일']} {c['최종작업내용']}")
sel = [h for h in hist if h["항목"] != "일일반영" and (not code or any(x["건ID"] == h["건ID"] and x["설비코드"] == code for x in cases))]
print("\n최근 변경이력 10줄")
for h in sel[-10:]:
    print(f"- {h['보고일']} {h['건ID']} {h['항목']}: {h['이전값'] or '(없음)'} → {h['새값']} ({h['근거']})")
