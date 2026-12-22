"""Tests for gofile-cli.

LiveUploadIntegrationTests is the only class that hits the network.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from typer.testing import CliRunner

import gofile_cli
from gofile_cli import auth, cli, client, i18n
from gofile_cli.cli import usage_spec

# Pin the message language so English assertions never depend on the host
# locale (a developer with LANG=id_ID.UTF-8 would otherwise get Indonesian
# output). LanguageTests overrides this per test.
os.environ["GOFILE_LANG"] = "en"


class UsageSpecTests(unittest.TestCase):
    def test_usage_spec_generates(self) -> None:
        spec = usage_spec()
        self.assertIn("name gofile-cli", spec)
        self.assertIn("bin gofile-cli", spec)

    def test_usage_spec_carries_package_version(self) -> None:
        spec = usage_spec()
        version_lines = [ln for ln in spec.splitlines() if ln.startswith("version ")]
        self.assertEqual(version_lines, [f'version "{gofile_cli.__version__}"'])

    def test_usage_spec_documents_private_negations(self) -> None:
        # typer_usage cannot express --public/--private; usage_spec() patches
        # negate=--private onto both commands (mkdir and contents create-folder).
        spec = usage_spec()
        self.assertEqual(spec.count("negate=--private"), 2)


class ImportTests(unittest.TestCase):
    def test_main_callable(self) -> None:
        self.assertTrue(callable(gofile_cli.main))


class GofileErrorTests(unittest.TestCase):
    """The CLI doubles a status when message falls back to status."""

    def test_message_defaults_to_status_without_duplicating_it(self) -> None:
        exc = client.GofileError("error-notPremium")
        self.assertEqual(str(exc), "error-notPremium")

    def test_explicit_message_keeps_prefix(self) -> None:
        exc = client.GofileError("error-http", "boom", 500)
        self.assertEqual(str(exc), "error-http: boom")

    def test_message_equal_to_status_is_not_repeated(self) -> None:
        exc = client.GofileError("error-notPremium", "error-notPremium")
        self.assertEqual(str(exc), "error-notPremium")


class DotenvTokenTests(unittest.TestCase):
    """_dotenv_token() mis-parses export lines, inline comments, and quotes."""

    def _read(self, text: str) -> str | None:
        """Write text into a .env, then read it as both cwd and home."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(text, encoding="utf-8")
            with (
                mock.patch("gofile_cli.auth.Path.cwd", return_value=Path(tmp)),
                mock.patch("gofile_cli.auth.Path.home", return_value=Path(tmp)),
            ):
                return auth._dotenv_token()

    def test_export_prefix_is_not_part_of_the_token(self) -> None:
        self.assertEqual(
            self._read("export GOFILE_API_TOKEN=test-token-value\n"),
            "test-token-value",
        )

    def test_inline_comment_is_not_part_of_the_token(self) -> None:
        self.assertEqual(self._read("GOFILE_API_TOKEN=abc123 # my note\n"), "abc123")

    def test_quoted_value_has_only_outer_quotes_stripped(self) -> None:
        self.assertEqual(self._read('GOFILE_API_TOKEN="tok"\n'), "tok")

    def test_interior_quotes_are_preserved(self) -> None:
        # Old code: .strip('"').strip("'") turned `"""tok"""` into `tok`.
        self.assertEqual(self._read('GOFILE_API_TOKEN="""tok"""\n'), '""tok""')

    def test_environment_token_is_used_before_dotenv(self) -> None:
        with (
            mock.patch.dict(
                "gofile_cli.auth.os.environ",
                {"GOFILE_API_TOKEN": "synthetic-ci-token"},
                clear=True,
            ),
            mock.patch("gofile_cli.auth._dotenv_token", return_value="dotenv-token"),
        ):
            self.assertEqual(auth.resolve_token(), "synthetic-ci-token")

    def test_empty_quotes_do_not_crash_and_are_skipped(self) -> None:
        self.assertIsNone(self._read('GOFILE_API_TOKEN=""\n'))
        self.assertEqual(
            self._read('GOFILE_API_TOKEN=""\nGOFILE_TOKEN=second\n'),
            "second",
        )

    def test_comment_after_closing_quote_is_dropped(self) -> None:
        self.assertEqual(self._read('GOFILE_API_TOKEN="tok" # note\n'), "tok")
        self.assertEqual(self._read("GOFILE_API_TOKEN='tok' # note\n"), "tok")
        self.assertEqual(self._read('GOFILE_API_TOKEN="tok" # "no"\n'), "tok")

    def test_hash_inside_quotes_is_kept(self) -> None:
        self.assertEqual(self._read('GOFILE_API_TOKEN="abc # keep"\n'), "abc # keep")

    def test_precedence_prefers_cwd_over_home(self) -> None:
        # A cwd .env takes priority over the home fallbacks.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "home").mkdir()
            (root / "work").mkdir()
            (root / "home" / ".env").write_text(
                "GOFILE_API_TOKEN=from-home\n", encoding="utf-8"
            )
            (root / "work" / ".env").write_text(
                "GOFILE_API_TOKEN=from-cwd\n", encoding="utf-8"
            )
            with (
                mock.patch("gofile_cli.auth.Path.home", return_value=root / "home"),
                mock.patch("gofile_cli.auth.Path.cwd", return_value=root / "work"),
            ):
                self.assertEqual(auth._dotenv_token(), "from-cwd")


