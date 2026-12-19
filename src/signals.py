"""Application signals. Receivers run on the sender's thread."""
import sys
import traceback
from functools import partial

from blinker import Namespace

_bus = Namespace()
app_stopping = _bus.signal("app.stopping")
clip_completed = _bus.signal("clip.completed")
clip_failed = _bus.signal("clip.failed")
config_updated = _bus.signal("config.updated")
login_ready = _bus.signal("login.ready")
login_updated = _bus.signal("login.updated")
obs_disconnected = _bus.signal("obs.disconnected")
pb_updated = _bus.signal("pb.updated")
service_error = _bus.signal("service.error")
status_updated = _bus.signal("status.updated")
upload_completed = _bus.signal("upload.completed")
upload_failed = _bus.signal("upload.failed")
upload_history = _bus.signal("upload.history")
log_recorded = _bus.signal("log")


def connect_ui(callback, *, include_logs=False):
    """Forward named signals to one UI queue. Return its cleanup function."""
    def forward(name, sender, *, data=None):
        try:
            callback(name, data)
        except Exception:
            # Logging here would send another signal to the same failing UI.
            if sys.stderr:
                traceback.print_exc()

    bindings = []
    for signal in _bus.values():
        if signal is log_recorded and not include_logs:
            continue
        receiver = partial(forward, signal.name)
        signal.connect(receiver, weak=False)
        bindings.append((signal, receiver))

    def disconnect():
        for signal, receiver in bindings:
            signal.disconnect(receiver)
        bindings.clear()

    return disconnect
