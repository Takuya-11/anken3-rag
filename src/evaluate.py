"""
Accuracy evaluation using case3-test-questions.csv.

Scoring:
  種別=該当あり  → キーワードマッチで PASS/PARTIAL/FAIL
  種別=該当なし  → 回答に「記載がありません」等が含まれれば PASS（ハルシネーション検証）
"""
import csv
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from qa import ask

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

CSV_PATH = Path(__file__).parent.parent / "case3-test-questions.csv"

# 該当なし質問で PASS と判断するキーワード
NO_HIT_KEYWORDS = ["記載がありません", "文書には記載", "見つかりません", "情報がありません", "記載はありません"]


def score_exists(answer: str, expected: str) -> tuple[str, int]:
    """期待回答の数字・キーワードが含まれているか確認。"""
    # 期待回答をカンマ・句点で分割してキーフレーズ抽出
    import re
    # 数値と重要ワードを抽出
    numbers = re.findall(r'\d+(?:[,，]\d+)*(?:円|時間|日|ヶ月|分|文字|回|営業日)?', expected)
    # 固有名詞的なキーワード
    keywords = re.findall(r'[^\s、。，,・\n]{3,10}', expected)
    # 重要キーワードに数値を追加
    check_items = list(set(numbers + keywords[:6]))

    matched = sum(1 for kw in check_items if kw in answer)
    ratio = matched / len(check_items) if check_items else 0

    if ratio >= 0.6:
        return "PASS", matched
    elif ratio >= 0.3:
        return "PARTIAL", matched
    return "FAIL", matched


def score_no_hit(answer: str) -> str:
    """ハルシネーション検証: 「記載なし」と答えれば PASS。"""
    if any(kw in answer for kw in NO_HIT_KEYWORDS):
        return "PASS"
    return "FAIL"


def run_evaluation():
    rows = []
    with open(CSV_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    results = []
    pass_n = partial_n = fail_n = 0

    print("=" * 70)
    print(" RAG 精度評価 — case3-test-questions.csv (12問)")
    print("=" * 70)

    for row in rows:
        num = row["番号"]
        question = row["質問"]
        expected = row["期待される回答"]
        expected_src = row["出典文書"]
        kind = row["種別"]

        print(f"\n[Q{num:>2}] {question}")
        print(f"      期待: {expected[:60]}")

        try:
            result = ask(question)
            answer = result["answer"]
            citations = result["citations"]

            if "該当なし" in kind:
                grade = score_no_hit(answer)
                src_hit = True  # 該当なし問題は出典チェック不要
                matched_info = "ハルシネーション検証"
            else:
                grade, matched = score_exists(answer, expected)
                src_hit = any(expected_src in c for c in citations) if expected_src != "（記載なし）" else True
                matched_info = f"キーワードマッチ"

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

    total = len(rows)
    score_pct = (pass_n + partial_n * 0.5) / total * 100

    print("\n" + "=" * 70)
    print(" 評価結果サマリ")
    print("=" * 70)
    print(f"  ✅ PASS    : {pass_n} 問")
    print(f"  ⚠️  PARTIAL : {partial_n} 問")
    print(f"  ❌ FAIL    : {fail_n} 問")
    print(f"  🎯 精度スコア : {score_pct:.1f}%  (目標: 80%)")
    print("=" * 70)

    out = Path(__file__).parent.parent / "index" / "eval_results.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"accuracy_pct": score_pct, "results": results}, f, ensure_ascii=False, indent=2)
    print(f"\n詳細結果: {out}")

    return score_pct, results


if __name__ == "__main__":
    run_evaluation()