class LiveUploadIntegrationTests(unittest.TestCase):
    """Exercise real uploads; successful remote content is intentionally kept."""

    def test_file_and_folder_upload_shortcuts(self) -> None:
        # resolve_token() honors every source the CLI supports (flag/env/.env);
        # skip rather than fail when none is configured.
        token = auth.resolve_token()
        if not token:
            self.skipTest(
                "no Gofile token configured (set GOFILE_API_TOKEN/GOFILE_TOKEN or a .env)"
            )

        executable = shutil.which("gofile-cli")
        self.assertIsNotNone(executable, "gofile-cli executable is required")
        env = os.environ.copy()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "file.txt").write_text("live upload integration test\n")
            folder = root / "folder"
            folder.mkdir()
            for name in ("file1.txt", "file2.txt", "file3.txt"):
                (folder / name).write_text(f"live upload integration test: {name}\n")

            for relative_path, expected_names in (
                ("file.txt", ("file.txt",)),
                ("folder/", ("file1.txt", "file2.txt", "file3.txt")),
            ):
                with self.subTest(path=relative_path):
                    result = subprocess.run(
                        [executable, relative_path],
                        cwd=root,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=600,
                        check=False,
                    )
                    self.assertEqual(
                        result.returncode,
                        0,
                        f"Upload command failed for {relative_path}:\n"
                        f"{result.stdout}\n{result.stderr}",
                    )
                    for name in expected_names:
                        self.assertIn(name, result.stdout)


class HeaderEscapingTests(unittest.TestCase):
    """Multipart headers reject quotes and swallow CR/LF."""

    def test_double_quote_is_escaped(self) -> None:
        self.assertEqual(client._escape_header_value('a"bc'), 'a\\"bc')

    def test_backslash_is_escaped_first(self) -> None:
        self.assertEqual(client._escape_header_value("a\\bc"), "a\\\\bc")

    def test_carriage_return_and_newline_are_removed(self) -> None:
        self.assertEqual(client._escape_header_value("a\r\nbc"), "abc")

    def test_plain_value_is_unchanged(self) -> None:
        self.assertEqual(client._escape_header_value("file.txt"), "file.txt")


class KnownCommandsTests(unittest.TestCase):
    """KNOWN_COMMANDS must be derived, not a hand-maintained literal."""

    def test_derived_set_matches_registered_commands(self) -> None:
        expected = {c.name for c in cli.app.registered_commands if c.name}
        expected |= {g.name for g in cli.app.registered_groups}
        self.assertTrue(expected.issubset(cli.KNOWN_COMMANDS))

    def test_bare_path_that_shadows_a_command_is_not_an_upload(self) -> None:
        # A file named like a command must not be rewritten to `upload`.
        self.assertIn("upload", cli.KNOWN_COMMANDS)

    def test_aliases_and_help_are_known_commands(self) -> None:
        for name in ("help", "up", "me", "acc", "dl"):
            with self.subTest(name=name):
                self.assertIn(name, cli.KNOWN_COMMANDS)


