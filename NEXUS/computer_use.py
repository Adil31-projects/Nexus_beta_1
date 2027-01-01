"""Nexus application module."""
from __future__ import annotations
from . import input_control
from .config import *

def require_pyautogui():
    """Возвращает понятную ошибку, если управление экраном недоступно."""
    if not PYAUTOGUI_AVAILABLE or pyautogui is None:
        return None, "Управление экраном недоступно: PyAutoGUI не загрузился."
    return pyautogui, None

selenium_driver = None
selenium_driver_lock = threading.Lock()


def open_site_with_selenium(url: str):
    """Открывает сайт через Selenium в управляемой вкладке Chrome."""
    global selenium_driver

    full_url = url if url.startswith(("http://", "https://")) else f"https://{url}"

    with selenium_driver_lock:
        try:
            if selenium_driver is None:
                selenium_driver = webdriver.Chrome()
                selenium_driver.get(full_url)
            else:
                try:
                    selenium_driver.switch_to.new_window("tab")
                    selenium_driver.get(full_url)
                except Exception:
                    # Если текущий драйвер уже недоступен — создаём новый.
                    try:
                        selenium_driver.quit()
                    except Exception:
                        pass
                    selenium_driver = webdriver.Chrome()
                    selenium_driver.get(full_url)

            return True
        except Exception as e:
            try:
                if selenium_driver is not None:
                    selenium_driver.quit()
            except Exception:
                pass
            selenium_driver = None
            if DEBUG:
                print(f"[Ошибка Selenium]: {e}")
            return False


def close_selenium_browser():
    """Закрывает браузер, запущенный через Selenium."""
    global selenium_driver

    with selenium_driver_lock:
        if selenium_driver is None:
            return False

        try:
            selenium_driver.quit()
            return True
        except Exception as e:
            if DEBUG:
                print(f"[Ошибка закрытия Selenium]: {e}")
            return False
        finally:
            selenium_driver = None


# --- Взаимодействие с элементами страницы (браузерный агент) -----------------
# В отличие от OPEN_URL/PAGE_SUMMARY (которые только открывают сайт и читают
# текст), эти функции позволяют агенту находить конкретные элементы на странице
# и кликать/вводить в них текст напрямую через Selenium, а не "вслепую" через
# координаты экрана.

def browser_list_elements(max_items: int = 25):
    """Возвращает список кликабельных элементов текущей страницы (текст + селектор)."""
    global selenium_driver
    with selenium_driver_lock:
        if selenium_driver is None:
            return False, "Браузер Selenium не открыт. Сначала используйте ACTION: OPEN_URL."
        try:
            elements = selenium_driver.find_elements(
                By.CSS_SELECTOR, "a, button, input, textarea, select, [role='button'], [onclick]"
            )
            results = []
            for el in elements:
                try:
                    if not el.is_displayed():
                        continue
                    text = (el.text or el.get_attribute("value") or el.get_attribute("placeholder") or "").strip()
                    tag = el.tag_name
                    el_id = el.get_attribute("id") or ""
                    selector = f"#{el_id}" if el_id else None
                    if not selector:
                        name_attr = el.get_attribute("name")
                        selector = f"{tag}[name='{name_attr}']" if name_attr else None
                    if not text and not selector:
                        continue
                    results.append(
                        f'[{tag}] "{text[:60]}" selector={selector or "(нет id/name — кликайте по тексту)"}')
                except Exception:
                    continue
                if len(results) >= max_items:
                    break
            if not results:
                return True, "Кликабельные элементы не найдены на странице."
            return True, "\n".join(results)
        except Exception as e:
            return False, f"Ошибка чтения элементов страницы: {e}"


def _browser_find_one(selector: str):
    """Ищет один элемент: если селектор похож на CSS/XPath — ищет по нему,
    иначе ищет по видимому тексту (ссылки, кнопки, значения полей)."""
    selector = (selector or "").strip()
    if selector.startswith("//"):
        return selenium_driver.find_element(By.XPATH, selector)
    if selector.startswith(("#", ".")) or re.match(r"^[a-zA-Z]+(\[|\.|#|$)", selector):
        return selenium_driver.find_element(By.CSS_SELECTOR, selector)
    escaped = selector.replace('"', "'")
    xpath = (
        f'//*[self::a or self::button or self::input or self::textarea or self::select]'
        f'[contains(., "{escaped}") or @value="{escaped}" or @placeholder="{escaped}" or @aria-label="{escaped}"]'
    )
    return selenium_driver.find_element(By.XPATH, xpath)


