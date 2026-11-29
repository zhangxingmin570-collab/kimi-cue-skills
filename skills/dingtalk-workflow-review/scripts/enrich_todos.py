#!/usr/bin/env python3
"""只读补齐已完成待办时间；Python 3.9+，仅标准库，不调用外部模型。"""
import argparse
import concurrent.futures
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

SCHEMA_VERSION = 1
TZ = dt.timezone(dt.timedelta(hours=8))
PROJECTION = '{ok,outcome,data:{taskId:.data.taskId,subject:.data.subject,isDone:.data.isDone,createdTime:.data.createdTime,finishTime:.data.finishTime,sourceTitle:.data.sourceTitle}}'


class ContractError(ValueError):
    pass


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '.', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def tasks_from_list(payload):
    if not isinstance(payload, dict) or payload.get('ok') is not True or payload.get('outcome') != 'success':
        raise ContractError('待办列表不是成功回执')
    data = payload.get('data')
    if not isinstance(data, dict) or not isinstance(data.get('tasks'), list):
        raise ContractError('列表缺少data.tasks数组')
    tasks, seen = [], set()
    for item in data['tasks']:
        if not isinstance(item, dict) or not item.get('taskId') or not isinstance(item.get('title'), str):
            raise ContractError('待办缺少合法ID或标题')
        task_id = str(item['taskId'])
        if task_id in seen:
            raise ContractError('列表有重复ID，需核对去重契约')
        seen.add(task_id)
        tasks.append({'taskId': task_id, 'title': item['title'], 'planFinishDate': item.get('planFinishDate')})
    count = data.get('count')
    if count is not None and (type(count) is not int or count != len(tasks)):
        raise ContractError('count与本次任务数不一致，需核对分页契约')
    return tasks


def normalize_detail(payload, task):
    if not isinstance(payload, dict) or payload.get('ok') is not True or payload.get('outcome') != 'success':
        raise ContractError('详情不是成功回执')
    data = payload.get('data')
    if not isinstance(data, dict) or str(data.get('taskId')) != task['taskId']:
        raise ContractError('详情与请求任务ID不一致')
    if data.get('isDone') is not True:
        raise ContractError('详情不是已完成任务')
    subject = data.get('subject')
    if not isinstance(subject, str) or subject != task['title']:
        raise ContractError('详情标题与列表不一致，需核对数据快照')
    finish = data.get('finishTime')
    if type(finish) is not int or finish <= 0:
        raise ContractError('缺少合法实际完成毫秒时间，不用计划时间替代')
    try:
        dt.datetime.fromtimestamp(finish / 1000, TZ)
    except (ValueError, OverflowError, OSError) as exc:
        raise ContractError('实际完成时间超出合法范围') from exc
    return {'taskId': task['taskId'], 'title': subject, 'isDone': True,
            'createdTime': data.get('createdTime'), 'finishTime': finish,
            'planFinishDate': task.get('planFinishDate'), 'sourceTitle': data.get('sourceTitle')}


