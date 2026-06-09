from __future__ import annotations

import argparse
from pathlib import Path

from app.graph import ShoppingAssistant


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Student scaffold CLI.")
    parser.add_argument("--question", help="Run one question through the graph.")
    parser.add_argument("--test-file", default="data/test.json")
    parser.add_argument("--trace-file", default=None)
    parser.add_argument("--batch", action="store_true")
    return parser


def main() -> None:
    # TODO:
    # - nếu `--batch` thì đọc `data/test.json` và chạy batch
    # - nếu có `--question` thì chạy một câu
    # - lưu trace nếu user truyền `--trace-file`
    # - in final answer hoặc summary ra terminal
    args = build_parser().parse_args()
    assistant = ShoppingAssistant()

    if args.batch:
        test_file = Path(args.test_file)
        output_dir = Path("src/artifacts/traces")
        result = assistant.run_batch(test_file, output_dir)
        summary = result.get("summary", [])
        print(f"\n✓ Batch test completed. {len(summary)} test cases run.")
        print(f"✓ Traces saved to {result.get('output_dir')}")
        passed = sum(1 for case in summary if case.get("passed", False))
        print(f"✓ Passed: {passed}/{len(summary)}")
    elif args.question:
        question = args.question
        trace_file = Path(args.trace_file) if args.trace_file else None
        result = assistant.ask(question, trace_file=trace_file)
        final_answer = result.get("final_answer", "")
        print(f"\n{final_answer}")
        if trace_file:
            print(f"\n✓ Trace saved to {trace_file}")
    else:
        print("Please provide --question or --batch")


if __name__ == "__main__":
    main()
