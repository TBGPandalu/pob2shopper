from __future__ import annotations

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

from pob2shopper.pipeline import ShoppingPipeline
from pob2shopper.pob import decode_build_payload, parse_build_xml
from pob2shopper.trade import CN_TRADE_BASE, encode_trade_query


ROOT = Path(__file__).resolve().parents[1]
FINAL_XML = ROOT / "tests" / "fixtures" / "Pathfinder_IceShot_300D_Jewels.xml"


class PobParserTests(unittest.TestCase):
    def test_decode_round_trip(self) -> None:
        xml = FINAL_XML.read_text(encoding="utf-8")
        import base64

        code = base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode().rstrip("=")
        self.assertEqual(decode_build_payload(code).strip(), xml.strip())

    def test_parse_final_build(self) -> None:
        xml = FINAL_XML.read_text(encoding="utf-8")
        build = parse_build_xml(
            xml,
            source_url="https://pobb.in/kWmATsVFYWOP",
            source_id="kWmATsVFYWOP",
        )
        self.assertEqual(build.class_name, "Ranger")
        self.assertEqual(build.ascendancy, "Pathfinder")
        self.assertEqual(build.main_skill, "Ice Shot")
        self.assertEqual(len(build.items), 23)
        self.assertAlmostEqual(build.stats["CombinedDPS"], 382259.67199563, places=4)


class PipelineTests(unittest.TestCase):
    def test_verified_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            pipeline = ShoppingPipeline(cache_path=Path(temp_dir) / "cache.sqlite3")
            result = pipeline.analyze_fixture(
                "https://pobb.in/kWmATsVFYWOP",
                FINAL_XML,
                source_id="kWmATsVFYWOP",
            )
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["llm_tokens"], 0)
        self.assertEqual([len(group["items"]) for group in result["groups"]], [10, 6, 2])
        self.assertAlmostEqual(result["build"]["combined_dps"], 382259.67)
        self.assertTrue(all(item["url"] for group in result["groups"] for item in group["items"]))


class TradeLinkTests(unittest.TestCase):
    def test_query_url_token_round_trip(self) -> None:
        import base64
        import gzip

        query = {"status": {"option": "any"}, "type": "Emerald"}
        url = encode_trade_query(query)
        self.assertTrue(url.startswith(CN_TRADE_BASE))
        token = url.rsplit("/", 1)[-1]
        payload = gzip.decompress(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        self.assertEqual(json.loads(payload), query)


class McpAdapterTests(unittest.TestCase):
    def test_analyze_tool_returns_compact_result(self) -> None:
        from pob2shopper.mcp_server import pob2shopper_analyze

        result = pob2shopper_analyze(str(FINAL_XML), use_cache=False)

        self.assertTrue(result["ok"])
        self.assertEqual(result["build"]["main_skill"], "Ice Shot")
        self.assertEqual(result["llm_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
