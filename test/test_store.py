from datetime import datetime, timedelta, UTC
from crab import CrabStatus

from . import CrabDBTestCase


class JobIdentifyTestCase(CrabDBTestCase):
    def test_identify(self):
        """Test that _check_job correctly identifies jobs."""

        id_ = self.store.check_job('host1', 'user1', None, 'command1')
        self.assertEqual(id_, 1, 'First job should have ID 1')

        id_ = self.store.check_job('host2', 'user1', None, 'command1')
        self.assertEqual(id_, 2, 'Job on new host should have new ID')

        id_ = self.store.check_job('host1', 'user2', None, 'command1')
        self.assertEqual(id_, 3, 'Job for new user should have new ID')

        id_ = self.store.check_job('host1', 'user1', None, 'command2')
        self.assertEqual(id_, 4, 'Job for new command should have new ID')

        id_ = self.store.check_job('host1', 'user1', None, 'command1')
        self.assertEqual(id_, 1, 'Original job should have ID 1')

        id_ = self.store.check_job('host1', 'user1', 'crabid1', 'command1')
        self.assertEqual(id_, 1, 'Original job should have ID 1 with crabid')

        id_ = self.store.check_job('host1', 'user1', 'crabid1', 'command3')
        self.assertEqual(id_, 1, 'Original job should have ID 1 by crabid')

        id_ = self.store.check_job('host1', 'user1', None, 'command3')
        self.assertEqual(id_, 1, 'Original job should have ID 1 by new cmd')

        id_ = self.store.check_job('host1', 'user1', None, 'command1')
        self.assertEqual(id_, 5, 'Original command should now be a new job')

        id_ = self.store.check_job('host1', 'user1', 'crabid2', 'command4')
        self.assertEqual(id_, 6, 'Additional new command creates new job')

        id_ = self.store.check_job('host1', 'user1', 'crabid3', 'command4')
        self.assertEqual(id_, 7, 'New ID should create  another new job')

    def test_undelete(self):
        """Test that _check_job undeletes jobs when desired."""

        # Create job via check - should not be deleted.
        id_ = self.store.check_job('host1', 'user1', 'crabid1', 'command1')
        self.assertEqual(id_, 1, 'Job should have ID 1')

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is None)

        # Delete job - should be deleted.
        self.store.delete_job(id_)

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is not None)

        # Check via crabid, should undelete.
        result = self.store.check_job('host1', 'user1', 'crabid1', 'command1')
        self.assertEqual(id_, 1, 'Job should have ID 1')

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is None)

        # Delete job.
        self.store.delete_job(id_)

        # Check via command, should undelete.
        result = self.store.check_job('host1', 'user1', None, 'command1')
        self.assertEqual(id_, 1, 'Job should have ID 1')

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is None)

        # Delete job.
        self.store.delete_job(id_)

        # Check via crabid with no_undelete, should not undelete.
        result = self.store.check_job(
            'host1', 'user1', 'crabid1', 'command1', no_undelete=True)
        self.assertEqual(id_, 1, 'Job should have ID 1')

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is not None)

        # Check via command with no_undelete, should not undelete.
        result = self.store.check_job(
            'host1', 'user1', None, 'command1', no_undelete=True)
        self.assertEqual(id_, 1, 'Job should have ID 1')

        jobs = self.store.get_jobs(crabid='crabid1', include_deleted=True)
        self.assertTrue(len(jobs) == 1 and jobs[0]['deleted'] is not None)

    def test_timestamp(self):
        now = datetime.now(UTC)

        id_ = self.store.check_job(
            'testhost', 'testuser', None, 'command')
        self.store.log_start(
            'testhost', 'testuser', id_, 'command')
        self.store.log_finish(
            'testhost', 'testuser', id_, 'command',
            CrabStatus.SUCCESS, 'stdout', 'stderr')

        fs = self.store.get_job_finishes(id_, 1)
        self.assertEqual(len(fs), 1)
        f = fs[0]
        timestamp = f['datetime']

        self.assertIsInstance(timestamp, datetime)
        diff = timestamp - now
        self.assertLess(abs(diff.total_seconds()), 2)


class SystemCrontabTestCase(CrabDBTestCase):
    def test_system_import_matches_running_jobs(self):
        root_id = self.store.check_job('host', 'root', None, '/bin/root-job')
        user_id = self.store.check_job('host', 'user', 'check', '/bin/user-job')
        lines = [
            '12 * * * * root /bin/root-job',
            '*/15 * * * * user CRABID=check /bin/user-job',
        ]
        for user in ['root', 'user']:
            self.assertEqual(self.store.save_crontab(
                'host', user, lines, timezone='UTC', system=True), [])
        jobs = self.store.get_jobs('host', 'root')
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['id'], root_id)
        self.assertEqual(jobs[0]['time'], '12 * * * *')
        self.assertEqual(jobs[0]['timezone'], 'UTC')
        jobs = self.store.get_jobs('host', 'user')
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['id'], user_id)
        self.assertEqual(jobs[0]['time'], '*/15 * * * *')
        self.assertEqual(self.store.get_raw_crontab('host', 'root'), lines)

        self.assertEqual(self.store.save_crontab(
            'host', 'root', lines[1:], system=True), [])
        self.assertEqual(self.store.get_jobs('host', 'root'), [])
        self.assertEqual(self.store.get_jobs('host', 'user')[0]['id'], user_id)