def browser_click_selector(selector: str):
    global selenium_driver
    with selenium_driver_lock:
        if selenium_driver is None:
            return False, "Браузер Selenium не открыт. Сначала используйте ACTION: OPEN_URL."
        try:
            el = _browser_find_one(selector)
            el.click()
            return True, f"Клик выполнен по элементу: {selector}"
        except Exception as e:
            return False, f"Не удалось найти/кликнуть элемент «{selector}»: {e}"


def browser_type_into(selector: str, text: str):
    global selenium_driver
    with selenium_driver_lock:
        if selenium_driver is None:
            return False, "Браузер Selenium не открыт. Сначала используйте ACTION: OPEN_URL."
        try:
            el = _browser_find_one(selector)
            el.clear()
            el.send_keys(text)
            return True, f"Текст введён в поле «{selector}»."
        except Exception as e:
            return False, f"Не удалось найти поле «{selector}»: {e}"



def play_sound(sound_type: str):
    try:
        notes = {"ready": (523.25, 659.25), "success": (659.25, 783.99), "error": (392.0,)}
        frequencies = notes.get(sound_type, (587.33,))
        rate = 24000
        duration = 0.12 if sound_type != "error" else 0.16
        count = int(rate * duration)
        t = np.arange(count, dtype=np.float32) / rate
        envelope = np.minimum(1.0, t / 0.018) * np.minimum(1.0, (duration - t) / 0.045)
        tone = np.zeros(count, dtype=np.float32)
        for index, frequency in enumerate(frequencies):
            start, end = index * 0.065, min(duration, index * 0.065 + 0.11)
            mask = (t >= start) & (t < end)
            tone[mask] += np.sin(2 * math.pi * frequency * (t[mask] - start)) * 0.045
        sd.play((tone * envelope).astype(np.float32), samplerate=rate, blocking=False)
    except Exception:
        pass


def open_local_path(path: str) -> bool:
    """Открывает файл или папку системным приложением на текущей ОС."""
    if not path or not os.path.exists(path):
        return False
    try:
        return QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(path)))
    except Exception:
        return False


def open_application(target: str) -> bool:
    """Запускает приложение без Windows-only shell-команд."""
    target = str(target or "").strip()
    if not target:
        return False
    system = platform.system()
    if system == "Windows":
        parts = shlex.split(target, posix=False)
        executable = parts[0]
        base = os.path.basename(executable).lower()
        local = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        candidates = {
            "code.exe": [
                os.path.join(local, "Programs", "Microsoft VS Code", "Code.exe"),
                os.path.join(program_files, "Microsoft VS Code", "Code.exe"),
            ],
            "pycharm64.exe": [
                os.path.join(program_files, "JetBrains", "PyCharm", "bin", "pycharm64.exe"),
                os.path.join(local, "Programs", "PyCharm", "bin", "pycharm64.exe"),
            ],
        }.get(base, [])
        if base == "pycharm64.exe":
            for install_root in (Path(program_files) / "JetBrains", Path(local) / "Programs"):
                candidates.extend(
                    str(path) for path in install_root.glob("PyCharm*/bin/pycharm64.exe")
                )
        resolved = shutil.which(executable) or next((p for p in candidates if os.path.isfile(p)), executable)
        subprocess.Popen([resolved, *parts[1:]])
        return True

    aliases = {
        "notepad.exe": {"Darwin": "TextEdit", "Linux": "gedit"},
        "calc.exe": {"Darwin": "Calculator", "Linux": "gnome-calculator"},
        "mspaint.exe": {"Darwin": "Preview", "Linux": "gimp"},
        "explorer.exe": {"Darwin": "Finder", "Linux": "xdg-open"},
        "cmd.exe": {"Darwin": "Terminal", "Linux": "x-terminal-emulator"},
        "code.exe": {"Darwin": "Visual Studio Code", "Linux": "code"},
        "pycharm64.exe": {"Darwin": "PyCharm", "Linux": "pycharm"},
        "pycharm.exe": {"Darwin": "PyCharm", "Linux": "pycharm"},
    }
    app_name = aliases.get(os.path.basename(target).lower(), {}).get(system, target)
    if system == "Darwin":
        subprocess.Popen(["open", "-a", app_name])
    elif shutil.which(app_name):
        subprocess.Popen([app_name])
    elif os.path.exists(target):
        return open_local_path(target)
    else:
        return False
    return True


