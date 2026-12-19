import os

from tempfile import gettempdir

from tendo import singleton


def shutdown(auto_clip, force=False):
    import signals
    from bili_login import login
    from task_manager import task_manager

    with auto_clip.lock:
        auto_clip.closing = True
    login.cancel(shutdown=True)
    signals.app_stopping.send()
    if force:
        task_manager.terminate_child_processes()
        return

    for worker in (auto_clip.service_thread, login.worker):
        if worker is not None:
            worker.join()
    scheduler = auto_clip.background_scheduler
    if auto_clip.is_running:
        scheduler.pause()
    task_manager.wait_for_all_tasks()
    if scheduler.running:
        scheduler.shutdown(wait=True)
    task_manager.wait_for_all_tasks()
    auto_clip.obs_controller.stop()


def main():
    lockfile = os.path.join(gettempdir(), "MCSR_Auto_Clip.lock")
    try:
        instance = singleton.SingleInstance(lockfile=lockfile)
    except (singleton.SingleInstanceException, FileExistsError):
        return

    try:
        from auto_clip import auto_clip
        from config import config
        from desktop.tray import Tray
        from web.server import Server

        server = Server()
        server.start()
        try:
            tray = Tray(server)
            if config.auto_start:
                auto_clip.start()
            if config.open_web_on_start:
                tray.open()
            force = tray.run()
            shutdown(auto_clip, force)
        finally:
            server.stop()
        if force:
            os._exit(0)
    finally:
        del instance


if __name__ == "__main__":
    main()
