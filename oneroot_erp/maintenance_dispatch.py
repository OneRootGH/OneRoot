"""Explicit staff-confirmed dispatch events, separate from job and payment status."""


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