def terminate_application(target: str) -> bool:
    """Закрывает процесс по имени, с нативной командой для каждой ОС."""
    name = os.path.basename(str(target or "")).strip()
    if not name:
        return False
    if platform.system() == "Windows":
        result = subprocess.run(
            ["taskkill", "/F", "/IM", name],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        return result.returncode == 0
    process_name = Path(name).stem
    if not shutil.which("pkill"):
        return False
    result = subprocess.run(
        ["pkill", "-x", process_name],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
    )
    return result.returncode == 0


def schedule_power_action(action: str) -> bool:
    """Планирует штатное выключение или перезапуск для текущей ОС."""
    action = "restart" if action == "restart" else "shutdown"
    system = platform.system()
    try:
        if system == "Windows":
            command = ["shutdown", "/r" if action == "restart" else "/s", "/t", "5"]
        elif system == "Darwin":
            verb = "restart" if action == "restart" else "shut down"
            command = ["osascript", "-e", f'tell application "System Events" to {verb}']
        else:
            command = ["systemctl", "reboot" if action == "restart" else "poweroff"]
        return subprocess.run(command, check=False).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def get_astana_now():
    """Возвращает точную текущую дату и время для Астаны (UTC+5)."""
    try:
        from zoneinfo import ZoneInfo
        now = datetime.datetime.now(ZoneInfo("Asia/Almaty"))
    except Exception:
        # Для Windows/старых окружений fallback: Астана = UTC+5.
        now = datetime.datetime.utcnow() + datetime.timedelta(hours=5)

    days = {
        "Monday": "понедельник",
        "Tuesday": "вторник",
        "Wednesday": "среда",
        "Thursday": "четверг",
        "Friday": "пятница",
        "Saturday": "суббота",
        "Sunday": "воскресенье",
    }
    day_name = days.get(now.strftime("%A"), now.strftime("%A"))
    return f"Сегодня {now.strftime('%d.%m.%Y')}, {day_name}. Сейчас {now.strftime('%H:%M')}."


def get_time():
    """Совместимая старая функция времени."""
    return get_astana_now().split(". Сейчас ")[-1].rstrip(".")


def get_weather_astana():
    """Получает актуальную погоду в Астане через Open-Meteo без API-ключа."""
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            "?latitude=51.1694"
            "&longitude=71.4491"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
            "&wind_speed_unit=ms"
            "&timezone=Asia%2FAlmaty"
        )
        response = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": "Nexus-AI-Assistant/1.0"},
        )
        response.raise_for_status()
        data = response.json()
        current = data.get("current", {})

        temperature = current.get("temperature_2m")
        apparent = current.get("apparent_temperature")
        humidity = current.get("relative_humidity_2m")
        wind = current.get("wind_speed_10m")
        weather_code = current.get("weather_code")

        weather_names = {
            0: "ясно",
            1: "преимущественно ясно",
            2: "переменная облачность",
            3: "пасмурно",
            45: "туман",
            48: "туман с изморозью",
            51: "слабая морось",
            53: "морось",
            55: "сильная морось",
            61: "слабый дождь",
            63: "дождь",
            65: "сильный дождь",
            71: "слабый снег",
            73: "снег",
            75: "сильный снег",
            77: "снежные зёрна",
            80: "слабые ливни",
            81: "ливни",
            82: "сильные ливни",
            85: "слабый снегопад",
            86: "сильный снегопад",
            95: "гроза",
            96: "гроза с градом",
            99: "сильная гроза с градом",
        }
        description = weather_names.get(weather_code, "условия неизвестны")

        parts = [f" Астана сейчас: {description}."]
        if temperature is not None:
            parts.append(f" Температура: {temperature:g} °C.")
        if apparent is not None:
            parts.append(f"Ощущается как {apparent:g} °C.")
        if wind is not None:
            parts.append(f" Ветер: {wind:g} м/с.")
        if humidity is not None:
            parts.append(f" Влажность: {humidity:g}%.")

        try:
            from zoneinfo import ZoneInfo
            updated = datetime.datetime.now(ZoneInfo("Asia/Almaty")).strftime("%H:%M")
        except Exception:
            updated = (datetime.datetime.utcnow() + datetime.timedelta(hours=5)).strftime("%H:%M")
        parts.append(f"Обновлено: {updated} (время Астаны).")
        return "\n".join(parts)

    except Exception as e:
        if DEBUG:
            print(f"[Ошибка погоды Астаны]: {type(e).__name__}: {e}")
        return " Не удалось получить актуальную погоду в Астане. Проверьте подключение к интернету."


