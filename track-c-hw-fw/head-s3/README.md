# Head

A XIAO ESP32S3 Sense gives Crabby ears, eyes, a voice and a character. It builds with ESP-IDF 6.1. **It has not run on hardware yet.**

| Part | Runs on | Job |
|---|---|---|
| [persona](../persona/persona.h) | head | Mood, trust per person, reactions. Works offline. |
| [link](../persona/link.h) | both | UART protocol. `act_admit` runs on the mainboard and refuses unsafe acts. |
| [head-s3](main/main.cpp) | head | Wake word "Hallo ESP", face recognition, sounds, WiFi |
| [head-agent](../head-agent/agent.py) | Mac | Whisper, Claude, `say` |

The head and the language model can only request the acts in [acts.h](../persona/acts.h), never joint angles.

## Wiring

| XIAO | To |
|---|---|
| D0, D1, D2 | MAX98357A BCLK, LRC, DIN |
| D7 (RX) | Mainboard J8.3 TX (GPIO41), see [pinout](../ecad-1s/pinout.csv) |
| D6 (TX) | Mainboard J8.4 RX (GPIO42). Mainboard firmware is still missing |
| 5V, GND | J8.2 and J8.1, or USB on the desk. J8 is switched from the servo rail and limited to about 0.8 A. Measure the current on the first board. |

The amplifier takes 5 V. Leave the microSD slot empty.

## Run

```sh
# Mac. Use its WiFi address for --host.
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export CRABBY_TOKEN=$(openssl rand -hex 16)
uv run ../head-agent/agent.py --whisper ggml-small.bin --host 192.168.1.10

# Head. Set WiFi, server address and the same token under "Crabby head".
idf.py menuconfig
idf.py build flash monitor

# Server test, no account needed
cd ../head-agent && uv run --with "anthropic>=1.0" python test_agent.py
```

Say "Hallo ESP", wait for the light, then talk. "Merk dir mein Gesicht, ich bin Mia" enrols a face, "Vergiss Mia" deletes it and all notes with that name.

## Privacy

* Sound is sent only after the wake word, until you stop talking. The user LED is on meanwhile.
* The camera checks for faces all the time, with the LED off. Those pictures stay in memory and are overwritten. A picture leaves the head only when someone asks Crabby to look, with the LED on.
* Face data stays in the head, notes in `~/.crabby/notes.json`. Claude receives the transcript, mood, name, notes and requested pictures.
* The connection to the Mac is plain HTTP with a token. Use it only in a trusted home network.
