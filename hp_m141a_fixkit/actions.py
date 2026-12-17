import subprocess

from .diagnostics import Diagnosis, DiagnosticEngine, QUEUE_NAME


def resume_queue(engine: DiagnosticEngine) -> Diagnosis:
    """Called only after the user confirms a live resume."""
    current = engine.check()
    if current.action != "resume_queue":
        return current
    try:
        result = subprocess.run(["cupsenable", QUEUE_NAME], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as exc:
        return Diagnosis("error", "resume_failed", (str(exc),))
    if result.returncode:
        return Diagnosis("error", "resume_failed", (result.stderr.strip() or result.stdout.strip(),))
    refreshed = engine.check()
    refreshed.evidence = (f"cupsenable {QUEUE_NAME}: OK", *refreshed.evidence)
    return refreshed