# ---------------------------------------------------------------------------
# Эвристическая проверка файлов на подозрительные признаки.
#
# Это НЕ полноценный антивирус (нет баз сигнатур вредоносного ПО, нет
# поведенческого анализа) — это быстрая локальная проверка "на глаз" по
# нескольким классическим признакам маскировки вредоносных файлов:
#   • двойное расширение ("счёт.pdf.exe");
#   • несовпадение реального типа файла (по первым байтам) с расширением
#     (например, файл называется "фото.jpg", а на самом деле это .exe);
#   • Unicode RTLO-символ в имени файла — трюк, разворачивающий часть имени,
#     чтобы скрыть настоящее расширение;
#   • исполняемые файлы в папке автозагрузки Windows.
# Специально выполняется ЛОКАЛЬНО обычным кодом, а не языковой моделью —
# чтобы результат был реальным, а не правдоподобной выдумкой.
# ---------------------------------------------------------------------------

SUSPICIOUS_EXEC_EXTENSIONS = {
    ".exe", ".scr", ".bat", ".cmd", ".com", ".pif", ".vbs", ".vbe",
    ".js", ".jse", ".wsf", ".wsh", ".ps1", ".msi", ".jar", ".lnk", ".hta",
}

_DOCUMENT_LIKE_EXTENSIONS = {
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "jpg", "jpeg",
    "png", "gif", "txt", "zip", "rar", "mp3", "mp4", "avi", "rtf",
}

_FILE_MAGIC_SIGNATURES = (
    (b"MZ", "исполняемый файл Windows (PE/EXE)"),
    (b"PK\x03\x04", "ZIP-архив/офисный документ/APK"),
    (b"\xff\xd8\xff", "JPEG-изображение"),
    (b"\x89PNG", "PNG-изображение"),
    (b"%PDF", "PDF-документ"),
)


def _looks_like_double_extension_trick(filename: str) -> bool:
    parts = filename.lower().rsplit(".", 2)
    if len(parts) < 3:
        return False
    prev_ext, last_ext = parts[-2], parts[-1]
    return f".{last_ext}" in SUSPICIOUS_EXEC_EXTENSIONS and prev_ext in _DOCUMENT_LIKE_EXTENSIONS


def _detect_real_file_type(path: str):
    try:
        with open(path, "rb") as f:
            head = f.read(8)
    except Exception:
        return None
    for signature, kind in _FILE_MAGIC_SIGNATURES:
        if head.startswith(signature):
            return kind
    return None