class HelpAndAliasTests(unittest.TestCase):
    """`help`, `-h`, aliases and the "Did you mean" hint."""

    def setUp(self) -> None:
        self.runner = CliRunner()

    def _run(self, argv: list[str]):
        with (
            mock.patch.dict(
                "gofile_cli.auth.os.environ",
                {"GOFILE_API_TOKEN": "real-token"},
                clear=True,
            ),
            mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
        ):
            return self.runner.invoke(cli.app, argv)

    def test_help_command_prints_the_main_help(self) -> None:
        result = self._run(["help"])
        self.assertEqual(result.exit_code, 0, _captured(result))
        text = _help_text(result)
        self.assertIn("Usage:", text)
        self.assertIn("upload", text)

    def test_help_command_resolves_a_nested_path(self) -> None:
        result = self._run(["help", "contents", "get"])
        self.assertEqual(result.exit_code, 0, _captured(result))
        text = _help_text(result)
        self.assertIn("contents get [OPTIONS]", text)
        self.assertIn("--maxdepth", text)

    def test_help_command_suggests_a_close_command(self) -> None:
        result = self._run(["help", "contents", "uptade"])
        self.assertEqual(result.exit_code, 2)
        self.assertIn("Did you mean 'update'?", _captured(result))

    def test_help_command_without_a_match_stays_plain(self) -> None:
        result = self._run(["help", "zzzz"])
        self.assertEqual(result.exit_code, 2)
        self.assertIn("No such command 'zzzz'", _captured(result))
        self.assertNotIn("Did you mean", _captured(result))

    def test_mistyped_help_suggests_the_help_command(self) -> None:
        result = self._run(["hlp"])
        self.assertEqual(result.exit_code, 2)
        self.assertIn("Did you mean 'help'?", _captured(result))

    def test_dash_h_works_on_every_level(self) -> None:
        for argv in (
            ["-h"],
            ["contents", "-h"],
            ["dl", "-h"],
            ["contents", "get", "-h"],
        ):
            with self.subTest(argv=argv):
                result = self._run(argv)
                self.assertEqual(result.exit_code, 0, _captured(result))
                self.assertIn("Usage:", _help_text(result))

    def test_visible_aliases_keep_the_original_flags(self) -> None:
        cases = {
            ("up", "--folder-id"): ["up", "--help"],
            ("me", "Alias for 'whoami'."): ["me", "--help"],
            ("dl", "create"): ["dl", "--help"],
            ("acc", "getid"): ["acc", "--help"],
        }
        for (alias, needle), argv in cases.items():
            with self.subTest(alias=alias):
                result = self._run(argv)
                self.assertEqual(result.exit_code, 0, _captured(result))
                self.assertIn(needle, _help_text(result))

    def test_alias_group_dispatches_to_the_client(self) -> None:
        with mock.patch(
            "gofile_cli.client.create_direct_link", return_value={"id": "dl1"}
        ) as create:
            result = self._run(["dl", "create", "cid", "--ip", "1.2.3.4"])
        self.assertEqual(result.exit_code, 0, _captured(result))
        create.assert_called_once_with(
            "cid",
            expire_time=None,
            source_ips_allowed=["1.2.3.4"],
            domains_allowed=None,
            domains_blocked=None,
            auth=None,
            token="real-token",
        )

    def test_hidden_subcommand_aliases_work(self) -> None:
        cases = {
            ("contents", "ls"): "--password",
            ("contents", "rm"): "--yes",
            ("contents", "cp"): "--to",
            ("contents", "mv"): "--to",
            ("directlinks", "rm"): "--yes",
        }
        for (group, alias), needle in cases.items():
            with self.subTest(group=group, alias=alias):
                result = self._run([group, alias, "--help"])
                self.assertEqual(result.exit_code, 0, _captured(result))
                self.assertIn(needle, _help_text(result))

    def test_hidden_aliases_stay_out_of_the_help_panel(self) -> None:
        contents_help = _help_text(self._run(["contents", "--help"]))
        self.assertNotIn("Alias for 'get'.", contents_help)
        links_help = _help_text(self._run(["directlinks", "--help"]))
        self.assertNotIn("Alias for 'delete'.", links_help)


