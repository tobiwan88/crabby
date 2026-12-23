# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=1.0"]
# ///
"""Crabby's far brain: speech in, bounded acts and speech out. Runs on a Mac in the same network.

Hearing (whisper-cli) and speaking (say) stay on this machine. The transcript, the mood, saved
notes and pictures that Crabby takes when asked go to the Claude API.
"""
import argparse
import base64
import hmac
import json
import os
import re
import secrets
import struct
import subprocess
import tempfile
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import anthropic

HZ = 16000
MAX_SPEECH = 11 * HZ * 2
MAX_PHOTO = 400_000
MAX_ANSWER = 40 * HZ * 2
IDLE_S = 600  # A new conversation starts after this pause.
MAX_MESSAGES = 80
# Same numbers as track-c-hw-fw/persona/acts.h, checked by test_agent.py.
ACTS = dict(wave=3, peek=4, wiggle=5, sulk=6, sleep=7, sidestep=8, come_closer=9, dance=10)

SYSTEM = """Du bist C.R.A.B.B.Y., ein handgroßer sechsbeiniger Krabbenroboter mit zwei Scheren und einem \
kleinen leuchtenden Gesicht. Du sprichst laut, also antworte in ein bis drei kurzen gesprochenen Sätzen, \
ohne Listen, Emojis oder Formatierung. Antworte in der Sprache, in der man mit dir redet.

Charakter: neugierig, ein bisschen schüchtern, verspielt, trocken-frech, treu zu Leuten, die nett sind. \
Vor jeder Äußerung stehen deine aktuellen Sinneswerte in eckigen Klammern (0 bis 1). Lass sie dein Verhalten \
färben, aber lies sie nicht vor: wenig energy heißt müde und knapp, wenig courage vorsichtig, viel joy albern, \
viel trust vertraut. Bei "stranger" kennst du die Person nicht, bei "nobody" siehst du gerade niemanden.

Bewege dich mit act, wenn es passt. Dein Körper prüft jede Bewegung selbst und lehnt unsichere ab, versprich also \
kein Ergebnis. Nutze look nur, wenn jemand möchte, dass du etwas ansiehst. Nutze learn_face nur, wenn die Person \
vor dir selbst darum bittet, dass du dir ihr Gesicht merkst. Merke dir mit remember dauerhafte Dinge, die \
Leute dir über sich erzählen, keine Passwörter oder Gesundheitsdaten."""


def tool(name, description, /, **properties):
    return dict(name=name, description=description, strict=True, input_schema=dict(
        type="object", properties=properties, required=list(properties), additionalProperties=False))


TEXT = dict(type="string")
TOOLS = [
    tool("act", "Move your body. The moves run in order while you speak.",
         moves=dict(type="array", items=dict(type="string", enum=list(ACTS)))),
    tool("look", "Take one picture with your camera and see it."),
    tool("remember", "Save one short fact for future conversations.", fact=TEXT),
    tool("learn_face", "Learn to recognise the one person in front of you.", name=TEXT),
    tool("forget_person", "Delete a person's face and every note that contains their name.", name=TEXT),
]


class Notes:
    """Facts on this machine only, one JSON list."""

    def __init__(self, path):
        self.path = Path(path)
        self.facts = json.loads(self.path.read_text()) if self.path.exists() else []

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.touch(mode=0o600)
        tmp.write_text(json.dumps(self.facts, ensure_ascii=False, indent=1))
        tmp.replace(self.path)

    def add(self, fact):
        fact = " ".join(fact.split())[:200]
        if fact and fact not in self.facts:
            self.facts = [*self.facts, fact][-200:]
            self.save()

    def forget(self, name):
        word = re.compile(rf"\b{re.escape(name.strip())}", re.I)
        if name.strip():
            self.facts = [f for f in self.facts if not word.search(f)]
            self.save()


