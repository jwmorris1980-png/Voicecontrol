# Voicecontrol

Windows voice navigation for Talon. Includes Chrome site shortcuts, pop-up and side-video dismissal, Discord navigation, horizontal scrolling, row targeting and local command diagnostics.

## Setup

1. Clone into `%USERPROFILE%\Voicecontrol`. Install Talon and its community commands, and Python 3.11 at the standard per-user location.
2. Install helper dependencies with `python -m pip install uiautomation psutil pillow numpy opencv-python rapidocr-onnxruntime`.
3. For model-assisted requests install `llama-cpp-python==0.3.18` with its dependencies and provide the Qwen3 4B GGUF at the path in helpers/local_intent.py. The model is not included. Exact commands and visual close-button detection can run without it.
4. Verify that Chrome's Default profile is personal before use. Adjust the profile in standalone_bridge.py if necessary. For a fresh install copy that bridge and the contents of talon-scripts/john into your Talon user directory. Skip the bridge if your existing Talon setup already provides these actions.

Try “Go to San Francisco Gate”, “Close the side ad”, “Show server names” or “Scroll over”. Use “Cancel that” to stop a search. Visual detection can miss controls. Verify the result before continuing.

## Privacy and testing

The repository includes the navigation module and isolated tests. It excludes personal configuration, work integrations, recordings, test logs, screenshots and model weights. “Start command testing” logs recognized phrases locally for up to 15 minutes in one window. Use on non-sensitive content only. “Clear command tests” removes that log. Opening websites makes network requests. Gmail drafts put text in the compose URL, which may appear in browser history.

Run `python -B diagnostics/test_personal_navigation.py`, `python -B diagnostics/test_command_testing.py` and `python -B diagnostics/test_popup_target.py`. The latter accepts optional paths to a centered ad and side-video test image. The desktop test opens an isolated Windows form and requires the local model.