class LanguageTests(unittest.TestCase):
    """English (default) and Indonesian catalogs, plus --lang selection."""

    def setUp(self) -> None:
        self.runner = CliRunner()
        self.addCleanup(i18n.set_language, i18n.DEFAULT_LANGUAGE)

    def _run(self, argv: list[str]):
        with (
            mock.patch.dict(
                "gofile_cli.auth.os.environ",
                {"GOFILE_API_TOKEN": "real-token", "GOFILE_LANG": "en"},
                clear=True,
            ),
            mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
        ):
            return self.runner.invoke(cli.app, argv)

    def test_catalogs_share_keys_and_placeholders(self) -> None:
        english = i18n.CATALOGS["en"]
        indonesian = i18n.CATALOGS["id"]
        self.assertEqual(set(english), set(indonesian))
        for key, template in english.items():
            with self.subTest(key=key):
                self.assertTrue(indonesian[key].strip(), f"{key} is empty in id")
                self.assertEqual(
                    set(re.findall(r"\{(\w+)\}", template)),
                    set(re.findall(r"\{(\w+)\}", indonesian[key])),
                )

    def test_default_language_is_english(self) -> None:
        with mock.patch.dict("gofile_cli.i18n.os.environ", {}, clear=True):
            self.assertEqual(i18n.resolve_language(), "en")

    def test_language_precedence(self) -> None:
        with mock.patch.dict(
            "gofile_cli.i18n.os.environ",
            {"GOFILE_LANG": "en", "LANG": "id_ID.UTF-8"},
            clear=True,
        ):
            self.assertEqual(i18n.resolve_language(), "en")
            self.assertEqual(i18n.resolve_language("id"), "id")
        with mock.patch.dict(
            "gofile_cli.i18n.os.environ", {"LANG": "id_ID.UTF-8"}, clear=True
        ):
            self.assertEqual(i18n.resolve_language(), "id")

    def test_unsupported_locale_falls_back_to_english(self) -> None:
        with mock.patch.dict(
            "gofile_cli.i18n.os.environ", {"LANG": "fr_FR.UTF-8"}, clear=True
        ):
            self.assertEqual(i18n.resolve_language(), "en")

    def test_unknown_explicit_language_is_rejected(self) -> None:
        with (
            mock.patch.dict("gofile_cli.i18n.os.environ", {}, clear=True),
            self.assertRaises(i18n.UnknownLanguage),
        ):
            i18n.resolve_language("fr")

    def test_unknown_lang_flag_is_rejected_with_a_choice_list(self) -> None:
        result = self._run(["--lang", "fr", "whoami"])
        self.assertEqual(result.exit_code, 2)
        self.assertIn("unknown language 'fr'", _captured(result))
        self.assertIn("en, id", _captured(result))

    def test_missing_translation_falls_back_to_english(self) -> None:
        with (
            mock.patch.dict(i18n.CATALOGS["id"], {}, clear=True),
            i18n.using_language("id"),
        ):
            self.assertEqual(
                i18n.t("cmd.upload.help"),
                "Upload one or more files or folders to Gofile.",
            )

    def test_lang_flag_translates_runtime_messages(self) -> None:
        result = self._run(["--lang", "id", "contents", "delete", "cid"])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("Menolak tanpa --yes.", _captured(result))

    def test_gofile_lang_env_translates_runtime_messages(self) -> None:
        with (
            mock.patch.dict(
                "gofile_cli.auth.os.environ", {"GOFILE_LANG": "id"}, clear=True
            ),
            mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
        ):
            result = self.runner.invoke(cli.app, ["contents", "delete", "cid"])
        self.assertIn("Menolak tanpa --yes.", _captured(result))

    def test_error_hint_is_translated(self) -> None:
        with (
            i18n.using_language("id"),
            mock.patch("typer.echo") as echo,
        ):
            cli._fail(client.GofileError("error-owner"))
        line = echo.call_args.args[0]
        self.assertIn("error-owner", line)
        self.assertIn("konten milik akun lain", line)

    def test_help_panel_is_translated(self) -> None:
        with i18n.using_language("id"):
            app = cli.build_app()
            result = self.runner.invoke(app, ["--help"])
        self.assertEqual(result.exit_code, 0, _captured(result))
        text = _help_text(result)
        self.assertIn("Kelola file dan folder di Gofile", text)
        self.assertIn("Kelola akun Gofile.", text)
        self.assertNotIn("Manage files and folders on", text)

    def test_usage_spec_stays_english_under_indonesian(self) -> None:
        with i18n.using_language("id"):
            spec = cli.usage_spec()
        self.assertNotIn("Kelola", spec)
        self.assertIn(
            'cmd upload help="Upload one or more files or folders to Gofile."', spec
        )

    def test_client_messages_are_translated(self) -> None:
        with (
            i18n.using_language("id"),
            self.assertRaises(client.GofileError) as caught,
        ):
            client.upload_host("nowhere")
        self.assertIn("region unggah tidak dikenal", str(caught.exception))


class _Body:
    def __init__(self, raw: bytes, status: int = 200) -> None:
        self._raw = raw
        self.status = status

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *exc_info) -> None:
        return None


class ParseResponseTests(unittest.TestCase):
    def test_status_without_message_is_not_duplicated(self) -> None:
        with self.assertRaises(client.GofileError) as caught:
            client._read_payload(_Body(b'{"status":"error-notPremium"}'))
        self.assertEqual(str(caught.exception), "error-notPremium")

    def test_distinct_message_keeps_the_prefix(self) -> None:
        with self.assertRaises(client.GofileError) as caught:
            client._read_payload(
                _Body(b'{"status":"error-field","message":"bad tags"}')
            )
        self.assertEqual(str(caught.exception), "error-field: bad tags")


class MultipartBodyTests(unittest.TestCase):
    def test_folder_id_is_body_text_and_filename_is_a_header(self) -> None:
        body = client._multipart_body(
            boundary="BOUND",
            filename='a"b.txt',
            content=b"hi",
            content_type="text/plain",
            folder_id='id"still',
        )
        self.assertIn(b'name="folderId"\r\n\r\nid"still\r\n', body)
        self.assertNotIn(b'id\\"still', body)
        self.assertIn(b'filename="a\\"b.txt"', body)

    def test_folder_id_cannot_inject_a_part(self) -> None:
        body = client._multipart_body(
            boundary="BOUND",
            filename="file.txt",
            content=b"hi",
            content_type="text/plain",
            folder_id="ab\r\n--BOUND",
        )
        self.assertNotIn(b"ab\r\n--BOUND", body)
        self.assertIn(b"ab--BOUND\r\n", body)


