"""Tests for the command's entry point."""

import os
import signal
import subprocess
import sys
import sysconfig
import threading
from importlib.metadata import entry_points, version
from pathlib import Path
from types import FrameType

import pytest

from tests.file_helpers import touch_files
from watershipup.cli import main


def test_console_script() -> None:
    """The `watershipup` console script must run `main`."""
    (script,) = entry_points(
        group="console_scripts",
        name="watershipup",
    )

    assert script.load() is main


def test_console_script_runs() -> None:
    """The installed `watershipup` command must run."""
    command = Path(sysconfig.get_path("scripts")) / "watershipup"

    result = subprocess.run(
        [command, "--version"],
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )

    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == f"watershipup {version('watershipup')}\n"


def test_dry_run_empty_directory(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A dry run of a directory with no files must exit 1, with an error."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    code = main(
        [
            "--dry-run",
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    output = capsys.readouterr()

    result = (code, output.out, output.err)

    expect = (
        1,
        "",
        f"watershipup: error: No files to publish in {str(tmp_path)!r}\n",
    )

    assert result == expect


def test_empty_directory(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A directory with no files must exit 1, with an error, before any request."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err
    expect = f"watershipup: error: No files to publish in {str(tmp_path)!r}\n"

    assert (code, err) == (1, expect)


def test_help(capsys: pytest.CaptureFixture[str]) -> None:
    """`--help` must describe the command, and exit 0."""
    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: watershipup ")

    # argparse wraps the description to the terminal's width.
    description = "Upload a static website to a Bunny Storage zone."
    assert description in " ".join(out.split())


def test_hidden_file(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A hidden file must exit 1, with an error, before any request."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")
    (tmp_path / ".env").touch()

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err

    expect = (
        "watershipup: error: Won't publish a hidden file or directory: "
        f"{str(tmp_path / '.env')!r}\n"
    )

    assert (code, err) == (1, expect)


def test_hutch_check_caching_fails(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A file that Hutch's configuration doesn't account for must exit 3 first."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")
    config = tmp_path / "hutch.json"
    config.write_text('{"mutable": ["html"]}')
    directory = tmp_path / "site"

    # The hidden file would fail the walk, if the walk came first.
    touch_files(directory, ".env", "notes.txt")

    code = main(
        [
            "--hutch-check-caching",
            "--hutch-config",
            str(config),
            "--zone",
            "example-zone",
            str(directory),
        ],
    )

    err = capsys.readouterr().err

    result = (code, "PROBLEM:" in err, "watershipup: error: " in err)
    expect = (3, True, False)

    assert result == expect


def test_hutch_check_caching_passes(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A passing caching check must go on to the publish."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")
    config = tmp_path / "hutch.json"
    config.write_text('{"mutable": ["html"]}')
    directory = tmp_path / "site"

    # The hidden file fails the walk, which shows that the publish started.
    touch_files(directory, ".env", "index.html")

    code = main(
        [
            "--hutch-check-caching",
            "--hutch-config",
            str(config),
            "--zone",
            "example-zone",
            str(directory),
        ],
    )

    result = (code, capsys.readouterr().err)

    expect = (
        1,
        "watershipup: error: Won't publish a hidden file or directory: "
        f"{str(directory / '.env')!r}\n",
    )

    assert result == expect


def test_hutch_check_caching_skipped(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Without `--hutch-check-caching`, the caching check must not run."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    # The hidden file fails the walk, which shows that the publish started.
    touch_files(tmp_path, ".env", "notes.txt")

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    result = (code, capsys.readouterr().err)

    expect = (
        1,
        "watershipup: error: Won't publish a hidden file or directory: "
        f"{str(tmp_path / '.env')!r}\n",
    )

    assert result == expect


def test_hutch_config_invalid(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A Hutch configuration file that Hutch can't use must exit 3."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")
    config = tmp_path / "hutch.json"
    config.write_text("not JSON")
    directory = tmp_path / "site"
    touch_files(directory, "index.html")

    code = main(
        [
            "--hutch-check-caching",
            "--hutch-config",
            str(config),
            "--zone",
            "example-zone",
            str(directory),
        ],
    )

    err = capsys.readouterr().err

    result = (code, "PROBLEM:" in err, "watershipup: error: " in err)
    expect = (3, True, False)

    assert result == expect


def test_hutch_config_missing(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A Hutch configuration file that doesn't exist must exit 1, with an error."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")
    config = tmp_path / "hutch.json"
    directory = tmp_path / "site"
    touch_files(directory, "index.html")

    code = main(
        [
            "--hutch-check-caching",
            "--hutch-config",
            str(config),
            "--zone",
            "example-zone",
            str(directory),
        ],
    )

    result = (code, capsys.readouterr().err)

    expect = (
        1,
        f"watershipup: error: [Errno 2] No such file or directory: {str(config)!r}\n",
    )

    assert result == expect


def test_hutch_config_without_check(capsys: pytest.CaptureFixture[str]) -> None:
    """`--hutch-config` without `--hutch-check-caching` must be a usage error."""
    with pytest.raises(SystemExit) as caught:
        main(
            [
                "--hutch-config",
                "hutch.json",
                "--zone",
                "example-zone",
                "site",
            ],
        )

    err = capsys.readouterr().err

    result = (caught.value.code, err.splitlines()[-1])

    expect = (
        2,
        "watershipup: error: --hutch-config needs --hutch-check-caching",
    )

    assert result == expect


# Run in a child process, so a signal that lands at the wrong moment can only end the
# child.
INTERRUPT_CHILD = """
import signal
import sys

from watershipup.cli import main

directory = sys.argv[1]
signum = int(sys.argv[2])

# A child of a shell that ignores Ctrl+C inherits that, so turn Ctrl+C back on.
signal.signal(signal.SIGINT, signal.default_int_handler)

def send_signal(event, args):
    # The walk opens the file inside the publish, after `main` has set its SIGTERM
    # handler and before it puts back the old one.
    if event == "open" and str(args[0]).startswith(directory):
        signal.raise_signal(signum)

# Python stops coverage from recording code that runs inside an audit hook, which is
# where the signal's handler runs, unless the hook allows it.
send_signal.__cantrace__ = True

sys.addaudithook(send_signal)

# If the signal were ever missed, a zone's name with a line break would fail before
# any request was sent.
sys.exit(main(["--zone", "example\\nzone", directory]))
"""


@pytest.mark.parametrize(
    ("signum", "expect_code", "expect_message"),
    [
        (signal.SIGINT, 130, "interrupted"),
        (signal.SIGTERM, 143, "terminated"),
    ],
)
def test_interrupt(
    expect_code: int,
    expect_message: str,
    monkeypatch: pytest.MonkeyPatch,
    signum: signal.Signals,
    tmp_path: Path,
) -> None:
    """Ctrl+C or SIGTERM during a publish must exit with an error."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    touch_files(tmp_path, "index.html")

    child = subprocess.run(
        [
            sys.executable,
            "-c",
            INTERRUPT_CHILD,
            str(tmp_path),
            str(
                int(signum),
            ),
        ],
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )

    result = (child.returncode, child.stderr)

    expect = (
        expect_code,
        f"watershipup: error: {expect_message}\n",
    )

    assert result == expect


@pytest.mark.parametrize(
    "password",
    [
        "made-up\n",
        " made-up",
        "made-up ",
        "mådé-up",
    ],
)
def test_invalid_password(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    password: str,
    tmp_path: Path,
) -> None:
    """An invalid password must exit 2, with an error that doesn't hold it."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", password)

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err

    result = (code, err)

    expect = (
        2,
        "watershipup: error: WATERSHIPUP_PASSWORD must be printable ASCII, with no "
        "spaces at either end\n",
    )

    assert result == expect


@pytest.mark.parametrize(
    "password",
    [
        None,
        "",
    ],
)
def test_missing_password(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    password: str | None,
    tmp_path: Path,
) -> None:
    """A missing or empty password must exit 2, with an error."""
    if password is None:
        monkeypatch.delenv("WATERSHIPUP_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("WATERSHIPUP_PASSWORD", password)

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err
    expect = "watershipup: error: WATERSHIPUP_PASSWORD must be set\n"

    assert (code, err) == (2, expect)


@pytest.mark.skipif(
    sys.platform == "darwin",
    reason="macOS can't create a name that isn't valid UTF-8",
)
def test_name_not_utf8(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A name that isn't valid UTF-8 must exit 1, with an error, before any request."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    touch_files(
        tmp_path,
        os.fsdecode(b"caf\xe9.html"),
    )

    code = main(
        [
            "--zone",
            "example-zone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err

    expect = (
        "watershipup: error: 'utf-8' codec can't encode character '\\udce9' in "
        "position 3: surrogates not allowed\n"
    )

    assert (code, err) == (1, expect)


def test_no_colour(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Help and usage errors must be plain text, even when colour is forced."""
    # Either would turn colour off, and let the test pass without the fix.
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("PYTHON_COLORS", raising=False)
    monkeypatch.setenv("FORCE_COLOR", "1")

    with pytest.raises(SystemExit):
        main(["--help"])

    with pytest.raises(SystemExit):
        main(["--unknown"])

    output = capsys.readouterr()

    assert "\x1b" not in output.out
    assert "\x1b" not in output.err
    assert "watershipup: error: " in output.err


def test_other_thread(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """`main` must run outside the main thread, which alone can set signal handlers."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    codes: list[int] = []

    # The directory is empty, so the publish fails before any request.
    thread = threading.Thread(
        target=lambda: codes.append(
            main(
                [
                    "--zone",
                    "example-zone",
                    str(tmp_path),
                ],
            ),
        ),
    )

    thread.start()
    thread.join()

    result = codes
    expect = [1]

    assert result == expect


def test_restores_sigterm_handler(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """`main` must put back the SIGTERM handler that it found."""
    monkeypatch.setenv(
        "WATERSHIPUP_PASSWORD",
        "made-up",
    )

    def handler(signum: int, frame: FrameType | None) -> None:
        pass

    previous = signal.signal(
        signal.SIGTERM,
        handler,
    )

    try:
        # The directory is empty, so the publish fails before any request.
        main(
            [
                "--zone",
                "example-zone",
                str(tmp_path),
            ],
        )

        restored = signal.getsignal(signal.SIGTERM)

    finally:
        signal.signal(
            signal.SIGTERM,
            previous,
        )

    assert restored is handler


def test_unknown_argument(capsys: pytest.CaptureFixture[str]) -> None:
    """An unknown argument must exit 2, with a usage error."""
    with pytest.raises(SystemExit) as caught:
        main(["--unknown"])

    assert caught.value.code == 2
    assert "watershipup: error: " in capsys.readouterr().err


def test_without_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    """Without arguments, the command must exit 2, with a usage error."""
    with pytest.raises(SystemExit) as caught:
        main([])

    assert caught.value.code == 2
    assert "watershipup: error: " in capsys.readouterr().err


def test_zone_with_line_break(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A line break in `--zone` must exit 1, with an error, before any request."""
    monkeypatch.setenv("WATERSHIPUP_PASSWORD", "made-up")

    touch_files(
        tmp_path,
        "index.html",
    )

    code = main(
        [
            "--zone",
            "example\nzone",
            str(tmp_path),
        ],
    )

    err = capsys.readouterr().err

    expect = (
        "watershipup: error: Invalid non-printable ASCII character in URL, '\\n' at "
        "position 36.\n"
    )

    assert (code, err) == (1, expect)
