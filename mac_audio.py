"""What a Mac is playing, whatever it plays it on: speakers, headphones, AirPods.

macOS 13 and newer lets a program that may record the screen also hear the sound of all apps
(ScreenCaptureKit). No driver to install; the first time macOS asks for permission.

    python mac_audio.py test     shows for ten seconds what it hears, and what to do if it doesn't
    python mac_audio.py          writes the sound to stdout: float32, mono, 48 kHz. input_capture.py
                                 runs it like this, on its own, so that nothing here can stop the show

There is no way to ask for the sound alone, so the smallest and slowest picture comes with it.
"""
from __future__ import annotations

import ctypes
import os
import sys
import threading
import time

RATE = 48000
NOT_ALLOWED = 3             # exit codes
NO_SUPPORT = 4
HOW = """macOS doesn't let this app hear what the Mac plays yet. Once:
  1. Open System Settings > Privacy & Security > Screen & System Audio Recording
  2. Switch on the app you started this from (Terminal, iTerm, VS Code ...)
  3. Quit that app completely (Cmd+Q), open it again and start the show again"""


def say(*a):
    print(*a, file=sys.stderr, flush=True)


def allowed() -> bool:
    """Asks for permission if it wasn't given or refused before."""
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGMainDisplayID()                    # connects to the window server; ScreenCaptureKit wants that done
    for name in ("CGPreflightScreenCaptureAccess", "CGRequestScreenCaptureAccess"):
        f = getattr(cg, name)
        f.restype = ctypes.c_bool
        if f():
            return True
    return False


def mono(raw: bytes, frames: int) -> bytes:
    """One channel. We ask for one; should there be more, they come one after the other."""
    import numpy as np
    x = np.frombuffer(raw[:len(raw) // 4 * 4], np.float32)
    if frames and len(x) >= 2 * frames:
        x = x[:len(x) // frames * frames].reshape(-1, frames).mean(0, dtype=np.float32)
    return x.tobytes()


def listen(write):
    """Calls write(bytes) for every bit of sound until the program ends."""
    import CoreMedia as cm
    import objc
    import ScreenCaptureKit as sck
    from Foundation import NSObject

    objc.options.verbose = True             # should a callback fail, say where before macOS ends us
    lost = threading.Event()

    class Ear(NSObject):
        def stream_didOutputSampleBuffer_ofType_(self, stream, buffer, kind):
            if kind != sck.SCStreamOutputTypeAudio:
                return
            try:
                block = cm.CMSampleBufferGetDataBuffer(buffer)
                n = cm.CMBlockBufferGetDataLength(block) if block is not None else 0
                if not n:
                    return
                wrong, data = cm.CMBlockBufferCopyDataBytes(block, 0, n, None)
                if not wrong:
                    write(mono(bytes(data), cm.CMSampleBufferGetNumSamples(buffer)))
            except BrokenPipeError:
                os._exit(0)                 # nobody listens any more
            except Exception as e:  # noqa: BLE001 - an exception here would end the program without a word
                say("sound lost:", repr(e))

        def stream_didStopWithError_(self, stream, error):
            say("macOS stopped the sound:", error)
            lost.set()

    def wait(start, answers):
        """Runs something that answers through a completion handler; returns its answers. The
        handlers must return None and take exactly what they are given, or macOS aborts us."""
        done, got = threading.Event(), []

        def one(a):
            got.append(a)
            done.set()

        def two(a, b):
            got.extend((a, b))
            done.set()
        start(one if answers == 1 else two)
        if not done.wait(10):
            raise RuntimeError("macOS didn't answer")
        return got

    ear = Ear.alloc().init()
    while True:                             # displays come and go: sleep, a monitor, a closed lid
        try:
            lost.clear()
            content, error = wait(sck.SCShareableContent.getShareableContentWithCompletionHandler_, 2)
            if error is not None or content is None or not content.displays():
                raise RuntimeError(error or "no display")
            seen = sck.SCContentFilter.alloc().initWithDisplay_excludingApplications_exceptingWindows_(content.displays()[0], [], [])
            c = sck.SCStreamConfiguration.alloc().init()
            c.setCapturesAudio_(True)
            c.setExcludesCurrentProcessAudio_(False)        # "this process" would mean everything the terminal started
            c.setSampleRate_(RATE)
            c.setChannelCount_(1)
            c.setWidth_(2)
            c.setHeight_(2)
            c.setMinimumFrameInterval_(cm.CMTimeMake(1, 1))
            stream = sck.SCStream.alloc().initWithFilter_configuration_delegate_(seen, c, ear)
            for kind in (sck.SCStreamOutputTypeAudio, sck.SCStreamOutputTypeScreen):      # without the second macOS complains all the time
                ok = stream.addStreamOutput_type_sampleHandlerQueue_error_(ear, kind, None, None)
                if not (ok[0] if isinstance(ok, tuple) else ok):
                    raise RuntimeError(ok)
            error, = wait(stream.startCaptureWithCompletionHandler_, 1)
            if error is not None:
                raise RuntimeError(error)
            say("listening to what this Mac plays")
            lost.wait()
        except Exception as e:  # noqa: BLE001 - try again
            say("can't hear this Mac yet:", e)
        time.sleep(1)


def main() -> int:
    test = sys.argv[1:2] == ["test"]
    if sys.platform != "darwin":
        say("This is only for a Mac.")
        return NO_SUPPORT
    try:
        import ScreenCaptureKit  # noqa: F401
    except ImportError as e:
        say(f"This needs macOS 13 or newer and: pip install -r requirements.txt  ({e})")
        return NO_SUPPORT
    if not allowed():
        if sys.argv[1:2] != ["again"]:
            say(HOW)
        return NOT_ALLOWED
    if not test:
        out = sys.stdout.buffer
        listen(lambda b: (out.write(b), out.flush()))
    import numpy as np
    heard = [0.0, 0]

    def level(b):
        x = np.frombuffer(b, np.float32)
        heard[0], heard[1] = max(heard[0], float(np.abs(x).max(initial=0))), heard[1] + len(x)
    threading.Thread(target=listen, args=(level,), daemon=True).start()
    say("Play some music now ...")
    best = 0.0
    for _ in range(50):
        time.sleep(0.2)
        best = max(best, heard[0])
        print("\r[" + ("#" * min(50, int(heard[0] * 50))).ljust(50) + "]", end="", flush=True)
        heard[0] = 0.0
    print()
    say("It works: python -m visualizer will hear this." if best > 0.01 else
        "macOS sends sound, but it is silent. Is something playing? If so:\n" + HOW if heard[1] else "No sound arrived.\n" + HOW)
    return 0 if best > 0.01 else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)                          # don't wait for the system's threads
