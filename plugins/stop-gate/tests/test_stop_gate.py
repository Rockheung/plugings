import contextlib
from datetime import datetime, timedelta, timezone
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "hooks" / "stop_gate.py"
SPEC = importlib.util.spec_from_file_location("stop_gate", SCRIPT)
stop_gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stop_gate)

NOW = datetime(2026, 12, 8, 4, 28, tzinfo=timezone.utc)
URL = "https://example.invalid/docs?section=api"


def transcript_row(role, age, content):
    return {
        "type": role,
        "timestamp": (NOW - timedelta(minutes=age)).isoformat(),
        "message": {"content": [content]},
    }


class WebFetchDeduplicationTests(unittest.TestCase):
    def run_hook(self, call_age=3, result_age=3, result_id="fetch-1", is_error=None):
        rows = [transcript_row("assistant", call_age, {
            "type": "tool_use", "name": "WebFetch", "id": "fetch-1",
            "input": {"url": URL},
        })]
        if result_age is not None:
            result = {
                "type": "tool_result", "tool_use_id": result_id,
                "content": "timeout" if is_error else "fetched content",
            }
            if is_error is not None:
                result["is_error"] = is_error
            rows.append(transcript_row("user", result_age, result))

        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "transcript.jsonl"
            transcript.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            hook_input = io.StringIO(json.dumps({"transcript_path": str(transcript)}))
            output = io.StringIO()
            with (
                patch.object(sys, "stdin", hook_input),
                patch.object(stop_gate, "datetime", wraps=datetime) as clock,
                patch.object(stop_gate, "judge", return_value=[
                    {"task": "Read docs", "lookup_url": URL},
                ]),
                contextlib.redirect_stdout(output),
            ):
                clock.now.return_value = NOW
                stop_gate.main()

        return json.loads(output.getvalue())["decision"] if output.getvalue() else "allow"

    def test_recent_success_is_deduplicated(self):
        self.assertEqual(self.run_hook(), "allow")

    def test_recent_explicit_success_is_deduplicated(self):
        self.assertEqual(self.run_hook(is_error=False), "allow")

    def test_failed_result_keeps_request_outstanding(self):
        self.assertEqual(self.run_hook(is_error=True), "block")

    def test_missing_result_keeps_request_outstanding(self):
        self.assertEqual(self.run_hook(result_age=None), "block")

    def test_unmatched_result_keeps_request_outstanding(self):
        self.assertEqual(self.run_hook(result_id="other-call"), "block")

    def test_old_success_is_not_deduplicated(self):
        self.assertEqual(self.run_hook(call_age=13, result_age=13), "block")

    def test_window_starts_at_success_not_at_call(self):
        self.assertEqual(self.run_hook(call_age=8, result_age=3), "allow")



class QueuedInputTests(unittest.TestCase):
    def run_hook(self, operations):
        rows = [{"type": "queue-operation", "operation": op} for op in operations]
        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "transcript.jsonl"
            transcript.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            output = io.StringIO()
            with (
                patch.object(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(transcript)}))),
                patch.object(stop_gate, "judge", return_value=[{"task": "Run x", "lookup_url": None}]),
                contextlib.redirect_stdout(output),
            ):
                stop_gate.main()
        return json.loads(output.getvalue())["decision"] if output.getvalue() else "allow"

    def test_pending_queued_input_allows_stop(self):
        self.assertEqual(self.run_hook(["enqueue", "dequeue", "enqueue"]), "allow")

    def test_delivered_or_removed_queue_still_judges(self):
        self.assertEqual(self.run_hook(["enqueue", "dequeue", "enqueue", "remove"]), "block")

    def test_pop_all_clears_queue(self):
        self.assertEqual(self.run_hook(["enqueue", "enqueue", "popAll"]), "block")


class HookFeedbackTests(unittest.TestCase):
    def test_hook_feedback_is_not_passed_as_user_message(self):
        rows = [
            transcript_row("user", 3, {"type": "text", "text": "Stop hook feedback:\n남은 일: X"}),
            transcript_row("user", 2, {"type": "text", "text": "diff 확인해"}),
        ]
        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "transcript.jsonl"
            transcript.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            lines, _ = stop_gate.read_transcript(str(transcript))
        self.assertEqual(len(lines), 1)
        self.assertIn("diff 확인해", lines[0])


