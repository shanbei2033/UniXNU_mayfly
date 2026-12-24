"""Tests for the explicit boot-image artifact gate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'stage-verified-bootimg.py'

class StageVerifiedBootImageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.image = self.root / 'boot.img'
        self.report = self.root / 'boot.json'
        self.destination = self.root / 'artifact'
        self.image.write_bytes(b'android-v4-test-image')
        self.write_report()

    def write_report(self, **overrides):
        report = {
            'header_version': 4,
            'image_sha256': hashlib.sha256(self.image.read_bytes()).hexdigest(),
            'image_bytes': self.image.stat().st_size,
            'hardware_tested': False,
            'payload_included': True,
        }
        report.update(overrides)
        self.report.write_text(json.dumps(report), encoding='utf-8')

    def run_stage(self):
        args = [sys.executable, str(SCRIPT)]
        if getattr(self, "menu_only", False):
            args.append("--menu-only")
        args.extend([str(self.image), str(self.report), str(self.destination)])
        return subprocess.run(
            args,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_matching_boot_report_stages_image_and_hash(self):
        result = self.run_stage()
        self.assertEqual(result.returncode, 0, result.stderr)
        staged = self.destination / 'boot.img'
        self.assertEqual(staged.read_bytes(), self.image.read_bytes())
        expected = f"{hashlib.sha256(staged.read_bytes()).hexdigest()}  boot.img\n"
        self.assertEqual((self.destination / 'boot.img.sha256').read_text(encoding='utf-8'), expected)
        self.assertTrue((self.destination / 'boot.json').is_file())

    def test_menu_only_gate_requires_empty_payload_report(self):
        self.menu_only = True
        self.write_report(payload_included=False)
        result = self.run_stage()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.destination / 'boot.img').is_file())

    def test_menu_only_gate_rejects_payload_image(self):
        self.menu_only = True
        result = self.run_stage()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("payload_included=false", result.stderr)
        self.assertFalse(self.destination.exists())

    def test_report_for_different_image_is_rejected(self):
        self.write_report(image_sha256='0' * 64)
        result = self.run_stage()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('hash and size', result.stderr)
        self.assertFalse(self.destination.exists())

    def test_non_v4_image_report_is_rejected(self):
        self.write_report(header_version=3)
        result = self.run_stage()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('header v4', result.stderr)
        self.assertFalse(self.destination.exists())

if __name__ == '__main__':
    unittest.main()