class UploadRegionTests(unittest.TestCase):
    def test_known_region_is_an_allowlisted_host(self) -> None:
        self.assertEqual(client.upload_host("EU-PAR"), "upload-eu-par.gofile.io")
        self.assertEqual(client.upload_host(None), "upload.gofile.io")
        self.assertEqual(client.upload_host("auto"), "upload.gofile.io")

    def test_unknown_region_is_rejected_before_the_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with mock.patch("gofile_cli.client.urllib.request.urlopen") as urlopen:
                with self.assertRaises(client.GofileError) as caught:
                    client.upload_file(path, region="https://evil.example")
                urlopen.assert_not_called()
        self.assertEqual(caught.exception.status, "error-region")

    def test_region_selects_the_host_and_keeps_a_top_level_guest_token(self) -> None:
        class _Resp(_Body):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        raw = (
            b'{"status":"ok","data":{"id":"1","parentFolder":"p"},'
            b'"guestToken":"guest-secret"}'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with mock.patch(
                "gofile_cli.client.urllib.request.urlopen",
                return_value=_Resp(raw),
            ) as urlopen:
                data = client.upload_file(path, region="eu-par", token="t")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://upload-eu-par.gofile.io/uploadfile")
        self.assertEqual(data["guestToken"], "guest-secret")
        self.assertEqual(data["parentFolder"], "p")


class StreamingUploadTests(unittest.TestCase):
    """upload_file streams the body; it never reads the whole file at once."""

    class _Resp(_Body):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _upload(self, path, **kwargs):
        raw = b'{"status":"ok","data":{"id":"1","parentFolder":"p"}}'
        captured = {}

        def fake_urlopen(request, timeout=None):
            # Consume the streaming body while the file is still open, the
            # way http.client.send() would during a real request.
            captured["body"] = b"".join(request.data)
            return self._Resp(raw)

        with mock.patch(
            "gofile_cli.client.urllib.request.urlopen",
            side_effect=fake_urlopen,
        ) as urlopen:
            client.upload_file(path, token="t", **kwargs)
        request = urlopen.call_args.args[0]
        request.streamed_body = captured["body"]
        return request

    def test_body_is_a_generator_and_content_length_matches(self) -> None:
        payload = b"x" * (3 * client._UPLOAD_CHUNK + 17)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.bin"
            path.write_bytes(payload)
            request = self._upload(path)

        self.assertIsInstance(request.data, types.GeneratorType)

        # Recompute what Content-Length must be: head + size + tail.
        head = client._multipart_head(
            boundary=request.get_header("Content-type").split("boundary=")[1],
            filename="big.bin",
            content_type="application/octet-stream",
            folder_id=None,
        )
        tail = (
            b"\r\n"
            + f"--{request.get_header('Content-type').split('boundary=')[1]}--\r\n".encode()
        )
        self.assertEqual(
            request.get_header("Content-length"),
            str(len(head) + len(payload) + len(tail)),
        )

    def test_streamed_body_matches_in_memory_body(self) -> None:
        payload = b"y" * (client._UPLOAD_CHUNK + 5)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.bin"
            path.write_bytes(payload)
            request = self._upload(path)
        boundary = request.get_header("Content-type").split("boundary=")[1]
        assembled = request.streamed_body
        expected = client._multipart_body(
            boundary=boundary,
            filename="f.bin",
            content=payload,
            content_type="application/octet-stream",
            folder_id=None,
        )
        self.assertEqual(assembled, expected)


class TransportErrorTests(unittest.TestCase):
    """Socket-level failures surface as GofileError, not raw tracebacks."""

    def test_timeout_becomes_error_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch(
                    "gofile_cli.client.urllib.request.urlopen",
                    side_effect=TimeoutError("timed out"),
                ),
                self.assertRaises(client.GofileError) as caught,
            ):
                client.upload_file(path, token="t")
        self.assertEqual(caught.exception.status, "error-timeout")

    def test_dns_failure_becomes_error_network(self) -> None:
        with (
            mock.patch(
                "gofile_cli.client.urllib.request.urlopen",
                side_effect=OSError("name resolution failed"),
            ),
            self.assertRaises(client.GofileError) as caught,
        ):
            client.get_account_id(token="t")
        self.assertEqual(caught.exception.status, "error-network")

    def test_http_exception_becomes_gofile_error(self) -> None:

        with (
            mock.patch(
                "gofile_cli.client.urllib.request.urlopen",
                side_effect=http.client.RemoteDisconnected("peer closed"),
            ),
            self.assertRaises(client.GofileError) as caught,
        ):
            client.get_account_id(token="t")
        self.assertIn(caught.exception.status, ("error-network", "error-http"))


def _captured(result) -> str:
    return (result.output or "") + (getattr(result, "stderr", None) or "")


# Rich emits colour when TERM=*-256color and a force-colour variable is set,
# which is what GitHub runners do. The escape codes land between the dashes of
# a flag ("-\x1b[1;36m-password"), so compare against plain text.
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _help_text(result) -> str:
    return _ANSI.sub("", _captured(result))


class UploadCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = CliRunner()

    def test_ls_accepts_the_same_options_as_contents_get(self) -> None:
        listing = self.runner.invoke(cli.app, ["ls", "--help"])
        reading = self.runner.invoke(cli.app, ["contents", "get", "--help"])
        self.assertEqual(listing.exit_code, 0)
        self.assertEqual(reading.exit_code, 0)
        for flag in ("--password", "--page", "--page-size", "--maxdepth", "--filter"):
            self.assertIn(flag, _help_text(listing))
            self.assertIn(flag, _help_text(reading))

    def test_missing_token_still_refuses_without_guest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict("gofile_cli.auth.os.environ", {}, clear=True),
                mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
                mock.patch("gofile_cli.client.upload_file") as upload,
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path)])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("no API token", _captured(result))
        upload.assert_not_called()

    def test_guest_flag_refuses_when_a_token_is_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file") as upload,
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path), "--guest"])
        self.assertEqual(result.exit_code, 1)
        self.assertIn("cannot be combined", _captured(result))
        upload.assert_not_called()

    def test_guest_upload_reuses_the_issued_token(self) -> None:
        calls: list[dict] = []

        def upload(path, *, token, folder_id, region, timeout):
            name = Path(path).name
            calls.append(
                {"name": name, "token": token, "folder_id": folder_id, "region": region}
            )
            if name == "b.txt":
                raise client.GofileError("error-limits", "cap")
            return {
                "name": name,
                "size": 1,
                "downloadPage": "https://gofile.io/d/abc",
                "parentFolder": "folder-1",
                "guestToken": "guest-secret",
            }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            with (
                mock.patch.dict("gofile_cli.auth.os.environ", {}, clear=True),
                mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(
                    cli.app,
                    ["upload", str(root / "a.txt"), str(root / "b.txt"), "--guest"],
                )
        text = _captured(result)
        self.assertEqual(result.exit_code, 1, text)
        self.assertEqual(calls[0]["token"], None)
        self.assertEqual(calls[1]["token"], "guest-secret")
        self.assertEqual(calls[1]["folder_id"], "folder-1")
        self.assertIn("guest-secret", text)
        self.assertIn("a.txt", text)

    def test_a_real_token_is_not_replaced_by_guest_token(self) -> None:
        seen: list[str | None] = []

        def upload(path, *, token, folder_id, region, timeout):
            seen.append(token)
            return {
                "name": Path(path).name,
                "size": 1,
                "downloadPage": "https://gofile.io/d/abc",
                "parentFolder": "folder-1",
                "guestToken": "should-not-print",
            }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path)])
        self.assertEqual(result.exit_code, 0, _captured(result))
        self.assertEqual(seen, ["real-token"])
        self.assertNotIn("should-not-print", _captured(result))

    def test_upload_table_keeps_download_page_and_folder_id_intact(self) -> None:
        url = "https://gofile.io/d/K0OxanfE"
        folder = "d1a365e0-b68e-4001-a4ba-9e6654ed8950"

        def upload(path, *, token, folder_id, region, timeout):
            return {
                "name": Path(path).name,
                "size": 1,
                "downloadPage": url,
                "parentFolder": folder,
            }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path)])
        text = _ANSI.sub("", _captured(result))
        self.assertEqual(result.exit_code, 0, text)
        self.assertIn(url, text)
        self.assertIn(folder, text)
        self.assertNotIn("\u2026", text)

    def test_failed_upload_leaves_stdout_empty(self) -> None:
        def upload(path, *, token, folder_id, region, timeout):
            raise client.GofileError("error-notFound")

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path)])
        self.assertEqual(result.exit_code, 1)
        self.assertEqual((result.stdout or "").strip(), "")

    def test_unknown_region_fails_before_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file.txt"
            path.write_text("x", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file") as upload,
            ):
                result = self.runner.invoke(
                    cli.app, ["upload", str(path), "--region", "https://evil.example"]
                )
        self.assertEqual(result.exit_code, 1)
        self.assertIn("unknown upload region", _captured(result))
        upload.assert_not_called()

    def test_missing_parent_folder_warns_that_the_batch_can_split(self) -> None:
        def upload(path, *, token, folder_id, region, timeout):
            return {"name": Path(path).name, "size": 1, "downloadPage": "https://x"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(
                    cli.app, ["upload", str(root / "a.txt"), str(root / "b.txt")]
                )
        self.assertEqual(result.exit_code, 0, _captured(result))
        self.assertIn("no parentFolder", _captured(result))
        self.assertIn("different folder", _captured(result))

    def test_missing_parent_folder_warns_only_once_for_a_large_batch(self) -> None:
        def upload(path, *, token, folder_id, region, timeout):
            return {"name": Path(path).name, "size": 1, "downloadPage": "https://x"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = []
            for i in range(4):
                (root / f"f{i}.txt").write_text("x", encoding="utf-8")
                names.append(str(root / f"f{i}.txt"))
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(cli.app, ["upload", *names])
        self.assertEqual(result.exit_code, 0, _captured(result))
        self.assertEqual(
            (getattr(result, "stderr", None) or "").count("no parentFolder"), 1
        )

    def test_single_file_without_parent_folder_does_not_warn(self) -> None:
        def upload(path, *, token, folder_id, region, timeout):
            return {"name": Path(path).name, "size": 1, "downloadPage": "https://x"}

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.txt"
            path.write_text("a", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(cli.app, ["upload", str(path)])
        self.assertEqual(result.exit_code, 0, _captured(result))
        self.assertNotIn("parentFolder", _captured(result))

    def test_explicit_folder_id_suppresses_missing_parent_folder_warning(self) -> None:
        def upload(path, *, token, folder_id, region, timeout):
            return {"name": Path(path).name, "size": 1, "downloadPage": "https://x"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("a", encoding="utf-8")
            (root / "b.txt").write_text("b", encoding="utf-8")
            with (
                mock.patch.dict(
                    "gofile_cli.auth.os.environ",
                    {"GOFILE_API_TOKEN": "real-token"},
                    clear=True,
                ),
                mock.patch("gofile_cli.client.upload_file", upload),
            ):
                result = self.runner.invoke(
                    cli.app,
                    [
                        "upload",
                        str(root / "a.txt"),
                        str(root / "b.txt"),
                        "--folder-id",
                        "dest",
                    ],
                )
        self.assertEqual(result.exit_code, 0, _captured(result))
        self.assertNotIn("parentFolder", _captured(result))


class PasswordHashingTests(unittest.TestCase):
    """The docs: clients send the SHA-256 hex of the folder password."""

    def test_already_hashed_value_passes_through_unchanged(self) -> None:
        digest = client.password_hash("hunter2")
        self.assertEqual(len(digest), 64)
        self.assertEqual(client.password_hash(digest), digest)

    def test_password_hash_matches_known_sha256(self) -> None:
        self.assertEqual(
            client.password_hash("abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_uppercase_digest_passes_through_unchanged(self) -> None:
        digest = client.password_hash("hunter2").upper()
        self.assertEqual(client.password_hash(digest), digest)

    def _wire(self, call) -> str:
        seen: list[str] = []

        def fake_urlopen(request, timeout=None):
            seen.append(
                request.full_url + (request.data.decode() if request.data else "")
            )
            return _Body(b'{"status":"ok","data":{"id":"x"}}')

        with mock.patch("gofile_cli.client.urllib.request.urlopen", fake_urlopen):
            call()
        self.assertEqual(len(seen), 1)
        self.assertNotIn("hunter2", seen[0])
        self.assertIn(client.password_hash("hunter2"), seen[0])
        return seen[0]

    def test_every_password_endpoint_hashes_on_the_wire(self) -> None:
        calls = {
            "get_content": lambda: client.get_content(
                "c", token="t", password="hunter2"
            ),
            "update_content": lambda: client.update_content(
                "c", "password", "hunter2", token="t"
            ),
            "import_contents": lambda: client.import_contents(
                ["a"], token="t", password="hunter2"
            ),
            "search_contents": lambda: client.search_contents(
                "c", "x", token="t", password="hunter2"
            ),
            "copy_contents": lambda: client.copy_contents(
                ["a"], "folder", token="t", password="hunter2"
            ),
        }
        for name, call in calls.items():
            with self.subTest(endpoint=name):
                self._wire(call)

    def test_update_content_empty_password_is_the_removal_sentinel(self) -> None:
        seen: list[str] = []

        def fake_urlopen(request, timeout=None):
            seen.append(request.data.decode())
            return _Body(b'{"status":"ok","data":{}}')

        with mock.patch("gofile_cli.client.urllib.request.urlopen", fake_urlopen):
            client.update_content("c", "password", "", token="t")
        body = json.loads(seen[0])
        self.assertEqual(body["attributeValue"], "")
        self.assertNotIn(client.password_hash(""), seen[0])

    def test_update_content_leaves_other_attributes_alone(self) -> None:
        seen: list[str] = []

        def fake_urlopen(request, timeout=None):
            seen.append(request.data.decode())
            return _Body(b'{"status":"ok","data":{}}')

        with mock.patch("gofile_cli.client.urllib.request.urlopen", fake_urlopen):
            client.update_content("c", "name", "hunter2", token="t")
        self.assertIn("hunter2", seen[0])


class AccountResetTokenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = CliRunner()

    def _invoke(self, tier: str):
        with (
            mock.patch.dict(
                "gofile_cli.auth.os.environ",
                {"GOFILE_API_TOKEN": "real-token"},
                clear=True,
            ),
            mock.patch("gofile_cli.auth._dotenv_token", return_value=None),
            mock.patch(
                "gofile_cli.client.get_account_id",
                return_value={"id": "acct-1", "tier": tier},
            ),
            mock.patch("gofile_cli.client.reset_token") as reset,
        ):
            result = self.runner.invoke(
                cli.app, ["account", "reset-token", "acct-1", "--yes"]
            )
        return result, reset

    def test_guest_account_reset_is_refused(self) -> None:
        result, reset = self._invoke("guest")
        self.assertEqual(result.exit_code, 1)
        self.assertIn("guest account", _captured(result))
        reset.assert_not_called()

    def test_standard_account_reset_is_allowed(self) -> None:
        result, reset = self._invoke("standard")
        self.assertEqual(result.exit_code, 0, _captured(result))
        reset.assert_called_once_with("acct-1", token="real-token")


class ErrorStatusHintTests(unittest.TestCase):
    def _failed_with(self, exc: client.GofileError) -> str:
        with mock.patch("typer.echo") as echo:
            exited = cli._fail(exc)
        self.assertEqual(exited.exit_code, 1)
        return echo.call_args.args[0]

    def test_known_status_gets_its_documented_meaning(self) -> None:
        line = self._failed_with(client.GofileError("error-owner"))
        self.assertIn("error-owner", line)
        self.assertIn("belongs to another account", line)

    def test_live_wrong_token_status_gets_a_hint(self) -> None:
        line = self._failed_with(client.GofileError("error-wrongToken"))
        self.assertIn("token was rejected", line)

    def test_live_premium_required_status_gets_a_hint(self) -> None:
        line = self._failed_with(client.GofileError("error-premiumRequired"))
        self.assertIn("Premium account", line)

    def test_unknown_status_is_not_decorated(self) -> None:
        self.assertEqual(
            self._failed_with(client.GofileError("error-parse")), "Error: error-parse"
        )

    def test_unknown_status_on_a_500_is_not_decorated(self) -> None:
        self.assertEqual(
            self._failed_with(client.GofileError("error-somethingNew", http=500)),
            "Error: error-somethingNew",
        )

    def test_parameter_validation_status_gets_the_documented_meaning(self) -> None:
        # The docs' error-field row: a 400 whose status names the parameter
        # that failed validation (error-contentsId, error-tags, ...).
        for status in (
            "error-parentFolderId",
            "error-contentId",
            "error-contentsId",
            "error-tags",
            "error-expire",
        ):
            with self.subTest(status=status):
                line = self._failed_with(client.GofileError(status, http=400))
                self.assertIn(status, line)
                self.assertIn("a parameter failed validation", line)

    def test_parameter_validation_status_without_http_400_stays_plain(self) -> None:
        self.assertEqual(
            self._failed_with(client.GofileError("error-tags")), "Error: error-tags"
        )

    def test_client_status_keeps_no_api_meaning_on_a_400(self) -> None:
        self.assertEqual(
            self._failed_with(client.GofileError("error-http", "boom", 400)),
            "Error: error-http: boom",
        )

    def test_rate_limit_hint_is_not_appended_twice(self) -> None:
        exc = client.GofileError(
            "error-rateLimit", "rate limit exceeded; back off and retry 30s"
        )
        exc._retry_after = 30.0
        line = self._failed_with(exc)
        self.assertEqual(line.count("back off and retry"), 1)

    def test_rate_limit_hint_includes_retry_after(self) -> None:
        exc = client.GofileError("error-rateLimit")
        exc._retry_after = 30.0
        self.assertIn("after 30s", self._failed_with(exc))


class RetryAfterHeaderTests(unittest.TestCase):
    def test_numeric_header_is_honoured(self) -> None:
        headers = http.client.HTTPMessage()
        headers["Retry-After"] = "45"
        self.assertEqual(_http_error(429, headers).retry_after, 45.0)

    def test_http_date_is_ignored(self) -> None:
        headers = http.client.HTTPMessage()
        headers["Retry-After"] = "Wed, 21 Oct 2026 07:28:00 GMT"
        self.assertIsNone(_http_error(429, headers).retry_after)

    def test_missing_header_is_none(self) -> None:
        self.assertIsNone(_http_error(500, http.client.HTTPMessage()).retry_after)

    def test_hint_survives_non_json_error_body(self) -> None:
        headers = http.client.HTTPMessage()
        headers["Retry-After"] = "20"
        exc = _http_error(429, headers, raw=b"<html>Too Many Requests</html>")
        self.assertEqual(exc.retry_after, 20.0)

    def test_rate_limit_hint_survives_html_body(self) -> None:
        headers = http.client.HTTPMessage()
        headers["Retry-After"] = "20"
        exc = _http_error(429, headers, raw=b"<html>Too Many Requests</html>")
        with mock.patch("typer.echo") as echo:
            cli._fail(exc)
        self.assertIn("after 20s", echo.call_args.args[0])


def _http_error(
    code: int, headers, raw: bytes = b'{"status":"error-rateLimit"}'
) -> client.GofileError:
    import io
    import urllib.error

    exc = urllib.error.HTTPError(
        "https://api.gofile.io/x", code, "err", headers, io.BytesIO(raw)
    )
    return client._from_transport(exc)


if __name__ == "__main__":
    unittest.main()
