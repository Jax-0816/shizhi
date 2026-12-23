"""Run before deployment, inside the workflow's shared concurrency group."""
import json
import os
import subprocess
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode

BEIJING = timezone(timedelta(hours=8))
SEND_STEP = '推送飞书早报'


def records(path, field, **params):
    # Read previous attempts as well, so rerunning a job does not resend a digest.
    params['per_page'] = 100
    for page in range(1, 11):
        query = urlencode(dict(params, page=page))
        url = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/{path}?{query}"
        result = json.loads(subprocess.check_output(['gh', 'api', url], timeout=25))
        yield from result[field]
        if page * 100 >= result['total_count']:
            return
    raise RuntimeError('无法确认完整的推送记录，等待下次检查。')


def delivered(day, read=records):
    midnight = datetime.combine(day, time.min, BEIJING).astimezone(timezone.utc)
    since = midnight.strftime('%Y-%m-%dT%H:%M:%SZ')
    # Only requests from this workflow can send. Page-only builds do not count.
    runs = read('workflows/daily.yml/runs', 'workflow_runs', created='>=' + since)
    for run in runs:
        if run['event'] not in ('schedule', 'workflow_dispatch'):
            continue
        if str(run['id']) == os.getenv('GITHUB_RUN_ID') and run['run_attempt'] == 1:
            continue
        for job in read(f"runs/{run['id']}/jobs", 'jobs', filter='all'):
            for step in job.get('steps', []):
                if step['name'] != SEND_STEP or step['conclusion'] != 'success':
                    continue
                sent = datetime.fromisoformat(step['completed_at'].replace('Z', '+00:00'))
                if sent.astimezone(BEIJING).date() == day:
                    return True
    return False


def due(now, scheduled, check=delivered):
    local = now.astimezone(BEIJING)
    # Do not let a late run from yesterday send tomorrow's issue overnight.
    if scheduled and local.time() < time(8, 17):
        return False
    return not check(local.date())


if __name__ == '__main__':
    needed = due(datetime.now(BEIJING), os.environ['GITHUB_EVENT_NAME'] == 'schedule')
    print('今天尚未发送，准备发布并推送。' if needed else '今天已推送或未到早报时间，跳过本次任务。')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print(f"due={str(needed).lower()}", file=output)
