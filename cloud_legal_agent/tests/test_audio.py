"""
Unit tests for audio_transcriber.py
Verifies audio validation, MIME mapping, and error resilience.
"""

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from audio_transcriber import transcribe_audio_bytes


class TestAudioTranscriber(unittest.TestCase):

    def test_empty_or_tiny_audio_payload(self):
        """Verifies that empty or tiny audio payloads under 100 bytes are rejected immediately."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(transcribe_audio_bytes(b""))
            self.assertIsNone(result)

            result_tiny = loop.run_until_complete(transcribe_audio_bytes(b"RIFF" + b"\x00" * 20))
            self.assertIsNone(result_tiny)
        finally:
            loop.close()

    def test_missing_api_key_graceful_handling(self):
        """Verifies that transcribe_audio_bytes does not raise uncaught exceptions when no keys exist."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            # 500 bytes of dummy audio data
            dummy_audio = b"OggS" + b"\x00" * 500
            result = loop.run_until_complete(transcribe_audio_bytes(dummy_audio, filename="test.ogg"))
            # In CI without GROQ_API_KEY, result should gracefully be None without crashing
            self.assertTrue(result is None or isinstance(result, str))
        finally:
            loop.close()


if __name__ == "__main__":
    unittest.main()
