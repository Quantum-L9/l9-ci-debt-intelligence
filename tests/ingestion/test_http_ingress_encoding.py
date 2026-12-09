"""The ingress decodes the LSP's gzip batches, bounded by the body-size limit.

`TelemetryTransport.deliver_once` in `Quantum-L9/l9-ci-debt-lsp` sends every
batch as `gzip.compress(ndjson)` with `Content-Encoding: gzip`. Before this
suite existed the ingress never decoded it, answered "422 body is not valid
UTF-8", and the LSP, for which a 422 is permanent, dead-lettered every batch.

The limit applies to the decoded size, so a small compressed body cannot expand
past it (413). An unknown coding is refused (415), not read as if it were plain,
and a body that claims gzip but is not gzip is refused (400).
"""

from __future__ import annotations

import gzip
import http.client
import json
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from typing import Any

from l9_debt_intelligence.ingestion.http_ingress import (
    DEFAULT_PATH,
    FeedbackIngress,
    IngressResponse,
    build_server,
)
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from tests.ingestion.test_http_ingress_telemetry import (
    EVENT_SCHEMA,
    PRODUCER_RETRYABLE,
    PRODUCER_SUCCESS,
    REGISTRY,
    TOKEN,
    batch_headers,
    ndjson,
    telemetry_event,
)

#: A small limit keeps the bomb cases fast; the bound logic does not depend on it.
LIMIT = 64 * 1024


def gzip_headers(*, coding: str = "gzip") -> dict[str, str]:
    """Exactly the headers `TelemetryTransport.deliver_once` sends."""
    return {**batch_headers(), "Content-Encoding": coding}


def three_events() -> list[dict[str, Any]]:
    return [telemetry_event(event_id=f"lsp_evt_{n:04d}", sequence=n) for n in range(3)]


class EncodingTestCase(unittest.TestCase):
    def ingress(self, *, max_body_bytes: int = LIMIT) -> FeedbackIngress:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.storage_root = Path(directory.name)
        return FeedbackIngress(
            service=IngestionService(
                event_schema=EVENT_SCHEMA,
                compatibility_registry=REGISTRY,
                storage_root=self.storage_root,
            ),
            adapter=ResolverFeedbackAdapter(),
            bearer_token=TOKEN,
            max_body_bytes=max_body_bytes,
        )

    @staticmethod
    def post(
        ingress: FeedbackIngress, body: bytes, headers: dict[str, str]
    ) -> IngressResponse:
        return ingress.handle(
            method="POST", path=DEFAULT_PATH, headers=headers, body=body
        )

    def stored(self) -> list[bytes]:
        """Every stored corpus record, so two runs can be compared byte for byte."""
        return sorted(
            path.read_bytes()
            for path in self.storage_root.rglob("*")
            if path.is_file() and path.suffix == ".json"
        )

    def assertPermanent(self, response: IngressResponse) -> None:  # noqa: N802
        self.assertNotIn(response.status, PRODUCER_SUCCESS)
        self.assertNotIn(response.status, PRODUCER_RETRYABLE)


class GzipAcceptanceTests(EncodingTestCase):
    def test_a_gzip_batch_is_accepted_exactly_like_the_plain_batch(self) -> None:
        body = ndjson(three_events())

        plain = self.post(self.ingress(), body, batch_headers())
        plain_records = self.stored()
        compressed = self.post(self.ingress(), gzip.compress(body), gzip_headers())
        gzip_records = self.stored()

        self.assertEqual(201, plain.status)
        self.assertEqual(201, compressed.status)
        self.assertEqual(plain.document, compressed.document)
        self.assertEqual(3, compressed.document["accepted"])
        self.assertTrue(gzip_records)
        self.assertEqual(plain_records, gzip_records)

    def test_a_replayed_gzip_batch_dedupes(self) -> None:
        ingress = self.ingress()
        body = gzip.compress(ndjson(three_events()))
        self.assertEqual(201, self.post(ingress, body, gzip_headers()).status)
        replay = self.post(ingress, body, gzip_headers())
        self.assertIn(replay.status, PRODUCER_SUCCESS)
        self.assertEqual(3, replay.document["duplicate"])

    def test_the_coding_token_is_case_insensitive(self) -> None:
        response = self.post(
            self.ingress(),
            gzip.compress(ndjson(three_events())),
            gzip_headers(coding="GZip"),
        )
        self.assertEqual(201, response.status)

    def test_identity_is_the_plain_body(self) -> None:
        response = self.post(
            self.ingress(), ndjson(three_events()), gzip_headers(coding="identity")
        )
        self.assertEqual(201, response.status)

    def test_a_multi_member_gzip_body_is_decoded_whole(self) -> None:
        events = three_events()
        body = gzip.compress(ndjson(events[:1])) + gzip.compress(ndjson(events[1:]))
        response = self.post(self.ingress(), body, gzip_headers())
        self.assertEqual(201, response.status)
        self.assertEqual(3, response.document["accepted"])

    def test_a_gzip_single_json_document_routes_by_schema_version(self) -> None:
        document = json.dumps(telemetry_event()).encode("utf-8")
        headers = {**gzip_headers(), "Content-Type": "application/json"}
        response = self.post(self.ingress(), gzip.compress(document), headers)
        self.assertEqual(201, response.status)


