from copy import deepcopy
from datetime import date
from types import SimpleNamespace
import unittest
from oneroot_erp.maintenance_dispatch import record_dispatch, followup_jobs


class DispatchTests(unittest.TestCase):
    def test_followups_deadlines_responses_and_deduplication(self):
        def job(identity, **changes):
            p=dict(status='Scheduled',issue=identity,scheduledDate='2026-12-27',assignedTo='Samuel',artisanDispatchStatus='Sent')
            p.update(changes)
            return SimpleNamespace(id=identity,module_key='maintenance_records',payload=p,status=p['status'],title=identity)
        records=[job('both'),job('accepted',artisanDispatchStatus='Accepted'),
                 job('declined',artisanDispatchStatus='Declined'),job('complete',status='Completed'),
                 job('complete-date',completedDate='2026-12-27'),
                 job('today',scheduledDate='2026-12-28'),
                 job('future-deadline',dueDate='2026-12-30'),
                 job('missing',artisanDispatchStatus='Not Sent',scheduledDate=''),
                 job('invalid-date',artisanDispatchStatus='Not Sent',scheduledDate='bad')]
        before=deepcopy([r.payload for r in records])
        result=followup_jobs(records,date(2026,12,28))
        self.assertEqual({r['id'] for r in result['awaiting']},{'both','today','future-deadline'})
        self.assertEqual({r['id'] for r in result['overdue']},{'both','accepted','declined'})
        self.assertEqual(len(result['reminders']),5)
        self.assertEqual(next(r for r in result['overdue'] if r['id']=='both')['daysLate'],1)
        self.assertEqual([r.payload for r in records],before)

    def job(self):
        return dict(assignedTo='Emmanuel', issue='Light repair', location='Medie', scheduledDate='2026-12-30',
                    status='Scheduled', customerCharge=100, maintenancePayments=[dict(amount=40)], actualCost=20)

    def test_sent_accepted_declined_keeps_job_and_payments(self):
        previous=self.job()
        for status in ('Sent','Accepted','Declined'):
            payload=deepcopy(previous)
            payload.update(artisanDispatchStatus=status,artisanDispatchNote='Confirmed by phone')
            self.assertEqual(record_dispatch(payload,previous,'Daniel','2026-12-28T22:00:00+00:00'),'')
            self.assertEqual(payload['artisanDispatchHistory'][-1]['status'],status)
            self.assertEqual(payload['artisanDispatchUpdatedBy'],'Daniel')
            for key in ('status','customerCharge','maintenancePayments','actualCost'):
                self.assertEqual(payload[key],previous[key])
            previous=deepcopy(payload)
        self.assertEqual(len(previous['artisanDispatchHistory']),3)
        saved=deepcopy(previous)
        self.assertEqual(record_dispatch(saved,previous,'Other','later'),'')
        self.assertEqual(len(saved['artisanDispatchHistory']),3)

    def test_cannot_accept_before_sent_or_send_without_details(self):
        previous=self.job()
        payload=dict(previous,artisanDispatchStatus='Accepted')
        self.assertIn('Sent',record_dispatch(payload,previous,'Daniel','now'))
        for missing in ('assignedTo','issue','location','scheduledDate'):
            payload=dict(previous,artisanDispatchStatus='Sent')
            payload[missing]=''
            self.assertTrue(record_dispatch(payload,previous,'Daniel','now'))

    def test_reassign_resets_status_and_preserves_history(self):
        previous=self.job()
        sent=dict(previous,artisanDispatchStatus='Sent')
        record_dispatch(sent,previous,'Daniel','first')
        reassigned=deepcopy(sent)
        reassigned['assignedTo']='Samuel'
        self.assertEqual(record_dispatch(reassigned,sent,'Philip','second'),'')
        self.assertEqual(reassigned['artisanDispatchStatus'],'Not Sent')
        self.assertEqual(reassigned['artisanDispatchHistory'][0]['artisan'],'Emmanuel')
        self.assertEqual(reassigned['artisanDispatchHistory'][1]['artisan'],'Samuel')
        self.assertEqual(len(sent['artisanDispatchHistory']),1)

    def test_decline_and_correction_need_note(self):
        previous=dict(self.job(),artisanDispatchStatus='Sent')
        for status in ('Declined','Not Sent'):
            self.assertTrue(record_dispatch(dict(previous,artisanDispatchStatus=status),previous,'Daniel','now'))
