"""Offline accounting fixtures. Never use these documents as trial evidence."""

import io
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from eval.frontier import account
from eval.frontier.providers import (
    ANTHROPIC,
    OPENAI,
    Meter,
    ProviderError,
    Request,
    decode,
    dollars,
)

PLAN = "a" * 64
SLOT = "b" * 64
NEXT = "c" * 64
ASK = Request(OPENAI, "public exercise", "use the supplied tools", 1024, 30)


def opened():
    return {
        "model": OPENAI,
        "status": "completed",
        "service_tier": "default",
        "output": [
            {"type": "reasoning", "summary": ["discard"]},
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "fixture"}],
            },
        ],
        "usage": {
            "input_tokens": 12000,
            "output_tokens": 500,
            "total_tokens": 12500,
            "input_tokens_details": {
                "cached_tokens": 4000,
                "cache_write_tokens": 7000,
                "cache_write_tokens_details": {"ttl_30m_tokens": 3000, "ttl_12h_tokens": 4000},
            },
            "output_tokens_details": {"reasoning_tokens": 450},
        },
    }


def claude():
    return {
        "model": ANTHROPIC,
        "role": "assistant",
        "stop_reason": "end_turn",
        "content": [
            {"type": "thinking", "thinking": "discard"},
            {"type": "text", "text": "fixture"},
        ],
        "usage": {
            "input_tokens": 1000,
            "output_tokens": 500,
            "output_tokens_details": {"thinking_tokens": 450},
            "cache_read_input_tokens": 4000,
            "cache_creation_input_tokens": 7000,
            "cache_creation": {
                "ephemeral_5m_input_tokens": 3000,
                "ephemeral_1h_input_tokens": 4000,
            },
            "service_tier": "standard",
            "speed": "standard",
            "inference_geo": "global",
        },
    }


class Metering(unittest.TestCase):
    def test_equal_input_count(self):
        for req, payload, money in (
            (ASK, opened(), "0.139600000"),
            (replace(ASK, model=ANTHROPIC), claude(), "0.122800000"),
        ):
            answer = decode(req, payload)
            self.assertNotIn("discard", json.dumps(answer))
            self.assertEqual(Meter(**answer["meter"]).inputs, 12000)
            self.assertEqual(dollars(answer["estimated_nanousd"]), money)
            self.assertEqual(answer["answer"], "fixture")
            self.assertNotIn("tools", req.body)
            self.assertNotIn("temperature", req.body)
            self.assertGreater(req.reserve, answer["estimated_nanousd"])
        self.assertFalse(ASK.body["store"])
        self.assertEqual(ASK.body["prompt_cache_options"]["mode"], "explicit")
        self.assertEqual(Meter(272000, 0, 0, 0, 1, 1).cost(OPENAI), 272000 * 8000 + 40000)
        self.assertEqual(Meter(272001, 0, 0, 0, 1, 1).cost(OPENAI), 272001 * 16000 + 60000)

    def test_reject_ambiguous_meters(self):
        for k, v in (("model", "other"), ("service_tier", "priority"), ("usage", None)):
            with self.assertRaises(ProviderError):
                decode(ASK, {**opened(), k: v})
        for k, v in (
            ("cached_tokens", True),
            ("cached_tokens", 13000),
            ("cache_write_tokens_details", None),
        ):
            doc = opened()
            doc["usage"]["input_tokens_details"][k] = v
            with self.assertRaises(ProviderError):
                decode(ASK, doc)
        for k, v in (
            ("cache_creation", None),
            ("service_tier", "priority"),
            ("output_tokens", -1),
            ("output_tokens", 1025),
            ("server_tool_use", {"web_search_requests": 1}),
        ):
            doc = claude()
            doc["usage"][k] = v
            with self.assertRaises(ProviderError):
                decode(replace(ASK, model=ANTHROPIC), doc)
        with self.assertRaises(ProviderError):
            Meter(0, 0, 0, 0, 10, 11)
        with self.assertRaises(ValueError):
            replace(ASK, limit=1)

    def test_phase_and_single_final(self):
        doc = opened()
        final = doc["output"][-1]
        final["phase"] = "final_answer"
        doc["output"].insert(
            0,
            {
                **final,
                "phase": "commentary",
                "content": [{"type": "output_text", "text": "discard"}],
            },
        )
        self.assertEqual(decode(ASK, doc)["answer"], "fixture")
        doc["output"].append(final)
        self.assertEqual(decode(ASK, doc)["status"], "invalid")
        doc["output"] = doc["output"][:1]
        self.assertEqual(decode(ASK, doc)["status"], "invalid")

    def test_failures_charged(self):
        for req, doc in (
            (ASK, {**opened(), "status": "incomplete"}),
            (replace(ASK, model=ANTHROPIC), {**claude(), "stop_reason": "max_tokens"}),
        ):
            answer = decode(req, doc)
            self.assertGreater(answer["estimated_nanousd"], 0)
            self.assertEqual((answer["status"], answer["answer"]), ("incomplete", ""))
        doc = opened()
        doc["output"][-1]["content"] = [{"type": "refusal", "refusal": "discard"}]
        self.assertEqual(decode(ASK, doc)["status"], "refusal")