def initial_state(tasks, profile):
    digest = hashlib.sha256(json.dumps(tasks, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {'schemaVersion': SCHEMA_VERSION, 'profile': profile, 'inputHash': digest,
            'inputCount': len(tasks), 'status': 'in_progress', 'verified': {}, 'failures': {}, 'history': []}


def load_state(path, tasks, profile):
    expected = initial_state(tasks, profile)
    if not Path(path).exists():
        return expected
    state = read_json(path)
    for key in ['schemaVersion', 'profile', 'inputHash', 'inputCount']:
        if state.get(key) != expected[key]:
            raise ContractError('检查点版本、组织账号或输入快照不匹配：' + key)
    if not isinstance(state.get('verified'), dict) or not isinstance(state.get('failures'), dict):
        raise ContractError('检查点缺少有效结果或失败记录')
    lookup = {t['taskId']: t for t in tasks}
    for task_id, detail in state['verified'].items():
        if task_id not in lookup or not isinstance(detail, dict):
            raise ContractError('检查点包含其他输入任务')
        candidate = dict(detail, subject=detail.get('title'))
        normalize_detail({'ok': True, 'outcome': 'success', 'data': candidate}, lookup[task_id])
    if any(task_id not in lookup for task_id in state['failures']):
        raise ContractError('失败检查点包含其他输入任务')
    return state


def error_record(exc):
    # 不保留CLI原始stderr；可能包含授权URL、密码、工资或银行字段。
    safe_message = str(exc) if isinstance(exc, ContractError) else '详情读取失败；需在任务中核查原因后再决定恢复'
    return {'type': type(exc).__name__, 'message': safe_message,
            'at': dt.datetime.now(TZ).isoformat(), 'retryableAutomatically': False}


def read_detail(binary, profile, task, runner=subprocess.run):
    args = [binary, 'todo', '+get', '--task-id', task['taskId'], '--profile', profile,
            '--format', 'json', '--jq', PROJECTION]
    result = runner(args, capture_output=True, text=True, timeout=45)
    if result.returncode != 0:
        raise RuntimeError('CLI退出码：' + str(result.returncode))
    return normalize_detail(json.loads(result.stdout), task)


def enrich(tasks, state, checkpoint, binary, profile, workers=2,
           offline=False, resume_after_failure=False, reader=read_detail):
    if not 1 <= workers <= 4:
        raise ContractError('并发范围必须为1至4')
    if state['failures'] and not offline:
        if not resume_after_failure:
            state['status'] = 'blocked'
            atomic_json(checkpoint, state)
            return state
        state['history'].append({'kind': 'user_authorized_resume', 'failures': state['failures'],
                                 'at': dt.datetime.now(TZ).isoformat()})
        state['failures'] = {}
    pending = [t for t in tasks if t['taskId'] not in state['verified']]
    if offline:
        state['status'] = 'blocked' if state['failures'] else ('complete' if not pending else 'partial_offline')
        atomic_json(checkpoint, state)
        return state
    if not binary:
        raise ContractError('在线核验必须提供已验证的dws路径')
    atomic_json(checkpoint, state)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        # 一波最多workers条；任何失败后不再发起下一波，在途成功仍保存。
        for start in range(0, len(pending), workers):
            if state['failures']:
                break
            wave = {pool.submit(reader, binary, profile, task): task for task in pending[start:start + workers]}
            for future in concurrent.futures.as_completed(wave):
                task = wave[future]
                try:
                    detail = future.result()
                    state['verified'][task['taskId']] = detail
                except Exception as exc:
                    state['failures'][task['taskId']] = error_record(exc)
                state['status'] = 'blocked' if state['failures'] else 'in_progress'
                atomic_json(checkpoint, state)
                print('已核验 {}/{}，失败 {}'.format(len(state['verified']), len(tasks), len(state['failures'])), flush=True)
    state['status'] = 'blocked' if state['failures'] else ('complete' if len(state['verified']) == len(tasks) else 'partial')
    atomic_json(checkpoint, state)
    return state


def summary(tasks, state, days, now):
    now_ms = int(now.timestamp() * 1000)
    start_ms = int((now - dt.timedelta(days=days)).timestamp() * 1000)
    verified = list(state['verified'].values())
    recent = [r for r in verified if start_ms <= r['finishTime'] <= now_ms]
    recent.sort(key=lambda r: r['finishTime'], reverse=True)
    complete = state['status'] == 'complete' and len(verified) == len(tasks)
    return {'status': state['status'], 'inputReturnedCount': len(tasks),
            'verifiedCount': len(verified), 'unknownCount': len(tasks) - len(verified),
            'days': days, 'asOf': now.isoformat(), 'recentVerifiedCount': len(recent),
            'recentCountCompleteWithinReturnedList': complete,
            'companyWideOrEndpointExhaustionClaim': False,
            'note': '时间排名仅覆盖已核验子集；本脚本不证明全公司视图或上游分页耗尽',
            'recentVerifiedTasks': recent}


def stamp(value):
    if type(value) is not int or value <= 0:
        return ''
    try:
        return dt.datetime.fromtimestamp(value / 1000, TZ).strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError, OverflowError, OSError):
        return ''


def export_csv(path, tasks, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['组织ID', '账号ID', '待办ID', '标题', '计划完成或截止时间_非实际完成', '已核验实际完成时间', '来源', '核验状态'])
        corp_id, user_id = state['profile'].split(':', 1)
        for task in tasks:
            detail = state['verified'].get(task['taskId'], {})
            row = [corp_id, user_id, task['taskId'], task['title'], stamp(task.get('planFinishDate')),
                   stamp(detail.get('finishTime')), detail.get('sourceTitle', ''),
                   '已核验' if detail else ('失败未重试' if task['taskId'] in state['failures'] else '未核验')]
            safe = ["'" + v if isinstance(v, str) and v.lstrip().startswith(('=', '+', '-', '@')) else v for v in row]
            writer.writerow(safe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='已完成待办成功列表JSON')
    parser.add_argument('--checkpoint', required=True, help='任务.work内检查点路径，不放在技能目录')
    parser.add_argument('--profile', required=True, help='从profile list得到的corpId:userId')
    parser.add_argument('--dws', help='当前设备已验证执行程序路径')
    parser.add_argument('--workers', type=int, default=2, choices=range(1, 5))
    parser.add_argument('--days', type=int, default=30)
    parser.add_argument('--now', help='带时区ISO时点；默认当前北京时间')
    parser.add_argument('--offline', action='store_true', help='不发接口请求，只使用检查点和已读详情')
    parser.add_argument('--seed-detail', action='append', default=[], help='复用同一profile本次已读详情，可重复')
    parser.add_argument('--resume-after-failure', action='store_true', help='仅用户明确批准且故障条件已改变后允许继续；不自动重试')
    parser.add_argument('--summary', required=True, help='核验统计JSON路径')
    parser.add_argument('--csv', help='脱敏时间明细CSV路径')
    args = parser.parse_args()
    try:
        if not re.fullmatch(r'[^\s:,]+:[^\s:,]+', args.profile):
            raise ContractError('profile须使用真实corpId:userId')
        if args.days < 1:
            raise ContractError('days必须为正整数')
        now = dt.datetime.fromisoformat(args.now) if args.now else dt.datetime.now(TZ)
        if now.tzinfo is None:
            raise ContractError('now须包含时区')
        paths = [str(Path(x).resolve()) for x in [args.input, args.checkpoint, args.summary, args.csv] if x]
        if len(paths) != len(set(paths)):
            raise ContractError('输入、检查点和输出路径不能重叠')
        tasks = tasks_from_list(read_json(args.input))
        state = load_state(args.checkpoint, tasks, args.profile)
        lookup = {t['taskId']: t for t in tasks}
        for source in args.seed_detail:
            payload = read_json(source)
            task_id = str(payload.get('data', {}).get('taskId'))
            if task_id not in lookup:
                raise ContractError('已读详情不在当前输入列表')
            if task_id in state['verified']:
                continue
            state['verified'][task_id] = normalize_detail(payload, lookup[task_id])
            atomic_json(args.checkpoint, state)
        state = enrich(tasks, state, args.checkpoint, args.dws, args.profile,
                       args.workers, args.offline, args.resume_after_failure)
        report = summary(tasks, state, args.days, now)
        atomic_json(args.summary, report)
        if args.csv:
            export_csv(args.csv, tasks, state)
        print(json.dumps({k: v for k, v in report.items() if k != 'recentVerifiedTasks'}, ensure_ascii=False))
        return 0 if state['status'] == 'complete' else 2
    except Exception as exc:
        print(json.dumps({'status': 'blocked', 'error': error_record(exc)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
