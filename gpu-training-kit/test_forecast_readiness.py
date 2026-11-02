import hashlib
import tempfile
import unittest
from pathlib import Path
from audit_forecast_readiness import blockers,verify_constraints,verified_flag


class ForecastReadinessTests(unittest.TestCase):
    def row(self):
        return dict(outcome='UNKNOWN',binary_label='',source_unit_assignment_verified=False,
            anchor_is_verified_occurrence_or_issue_time=False,input_historical_availability_verified=False,
            association_date_start='2020-01-01',association_date_end_inclusive='2020-01-02',
            static_coverage_at_least_95pct=True,rain_all_168h_coverage_at_least_95pct=True,
            gfs_first_association_day_valid_area_fraction=1.,split='')

    def test_complete_covariates_do_not_verify_label_or_issue_time(self):
        reasons=blockers(self.row())
        self.assertIn('UNADJUDICATED_TARGET_LABEL',reasons)
        self.assertIn('CALENDAR_ANCHOR_NOT_VERIFIED_ISSUE_TIME',reasons)
        self.assertIn('HISTORICAL_INPUT_AVAILABILITY_UNVERIFIED',reasons)
        self.assertNotIn('STATIC_COVERAGE_BELOW_95PCT',reasons)

    def test_multiday_and_missing_forecast_have_separate_blockers(self):
        row=self.row();row['gfs_first_association_day_valid_area_fraction']=0
        reasons=blockers(row)
        self.assertIn('MULTIDAY_ASSOCIATION_NOT_ADJUDICATED_24H_TARGET',reasons)
        self.assertIn('FIRST_DAY_GFS_COVERAGE_BELOW_95PCT',reasons)

    def test_mixed_csv_boolean_flags_fail_closed(self):
        for value in ['False','false','',None,1,float('nan')]:
            self.assertFalse(verified_flag(value))
            row=self.row();row['source_unit_assignment_verified']=value
            self.assertIn('UNIT_ASSIGNMENT_UNVERIFIED',blockers(row))
        self.assertTrue(verified_flag(True));self.assertTrue(verified_flag(' True '))

    def test_source_constraint_rejects_changed_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'source.html').write_bytes(b'original')
            constraints={'records':[dict(record_id='x',snapshot_file='source.html',
                snapshot_sha256=hashlib.sha256(b'original').hexdigest())]}
            verify_constraints(root,constraints)
            (root/'source.html').write_bytes(b'changed')
            with self.assertRaises(ValueError):verify_constraints(root,constraints)


if __name__=='__main__':unittest.main()
