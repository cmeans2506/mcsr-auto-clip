"""Temporary Tk dialogs for the dashboard and tray."""
from contextlib import contextmanager
from tkinter import Tk, filedialog, messagebox

from translator import tr


@contextmanager
def _dialog_parent():
    # Create and destroy Tk on the calling thread, including Web workers.
    root = Tk()
    try:
        root.withdraw()
        root.attributes("-topmost", True)
        yield root
    finally:
        root.destroy()


def choose_folder() -> str | None:
    with _dialog_parent() as root:
        folder = filedialog.askdirectory(parent=root, title=tr("Videos"))
        return folder or None


def confirm_exit() -> bool | None:
    with _dialog_parent() as root:
        return messagebox.askyesnocancel(
            title="MCSR Auto Clip",
            message=tr("Tasks are running. Yes: wait and exit. No: force exit. Cancel: keep running."),
            parent=root,
            icon=messagebox.WARNING,
            default=messagebox.CANCEL,
        )
