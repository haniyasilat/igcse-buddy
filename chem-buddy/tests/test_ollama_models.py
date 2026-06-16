"""Tests for Ollama model presets."""

import unittest

from src.ollama_models import (
    default_model_id,
    preset_by_id,
    recommended_model_id,
    resolve_model_name,
)


class TestOllamaModels(unittest.TestCase):
    def test_resolve_preset(self):
        self.assertEqual(resolve_model_name("fast"), "llama3.2:3b")
        self.assertEqual(resolve_model_name("balanced"), "llama3.1:8b")

    def test_resolve_custom(self):
        self.assertEqual(resolve_model_name("custom:mistral:7b"), "mistral:7b")

    def test_default_id(self):
        self.assertIn(default_model_id(), ("fast", "balanced", "quality"))

    def test_preset_by_id(self):
        self.assertEqual(preset_by_id("fast")["model"], "llama3.2:3b")

    def test_recommended_prefers_quality(self):
        installed = ["gemma2:9b", "llama3.1:8b", "llama3.2:3b"]
        self.assertEqual(recommended_model_id(installed), "quality")

    def test_recommended_falls_back_balanced(self):
        installed = ["llama3.1:8b", "llama3.2:3b"]
        self.assertEqual(recommended_model_id(installed), "balanced")


if __name__ == "__main__":
    unittest.main()