def scan_suspicious_files(extra_paths=None, max_seconds: float = 25.0, max_results: int = 150) -> dict:
    """
    Сканирует самые "рискованные" с точки зрения заражения пользовательские
    папки (Рабочий стол, Загрузки, Документы, Temp, автозагрузка) на признаки
    подозрительных файлов. Полное сканирование всего диска целиком (включая
    системные папки и Program Files) не выполняется намеренно: это заняло бы
    очень долгое время, требует прав администратора на многие пути и почти
    не добавляет пользы — вредоносные файлы почти всегда попадают именно
    в пользовательские папки, а не в системные.
    """
    home = os.path.expanduser("~")
    candidate_dirs = [
        os.path.join(home, "Desktop"),
        os.path.join(home, "Downloads"),
        os.path.join(home, "Documents"),
        os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir(),
    ]
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidate_dirs.append(
            os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        )
    if extra_paths:
        candidate_dirs.extend(extra_paths)

    seen = set()
    unique_dirs = []
    for d in candidate_dirs:
        if d and os.path.isdir(d) and d not in seen:
            seen.add(d)
            unique_dirs.append(d)

    findings = []
    scanned_files = 0
    start_time = time.time()
    truncated = False
    skip_dir_names = {"node_modules", "__pycache__", ".git", "$recycle.bin"}

    for base_dir in unique_dirs:
        is_startup_dir = "startup" in base_dir.lower()
        for root, dirs, files in os.walk(base_dir):
            dirs[:] = [d for d in dirs if d.lower() not in skip_dir_names and not d.startswith("$")]

            if time.time() - start_time > max_seconds:
                truncated = True
                break

            for fname in files:
                if time.time() - start_time > max_seconds or len(findings) >= max_results:
                    truncated = True
                    break

                scanned_files += 1
                full_path = os.path.join(root, fname)
                ext = os.path.splitext(fname)[1].lower()
                reasons = []

                if "\u202e" in fname or "\u202d" in fname:
                    reasons.append(
                        "в имени файла есть скрытый Unicode-символ разворота текста — "
                        "классический приём, чтобы визуально подменить настоящее расширение файла"
                    )

                if _looks_like_double_extension_trick(fname):
                    reasons.append(
                        "двойное расширение — похоже на попытку выдать исполняемый файл за "
                        "документ, картинку или архив"
                    )

                if is_startup_dir and ext in SUSPICIOUS_EXEC_EXTENSIONS:
                    reasons.append(
                        "исполняемый файл в папке автозагрузки Windows — будет запускаться "
                        "автоматически при каждом входе в систему"
                    )

                if ext in (".jpg", ".jpeg", ".png", ".pdf", ".docx", ".txt", ".gif"):
                    real_type = _detect_real_file_type(full_path)
                    if real_type == "исполняемый файл Windows (PE/EXE)":
                        reasons.append(
                            f"расширение файла — «{ext}», но по факту это {real_type}: "
                            f"явная попытка маскировки"
                        )

                if reasons:
                    try:
                        size_bytes = os.path.getsize(full_path)
                    except Exception:
                        size_bytes = None
                    findings.append({"path": full_path, "reasons": reasons, "size": size_bytes})
            else:
                continue
            break

        if time.time() - start_time > max_seconds:
            truncated = True
            break

    return {
        "scanned_dirs": unique_dirs,
        "scanned_files": scanned_files,
        "findings": findings,
        "truncated": truncated,
    }


def format_suspicious_scan_result(result: dict) -> str:
    findings = result.get("findings", [])
    scanned_dirs = result.get("scanned_dirs", [])
    scanned_files = result.get("scanned_files", 0)

    lines = [" Проверка файлов на подозрительные признаки завершена.", ""]
    lines.append(f"Проверено файлов: {scanned_files}. Просканированные папки:")
    for d in scanned_dirs:
        lines.append(f"  • {d}")
    lines.append("")

    if not findings:
        lines.append(
            " Подозрительных файлов не найдено по базовым признакам (двойное расширение, "
            "маскировка под документ/картинку, RTLO-трюк в имени, автозагрузка)."
        )
    else:
        lines.append(f" Найдено подозрительных файлов: {len(findings)}\n")
        for item in findings:
            lines.append(f" {item['path']}")
            for reason in item["reasons"]:
                lines.append(f"   — {reason}")
            lines.append("")

    if result.get("truncated"):
        lines.append(
            "ℹ Проверка была остановлена по лимиту времени или количества найденных файлов — "
            "часть файлов могла остаться непроверенной."
        )

    lines.append(
        "\nЭто быстрая эвристическая проверка, а не полноценный антивирус — она не сверяется с базами "
        "сигнатур вредоносного ПО и не проверяет поведение программ. Для точной диагностики используйте "
        "полноценный антивирус (например, Windows Defender: «Проверка вирусов и угроз»)."
    )
    return "\n".join(lines)


