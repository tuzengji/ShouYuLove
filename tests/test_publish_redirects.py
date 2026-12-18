"""A reload can briefly route new connections through an old Nginx worker."""
from contextlib import nullcontext
import gzip
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('publish_astra', Path(__file__).resolve().parents[1] / 'deploy/publish_astra.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


def connection(location):
    response = Mock(status=302)
    response.getheader.return_value = location
    client = Mock()
    client.getresponse.return_value = response
    return client


class PageProbeTests(unittest.TestCase):
    def test_probe_reads_verified_content_with_or_without_gzip(self):
        content = b"<html>Complete page</html>"
        for headers, body in [({}, content), ({"Content-Encoding": "gzip"}, gzip.compress(content))]:
            response = Mock(status=200, headers=headers)
            response.read.return_value = body
            with patch.object(publisher.urllib.request, "urlopen", return_value=nullcontext(response)) as get:
                self.assertEqual(publisher.get("/portfolio/"), (200, content))
                self.assertEqual(get.call_args.args[0].get_header("Accept-encoding"), "gzip")

    def test_truncated_gzip_is_rejected(self):
        response = Mock(status=200, headers={"Content-Encoding": "gzip"})
        response.read.return_value = gzip.compress(b"page")[:-4]
        with patch.object(publisher.urllib.request, "urlopen", return_value=nullcontext(response)):
            with self.assertRaises(EOFError):
                publisher.get("/dict/entries")


class ExternalRedirectReadinessTests(unittest.TestCase):
    def test_old_worker_then_new_worker_keeps_exact_target_check(self):
        target = 'https://39.96.206.228/?qa=where-to-study'
        old, new = connection('/'), connection(target)
        with patch.object(publisher, 'HTTPConnection', side_effect=[old, new]), patch.object(publisher.time, 'sleep'):
            observed = publisher.wait_for_external_redirect('/where-to-study/?qa=where-to-study', target, attempts=3)
        self.assertEqual([item['location'] for item in observed], ['/', target])
        old.close.assert_called_once()
        new.close.assert_called_once()

    def test_persistently_wrong_redirect_still_fails(self):
        wrong = connection('/')
        with patch.object(publisher, 'HTTPConnection', return_value=wrong), patch.object(publisher.time, 'sleep'):
            with self.assertRaises(AssertionError):
                publisher.wait_for_external_redirect('/where-to-study/', 'https://39.96.206.228/', attempts=3)

    def test_switch_and_replace_file_tolerate_stale_astra_new_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            r1, r2 = root / 'r1', root / 'r2'
            r1.mkdir()
            r2.mkdir()
            home = root / 'shouyulove-home'
            home.symlink_to(r1)
            (root / 'shouyulove-home.astra-new').symlink_to(r1)
            publisher.switch(home, r2)
            self.assertEqual(home.resolve(), r2.resolve())
            self.assertFalse((root / 'shouyulove-home.astra-new').exists())

            snippet = root / 'shouyulove-home.conf'
            snippet.write_bytes(b'old')
            (root / 'shouyulove-home.conf.astra-new').write_bytes(b'stale')
            publisher.replace_file(snippet, b'new-content')
            self.assertEqual(snippet.read_bytes(), b'new-content')
            self.assertFalse((root / 'shouyulove-home.conf.astra-new').exists())


if __name__ == '__main__':
    unittest.main()