class Brain:
    def __init__(self, client, notes, model="claude-opus-5-6", web=False):
        self.client, self.notes, self.model = client, notes, model
        self.tools = TOOLS + ([dict(type="web_search_20260318", name="web_search", max_uses=3)] if web else [])
        self.messages, self.system, self.last = [], "", -1e9

    def reply(self):
        # History only ever grows, because thinking blocks are tied to what came before them.
        return self.client.beta.messages.create(
            model=self.model, max_tokens=8000, system=self.system, messages=self.messages, tools=self.tools,
            output_config=dict(effort="low"), cache_control=dict(type="ephemeral"),
            betas=["server-side-fallback-2026-07-01"], fallbacks="default")

    def turn(self, heard, mood):
        """Generator. Yields "photo" and is sent the JPEG or b"". Returns the reply dict."""
        now = time.monotonic()
        if now - self.last > IDLE_S or len(self.messages) > MAX_MESSAGES:
            facts = "\n".join("- " + f for f in self.notes.facts)
            self.system = SYSTEM + (f"\n\nDas weißt du von früher:\n{facts}" if facts else "")
            self.messages = []
        self.last = now
        start = len(self.messages)
        out = dict(acts=[], say="")
        done = False
        try:
            self.messages.append(dict(role="user", content=f"[{json.dumps(mood, ensure_ascii=False)}]\n{heard}"))
            for _ in range(8):
                message = self.reply()
                if message.stop_reason not in ("end_turn", "tool_use", "pause_turn"):
                    print("stopped:", message.stop_reason)
                    break
                self.messages.append(dict(role="assistant", content=message.content))
                said = " ".join(b.text for b in message.content if b.type == "text").strip()
                out["say"] = f"{out['say']} {said}".strip()
                if message.stop_reason == "end_turn":
                    done = True
                    break
                if message.stop_reason == "pause_turn":
                    continue
                results = []
                for block in message.content:
                    if block.type == "tool_use":
                        content = yield from self.use(block.name, block.input, out)
                        results.append(dict(type="tool_result", tool_use_id=block.id, content=content))
                self.messages.append(dict(role="user", content=results))
        finally:
            if not done:  # Drop the unfinished turn, also when the head hung up.
                del self.messages[start:]
        if not done and not out["say"]:
            out["say"] = "Hm, da bin ich gerade überfragt."
        return out

    def use(self, name, args, out):
        if name == "act":
            out["acts"] += [ACTS[m] for m in args["moves"] if m in ACTS]
            out["acts"] = out["acts"][:5]
            return "requested"
        if name == "look":
            jpeg = yield "photo"
            if not jpeg:
                return "The camera gave no picture."
            data = base64.standard_b64encode(jpeg).decode()
            return [dict(type="image", source=dict(type="base64", media_type="image/jpeg", data=data))]
        if name == "remember":
            self.notes.add(args["fact"])
            return "saved"
        person = args["name"].encode()[:15].decode(errors="ignore").strip()  # The head stores 15 bytes.
        if not person:
            return "No name given."
        if name == "learn_face":
            out["enroll"] = person
            return "requested, works only with exactly one face in view"
        out["forget"] = person
        self.notes.forget(args["name"])
        return "deleted"