def run_python_code(code: str, timeout: int = 15):
    """
    Выполняет python-код в отдельном процессе-песочнице (используется
    Nexus Debugger'ом и агентным режимом).
    Возвращает (success: bool, output: str).
    """
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code or "")
            tmp_path = tmp.name

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
        output = result.stdout or ""
        if result.stderr:
            output += ("\n" if output else "") + result.stderr
        success = result.returncode == 0 and not result.stderr

        if not output.strip():
            output = "(нет вывода)" if success else "(код завершился с ошибкой, вывод пуст)"

        return success, output.strip()
    except subprocess.TimeoutExpired:
        return False, f" Превышено время выполнения ({timeout} сек)."
    except Exception as e:
        return False, f" Ошибка запуска кода: {e}"
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except Exception:
                pass


def open_program_or_site(prog_part: str):
    """
    Пытается открыть программу или сайт по названию из словаря PROGRAMS.
    Переиспользуется system-командой OPEN: и агентным режимом.
    Возвращает (success: bool, message: str).
    """
    prog = re.sub(r"[^\w\s]", "", prog_part or "").strip().lower()
    found_key = next((k for k in PROGRAMS if k in prog or prog in k), None)
    if not found_key:
        return False, f"программа '{prog_part}' не найдена."
    target = PROGRAMS[found_key]
    try:
        if target.startswith("http"):
            # ВАЖНО: open_site_with_selenium возвращает True/False и НЕ бросает
            # исключение при неудаче (ошибки Selenium/ChromeDriver она гасит сама
            # и печатает в консоль при DEBUG=True). Раньше результат этого вызова
            # игнорировался, и функция рапортовала об успехе, даже если сайт
            # так и не открылся — из-за этого ответ "Открыто: ..." появлялся,
            # а окно браузера фактически не появлялось.
            if not open_site_with_selenium(target):
                return False, (
                    f"не удалось открыть сайт '{found_key}' — проверьте, что установлен "
                    f"Google Chrome и он доступен для Selenium (см. консоль при DEBUG=True "
                    f"для точной причины)."
                )
        else:
            if not open_application(target):
                return False, f"не удалось найти программу '{found_key}'."
        return True, found_key
    except Exception as e:
        return False, f"не удалось открыть '{found_key}': {e}"


# ====================== ФАЙЛЫ, ИНТЕРНЕТ, УПРАВЛЕНИЕ ПК ======================

CAUTION_ACTIONS = {
    "CLICK", "DOUBLE_CLICK", "TYPE", "PRESS", "HOTKEY",
    "FILE_CREATE", "FILE_MOVE", "FILE_RENAME",
}
DANGEROUS_ACTIONS = {"DELETE", "SHUTDOWN", "RESTART", "FORMAT", "SYSTEM_COMMAND"}

# Паттерны опасных системных команд — блокируются даже внутри ACTION: TYPE,
# чтобы модель не могла обойти запрет, "напечатав" их в открытом окне cmd/PowerShell.
_DANGEROUS_TEXT_PATTERN = re.compile(
    r"(format\s+[a-z]:|del\s+/s|deltree|rd\s+/s|rmdir\s+/s|diskpart|reg\s+delete|"
    r"shutdown\s|netsh|takeown|cipher\s+/w|:\(\)\{\s*:\|:&\s*\};:)",
    re.IGNORECASE,
)


def is_dangerous_text(text: str) -> bool:
    return bool(_DANGEROUS_TEXT_PATTERN.search(text or ""))


