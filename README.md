# NEXUS — Beta 1

**NEXUS** is a desktop AI assistant built with Python and PySide6. It brings AI chat, agent-based workflows, voice interaction, and computer tools together in a single application.

The project is designed to work with different AI providers and give users more control over how they interact with AI. Instead of being limited to a simple chatbot, NEXUS can use tools, work with files, search the web, and handle more complex tasks.

## Features

- **AI Chat** — Connect to different AI providers, including OpenAI, Groq, Gemini, Anthropic, DeepSeek, and OpenRouter.
- **AI Agent** — Handle multi-step tasks using available tools.
- **Skills** — Extend the assistant with built-in and custom skills.
- **Computer Use** — Interact with desktop applications and perform supported actions.
- **File Management** — Read, create, edit, and organize files.
- **Web Search** — Find information online and analyze web pages.
- **Voice Assistant** — Use voice input and speech recognition with Vosk.
- **Image Generation** — Generate images through supported services.
- **Integrations** — Connect external services such as GitHub, Telegram, and other tools.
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

Update pip and install the required packages:

```bash
python -m pip install --upgrade pip
python -m pip install PySide6 numpy sounddevice markdown Pygments requests httpx SpeechRecognition selenium
```

### 4. Launch the application

Once the installation is complete, run:

```bash
python Nexus_File
```

NEXUS should now open.

## Configuration

On the first launch, you'll need to connect an AI provider.

1. Open the **Settings** section.
2. Choose your preferred provider.
3. Enter your API key.
4. Select an available model.
5. Test the connection.
6. Return to the chat and start using NEXUS.

Different providers have different models, limits, and pricing. Some offer free API access with usage restrictions.

Keep your API keys private and never commit them to a public repository.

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

A few components also require separate configuration. For example, Vosk needs a downloaded speech recognition model before offline voice recognition can work.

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
