"""Helpers for child processes on Windows."""

import subprocess

CREATE_NO_WINDOW = 0x08000000


def kill_process_tree(pid: int) -> None:
    """Terminate a process and every process it started.

    yt-dlp starts ffmpeg as a child; killing only yt-dlp would leave ffmpeg running.

    Args:
        pid: Id of the root process.
    """
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/T", "/F"],
        capture_output=True,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