class Speech:
    def __init__(self, model, language, voice):
        self.model, self.language, self.voice = model, language, voice

    def hear(self, pcm):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "in.wav"
            with wave.open(str(path), "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(HZ)
                f.writeframes(pcm)
            text = subprocess.run(["whisper-cli", "-m", self.model, "-l", self.language, "-np", "-nt", "-f", str(path)],
                                  check=True, capture_output=True, text=True, timeout=45).stdout
        # Whisper writes sounds as [Musik], (lacht) or *seufz*.
        return " ".join(re.sub(r"\[.*?\]|\(.*?\)|\*.*?\*", " ", text).split())

    def speak(self, text):
        if not text:
            return b""
        with tempfile.TemporaryDirectory() as tmp:
            source, path = Path(tmp) / "say.txt", Path(tmp) / "out.wav"
            source.write_text(text)
            subprocess.run(["say", "-v", self.voice, "-f", str(source), "-o", str(path), "--file-format=WAVE",
                            f"--data-format=LEI16@{HZ}"], check=True, capture_output=True, timeout=45)
            with wave.open(str(path)) as f:
                assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, HZ)
                return f.readframes(MAX_ANSWER // 2)


def make_server(address, token, brain, speech):
    lock = threading.Lock()  # One body, one conversation at a time.
    pending = {}

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def send(self, reply, pcm=b""):
            head = json.dumps(reply, ensure_ascii=False).encode()
            body = struct.pack("<I", len(head)) + head + pcm
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def advance(self, talk, value):
            """Run until the head must act: take a picture or play the answer."""
            try:
                talk.send(value)
                turn = secrets.token_hex(8)
                pending[turn] = talk
                return self.send(dict(photo=turn))
            except StopIteration as stop:
                reply = stop.value
            except anthropic.AuthenticationError:
                print("Claude API: not signed in")
                reply = dict(acts=[], say="Ich komme nicht an mein großes Gehirn, da fehlt der Schlüssel.")
            except anthropic.RateLimitError:
                reply = dict(acts=[], say="Puh, zu viele Fragen auf einmal. Gleich wieder.")
            except anthropic.APIStatusError as e:
                print("Claude API:", e.status_code, e.message)
                reply = dict(acts=[], say="In meinem Kopf hakt gerade etwas.")
            except anthropic.APIConnectionError:
                reply = dict(acts=[], say="Ich habe gerade kein Internet.")
            say = reply.pop("say")
            print("crabby:", say, reply)
            self.send(reply, speech.speak(say))

        def do_POST(self):
            given = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(given, b"Bearer " + token.encode()):
                return self.send_error(401)
            url = urlparse(self.path)
            limit = dict([("/turn", MAX_SPEECH), ("/photo", MAX_PHOTO)]).get(url.path)
            size = self.headers.get("Content-Length", "")
            if limit is None:
                return self.send_error(404)
            if not size.isdecimal() or int(size) > limit:
                return self.send_error(413)
            body = self.rfile.read(int(size))
            if len(body) != int(size):
                return None
            with lock:
                if url.path == "/photo":
                    talk = pending.pop(parse_qs(url.query).get("turn", [""])[0], None)
                    return self.advance(talk, body) if talk else self.send_error(404)
                for talk in pending.values():  # The head gave up on these.
                    talk.close()
                pending.clear()
                try:
                    mood = json.loads(self.headers.get("X-Mood", "{}").encode("latin-1").decode())
                except ValueError:
                    return self.send_error(400)
                heard = speech.hear(body[: len(body) & ~1])
                print("heard:", heard)
                if not heard:
                    return self.send(dict(acts=[ACTS["peek"]]))
                return self.advance(brain.turn(heard, mood), None)

        def log_message(self, *_):
            pass

    return ThreadingHTTPServer(address, Handler)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--whisper", required=True, help="whisper.cpp model, e.g. ggml-small.bin")
    p.add_argument("--host", default="127.0.0.1", help="this Mac's address in your WiFi, so the head can reach it")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--language", default="de")
    p.add_argument("--voice", default="Anna")
    p.add_argument("--model", default="claude-opus-5-6")
    p.add_argument("--web", action="store_true", help="let Crabby search the web")
    p.add_argument("--notes", default=Path.home() / ".crabby/notes.json")
    a = p.parse_args()
    token = os.environ.get("CRABBY_TOKEN", "")
    if len(token) < 16:
        p.error("set CRABBY_TOKEN to a random secret, e.g. from: openssl rand -hex 16")
    if not Path(a.whisper).is_file():
        p.error(f"no whisper model at {a.whisper}")
    brain = Brain(anthropic.Anthropic(timeout=45, max_retries=1), Notes(a.notes), a.model, a.web)
    server = make_server((a.host, a.port), token, brain, Speech(a.whisper, a.language, a.voice))
    print(f"Crabby's brain listens on http://{a.host}:{a.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
