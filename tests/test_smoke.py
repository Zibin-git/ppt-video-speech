# -*- coding: utf-8 -*-
"""Offline smoke tests: no network and no API key required."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, llm, ppt_parser, presentation, story_engine  # noqa: E402


class SmokeTests(unittest.TestCase):
    def test_config_paths_are_repo_relative(self):
        self.assertEqual(config.ROOT, ROOT)
        self.assertTrue(config.INDEX.is_file())
        self.assertTrue(config.SCENE_ENGINE.is_file())
        self.assertIn(str(ROOT), str(config.TASKS_DIR))

    def test_sample_pptx_parses(self):
        sample = ROOT / "examples" / "sample_presentation.pptx"
        slides = ppt_parser.parse_pptx(sample)
        self.assertGreater(len(slides), 0)
        self.assertTrue(slides[0]["title"] or slides[0]["bullets"])
        self.assertIn("【第 1 页】", ppt_parser.slides_to_outline(slides))

    def test_fallback_analysis_forms_story_chain(self):
        slides = [
            {"index": 1, "title": "背景与目标", "bullets": ["业务增长带来新的挑战", "演讲希望说明解决路径"], "notes": ""},
            {"index": 2, "title": "方案展开", "bullets": ["采集关键数据", "用故事串联要点"], "notes": ""},
            {"index": 3, "title": "结论行动", "bullets": ["形成可复用的演讲视频", "下一步扩大试点"], "notes": ""},
        ]
        result = story_engine.fallback_analysis(slides, "测试")
        self.assertEqual(result["source"], "local_fallback")
        self.assertGreaterEqual(len(result["key_points"]), 3)
        self.assertGreaterEqual(len(result["stories"]), 2)
        self.assertTrue(result["logic"])

    def test_llm_providers_are_pluggable(self):
        with mock.patch.dict(os.environ, {
            "PPTVS_LLM_PROVIDER": "zhipu",
            "PPTVS_LLM_MODELS": "model-a,model-b",
        }, clear=False):
            provider = llm.get_llm_provider()
            self.assertEqual(provider.name, "zhipu")
            self.assertEqual(provider.models, ["model-a", "model-b"])
        with mock.patch.dict(os.environ, {
            "PPTVS_LLM_PROVIDER": "placeholder",
            "PPTVS_IMAGE_PROVIDER": "placeholder",
        }, clear=False):
            provider = llm.get_llm_provider()
            image_provider = llm.get_image_provider()
            self.assertEqual(provider.name, "placeholder")
            self.assertFalse(provider.available())
            self.assertFalse(image_provider.available())
            with self.assertRaises(llm.LLMError):
                llm.llm_chat("system", "user")

    def test_presentation_html_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = presentation.build_presentation(
                {
                    "title": "冒烟测试",
                    "slide_count": 2,
                    "analysis": {"logic": "测试逻辑", "key_points": [{"id": 1, "text": "要点一"}]},
                },
                [
                    {"title": "故事一", "synopsis": "梗概一", "keywords": ["desk"], "video_file": "story_01.mp4"},
                    {"title": "故事二", "synopsis": "梗概二", "keywords": ["stage"], "video_file": "story_02.mp4"},
                ],
                Path(tmp),
            )
            html = out.read_text(encoding="utf-8")
            self.assertIn("story_01.mp4", html)
            self.assertIn("story_02.mp4", html)
            self.assertIn("开始演讲", html)
            self.assertIn("STORY 02 / 02", html)


if __name__ == "__main__":
    unittest.main()