class Planning(unittest.TestCase):
    def test_paired_variance_and_price(self):
        from eval.frontier.plan import plan, power, size

        pilot = power()
        self.assertAlmostEqual(pilot["paired_delta"], -0.175)
        self.assertAlmostEqual(pilot["discordance"], 47 / 120)
        self.assertEqual(
            pilot["at_observed_variance"],
            {
                "parity_true_tie": 1540,
                "win_true_eight_pp": 220,
            },
        )
        data = plan()
        self.assertEqual(data["total_attempts"], 14400)
        self.assertEqual(data["authorized_spend_usd"], "0.00")
        self.assertFalse(data["eligible_for_comparison"])
        self.assertEqual(data["per_provider"][OPENAI]["per_hosted_arm_track_usd"], "288.000000000")
        self.assertEqual(
            plan(1540)["per_provider"][ANTHROPIC]["per_hosted_arm_track_usd"], "2217.600000000"
        )
        for options in ({"tasks": 210}, {"repeats": 2}, {"inputs": 300000}, {"outputs": 9000}):
            with self.assertRaises(ValueError):
                plan(**options)
        with self.assertRaises(ValueError):
            size(0)


class Reservations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "meter.sqlite"
        self.budget = account.Budget(PLAN, OPENAI, ASK.reserve)
        self.approve = self.budget.permit(SLOT, ASK)
        account.create(self.path, self.budget)

    def issue(self, slot=SLOT, req=ASK):
        return account.dispatch(
            self.path, self.budget, slot, req, approval=self.budget.permit(slot, req)
        )

    @patch("eval.frontier.providers._post_once")
    def test_zero_and_wrong_plan_block_before_send(self, post):
        with self.assertRaises(account.Blocked):
            account.dispatch(
                self.path, account.Budget(PLAN, OPENAI), SLOT, ASK, approval=self.approve
            )
        with self.assertRaises(account.Blocked):
            account.dispatch(self.path, self.budget, SLOT, ASK)
        with self.assertRaises(account.Blocked):
            account.dispatch(self.path, self.budget, NEXT, ASK, approval=self.approve)
        with self.assertRaises(account.Blocked):
            account.dispatch(
                self.path, self.budget, SLOT, replace(ASK, task="changed"), approval=self.approve
            )
        with self.assertRaises(account.Blocked):
            account.balance(self.path, replace(self.budget, ceiling_nanousd=ASK.reserve + 1))
        with self.assertRaises(FileExistsError):
            account.create(self.path, self.budget)
        post.assert_not_called()

    @patch("eval.frontier.providers._post_once")
    def test_receipt_recovery_and_next_cell_cap(self, post):
        post.return_value = decode(ASK, opened())
        result = self.issue()
        self.assertEqual(self.issue(), result)
        with self.assertRaises(account.Blocked):
            self.issue(NEXT)
        with self.assertRaises(account.Blocked):
            self.issue(SLOT, replace(ASK, task="changed"))
        post.assert_called_once()
        summary = account.balance(self.path, self.budget)
        self.assertEqual(summary["estimated_nanousd"], 139600000)
        self.assertEqual(summary["settled"], 1)
        self.assertEqual(summary["pending"], 0)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE receipts SET cost=1")
            db.commit()
        with self.assertRaises(account.Blocked):
            self.issue(NEXT)
        with self.assertRaises(account.Blocked):
            account.balance(self.path, self.budget)
        with self.assertRaises(account.Blocked):
            self.issue()
        post.assert_called_once()

    @patch("eval.frontier.providers._post_once")
    def test_interruption_never_reissues(self, post):
        post.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.issue()
        for slot in (SLOT, NEXT):
            with self.assertRaises(account.Blocked):
                self.issue(slot)
        post.assert_called_once()
        summary = account.balance(self.path, self.budget)
        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["held_nanousd"], ASK.reserve)

    @patch("eval.frontier.providers._post_once")
    def test_concurrent_cap(self, post):
        post.return_value = decode(ASK, opened())
        with ThreadPoolExecutor(4) as pool:
            jobs = [pool.submit(self.issue, str(i) * 64) for i in range(4)]
        self.assertEqual(sum(f.exception() is None for f in jobs), 1)
        self.assertTrue(
            all(f.exception() is None or isinstance(f.exception(), account.Blocked) for f in jobs)
        )
        post.assert_called_once()

    @patch("eval.frontier.providers.http.client.HTTPSConnection")
    @patch("eval.frontier.providers.ssl.create_default_context")
    def test_mock_transport(self, context, https):
        class Response(io.BytesIO):
            status = 200

        conn = https.return_value
        conn.sock = None
        conn.getresponse.return_value = Response(json.dumps(opened()).encode())
        with patch.dict(os.environ, {"OPENAI_API_KEY": "only-a-fixture"}, clear=True):
            result = self.issue()
        context.assert_called_once_with()
        self.assertIs(https.call_args.kwargs["context"], context.return_value)
        self.assertEqual(https.call_args.args[0], "api.openai.com")
        self.assertEqual(conn.request.call_args.args, ("POST", "/v1/responses"))
        self.assertEqual(result["answer"], "fixture")
        self.assertNotIn(b"only-a-fixture", self.path.read_bytes())
        self.assertNotIn(b"discard", self.path.read_bytes())
        conn.close.assert_called_once()

    @patch("eval.frontier.providers.http.client.HTTPSConnection")
    @patch("eval.frontier.providers.ssl.create_default_context")
    def test_messages_and_failed_submission(self, context, https):
        class Response(io.BytesIO):
            status = 200

        conn = https.return_value
        conn.sock = None
        conn.getresponse.return_value = Response(json.dumps(claude()).encode())
        path = self.path.with_name("second.sqlite")
        req = replace(ASK, model=ANTHROPIC)
        budget = account.Budget(PLAN, ANTHROPIC, req.reserve * 2)
        account.create(path, budget)
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "only-a-fixture"}, clear=True):
            result = account.dispatch(path, budget, SLOT, req, approval=budget.permit(SLOT, req))
            context.assert_called_once_with()
            self.assertIs(https.call_args.kwargs["context"], context.return_value)
            self.assertEqual(https.call_args.args[0], "api.anthropic.com")
            self.assertEqual(conn.request.call_args.args, ("POST", "/v1/messages"))
            self.assertEqual(result["status"], "completed")
            conn.getresponse.return_value.status = 503
            with self.assertRaisesRegex(ProviderError, "HTTP 503"):
                account.dispatch(path, budget, NEXT, req, approval=budget.permit(NEXT, req))
            with self.assertRaises(account.Blocked):
                account.dispatch(path, budget, NEXT, req, approval=budget.permit(NEXT, req))
        self.assertEqual(https.call_count, 2)
        self.assertEqual(account.balance(path, budget)["pending"], 1)
        self.assertNotIn(b"only-a-fixture", path.read_bytes())

    @patch("eval.frontier.providers.http.client.HTTPSConnection")
    @patch(
        "eval.frontier.providers.ssl.create_default_context",
        side_effect=OSError("test trust store"),
    )
    def test_tls_initialization_failure(self, context, https):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "only-a-fixture"}, clear=True):
            with self.assertRaisesRegex(ProviderError, "transport or encoding failure"):
                self.issue()
            with self.assertRaises(account.Blocked):
                self.issue()
        context.assert_called_once_with()
        https.assert_not_called()
        self.assertEqual(account.balance(self.path, self.budget)["pending"], 1)
