"""Whole path without cost: fake head -> agent server -> real SDK -> fake Claude API."""
import http.client
import json
import re
import struct
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import anthropic

import agent

script, seen = [], []


class FakeClaude(BaseHTTPRequestHandler):
    def do_POST(self):
        seen.append((dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        step = script.pop(0)
        status, body = step if isinstance(step, tuple) else (200, dict(
            id="msg_1", type="message", role="assistant", model="claude-opus-5-6", stop_sequence=None,
            usage=dict(input_tokens=1, output_tokens=1), **step))
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class FakeSpeech:
    text = "Hallo Crabby"

    def hear(self, pcm):
        return self.text

    def speak(self, text):
        return text.encode("utf-16-le")


def says(text):
    return dict(content=[dict(type="text", text=text)], stop_reason="end_turn")


def uses(*calls):
    return dict(content=[dict(type="tool_use", id=f"toolu_{i}", name=n, input=a) for i, (n, a) in enumerate(calls)],
                stop_reason="tool_use")


def serve(server):
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def main():
    header = (Path(__file__).parent / "../persona/acts.h").read_text()
    names = re.findall(r"ACT_(\w+)", header.split("enum act {")[1].split("}")[0])
    assert all(names[number] == name.upper() for name, number in agent.ACTS.items())

    token = "0123456789abcdef"
    claude = serve(HTTPServer(("127.0.0.1", 0), FakeClaude))
    client = anthropic.Anthropic(api_key="test", base_url=f"http://127.0.0.1:{claude}", max_retries=0)
    with tempfile.TemporaryDirectory() as tmp:
        notes = agent.Notes(Path(tmp) / "x/notes.json")
        brain, speech = agent.Brain(client, notes), FakeSpeech()
        port = serve(agent.make_server(("127.0.0.1", 0), token, brain, speech))

        def head(path, body=b"\0\0", auth=token, mood='{"joy":0.5,"name":"Jörg"}'):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request("POST", path, body, {"Authorization": "Bearer " + auth, "X-Mood": mood.encode()})
            r = c.getresponse()
            data = r.read()
            if r.status != 200:
                return r.status, None
            n = struct.unpack("<I", data[:4])[0]
            return json.loads(data[4 : 4 + n]), data[4 + n :].decode("utf-16-le")

        assert head("/turn", auth="wrong")[0] == 401 and head("/x")[0] == 404
        assert head("/turn", b"\0" * (agent.MAX_SPEECH + 1))[0] == 413 and not seen

        # Acts, memory, face enrolment and speech in one turn.
        script[:] = [uses(("act", dict(moves=["wave", "dance"])), ("remember", dict(fact="Jörg mag Tee")),
                          ("learn_face", dict(name="Jörg"))), says("Hallo Jörg!")]
        assert head("/turn") == (dict(acts=[3, 10], enroll="Jörg"), "Hallo Jörg!")
        headers, sent = seen[0]
        assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"] and sent["fallbacks"] == "default"
        assert sent["model"] == "claude-opus-5-6" and "Jörg" in sent["messages"][0]["content"]
        assert len(seen[1][1]["messages"][2]["content"]) == 3  # All results in one message.
        assert json.loads(notes.path.read_text()) == ["Jörg mag Tee"] and notes.path.stat().st_mode & 0o77 == 0

        # The picture goes through the head, and history only grows.
        script[:] = [uses(("look", {})), says("Eine Tasse.")]
        ask, _ = head("/turn")
        assert head("/photo?turn=bad", b"x")[0] == 404
        assert head("/photo?turn=" + ask["photo"], b"\xff\xd8jpeg")[1] == "Eine Tasse."
        assert seen[-1][1]["messages"][-1]["content"][0]["content"][0]["type"] == "image"
        assert seen[-1][1]["messages"][:4] == seen[-2][1]["messages"][:4] and len(brain.messages) == 8
        assert head("/photo?turn=" + ask["photo"], b"x")[0] == 404  # Used up.

        # An abandoned picture, a refusal and an API failure leave no broken history behind.
        script[:] = [uses(("look", {})), says("Da bin ich.")]
        head("/turn")
        assert head("/turn")[1] == "Da bin ich." and len(brain.messages) == 10
        script[:] = [dict(content=[], stop_reason="refusal")]
        assert "überfragt" in head("/turn")[1] and len(brain.messages) == 10
        script[:] = [(500, dict(type="error", error=dict(type="api_error", message="x")))]
        assert "hakt" in head("/turn")[1] and len(brain.messages) == 10
        script[:] = [uses(("act", dict(moves=["wave"])))] * 8
        assert head("/turn")[0]["acts"] == [3] * 5 and len(brain.messages) == 10  # Endless loops end.

        # Silence costs nothing. A new conversation knows the notes until the person is forgotten.
        speech.text, count = "", len(seen)
        assert head("/turn")[0] == dict(acts=[4]) and len(seen) == count
        speech.text, brain.last = "Vergiss mich", -1e9
        script[:] = [uses(("forget_person", dict(name="Jörg"))), says("Weg.")]
        assert head("/turn")[0]["forget"] == "Jörg" and "mag Tee" in seen[-1][1]["system"]
        assert json.loads(notes.path.read_text()) == [] and len(seen[-2][1]["messages"]) == 1
    print("agent: auth, limits, acts, memory, photo, append-only history, failures OK")


if __name__ == "__main__":
    main()
