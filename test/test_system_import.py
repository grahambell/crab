import codecs
import json
import os
import runpy
import sys
from unittest import TestCase
from unittest.mock import patch

import cherrypy

from crab.client import CrabClient
from crab.server import CrabServer

from . import CrabDBTestCase


class SystemImportTestCase(CrabDBTestCase):
    def test_cli_client_server_store(self):
        cli = runpy.run_path('scripts/crab')
        server = CrabServer(None)
        server.store = self.store
        lines = ('12 * * * * root /bin/root-job\n'
                 '*/15 * * * * user CRABID=check /bin/user-job\n')
        payloads = []

        def write_json(url, data, read=False):
            payloads.append(data)
            self.assertTrue(read)
            with patch.object(server, '_read_json', return_value=data):
                with patch.object(cherrypy.request, 'method', 'PUT'):
                    return json.loads(server.crontab('host', 'user'))

        with patch.dict(os.environ, {
                'CRABSYSCONFIG': '/nonexistent',
                'CRABUSERCONFIG': '/nonexistent'}):
            client = CrabClient()
        with patch.object(client, '_write_json', side_effect=write_json):
            with patch.object(sys, 'stdin') as stdin:
                stdin.read.return_value = lines
                result = cli['do_import'](
                    client, codecs.lookup('utf-8'), '-', system=True)

        self.assertEqual(result, 0)
        self.assertTrue(payloads[0]['system'])
        jobs = self.store.get_jobs('host', 'user')
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['command'], '/bin/user-job')
        self.assertEqual(jobs[0]['crabid'], 'check')
        self.assertEqual(jobs[0]['time'], '*/15 * * * *')
        self.assertEqual(self.store.get_jobs('host', 'root'), [])

    def test_legacy_request_without_system_flag(self):
        server = CrabServer(None)
        server.store = self.store
        with patch.object(server, '_read_json', return_value={
                'crontab': ['* * * * * echo hello']}):
            with patch.object(cherrypy.request, 'method', 'PUT'):
                result = json.loads(server.crontab('host', 'user'))
        self.assertEqual(result, {'warning': []})
        self.assertEqual(self.store.get_jobs('host', 'user')[0]['command'],
                         'echo hello')


class SystemImportOptionsTestCase(TestCase):
    def test_system_requires_file_and_import(self):
        cli = runpy.run_path('scripts/crab')
        for args in [['crab', 'import', '--system'],
                     ['crab', 'export', '--system', '--file', '-']]:
            with patch.object(sys, 'argv', args):
                with patch.object(sys, 'stderr'):
                    with self.assertRaises(SystemExit) as error:
                        cli['main']()
            self.assertEqual(error.exception.code, 2)
