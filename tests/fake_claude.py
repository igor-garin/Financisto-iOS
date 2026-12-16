"""Stands in for the Anthropic client, using the response shapes the SDK documents."""

import json
from types import SimpleNamespace


def message(payload, stop_reason="end_turn"):
    text = json.dumps(payload, ensure_ascii=False)
    return SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=100, output_tokens=50, cache_read_input_tokens=0),
    )


def succeeded(custom_id, payload, stop_reason="end_turn"):
    result = SimpleNamespace(type="succeeded", message=message(payload, stop_reason))
    return SimpleNamespace(custom_id=custom_id, result=result)


def failed(custom_id, kind):
    return SimpleNamespace(custom_id=custom_id, result=SimpleNamespace(type=kind))


class FakeBatches:
    def __init__(self, answer):
        self.answer = answer
        self.created = []
        self.retrieved = []

    def create(self, requests):
        self.created.append(requests)
        return SimpleNamespace(id=f"batch-{len(self.created)}", processing_status="in_progress")

    def retrieve(self, batch_id):
        self.retrieved.append(batch_id)
        return SimpleNamespace(id=batch_id, processing_status="ended")

    def results(self, batch_id):
        requests = self.created[int(batch_id.split("-")[1]) - 1]
        return [self.answer(request) for request in requests]


class FakeClient:
    """`answer` turns one batch request into one batch result."""

    def __init__(self, answer):
        self.messages = SimpleNamespace(batches=FakeBatches(answer))

    @property
    def batches(self):
        return self.messages.batches


class FakeReviewClient:
    """`answer` turns the items sent for review into the model's message."""

    def __init__(self, answer):
        self.calls = []
        self.answer = answer
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **params):
        self.calls.append(params)
        return self.answer(json.loads(params["messages"][0]["content"]))