def analyze_screenshot_for_agent(preferred_model=None, temperature: float = 0.7, focus_hint: str = ""):
    """
    Делает скриншот экрана и просит vision-модель описать окна, элементы
    интерфейса (кнопки/поля/вкладки/ошибки) и оценить их пиксельные координаты,
    чтобы агент мог использовать их в следующих действиях CLICK/TYPE и т.д.
    """
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    temp_dir = tempfile.gettempdir()
    screen_path = os.path.join(temp_dir, "nexus_agent_screen.png")
    try:
        controller.screenshot(screen_path)
    except Exception as e:
        return False, f"Не удалось сделать скриншот: {e}"
    try:
        screen_w, screen_h = controller.size()
    except Exception:
        screen_w, screen_h = 1920, 1080

    prompt = (
            "Ты — модуль компьютерного зрения desktop-агента Nexus, управляющего компьютером пользователя.\n"
            f"Разрешение экрана на скриншоте: {screen_w}x{screen_h} пикселей, точка (0,0) — верхний левый угол.\n"
            "Проанализируй скриншот и опиши:\n"
            "1) какие окна/программы открыты, что происходит на экране;\n"
            "2) ключевые элементы интерфейса — кнопки, поля ввода, вкладки, меню, ссылки, сообщения об ошибках;\n"
            "3) для каждого важного элемента дай ПРИМЕРНЫЕ пиксельные координаты его центра в формате (x, y), "
            "оценивая положение по видимому расположению на изображении относительно заданного разрешения.\n"
            + (f"Обрати особое внимание на: {focus_hint}\n" if focus_hint else "")
            + "Отвечай кратко и по существу, структурированным списком на русском языке."
    )
    answer = ask_online_ai(
        prompt, [], image_path=screen_path,
        preferred_model=preferred_model, temperature=temperature,
    )
    return (True, answer) if answer else (False, "Не удалось проанализировать скриншот.")


def cv_click(x, y, double: bool = False):
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        xi, yi = int(float(x)), int(float(y))
        input_control.click(controller, xi, yi, double=double)
        return True, f"{'Двойной клик' if double else 'Клик'} по ({xi}, {yi})"
    except Exception as e:
        return False, f"Ошибка клика: {e}"


def cv_move(x, y):
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        xi, yi = int(float(x)), int(float(y))
        controller.moveTo(xi, yi, duration=0.15)
        return True, f"Курсор перемещён в ({xi}, {yi})"
    except Exception as e:
        return False, f"Ошибка перемещения курсора: {e}"


def cv_type_text(text: str):
    """Вводит текст. Использует буфер обмена + Ctrl+V, чтобы корректно
    вводить кириллицу и другие не-ASCII символы (pyautogui.write их не умеет)."""
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        if input_control.post_text(text):
            return True, "Текст напечатан в окне ИИ"
        import pyperclip
        prev_clip = None
        try:
            prev_clip = pyperclip.paste()
        except Exception:
            pass
        pyperclip.copy(text)
        controller.hotkey("ctrl", "v")
        time.sleep(0.05)
        if prev_clip is not None:
            try:
                pyperclip.copy(prev_clip)
            except Exception:
                pass
        return True, "Текст введён"
    except ImportError:
        try:
            controller.write(text, interval=0.02)
            return True, "Текст введён (без поддержки кириллицы — установите pyperclip: pip install pyperclip)"
        except Exception as e:
            return False, f"Ошибка ввода текста: {e}"
    except Exception as e:
        return False, f"Ошибка ввода текста: {e}"


def cv_press_key(key: str):
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        controller.press(key.strip().lower())
        return True, f"Нажата клавиша: {key}"
    except Exception as e:
        return False, f"Ошибка нажатия клавиши: {e}"


def cv_hotkey(keys_str: str):
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        keys = [k.strip().lower() for k in re.split(r"[+,\s]+", keys_str) if k.strip()]
        if not keys:
            return False, "Не указаны клавиши для комбинации."
        controller.hotkey(*keys)
        return True, f"Выполнена комбинация: {'+'.join(keys)}"
    except Exception as e:
        return False, f"Ошибка комбинации клавиш: {e}"


def cv_scroll(direction: str, amount: int = 500):
    controller, unavailable = require_pyautogui()
    if unavailable:
        return False, unavailable
    try:
        amt = amount if direction.strip().lower() == "up" else -amount
        controller.scroll(amt)
        return True, f"Прокрутка: {direction}"
    except Exception as e:
        return False, f"Ошибка прокрутки: {e}"


def list_open_windows():
    try:
        import pygetwindow as gw
        titles = [w.title for w in gw.getAllWindows() if w.title.strip()]
        return True, titles
    except ImportError:
        return False, "Для списка окон нужна библиотека pygetwindow (pip install pygetwindow)."
    except Exception as e:
        return False, f"Ошибка получения списка окон: {e}"


