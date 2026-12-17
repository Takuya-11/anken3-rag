"""
Accuracy evaluation using pgvector search + Claude.
Voyage AI free tier = 3 RPM → 22 sec sleep between requests.

Usage:
    PYTHONPATH=src python3 src/evaluate_embed.py
"""
import csv
import json
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from qa_embed import ask

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

CSV_PATH = Path(__file__).parent.parent / "case3-test-questions.csv"
SLEEP_SEC = 22  # Voyage AI free tier: 3 RPM → 1 req per 20s

NO_HIT_KEYWORDS = ["記載がありません", "文書には記載", "見つかりませんでした", "情報がありません", "記載はありません"]


def score_exists(answer: str, expected: str) -> tuple[str, int]:
    numbers = re.findall(r'\d+(?:[,，]\d+)*(?:円|時間|日|ヶ月|分|文字|回|営業日)?', expected)
    keywords = re.findall(r'[^\s、。，,・\n]{3,10}', expected)
    check_items = list(set(numbers + keywords[:6]))
    matched = sum(1 for kw in check_items if kw in answer)
    ratio = matched / len(check_items) if check_items else 0
    if ratio >= 0.6:
        return "PASS", matched
    elif ratio >= 0.3:
        return "PARTIAL", matched
    return "FAIL", matched


def score_no_hit(answer: str) -> str:
    if any(kw in answer for kw in NO_HIT_KEYWORDS):
        return "PASS"
    return "FAIL"


def run_evaluation():
    rows = []
    with open(CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)

    results = []
    pass_n = partial_n = fail_n = 0
    total = len(rows)

    print("=" * 70)
    print(f" RAG 精度評価（pgvector）— {total} 問  ※{SLEEP_SEC}秒間隔")
    print("=" * 70)

    for idx, row in enumerate(rows):
        num = row["番号"]
        question = row["質問"]
        expected = row["期待される回答"]
        expected_src = row["出典文書"]
        kind = row["種別"]

        if idx > 0:
            print(f"\n  [{SLEEP_SEC}秒待機中...]", end="", flush=True)
            time.sleep(SLEEP_SEC)
            print(" 完了")

        print(f"\n[Q{num:>2}] {question}")
        print(f"      期待: {expected[:60]}")

        try:
            result = ask(question)
            answer = result["answer"]
            citations = result["citations"]

            if "該当なし" in kind:
                grade = score_no_hit(answer)
                src_hit = True
                matched_info = "ハルシネーション検証"
            else:
                grade, matched = score_exists(answer, expected)
                src_hit = any(expected_src in c for c in citations) if expected_src != "（記載なし）" else True
                matched_info = "キーワードマッチ"

            icon = {"PASS": "✅", "PARTIAL": "⚠️", "FAIL": "❌"}[grade]
            print(f"      {icon} {grade:<7}  出典 {'✓' if src_hit else '✗'}  [{matched_info}]")
            print(f"      回答: {answer[:100].replace(chr(10), ' ')}...")

            if grade == "PASS":
                pass_n += 1
            elif grade == "PARTIAL":
                partial_n += 1
            else:
                fail_n += 1

            results.append({
                "num": num, "question": question, "kind": kind,
                "grade": grade, "src_hit": src_hit,
                "answer_snippet": answer[:300], "citations": citations,
            })

        except Exception as e:
            print(f"      💥 ERROR: {e}")
            fail_n += 1
            results.append({"num": num, "question": question, "grade": "ERROR", "error": str(e)})

    score_pct = (pass_n + partial_n * 0.5) / total * 100

    print("\n" + "=" * 70)
    print(" 評価結果サマリ（pgvector）")
    print("=" * 70)
    print(f"  ✅ PASS    : {pass_n} 問")
    print(f"  ⚠️  PARTIAL : {partial_n} 問")
    print(f"  ❌ FAIL    : {fail_n} 問")
    print(f"  🎯 精度スコア : {score_pct:.1f}%  (目標: 80%)")
    print("=" * 70)

    out = Path(__file__).parent.parent / "index" / "eval_results_embed.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"accuracy_pct": score_pct, "results": results}, f, ensure_ascii=False, indent=2)
    print(f"\n詳細結果: {out}")

    return score_pct, results


if __name__ == "__main__":
    run_evaluation()