class DecompressionBoundTests(EncodingTestCase):
    def test_a_gzip_bomb_is_refused_with_413(self) -> None:
        bomb = gzip.compress(b"\n" * (64 * LIMIT))
        self.assertLess(len(bomb), LIMIT)
        response = self.post(self.ingress(), bomb, gzip_headers())
        self.assertEqual(413, response.status)
        self.assertEqual("decompressed payload too large", response.document["reason"])
        self.assertEqual([], self.stored())

    def test_the_bound_covers_every_member_together(self) -> None:
        member = gzip.compress(b"\n" * (LIMIT // 2 + 1))
        response = self.post(self.ingress(), member + member, gzip_headers())
        self.assertEqual(413, response.status)

    def test_a_body_that_decodes_to_exactly_the_limit_is_read(self) -> None:
        body = ndjson(three_events())
        padded = body + b"\n" * (LIMIT - len(body))
        self.assertEqual(LIMIT, len(padded))
        response = self.post(self.ingress(), gzip.compress(padded), gzip_headers())
        self.assertEqual(201, response.status)

    def test_one_byte_past_the_limit_is_refused(self) -> None:
        body = ndjson(three_events())
        padded = body + b"\n" * (LIMIT + 1 - len(body))
        response = self.post(self.ingress(), gzip.compress(padded), gzip_headers())
        self.assertEqual(413, response.status)

    def test_the_compressed_size_is_still_bounded(self) -> None:
        response = self.post(
            self.ingress(max_body_bytes=16),
            gzip.compress(ndjson(three_events())),
            gzip_headers(),
        )
        self.assertEqual(413, response.status)
        self.assertEqual("payload too large", response.document["reason"])


class RefusedEncodingTests(EncodingTestCase):
    def test_an_unknown_encoding_is_refused_with_415(self) -> None:
        body = zlib.compress(ndjson(three_events()))
        for coding in ("deflate", "br", "zstd", "x-unknown"):
            with self.subTest(coding=coding):
                response = self.post(self.ingress(), body, gzip_headers(coding=coding))
                self.assertEqual(415, response.status)
                self.assertPermanent(response)
                self.assertEqual([], self.stored())

    def test_a_stacked_coding_is_refused_with_415(self) -> None:
        body = gzip.compress(gzip.compress(ndjson(three_events())))
        response = self.post(self.ingress(), body, gzip_headers(coding="gzip, gzip"))
        self.assertEqual(415, response.status)

    def test_an_invalid_gzip_stream_is_refused_with_400(self) -> None:
        valid = gzip.compress(ndjson(three_events()))
        cases = {
            "not gzip at all": ndjson(three_events()),
            "truncated stream": valid[: len(valid) // 2],
            "corrupt trailer": valid[:-4] + b"\x00\x00\x00\x00",
            "trailing garbage": valid + b"not a gzip member",
            "empty body": b"",
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                response = self.post(self.ingress(), body, gzip_headers())
                self.assertEqual(400, response.status)
                self.assertEqual(
                    "body is not a valid gzip stream", response.document["reason"]
                )
                self.assertPermanent(response)
                self.assertEqual([], self.stored())


class SocketTests(EncodingTestCase):
    def test_a_gzip_batch_over_a_real_socket_is_accepted(self) -> None:
        server = build_server(ingress=self.ingress(), host="127.0.0.1", port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        connection = http.client.HTTPConnection(str(host), int(port), timeout=10)
        self.addCleanup(connection.close)
        connection.request(
            "POST",
            DEFAULT_PATH,
            body=gzip.compress(ndjson(three_events())),
            headers=gzip_headers(),
        )
        response = connection.getresponse()
        document = json.loads(response.read())
        self.assertEqual(201, response.status)
        self.assertEqual(3, document["accepted"])


if __name__ == "__main__":
    unittest.main()
