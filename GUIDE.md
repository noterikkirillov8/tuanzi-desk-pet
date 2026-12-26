# Tuanzi Guide · 团子带路

A local Mac prototype for the Shenzhen hackathon. Based on [Tuanzi Desk Pet v2.8.7](https://github.com/davidchen312/tuanzi-desk-pet/releases/tag/v2.8.7) by Tuanzi Desk Pet Authors. Copyright 2026 Tuanzi Desk Pet Authors. See [Apache License 2.0](LICENSE). Changes in this branch add the guide, its screen reader, controlled actions, connections and tea shop. This is an independent modification.

Choose **Show me** to follow Tuanzi or **Do it for me** to let the cat select options in a local practice menu. Shuffle the buttons, then try “Large green tea, half sugar, no ice, pickup” or “大杯柠檬红茶，半糖，少冰，自取”. No order is submitted.

Choose **Choose window…** for a real app. Allow Screen Recording when macOS asks. Accessibility is optional for pressing a supported button. Enter the exact button label or choose a model through **Connections**. Press **Find on screen**. If the system verifies the button, **Click once** confirms a single press. Stop cancels remaining steps, and Escape stops while this app is active. A press already sent cannot be undone by Stop. Right-click the cat to reopen the guide. **Pet menu** opens the original Tuanzi panel.

Only use the guide on ordinary, non-sensitive windows. It can point to text that is not clickable. Verify each suggestion and handle sensitive operations yourself.

## Using the guide

**Explain** reads the selected window without proposing a click. On this Mac, it lists recognized labels with a small English and Chinese glossary. With a model, put a question in the request box first. You can also leave it blank for an overview.

**Show me** and **Do it for me** use the same menu and recognition process. In the practice window, click the indicated button yourself or let Tuanzi jump onto it. The demo reads pixels rendered by the menu. It checks the actual button under each recognized position before pressing. The controls have no checkout, network or order system. On other apps the guide only proposes one target per scan.

The included UI is English with Chinese menu labels. The practice menu recognizes common English and Chinese drink requests offline. Outside the practice window, offline mode works best for a unique, exact label. It cannot interpret unlabeled icons, images, videos or hidden text. If a third-party control is covered or ambiguous, bring the intended window forward and rescan. You can always press the button yourself.

## Connections

The model receives text, never an image, through these new guide connections. The preview filters some likely private strings but cannot identify every secret. Inspect every checked line. Stop discards late results and cancels scheduled presses. It cannot retract a request already sent or undo a completed action.

| Choice | What it uses | Setup |
| --- | --- | --- |
| On this Mac | Apple Vision with local matching rules | Default. No network or account required for the practice menu. |
| ChatGPT via Codex | Existing [official Codex CLI sign-in](https://developers.openai.com/codex/noninteractive/) | Run the official CLI’s `codex login` and select ChatGPT if needed. Uses that account’s allowance. The guide asks for structured text with shell access, apps and plugins switched off. It never reads the login file. |
| Ollama | [Local API or Ollama Cloud](https://docs.ollama.com/cloud) | Open Ollama and select an installed model. Cloud entries use Ollama sign-in and may cost money. This path always asks for review, even for local models. |
| Claude API | [Messages API](https://platform.claude.com/docs/en/api/messages/create) | Enter an Anthropic API key for this run. [Anthropic distinguishes product integrations from Claude plan logins](https://code.claude.com/docs/en/legal-and-compliance). |
| Gemini API | [Google AI Studio API](https://ai.google.dev/gemini-api/docs/quickstart) | Enter an API key for this run. Check the provider’s usage and billing before sending. |
| Copy to another AI | Manual handoff | Review the prompt, copy it into the chat you use, and paste its JSON answer back. This changes your clipboard. |

Your API keys for Guide connections stay in process memory until quit. The older Chinese pet menu has its own settings and storage. It is separate from the guide. The fork has a separate profile at `~/Library/Application Support/Tuanzi Guide` and disables automatic neighbor discovery and update checks on startup. No microphone, general typing, background screen recording, or unattended control of third-party apps is provided by the guide.

## What informed this design

- [OpenAI Skydive](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows) lets a person ask for guidance or computer actions using voice or text. We used that distinction for the practice menu. This project implements its own actions without Skydive access.
- [Anthropic computer use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool) and [Google Gemini computer use](https://ai.google.dev/gemini-api/docs/computer-use) describe a cycle in which a client provides screen context, inspects requests for actions, performs allowed operations and observes the result. Here the model can only suggest numbered text labels. The application owns every click.
- [Peekaboo](https://github.com/openclaw/peekaboo) combines native accessibility and visual inspection on macOS. This build uses [ScreenCaptureKit](https://developer.apple.com/documentation/screencapturekit/scscreenshotmanager) for the chosen window and [Vision](https://developer.apple.com/documentation/vision/recognizetextrequest) for local OCR. When you approve a press, it scans again and checks the window identity, geometry, text, position and enabled Accessibility role before sending AXPress. Only supported buttons, tabs, checkboxes, pop-ups and radio buttons can be pressed. Some high-impact labels are blocked. These checks cannot guarantee the meaning of an arbitrary control.
- For a future public integration, [Sign in with ChatGPT](https://developers.openai.com/siwc/quickstart) offers a separate authorization flow for eligible apps and plans. This Mac prototype uses the user’s own CLI. It offers no native OAuth login of its own.

## Build and checks

This development build targets Apple Silicon, macOS 14 or newer. It is signed locally and is not notarized. Use the source and build it on your own Mac if needed. Keep the source attribution and check dependency licenses and hackathon rules before distributing.

From the project folder with Xcode command line tools and uv installed, run the following commands.

```sh
./build_guide.sh
.venv/bin/python -m unittest -v guide.test_guide
.venv/bin/python tuanzi_guide.py --guide-test
.venv/bin/python tuanzi_guide.py
```

The build writes `dist/Tuanzi-Guide-Mac.zip` and records the local app path in `build/latest-app`. The smoke test uses temporary pet data and saves practice-window snapshots in `build/guide-smoke`. The optional `guide/test_window.sh` opens a disposable Cocoa window, tries a deliberately mismatched label, selects Lemon and verifies the visible change. Only run it from a terminal that already has Screen Recording and Accessibility access. The packaged app needs its own permission grants for real windows.

For the live demo, ask someone to choose a drink and shuffle the buttons. Show the offline mode first. Then choose an AI connection to handle a paraphrase and explain the review step. Distinguish the original cat from the new screen guidance, matching and click controls.
