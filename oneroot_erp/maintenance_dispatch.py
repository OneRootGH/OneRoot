"""Explicit staff-confirmed dispatch events, separate from job and payment status."""
from datetime import date


def followup_jobs(records, today):
    """Derive reminders without writing tasks, job status or financial records."""
    def day(value):
        try:
            return date.fromisoformat(str(value or '')[:10])
        except ValueError:
            return None

    awaiting, overdue, reminders = [], [], []
    for record in records:
        if record.module_key != 'maintenance_records':
            continue
        p = record.payload or {}
        status = str(p.get('status') or record.status or '').strip()
        if status in {'Completed', 'Cancelled', 'Closed'} or day(p.get('completedDate')):
            continue
        deadline = day(p.get('dueDate')) or day(p.get('scheduledDate'))
        waiting = p.get('artisanDispatchStatus') == 'Sent'
        late = bool(deadline and deadline < today)
        if not waiting and not late:
            continue
        row = dict(id=record.id, reference=p.get('workOrderNumber') or 'Work order',
                   issue=p.get('issue') or record.title, artisan=p.get('assignedTo') or p.get('vendor') or 'Not assigned',
                   dispatch=p.get('artisanDispatchStatus') or 'Not Sent', status=status,
                   scheduled=p.get('scheduledDate') or '', due=deadline.isoformat() if deadline else '',
                   daysLate=(today-deadline).days if late else 0, awaiting=waiting, overdue=late,
                   reminder='Confirm artisan acceptance and record their reply.' if waiting else 'Contact the artisan, check progress and update the job.',
                   sortDate=(deadline or day(p.get('reportedDate')) or date.max).isoformat())
        if waiting:
            awaiting.append(row)
        if late:
            overdue.append(row)
        reminders.append(row)
    for rows in (awaiting, overdue, reminders):
        rows.sort(key=lambda row: (not row['overdue'], row['sortDate'], row['id']))
    return dict(awaiting=awaiting, overdue=overdue, reminders=reminders)


def record_dispatch(payload, previous, actor, timestamp):
    old = previous.get('artisanDispatchStatus') or 'Not Sent'
    status = payload.get('artisanDispatchStatus') or 'Not Sent'
    artisan = str(payload.get('assignedTo') or '').strip()
    prior_artisan = str(previous.get('assignedTo') or '').strip()
    note = str(payload.get('artisanDispatchNote') or '').strip()[:1000]
    changed_artisan = artisan != prior_artisan
    if status not in {'Not Sent', 'Sent', 'Accepted', 'Declined'}:
        return 'Choose a valid artisan dispatch status.'
    if changed_artisan and old != 'Not Sent':
        status = 'Not Sent'
        note = f'Assignment changed from {prior_artisan or "Unassigned"} to {artisan or "Unassigned"}; dispatch reset.'
    if status in {'Accepted', 'Declined'} and old not in {'Sent', 'Accepted', 'Declined'}:
        return 'Record the job as Sent before recording the artisan response.'
    if status != 'Not Sent' and not artisan:
        return 'Select an artisan before recording dispatch or a response.'
    if status == 'Sent' and (not payload.get('issue') or not payload.get('location') or not payload.get('scheduledDate')):
        return 'Enter the task, location and scheduled date before marking the job Sent.'
    if status != old and status == 'Declined' and not note:
        return 'Add the artisan response or decline reason in Dispatch / Response Note.'
    if status != old and status == 'Not Sent' and not note:
        return 'Add a correction reason when resetting a dispatch to Not Sent.'
    history = list(previous.get('artisanDispatchHistory') or [])
    if status != old or note != str(previous.get('artisanDispatchNote') or '').strip() or (changed_artisan and old != 'Not Sent'):
        history.append(dict(status=status, artisan=artisan, previousArtisan=prior_artisan,
                            recordedBy=actor, recordedAt=timestamp, note=note))
        payload['artisanDispatchUpdatedBy'] = actor
        payload['artisanDispatchUpdatedAt'] = timestamp
    payload['artisanDispatchStatus'] = status
    payload['artisanDispatchNote'] = note
    payload['artisanDispatchHistory'] = history
    return ''
