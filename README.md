# Nexus — Beta 1

Nexus is a desktop AI assistant built with Python and PySide6. This beta combines an AI chat interface with configurable tools for working with files, researching the web, and automating selected tasks on your computer.

> **Beta software:** Features and integrations are still being developed. Review actions before approving them, and keep backups of important files.

## What Nexus can do

- Chat with AI models through supported providers such as Groq, OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, and other OpenAI-compatible APIs.
- Handle multi-step tasks with an agent and a built-in skill system, including creating and managing custom skills.
- Search the web and summarize pages; attach files to conversations and ask Nexus to read or analyze them.
- Find, create, and organize files; generate documents, spreadsheets, presentations, code files, and project archives. Some formats require optional Python packages.
- Analyze and transform spreadsheet data, and work with local tools such as Git, SQLite, archives, JSON, and a calculator.
- Generate images through a configured image-generation provider.
- Use voice features, including an optional offline wake word powered by Vosk.
- Configure plugins and integrations such as GitHub, email, Telegram, VS Code, and browser tools.
- Keep multiple chats, customize the interface theme, and use the assistant's saved memory.

Some capabilities require an internet connection, an API key, optional dependencies, or a separately installed application. Provider usage may incur charges. Computer-control and file actions can affect your system; Nexus uses a safe permission mode by default and may ask you to confirm actions.

## Requirements

- Python 3.10 or newer
- A desktop environment supported by PySide6
- Internet access and an API key for online AI features

## Run from source

Clone the repository and enter its folder:

```bash
git clone https://github.com/Adil31-projects/Nexus_beta_1.git
cd Nexus_beta_1
```

Create and activate a virtual environment.

**Windows (PowerShell):**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the required Python packages:

```bash
python -m pip install --upgrade pip
python -m pip install PySide6 numpy sounddevice markdown Pygments requests httpx SpeechRecognition selenium
```

Start the application from the repository folder:

```bash
python Nexus_File
```

If audio features fail to initialize, install the PortAudio system library required by `sounddevice` for your operating system.

## Connect an AI provider

1. Open Nexus and go to **Settings**.
2. Select a provider, enter its API key, and choose a model.
3. Use the connection-test option in settings, then start a chat.

API keys and model access are managed by their respective providers. Check their pricing and terms before use. Do not share your API keys.

## Optional features

Install only the extra packages needed for the features you plan to use:

```bash
python -m pip install vosk pyautogui openpyxl python-docx python-pptx reportlab pypdf pyperclip
```

- **Offline wake word:** Install `vosk`, download a Vosk Russian model (for example, `vosk-model-small-ru-0.22`) from the [Vosk models page](https://alphacephei.com/vosk/models), and extract the model folder next to `Nexus_File`. Allow microphone access in your operating system.
- **Computer interaction:** `pyautogui` enables some screen-control features. Availability depends on your operating system and desktop permissions.
- **Office and PDF files:** `openpyxl`, `python-docx`, `python-pptx`, `reportlab`, and `pypdf` enable additional spreadsheet, Word, presentation, PDF creation, or PDF reading features.
- **Clipboard support:** `pyperclip` enables clipboard operations.

Image generation and integrations such as GitHub, email, and Telegram also need their own provider credentials or configuration in Nexus settings. Optional dependencies do not replace those credentials.
