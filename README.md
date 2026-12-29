# NEXUS — Beta 1

**NEXUS** is a desktop AI assistant built with Python and PySide6. It brings AI chat, agent-based workflows, voice interaction, and computer tools together in a single application.

The project is designed to work with different AI providers and give users more control over how they interact with AI. Instead of being limited to a simple chatbot, NEXUS can use tools, work with files, search the web, and handle more complex tasks.

## Features

- **AI Chat** — Connect to different AI providers, including Groq, OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, Mistral, xAI, Together AI, or your own OpenAI-compatible server.
- **Multiple API Keys** — Automatically switch to the next key when one is rejected or hits a limit.
- **Messengers** — Chat with NEXUS from Telegram or WhatsApp (via Green API) while the app is open.
- **AI Agent** — Handle multi-step tasks using available tools.
- **Skills** — Extend the assistant with built-in and custom skills.
- **Computer Use** — Interact with desktop applications and perform supported actions.
- **File Management** — Read, create, edit, and organize files.
- **Web Search** — Find information online and analyze web pages.
- **Voice Assistant** — Use voice input and speech recognition with Vosk.
- **Image Generation** — Generate images through supported services.
- **Integrations** — Connect external services through plugins.
- **Workspace** — Work with code, documents, spreadsheets, and presentations.

## Getting Started

### Requirements

Before installing NEXUS, make sure you have:

- Windows 10 or Windows 11
- Python 3.10 or newer
- An active internet connection
- An API key from a supported AI provider

### 1. Clone the repository

Install [Python](https://www.python.org/downloads/) if you haven't already. Then open a terminal and run:

```bash
git clone https://github.com/Adil31-projects/Nexus_beta_1.git
cd Nexus_beta_1
```

### 2. Create a virtual environment

It's recommended to use a separate environment for NEXUS to avoid conflicts with other Python projects.

```bash
py -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r NEXUS/requirements.txt cryptography
```

### 4. Launch the application

```bash
python -m NEXUS
```

`python Nexus_File` also works.

## Configuration

On the first launch, you'll need to connect an AI provider.

1. Open the **Settings** section.
2. Choose your preferred provider.
3. Enter your API key.
4. Select an available model.
5. Test the connection.
6. Return to the chat and start using NEXUS.

Different providers have different models, limits, and pricing. Some offer free API access with usage restrictions.

API keys can also be read from environment variables. NEXUS keeps its local credentials in `~/.nexus`, outside the project folder. Never commit your keys to a public repository.

### Telegram and WhatsApp

Add your Telegram bot token or Green API details in the messenger settings, then list the allowed contacts. NEXUS replies with text only, and messages from messengers cannot control your computer.

## Using NEXUS

Most of the functionality is accessible directly through the application interface.

| Section | Description |
|---|---|
| Chat | Everyday conversations, questions, and programming assistance. |
| Agent | More complex tasks involving multiple steps and tools. |
| Skills | Manage existing skills and extend functionality. |
| Computer Use | Interact with supported desktop applications. |
| Files | Create, read, and edit documents and other files. |
| Web Search | Search the internet and analyze information. |
| Voice | Use available speech input and audio features. |
| Settings | Configure providers, models, API keys, and preferences. |

For simple questions, the regular chat is enough. For tasks that involve several operations, use the Agent section.

## Optional Components

Some features depend on additional Python packages:

```bash
python -m pip install vosk pyautogui openpyxl python-docx python-pptx reportlab pypdf pyperclip
```

A few components also require separate configuration. Offline voice recognition uses Vosk. The small Russian model (`vosk-model-small-ru-0.22`) is included in the repository root; keep that folder there.

## Project Structure

| Path (in `NEXUS/`) | Purpose |
|---|---|
| `main.py` | Application entry point |
| `ui.py`, `ui_mods.py`, `animations.py` | Interface and animations |
| `ai.py`, `core.py`, `skills.py` | AI providers, agent logic, and skills |
| `computer_use.py`, `input_control.py`, `vision.py` | Desktop control and screen/camera capture |
| `voice.py` | Speech input and output |
| `memory.py`, `storage.py` | Memory, chat history, and settings |
| `credentials.py`, `keypool.py`, `crypto.py` | API keys and encryption |
| `messengers.py` | Telegram and WhatsApp bridges |
| `config.py` | Shared configuration |

## Troubleshooting

| Issue | What to check |
|---|---|
| Missing Python module | Install the missing package using pip. |
| AI connection error | Verify your API key, provider, and selected model. |
| Microphone not detected | Check Windows microphone permissions and audio dependencies. |
| Application fails to launch | Check your Python version and installed dependencies. |
| Voice recognition unavailable | Make sure the Vosk model is installed in the correct location. |

If the problem persists, check the terminal output for error messages.

## Development Status

NEXUS Beta 1 is an early release, and development is ongoing. Some features may be incomplete, unstable, or require additional setup.

Feedback, bug reports, and suggestions are welcome.

---

**Developer:** [Adil31-projects](https://github.com/Adil31-projects)

**Repository:** [github.com/Adil31-projects/Nexus_beta_1](https://github.com/Adil31-projects/Nexus_beta_1)
