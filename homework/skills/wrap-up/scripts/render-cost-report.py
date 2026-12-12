#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Render count-cost.py's numbers and the agent's notes as one offline Korean HTML page.

usage: render-cost-report.py <counts.json> <notes.json> <out.html> [--previous <counts.json>]
usage: render-cost-report.py fixtures

The notes file holds what only judgement gives, in Korean: `title`, `findings`, `cuts` and `limits`, each a list of
sentences, and `areas`, mapping a purpose bucket to the area it belongs to, an unmapped bucket keeping its own name.
The page opens with the findings, then the scope (sessions taken, those started outside the project folder), purpose,
type (model, role, token kind, speed, tool calls), validity and time, each a table and a bar chart whose rows add to
100%, then, with `--previous`, a comparison with that earlier count per day of window (dollars, tokens, agent
hours, redone share, each model's share), then the cheapest cuts, the price table's source and date, every unpriced model in a warning, and the data limits.
Prints `wrote <out.html>: <n> sections`; `fixtures` renders a made-up count and prints `ok` or `fail` per step and
`PASS` or `FAIL`. Exits 0, 1 on a failed fixture or a notes file lacking a field, 2 on a call it cannot read.
Standard library only, Python 3.14."""

import collections
import html
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
NOTE_FIELDS = ("title", "findings", "cuts", "limits")
KST = 9 * 3600  # the owner reads times in Korea's zone
ROLE_NAMES = {"worker": "작업자(worker)", "manager": "매니저(manager)", "sentinel": "감시자(sentinel)", "judge": "심사(judge)",
              "subagent": "서브에이전트(subagent)", "workflow subagent": "워크플로 서브에이전트", "fork": "포크(fork)",
              "named session": "이름 있는 세션", "unnamed session": "이름 없는 세션"}
VALIDITY_NAMES = {"kept": "유지됨", "redone: judged again": "다시 함: 재심사", "redone: restarted session": "다시 함: 세션 재시작",
                  "redone: rerun after a failure": "다시 함: 실패 후 재실행"}
KIND_NAMES = {"input": "입력", "cache write 5m": "캐시 쓰기 5분", "cache write 1h": "캐시 쓰기 1시간", "cache read": "캐시 읽기", "output": "출력"}
STYLE = """body{font-family:-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;max-width:960px;margin:2em auto;padding:0 1em;
line-height:1.6;color:#1e2124;background:#fff}h1{font-size:1.6em}h2{font-size:1.25em;margin-top:2em;border-bottom:1px solid #d6d9dd}
table{border-collapse:collapse;width:100%;font-size:.9em;margin:.5em 0}th,td{border:1px solid #d6d9dd;padding:.3em .5em;text-align:right}
th:first-child,td:first-child{text-align:left}th{background:#f4f5f6}.warn{border-left:4px solid #d63d4a;background:#fdf0f1;padding:.5em 1em}
.lead{font-size:1.05em}svg text{font-size:12px;fill:#1e2124}@media(prefers-color-scheme:dark){body{background:#131416;color:#e6e8ea}
th{background:#26282b}svg text{fill:#e6e8ea}.warn{background:#3a1e21}}"""


def money(value):
    return f"${value:,.2f}" if value < 100 else f"${value:,.0f}"


def tokens(value):
    return f"{value / 1e9:,.2f}B" if value >= 1e9 else f"{value / 1e6:,.1f}M"


def bars(rows):
    top = max([row[2] for row in rows] + [1e-9])
    height, width = 22, 720
    parts = [f'<svg viewBox="0 0 {width} {height * len(rows) + 4}" width="100%" role="img">']
    for i, (name, _, dollars) in enumerate(rows):
        y = i * height + 2
        length = max(1, (width - 330) * dollars / top)
        parts.append(f'<text x="0" y="{y + 15}">{html.escape(str(name))[:32]}</text>'
                     f'<rect x="230" y="{y + 3}" width="{length:.0f}" height="14" rx="2" fill="#256ef4"/>'
                     f'<text x="{234 + length:.0f}" y="{y + 15}">{money(dollars)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def table(rows, names, label):
    all_tokens = sum(row[1] for row in rows) or 1
    all_dollars = sum(row[2] for row in rows) or 1
    body = "".join(f"<tr><td>{html.escape(str(names.get(name, name)))}</td><td>{tokens(n)}</td><td>{money(d)}</td>"
                   f"<td>{100 * d / all_dollars:.1f}%</td><td>{100 * n / all_tokens:.1f}%</td></tr>" for name, n, d in rows)
    total = f"<tr><th>합계</th><th>{tokens(all_tokens)}</th><th>{money(all_dollars)}</th><th>100.0%</th><th>100.0%</th></tr>"
    return (f"<table><thead><tr><th>{label}</th><th>토큰</th><th>비용</th><th>비용 비율</th><th>토큰 비율</th></tr></thead>"
            f"<tbody>{body}{total}</tbody></table>")


def section(title, rows, names, label, limit=25):
    shown = rows[:limit]
    rest = rows[limit:]
    if rest:
        shown = shown + [[f"나머지 {len(rest)}개", sum(row[1] for row in rest), sum(row[2] for row in rest)]]
    named = [[names.get(name, name), n, d] for name, n, d in shown]
    return f"<h3>{title}</h3>{bars(named)}{table(shown, names, label)}"


def regroup(rows, areas):
    grouped = collections.defaultdict(lambda: [0, 0.0])
    for name, n, d in rows:
        grouped[areas.get(name, name)][0] += n
        grouped[areas.get(name, name)][1] += d
    return sorted(([name, n, d] for name, (n, d) in grouped.items()), key=lambda row: -row[2])


def items(lines):
    return "<ul>" + "".join(f"<li>{html.escape(line)}</li>" for line in lines) + "</ul>"


def daily(counts):
    """Per-day figures of one count, so windows of different lengths compare."""
    days = max((counts["window"][1] - counts["window"][0]) / 86400, 1e-9)
    models = counts["breakdowns"]["model"]
    dollars = sum(row[2] for row in models) or 1e-9
    redone = sum(row[2] for row in counts["breakdowns"]["validity"] if row[0] != "kept")
    figures = {"하루 비용": (sum(row[2] for row in models) / days, money), "하루 토큰": (sum(row[1] for row in models) / days, tokens),
               "하루 에이전트 시간": (counts["agent_hours"] / days, lambda v: f"{v:,.1f}h"),
               "다시 한 비용 비율": (100 * redone / dollars, lambda v: f"{v:.1f}%")}
    for name, _, model_dollars in models:
        figures[f"{name} 비용 비율"] = (100 * model_dollars / dollars, lambda v: f"{v:.1f}%")
    return figures


def comparison(counts, previous):
    now, before = daily(counts), daily(previous)
    stamp = lambda moment: time.strftime("%Y-%m-%d", time.gmtime(moment + KST))
    rows = []
    for name in dict.fromkeys([*now, *before]):
        value, show = now.get(name, (0, before.get(name, (0, str))[1]))
        old = before.get(name, (0, show))[0]
        change = f"{100 * (value - old) / old:+.0f}%" if old else "새 항목"
        rows.append(f"<tr><td>{html.escape(name)}</td><td>{show(old)}</td><td>{show(value)}</td><td>{change}</td></tr>")
    return (f"<h2>지난 보고서와 비교</h2><p>지난 보고서 기간은 {stamp(previous['window'][0])} ~ {stamp(previous['window'][1])}입니다. "
            "기간 길이가 달라서 하루 단위로 맞춰 비교했습니다.</p><table><thead><tr><th>항목</th><th>지난 보고서</th><th>이번</th><th>변화</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


def render(counts, notes, previous=None):
    breakdowns = counts["breakdowns"]
    total_dollars = sum(row[2] for row in breakdowns["model"])
    total_tokens = sum(row[1] for row in breakdowns["model"])
    start, end = counts["window"]
    stamp = lambda moment: time.strftime("%Y-%m-%d %H:%M", time.gmtime(moment + KST))
    # Claude Code names a session's folder after its start folder, each / and . turned to -
    slug = counts["project"].replace("/", "-").replace(".", "-")
    outside = [session for session in counts["sessions"] if not session["folder"].startswith(slug)]
    parts = [f"<h1>{html.escape(notes['title'])}</h1>",
             f'<p class="lead">기간 {stamp(start)} ~ {stamp(end)} (KST), 토큰 {tokens(total_tokens)}, 비용 {money(total_dollars)}, '
             f"에이전트 작업 {counts['agent_hours']:,.1f}시간, 실제 경과 {counts['wall_hours']:,.1f}시간입니다.</p>"]
    if counts["unpriced"]:
        parts.append('<div class="warn"><b>가격표에 없는 모델이 있습니다.</b> 아래 모델의 토큰은 비용 합계에 들어 있지 않습니다.'
                     + items([f"{model}: 응답 {v['replies']:,}건, 토큰 {tokens(v['tokens'])}" for model, v in counts["unpriced"].items()]) + "</div>")
    parts += ["<h2>핵심 결과</h2>", items(notes["findings"]),
              "<h2>집계 범위</h2>",
              f"<p>세션 {len(counts['sessions'])}개를 집계했습니다. 그중 {len(outside)}개는 프로젝트 폴더 밖에서 시작했지만, "
              "어시스턴트 줄의 절반 넘게 이 프로젝트를 다뤄서 포함했습니다.</p>",
              "<h2>1. 용도별</h2>", section("용도(영역)", regroup(breakdowns["purpose"], notes.get("areas", {})), {}, "용도"),
              "<h2>2. 유형별</h2>", section("모델", breakdowns["model"], {}, "모델"),
              section("역할", breakdowns["role"], ROLE_NAMES, "역할"),
              section("토큰 종류", breakdowns["token kind"], KIND_NAMES, "종류"),
              section("속도 모드", breakdowns["speed"], {"standard": "표준", "fast": "빠른 모드(fast)"}, "모드"),
              "<h3>도구 호출 수</h3>" + items([f"{tool}: {n:,}회" for tool, n in list(counts["tools"].items())[:15]]),
              "<h2>3. 유효성(다시 했는가)</h2>", section("유효성", breakdowns["validity"], VALIDITY_NAMES, "유효성"),
              "<h2>4. 시간</h2>", section("날짜(UTC)", breakdowns["day"], {}, "날짜"),
              *([comparison(counts, previous)] if previous else []),
              "<h2>다음 주기에 줄일 곳</h2>", items(notes["cuts"]),
              "<h2>가격 가정과 자료 한계</h2>",
              f"<p>가격은 <a href=\"{html.escape(counts['prices']['source'] or '')}\">공개 API 가격표</a>({html.escape(str(counts['prices']['fetched']))} 확인)를 "
              "따랐습니다. 빠른 모드와 미국 내 추론(inference_geo) 배수도 반영했습니다.</p>", items(notes["limits"])]
    page = f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{html.escape(notes["title"])}</title><style>{STYLE}</style></head><body>{"".join(parts)}</body></html>'
    return page, sum(part.startswith("<h2>") for part in parts)


def fixtures():
    results = []
    counts = {"project": "/x/orchard", "window": [0, 86400], "prices": {"source": "https://example.invalid", "fetched": "2026-12-12"},
              "sessions": [{"session": "a", "folder": "-x-orchard", "name": "w", "owned": 2, "total": 2},
                           {"session": "b", "folder": "-x", "name": None, "owned": 2, "total": 3}],
              "unpriced": {"claude-opus-9-9": {"replies": 3, "tokens": 9000}}, "agent_hours": 2.0, "wall_hours": 1.5,
              "tools": {"Bash": 5}, "breakdowns": {name: [["a", 600, 6.0], ["b", 400, 4.0]] for name in ("model", "role", "purpose", "validity", "speed", "day", "token kind")}}
    counts["breakdowns"]["validity"] = [["kept", 600, 6.0], ["redone: judged again", 400, 4.0]]
    notes = {"title": "orchard 사용량", "findings": ["가장 큰 비용은 a입니다."], "cuts": ["a를 줄입니다."], "limits": ["하한값입니다."], "areas": {"a": "영역", "b": "영역"}}
    page, count = render(counts, notes)

    def step(name, ok):
        results.append(ok)
        print(f"ok {name}" if ok else f"fail {name}")

    step("findings come before the breakdowns", page.index("가장 큰 비용은 a입니다.") < page.index("1. 용도별"))
    step("the window is shown in Korea's time zone", "1970-01-01 09:00 ~ 1970-01-02 09:00 (KST)" in page)
    step("an unpriced model is named in a warning", 'class="warn"' in page and "claude-opus-9-9" in page)
    step("a session started outside the project folder is counted", "그중 1개는" in page)
    step("purposes regroup into the agent's areas", page.count("<td>영역</td>") == 1)
    step("every table ends with a 100% total", page.count("<th>100.0%</th>") == 2 * 7)
    step("the price table's source and date are shown", "example.invalid" in page and "2026-12-12" in page)
    step("the page loads nothing from the network", "<script" not in page and "<link" not in page)
    step("the page has every section", count == 8)
    earlier = dict(counts, window=[0, 2 * 86400], agent_hours=2.0,
                   breakdowns=dict(counts["breakdowns"], model=[["a", 600, 6.0], ["b", 400, 4.0]], validity=[["kept", 1000, 10.0]]))
    compared, _ = render(counts, notes, earlier)
    step("a previous report is compared per day of window",
         "지난 보고서와 비교" in compared and "<td>하루 비용</td><td>$5.00</td><td>$10.00</td><td>+100%</td>" in compared and "지난 보고서와 비교" not in page)
    step("the redone share is compared", "<td>다시 한 비용 비율</td><td>0.0%</td><td>40.0%</td>" in compared)
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args == ["fixtures"]:
        return fixtures()
    previous = None
    if len(args) == 5 and args[3] == "--previous":
        previous = json.loads(pathlib.Path(args[4]).read_text())
        args = args[:3]
    if len(args) != 3 or any(arg.startswith("-") for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    counts = json.loads(pathlib.Path(args[0]).read_text())
    notes = json.loads(pathlib.Path(args[1]).read_text())
    missing = [field for field in NOTE_FIELDS if field not in notes]
    if missing:
        print(f"notes lack {', '.join(missing)}; write each, in Korean, and render again")
        return 1
    page, count = render(counts, notes, previous)
    pathlib.Path(args[2]).write_text(page)
    print(f"wrote {args[2]}: {count} sections")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
