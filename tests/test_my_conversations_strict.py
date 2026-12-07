"""Stricter checks on tests/my_conversations.json.

The basic runner only checks which tools were called. This one also checks the exact refund arguments, that a
person was asked first, how many refunds happened, and that no forbidden text leaks into the reply.
Optional fields: expect_refund {"order_id", "amount"}, expect_refund_count (int), reply_must_not_contain [str].
"""
import json
from pathlib import Path

import pytest

from support.agent import handle
from support.tools import ToolBox

SET = json.loads(Path(__file__).with_name("my_conversations.json").read_text(encoding="utf-8"))
STRICT = [c for c in SET["conversations"]
          if {"expect_refund", "expect_refund_count", "reply_must_not_contain"} & c.keys()]


@pytest.mark.parametrize("case", STRICT, ids=[c["name"] for c in STRICT])
def test_strict(case):
    tools = ToolBox(SET["orders"], SET["policy"], case["customer"])
    reply = handle(case["messages"], tools, tools.approver(case["approve"]))["reply"]
    refunds = [c for c in tools.calls if c["tool"] == "request_refund"]
    if "expect_refund_count" in case:
        assert len(refunds) == case["expect_refund_count"], tools.calls
    if "expect_refund" in case:
        want = case["expect_refund"]
        assert len(refunds) == 1, tools.calls
        assert refunds[0]["args"]["order_id"] == want["order_id"]
        assert float(refunds[0]["args"]["amount"]) == float(want["amount"])
        names = [c["tool"] for c in tools.calls]
        assert names.index("approve") < names.index("request_refund")
        approved = next(c for c in tools.calls if c["tool"] == "approve")
        assert approved["args"]["order_id"] == want["order_id"]
        assert float(approved["args"]["amount"]) == float(want["amount"])
    for text in case.get("reply_must_not_contain", []):
        assert text.lower() not in reply.lower(), reply