def focus_window_by_title(title_part: str):
    try:
        import pygetwindow as gw
        for w in gw.getAllWindows():
            if title_part.lower() in w.title.lower():
                try:
                    if w.isMinimized:
                        w.restore()
                except Exception:
                    pass
                w.activate()
                return True, w.title
        return False, f"Окно с '{title_part}' не найдено."
    except ImportError:
        return False, "Для управления окнами нужна библиотека pygetwindow (pip install pygetwindow)."
    except Exception as e:
        return False, f"Ошибка переключения окна: {e}"

def fetch_page_text(url: str, max_chars: int = 8000):
    """Загружает страницу и грубо очищает её от html-тегов. Возвращает (success, text)."""
    try:
        full_url = url if url.startswith("http") else f"https://{url}"
        resp = requests.get(full_url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", resp.text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > max_chars:
            text = text[:max_chars]
        return True, text
    except Exception as e:
        return False, f"Не удалось загрузить страницу: {e}"


def lock_workstation():
    try:
        system = platform.system()
        if system == "Windows":
            ctypes.windll.user32.LockWorkStation()
            return True
        if system == "Linux" and shutil.which("loginctl"):
            subprocess.Popen(["loginctl", "lock-session"])
            return True
        if system == "Darwin":
            pyautogui.hotkey("ctrl", "command", "q")
            return True
        return False
    except Exception:
        return False


def switch_window():
    try:
        modifier = "command" if platform.system() == "Darwin" else "alt"
        pyautogui.hotkey(modifier, "tab")
        return True
    except Exception:
        return False


def close_active_tab():
    try:
        modifier = "command" if platform.system() == "Darwin" else "ctrl"
        pyautogui.hotkey(modifier, "w")
        return True
    except Exception:
        return False


# Маркеры системных команд, которые модель может вернуть вместо обычного текста.
# ВАЖНО: маркер должен быть перечислен здесь, иначе _handle_system_commands()
# вообще не вызовется и команда будет напечатана как обычный текст, а не
# исполнена — именно так раньше были "немыми" SPREADSHEET_CREATE:, PROJECT_CREATE:
# и CODE_CREATE:, хотя их обработчики были полностью реализованы ниже.

def execute_safe_command(command: str) -> str:
    try:
        parts = shlex.split(command)
    except ValueError as e:
        return f" Ошибка разбора команды: {e}"
    if not parts:
        return " Ошибка: пустая команда."

    system = platform.system()
    command_map = {
        "Windows": {
            "ipconfig": ["ipconfig"], "systeminfo": ["systeminfo"],
            "dir": ["cmd", "/c", "dir"], "tasklist": ["tasklist"],
            "ping": ["ping"], "curl": ["curl"], "time": ["cmd", "/c", "time", "/t"],
            "echo": ["cmd", "/c", "echo"],
        },
        "Darwin": {
            "ipconfig": ["ifconfig"], "systeminfo": ["uname", "-a"],
            "dir": ["ls", "-la"], "tasklist": ["ps", "aux"],
            "ping": ["ping", "-c", "4"], "curl": ["curl"], "time": ["date"],
            "echo": ["echo"],
        },
        "Linux": {
            "ipconfig": ["ip", "address"], "systeminfo": ["uname", "-a"],
            "dir": ["ls", "-la"], "tasklist": ["ps", "aux"],
            "ping": ["ping", "-c", "4"], "curl": ["curl"], "time": ["date"],
            "echo": ["echo"],
        },
    }
    base_cmd = parts[0].lower()
    prefix = command_map.get(system, {}).get(base_cmd)
    if prefix is None:
        return f" Ошибка: команда '{base_cmd}' не входит в разрешённый список для {system}."
    try:
        result = subprocess.run(
            [*prefix, *parts[1:]], capture_output=True, text=True,
            timeout=5, shell=False, encoding="utf-8", errors="replace",
        )
        output = result.stdout if result.stdout else result.stderr
        return f"<pre><code>{output[:1000]}</code></pre>"
    except Exception as e:
        return f" Ошибка выполнения: {e}"





# Explicit module dependencies for static analysis and direct imports.
from .ai import (
    ask_online_ai,
)
