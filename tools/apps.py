import subprocess


APP_COMMANDS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
}


def open_app(app_name: str) -> str:
    app_name = app_name.lower().strip()

    command = APP_COMMANDS.get(app_name)

    if not command:
        return f"I don't know how to open '{app_name}'."

    try:
        subprocess.Popen(command)
        return f"Opened {app_name}."
    except Exception as e:
        return f"Failed to open {app_name}: {e}"