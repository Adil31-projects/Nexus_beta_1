# NEXUS Beta 1

NEXUS is a desktop assistant written in Python using PySide6. It supports AI chat, agent-based tasks, voice interaction, file operations, and various tools that can be used directly from the application.

## Features

- AI chat with different providers (OpenAI, Groq, Gemini, Anthropic, DeepSeek, OpenRouter, etc.).
- AI agent for handling tasks using available tools.
- Skills for adding new functionality.
- Computer Use for interacting with the desktop.
- File creation, reading, and editing.
- Web search and webpage analysis.
- Voice input and speech recognition using Vosk.
- Image generation through supported services.
- Integrations with external tools and services.
- Workspace for working with code and documents.

## Installation

### Requirements

- Windows 10/11
- Python 3.10+
- Internet connection
- API key from a supported provider

### 1. Download the project

Install [Python](https://www.python.org/downloads/) and clone the repository:

```bash
git clone https://github.com/Adil31-projects/Nexus_beta_1.git
cd Nexus_beta_1
```

### 2. Set up the environment

Create a virtual environment:

```bash
py -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install PySide6 numpy sounddevice markdown Pygments requests httpx SpeechRecognition selenium
```

### 3. Run NEXUS

Start the application:

```bash
python Nexus_File
```

## First Launch

Before using the assistant, configure an AI provider:

1. Open Settings.
2. Select a provider.
3. Enter your API key.
4. Select a model.
5. Check the connection.
6. Open the chat and send a message.

Some providers offer free API limits, while others require a paid subscription.

Keep your API keys private. Do not upload them to GitHub.

## Using NEXUS

The application has several main sections:

- **Chat** — Send messages and communicate with the selected AI model.
- **Agent** — Give NEXUS tasks that require multiple steps and tool usage.
- **Skills** — Manage and use additional skills.
- **Computer Use** — Perform supported actions on your desktop.
- **Files** — Work with files and documents.
- **Web Search** — Search for information online.
- **Voice** — Use voice input and other available audio features.
- **Settings** — Manage providers, models, API keys, and application preferences.

You can start by using the chat normally and then try the agent for more complicated tasks.

## Optional Dependencies

Some features require additional packages:

```bash
python -m pip install vosk pyautogui openpyxl python-docx python-pptx reportlab pypdf pyperclip
```

Depending on the feature, additional setup may be needed. For example, Vosk requires a separately downloaded speech recognition model.

## Troubleshooting

| Problem | Possible solution |
|---|---|
| ModuleNotFoundError | Install the missing Python package. |
| AI connection error | Check your API key and selected model. |
| Microphone not working | Check Windows microphone permissions. |
| Application does not start | Check Python and PySide6 installation. |
| Voice recognition not working | Check the Vosk model path. |

## Notes

NEXUS Beta 1 is still under development. Some features may not work as expected or may require additional configuration.

Be careful when using tools that modify files or interact with your computer. Keep backups of important files.
