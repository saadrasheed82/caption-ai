import importlib
import os
import sys
import types
import unittest
from unittest import mock


def _stub_pipeline_runner():
    module = types.ModuleType("server.pipeline_runner")
    module.run_pipeline_sync = lambda *args, **kwargs: None
    sys.modules["server.pipeline_runner"] = module


class ServerStartupTests(unittest.TestCase):
    def setUp(self):
        for name in ["server.main", "server.api.jobs", "server.pipeline_runner"]:
            sys.modules.pop(name, None)
        _stub_pipeline_runner()

    def tearDown(self):
        for name in ["server.main", "server.api.jobs", "server.pipeline_runner"]:
            sys.modules.pop(name, None)

    def test_server_main_exposes_cli_entrypoint(self):
        module = importlib.import_module("server.main")

        self.assertTrue(hasattr(module, "main"))

        with mock.patch.dict(os.environ, {"HOST": "127.0.0.1", "PORT": "8123"}, clear=False):
            with mock.patch.object(module.uvicorn, "run") as run_mock:
                module.main()

        run_mock.assert_called_once_with(
            "server.main:app",
            host="127.0.0.1",
            port=8123,
            reload=False,
        )

    def test_jobs_module_defers_pipeline_runner_import_until_job_start(self):
        jobs = importlib.import_module("server.api.jobs")

        self.assertTrue(hasattr(jobs, "start_pipeline_job"))

        captured = {}

        def fake_runner(job_id, file_path, target_lang):
            captured["args"] = (job_id, file_path, target_lang)

        sys.modules["server.pipeline_runner"].run_pipeline_sync = fake_runner

        class ImmediateThread:
            def __init__(self, target, args):
                self.target = target
                self.args = args
                self.daemon = False

            def start(self):
                self.target(*self.args)

        with mock.patch.object(jobs, "Thread", ImmediateThread):
            jobs.start_pipeline_job("job-1", "video.mp4", "en")

        self.assertEqual(captured["args"], ("job-1", "video.mp4", "en"))


if __name__ == "__main__":
    unittest.main()
