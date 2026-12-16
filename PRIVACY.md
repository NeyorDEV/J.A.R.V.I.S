# Privacy policy

J.A.R.V.I.S is a free, open-source voice assistant that runs on your own PC. **The project maintainers operate no server, run no analytics and receive no data from your installation.** There is no account, no telemetry and no tracking. (The vector memory library, ChromaDB, is configured with its anonymous telemetry turned off.)

Everything JARVIS stores stays in its installation folder on your PC: settings (`jarvis_config.json`), API keys (`.env`), memory, conversations, alarms, lists, voiceprints and the encrypted vault (`data/`, `backend/core/voiceprints/`). Uninstalling the program does not delete these files.

## Data sent to third-party services

JARVIS only contacts a service when the matching feature is used. You choose which AI providers are active by entering your own API keys, and you can switch each provider off in **Settings › API keys**.

| Purpose | Service | What is sent |
|---|---|---|
| Answering questions | Google Gemini, Groq, Mistral, Anthropic (Claude), xAI (Grok) | Your request, the recent conversation and the assistant's instructions, with your own API key |
| Speech recognition (only when local Whisper is unavailable or fails) | Groq (Whisper); Google speech recognition as a fallback | Short audio clips of the speech detected by the microphone |
| Speech synthesis | Microsoft Edge text-to-speech (`edge-tts`), ElevenLabs if you add a key | The text JARVIS is about to say |
| Web and image search | SerpAPI, DuckDuckGo | Your search query |
| Image generation | Cloudflare Workers AI (your account), Pollinations as a fallback | The image description |
| Screen reading and step-by-step guide | Google Gemini (Groq if the Gemini credit is exhausted) | A picture of the window or screen, only when you ask; never for bank or vault windows |
| 3D workshop | Google Gemini (Groq as a text-only fallback) | Your request and measurements; webcam photos of the object when you ask for a scan |
| PC, web and studio agents | Google Gemini | The task, window or page contents and screenshots needed to carry it out |
| Living memory | Google Gemini | Extracts from conversations and the sources you leave on, after removing bank details, codes and passwords |
| Google account (optional) | Gmail, Calendar, Drive and other Google APIs | What the command needs, with your own authorisation |
| Video generation (paid) | Google Gemini (Omni) | Your description, only after you confirm the price |
| Music recognition | Shazam (unofficial), AudD | A few seconds of audio, only when you ask |
| Remote Control (off by default) | A Cloudflare Workers relay | End-to-end encrypted traffic; the relay cannot read it |
| Weather and places | Open-Meteo, wttr.in, OpenStreetMap Nominatim | Approximate coordinates or place names |
| Network radar | ip-api.com, ipify | IP addresses of your active connections (for a world map); your public IP |
| Music and video | Deezer API, YouTube API | Search terms |
| Smart home | Your own Home Assistant server | Commands you give |
| Page summary (browser extension) | Google Gemini | The text of the current page, only when you ask JARVIS to summarize it; the extension never reads pages on its own, and sites you list as forbidden in its options are never read |
| Discord messages | Discord (webhook or bot API) | The message you asked JARVIS to send and the target channel, only after you confirm; webhook addresses are stored locally and never shown in clear in the interface |
| Update check | GitHub (public API, no account or key) | A request for the latest release of this project, about 3 seconds after start and when you click *Check for updates*. Turn the automatic check off in Settings (*Check at launch*). Nothing is downloaded or installed without you |
| First-run downloads | GitHub, Hugging Face, python.org, PyPI, Microsoft | Standard download requests (voice-detection and speaker models, Python, dependencies, WebView2) |

These services have their own privacy policies. **To keep everything on your PC**, switch off every cloud provider and use the offline mode with [Ollama](https://ollama.com): your questions to the AI then stay local. Speech synthesis, search, weather and the network radar still use the internet when they are used.

Optional features added in December 2026:

- **Telegram** (only if `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set): the text of proactive cards is sent to your chat, with secrets masked.
- **Topic watch**: the watched topic is sent to SerpAPI.
- **Windows notifications**: read on your PC when you ask or when a card watches a sender; not sent to any service by that feature.
- **Chat history import**: extracts of the export you choose go to Gemini, like other memory sources.
- **WhatsApp**: a draft is opened in your WhatsApp app; nothing is sent for you.

## Voice

The microphone is read continuously. A voice-activity detector running on your PC cuts the audio into speech segments, which are **transcribed on your PC** by Whisper (NVIDIA GPU) to look for the wake word "Jarvis". **Without such a GPU, or if the local model fails or is switched off, each speech segment is sent for transcription** (Groq Whisper, or the Google fallback). Silence and noise are not sent. Nothing is recorded to disk apart from the voiceprint samples you explicitly enroll. Without the wake word, JARVIS ignores what it heard once the transcription is done. You can mute the microphone at any time from the interface. Speech synthesis still needs an internet connection, apart from the Windows fallback voice.

Voiceprints (optional) are computed and stored locally on your PC.

## Contact

Questions or requests: open an issue at https://github.com/NeyorDEV/J.A.R.V.I.S/issues.
