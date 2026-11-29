from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import ShoppingPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pob2shopper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser("analyze", help="Analyze one POB and print compact JSON")
    analyze.add_argument("source", help="pobb.in URL, POB code, XML file, or XML text")
    analyze.add_argument("--output", type=Path)
    analyze.add_argument("--no-cache", action="store_true")

    serve = subparsers.add_parser("serve", help="Run the local web UI")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8877)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    pipeline = ShoppingPipeline()
    if args.command == "analyze":
        result = pipeline.analyze(args.source, use_cache=not args.no_cache)
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            args.output.write_text(text, encoding="utf-8")
        else:
            print(text)
        return 0

    if args.command == "serve":
        from .web import serve

        serve(host=args.host, port=args.port)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

