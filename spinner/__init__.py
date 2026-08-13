

import itertools
import builtins
import sys
import threading


class Spinner:
    def __init__(self, message="Поиск", interval=0.1):
        self.message = message
        self.interval = interval
        self._stop = threading.Event()
        self._output_lock = threading.Lock()
        self._thread = None

    def _run(self):
        frames = itertools.cycle(("|", "/", "-", "\\"))
        while not self._stop.is_set():
            with self._output_lock:
                if self._stop.is_set():
                    break
                sys.stdout.write(f"\r  {self.message} {next(frames)}")
                sys.stdout.flush()
            self._stop.wait(self.interval)

    def start(self):
        if self._thread and self._thread.is_alive():
            return self
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
        with self._output_lock:
            sys.stdout.write("\r" + " " * (len(self.message) + 8) + "\r")
            sys.stdout.flush()

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        self.stop()
        return False


def run_with_spinner(func, message="Выполняется поиск"):
    spinner = Spinner(message)
    original_input = builtins.input
    original_print = builtins.print

    def input_without_spinner(prompt=""):
        spinner.stop()
        try:
            return original_input(prompt)
        finally:
            spinner.start()

    def print_without_spinner(*args, **kwargs):
        spinner.stop()
        try:
            return original_print(*args, **kwargs)
        finally:
            spinner.start()

    builtins.input = input_without_spinner
    builtins.print = print_without_spinner
    try:
        spinner.start()
        return func()
    finally:
        spinner.stop()
        builtins.input = original_input
        builtins.print = original_print
