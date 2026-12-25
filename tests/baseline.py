"""Explicit opt-in offline run using the temporary test database and loopback MCP."""

from evaluate import run


def test_basic(server):
    run(str(server.base_url), "basic")
