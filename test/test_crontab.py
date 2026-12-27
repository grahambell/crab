from unittest import TestCase

from crab.util.crontab import parse_crontab, write_crontab


class CrontabTestCase(TestCase):
    def test_read_write(self):
        """Test crontab read and write functions."""

        crontab_orig = [
            'CRON_TZ=Europe/Berlin',
            '* * * * * CRABID=job_one command_one',
            '0 15 * * * command_two',
            '0 0 1 4 * date +\%Y\%m\%d',
            '59 23 12 31 * echo%a\%b%c\%d',
            '1 2 3 4 * CRABID=cal CRABCLIENTHOSTNAME=b CRABUSERNAME=a cal',
        ]

        (jobs, warnings) = parse_crontab(crontab_orig)

        self.assertEqual(jobs, [
            {
                'crabid': 'job_one',
                'command': 'command_one',
                'time': '* * * * *',
                'timezone': 'Europe/Berlin',
                'rule': '* * * * * CRABID=job_one command_one',
                'input': None,
                'vars': {},
            },
            {
                'crabid': None,
                'command': 'command_two',
                'time': '0 15 * * *',
                'timezone': 'Europe/Berlin',
                'rule': '0 15 * * * command_two',
                'input': None,
                'vars': {},
            },
            {
                'crabid': None,
                'command': 'date +%Y%m%d',
                'time': '0 0 1 4 *',
                'timezone': 'Europe/Berlin',
                'rule': '0 0 1 4 * date +\%Y\%m\%d',
                'input': None,
                'vars': {},
            },
            {
                'crabid': None,
                'command': 'echo',
                'time': '59 23 12 31 *',
                'timezone': 'Europe/Berlin',
                'rule': '59 23 12 31 * echo%a\%b%c\%d',
                'input': 'a%b\nc%d',
                'vars': {},
            },
            {
                'crabid': 'cal',
                'command': 'cal',
                'time': '1 2 3 4 *',
                'timezone': 'Europe/Berlin',
                'rule': '1 2 3 4 * CRABID=cal CRABCLIENTHOSTNAME=b CRABUSERNAME=a cal',
                'input': None,
                'vars': {
                    'CRABCLIENTHOSTNAME': 'b',
                    'CRABUSERNAME': 'a',
                },
            },
        ])

        self.assertEqual(warnings, [])

        crontab_written = write_crontab(jobs)

        self.assertEqual(crontab_written, crontab_orig)

    def test_system_crontab(self):
        lines = [
            '# System jobs',
            'SHELL=/bin/sh',
            'CRON_TZ=UTC',
            '12 * * * * root /usr/bin/disk_check.sh >> /dev/null 2>&1',
            '*/15 * * * * user CRABID=check /usr/bin/command.sh',
            '@daily\tbackup\tcat%first%second',
            '* * * * * root CRABIGNORE=yes ignored',
        ]
        jobs, warnings = parse_crontab(lines, system=True)
        self.assertEqual(warnings, [])
        self.assertEqual([job['user'] for job in jobs],
                         ['root', 'user', 'backup'])
        self.assertEqual([job['command'] for job in jobs], [
            '/usr/bin/disk_check.sh >> /dev/null 2>&1',
            '/usr/bin/command.sh', 'cat'])
        self.assertEqual([job['time'] for job in jobs],
                         ['12 * * * *', '*/15 * * * *', '@daily'])
        self.assertEqual(jobs[1]['crabid'], 'check')
        self.assertEqual(jobs[2]['input'], 'first\nsecond')
        self.assertEqual([job['timezone'] for job in jobs], ['UTC'] * 3)
        self.assertEqual(jobs[0]['rule'], lines[3])

    def test_system_crontab_missing_command(self):
        lines = ['* * * * * root', '@daily root   ']
        jobs, warnings = parse_crontab(lines, system=True)
        self.assertEqual(jobs, [])
        self.assertEqual(warnings,
                         ['Did not recognise line: ' + line for line in lines])

    def test_user_crontab_keeps_command(self):
        jobs, warnings = parse_crontab(['* * * * * echo hello'])
        self.assertEqual(warnings, [])
        self.assertEqual(jobs[0]['command'], 'echo hello')
        self.assertNotIn('user', jobs[0])