class RewindTests(unittest.TestCase):
    def test_rewound_branch_is_not_passed(self):
        def row(uuid, parent, role, text):
            return {**transcript_row(role, 1, {"type": "text", "text": text}), "uuid": uuid, "parentUuid": parent}
        rows = [
            row("a", None, "user", "시간은 UTC?"),
            row("b", "a", "assistant", "응"),
            row("c", "b", "user", "타임존도 보이게"),
            row("d", "b", "user", "병합해"),
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write("\n".join(map(json.dumps, rows)))
        lines, _ = stop_gate.read_transcript(f.name)
        text = "\n".join(lines)
        self.assertIn("병합해", text)
        self.assertNotIn("타임존도 보이게", text)


class QueuedCommandTests(unittest.TestCase):
    def test_mid_turn_user_message_reaches_judge(self):
        row = {"type": "attachment", "timestamp": NOW.isoformat(), "attachment": {
            "type": "queued_command", "prompt": "동적 서브셋은 이후 진행", "timestamp": NOW.isoformat()}}
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        lines, _ = stop_gate.read_transcript(f.name)
        self.assertEqual(lines, [f"[{NOW.isoformat()} user] 동적 서브셋은 이후 진행"])


class ClipTests(unittest.TestCase):
    def test_keeps_head_and_tail(self):
        self.assertEqual(stop_gate.clip("a" * 5 + "TAIL", 8), "aa … AIL")
        self.assertEqual(stop_gate.clip("short", 8), "short")


class FitTests(unittest.TestCase):
    def test_keeps_newest_whole_lines(self):
        self.assertEqual(stop_gate.fit(["old" * 10, "mid", "new"], 8), ["mid", "new"])

    def test_clips_single_oversized_newest_line(self):
        self.assertEqual(stop_gate.fit(["x", "a" * 5 + "TAIL"], 8), ["aa … AIL"])

class JudgeInputTests(unittest.TestCase):
    def capture(self, answer, in_transcript=True, **meta):
        rows = [
            transcript_row("user", 3, {"type": "text", "text": "DO NOT rerun"}),
            transcript_row("user", 2, {"type": "tool_result", "content": "TESTS PASSED " + "t" * 9000}),
        ]
        if in_transcript:
            rows.append(transcript_row("assistant", 1, {"type": "text", "text": answer}))
        with tempfile.TemporaryDirectory() as directory:
            transcript = Path(directory) / "transcript.jsonl"
            transcript.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            hook = {"transcript_path": str(transcript), "last_assistant_message": answer, **meta}
            with (
                patch.object(sys, "stdin", io.StringIO(json.dumps(hook))),
                patch.object(stop_gate, "judge", return_value=[]) as judge,
            ):
                stop_gate.main()
            judge.assert_called_once()
            return judge.call_args.args[0]

    def test_long_final_keeps_evidence_without_duplicate(self):
        text = self.capture("FINAL_SENTINEL " + "a" * 12000)
        self.assertLessEqual(len(text), 32000)
        self.assertEqual(text.count("FINAL_SENTINEL"), 1)
        self.assertIn("DO NOT rerun", text)
        self.assertIn("TESTS PASSED", text)

    def test_hook_only_final_is_kept_once(self):
        text = self.capture("FINAL_SENTINEL " + "a" * 12000, False)
        self.assertLessEqual(len(text), 32000)
        self.assertEqual(text.count("FINAL_SENTINEL"), 1)
        self.assertIn("DO NOT rerun", text)
        self.assertIn("TESTS PASSED", text)

    def test_oversized_final_respects_full_budget(self):
        text = self.capture("FINAL_SENTINEL " + "a" * 40000 + " FINAL_TAIL")
        self.assertEqual(len(text), 32000)
        self.assertEqual(text.count("FINAL_SENTINEL"), 1)
        self.assertTrue(text.endswith("FINAL_TAIL"))

    def test_oversized_metadata_leaves_room_for_evidence(self):
        text = self.capture("FINAL_SENTINEL", background_tasks=["a" * 40000])
        self.assertLessEqual(len(text), 32000)
        self.assertIn("[생략된 hook 입력]", text)
        self.assertIn("DO NOT rerun", text)
        self.assertIn("TESTS PASSED", text)
        self.assertEqual(text.count("FINAL_SENTINEL"), 1)


if __name__ == "__main__":
    unittest.main()
